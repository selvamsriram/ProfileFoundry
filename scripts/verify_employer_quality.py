"""Verify employer pool metadata and job/industry compatibility."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections import defaultdict
from datetime import date
from pathlib import Path

import pyarrow.parquet as pq

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.generate.occupation import TITLE_TO_TIER  # noqa: E402
from profilefoundry.generate.employer_names import infer_industry_from_employer_name  # noqa: E402
from profilefoundry.io.hf_export import write_employers_parquet, write_employment_parquet  # noqa: E402
from profilefoundry.linkage.employers import eligible_industries_for_title, employer_pool_for  # noqa: E402
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


def _generate(n_households_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for bundle in iter_households(locale, n_households_per_locale, global_seed=seed, today=TODAY):
            people.extend(bundle.persons)
    return people


def _load_profiles_jsonl(path: Path) -> list[Person]:
    people: list[Person] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _pool_metadata(people: list[Person]) -> dict[str, tuple[str, str]]:
    seeds_by_locale: dict[str, set[int]] = defaultdict(set)
    for person in people:
        seeds_by_locale[person.locale].add(person.generation.global_seed)

    metadata: dict[str, tuple[str, str]] = {}
    for locale, seeds in seeds_by_locale.items():
        if len(seeds) != 1:
            raise ValueError(f"multiple global seeds found for locale {locale}: {sorted(seeds)}")
        seed = next(iter(seeds))
        for employer in employer_pool_for(locale, seed):
            metadata[employer.employer_id] = (employer.industry, employer.size_label)
    return metadata


def _check_tables(
    people: list[Person],
    *,
    employment,
    employers,
) -> list[str]:
    errors: list[str] = []
    metadata = _pool_metadata(people)
    current = employment[employment["is_current"]].copy()
    current["pool_industry"] = current["employer_id"].map(
        lambda employer_id: metadata.get(employer_id, (None, None))[0]
    )
    current["tier"] = current["job_title"].map(lambda title: TITLE_TO_TIER.get(title, "Entry/Service"))
    missing_metadata = current[current["pool_industry"].isna()]
    current["eligible_industries"] = current["job_title"].map(eligible_industries_for_title)
    employment["visible_industry"] = employment["employer_name"].map(infer_industry_from_employer_name)
    employment["eligible_industries"] = employment["job_title"].map(eligible_industries_for_title)
    incompatible = current[
        current.apply(
            lambda row: (
                row.pool_industry not in row.eligible_industries
                if row.pool_industry == row.pool_industry
                else False
            ),
            axis=1,
        )
    ]
    visible_cue_mismatches = employment[
        employment.apply(
            lambda row: (
                bool(row.visible_industry)
                and row.visible_industry not in row.eligible_industries
            ),
            axis=1,
        )
    ]

    print(f"records                  = {len(people)}")
    print(f"current_employments      = {len(current)}")
    print(f"employer_rows            = {len(employers)}")
    print(f"missing_pool_metadata    = {len(missing_metadata)}")
    print(f"incompatible_current_jobs= {len(incompatible)}")
    print(f"visible_employer_cue_mismatches = {len(visible_cue_mismatches)}")
    print(f"current_job_tiers        = {current['tier'].value_counts().to_dict()}")
    if "industry" in employers.columns:
        print(f"export_industries        = {employers['industry'].value_counts(dropna=False).to_dict()}")
    if "size_label" in employers.columns:
        print(f"export_size_labels       = {employers['size_label'].value_counts(dropna=False).to_dict()}")

    if not missing_metadata.empty:
        examples = missing_metadata[["profile_id", "employer_id", "job_title"]].head(10).to_dict("records")
        errors.append(f"current employment rows missing pool metadata: {examples}")
    if not incompatible.empty:
        examples = incompatible[
            [
                "profile_id",
                "employer_id",
                "employer_name",
                "job_title",
                "tier",
                "pool_industry",
                "eligible_industries",
            ]
        ].head(10).to_dict("records")
        errors.append(f"current jobs assigned to incompatible employer industries: {examples}")
    if not visible_cue_mismatches.empty:
        examples = visible_cue_mismatches[
            [
                "profile_id",
                "employer_id",
                "employer_name",
                "job_title",
                "is_current",
                "visible_industry",
                "eligible_industries",
            ]
        ].head(10).to_dict("records")
        errors.append(f"employment rows have incompatible visible employer industry cues: {examples}")

    required_employer_columns = {"industry", "size_label"}
    missing_employer_columns = required_employer_columns - set(employers.columns)
    if missing_employer_columns:
        errors.append(f"employers export missing pool metadata columns: {sorted(missing_employer_columns)}")
        return errors

    current_employer_ids = set(current["employer_id"])
    current_employers = employers[employers["employer_id"].isin(current_employer_ids)]
    null_all_metadata = employers[
        employers["industry"].isna() | employers["size_label"].isna()
    ]
    if not null_all_metadata.empty:
        examples = null_all_metadata[["employer_id", "name", "employee_count_in_dataset"]].head(10).to_dict("records")
        errors.append(f"employer dimension rows missing industry/size metadata: {examples}")
    null_current_metadata = current_employers[
        current_employers["industry"].isna() | current_employers["size_label"].isna()
    ]
    if not null_current_metadata.empty:
        examples = null_current_metadata[["employer_id", "name"]].head(10).to_dict("records")
        errors.append(f"current employers missing exported pool metadata: {examples}")

    for row in current_employers.itertuples(index=False):
        expected = metadata.get(row.employer_id)
        if not expected:
            continue
        if row.industry != expected[0] or row.size_label != expected[1]:
            errors.append(
                f"{row.employer_id} exported industry/size=({row.industry!r}, {row.size_label!r}) "
                f"but pool metadata is {expected!r}"
            )
            if len(errors) >= 10:
                break
    return errors


def _check_generated(n_households_per_locale: int, seed: int) -> list[str]:
    people = _generate(n_households_per_locale, seed)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        write_employment_parquet(people, out / "employment.parquet")
        write_employers_parquet(people, out / "employers.parquet")
        return _check_tables(
            people,
            employment=pq.read_table(out / "employment.parquet").to_pandas(),
            employers=pq.read_table(out / "employers.parquet").to_pandas(),
        )


def _check_dataset_dir(dataset_dir: Path) -> list[str]:
    people = _load_profiles_jsonl(dataset_dir / "profiles.jsonl")
    return _check_tables(
        people,
        employment=pq.read_table(dataset_dir / "employment.parquet").to_pandas(),
        employers=pq.read_table(dataset_dir / "employers.parquet").to_pandas(),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-households-per-locale", type=int, default=500)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--dataset-dir", type=Path, help="Audit an existing normalized release directory.")
    args = parser.parse_args()

    errors = (
        _check_dataset_dir(args.dataset_dir)
        if args.dataset_dir
        else _check_generated(args.n_households_per_locale, args.seed)
    )
    if errors:
        print("\nFAIL: employer quality invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: employer quality invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
