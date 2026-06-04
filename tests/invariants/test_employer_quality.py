"""Employer assignment and export realism invariants."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from pathlib import Path

import pyarrow.parquet as pq

from profilefoundry.generate.employer_names import infer_industry_from_employer_name
from profilefoundry.io.hf_export import write_employers_parquet, write_employment_parquet
from profilefoundry.linkage.employers import eligible_industries_for_title, employer_pool_for
from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import Person

TODAY = date(2026, 5, 24)
LOCALES = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")


def _sample_people() -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for bundle in iter_households(locale, 160, global_seed=4321, today=TODAY):
            people.extend(bundle.persons)
    return people


def _pool_metadata(people: list[Person]) -> dict[str, tuple[str, str]]:
    seeds_by_locale: dict[str, set[int]] = defaultdict(set)
    for person in people:
        seeds_by_locale[person.locale].add(person.generation.global_seed)

    metadata: dict[str, tuple[str, str]] = {}
    for locale, seeds in seeds_by_locale.items():
        assert len(seeds) == 1
        seed = next(iter(seeds))
        for employer in employer_pool_for(locale, seed):
            metadata[employer.employer_id] = (employer.industry, employer.size_label)
    return metadata


def test_current_jobs_are_compatible_with_assigned_employer_industry() -> None:
    people = _sample_people()
    metadata = _pool_metadata(people)
    offenders: list[tuple[str, str, str, str]] = []

    for person in people:
        for employment in person.employment:
            if employment.valid_to is not None:
                continue
            industry = metadata[employment.employer_id][0]
            eligible = eligible_industries_for_title(employment.job_title)
            if industry not in eligible:
                offenders.append((person.profile_id, employment.job_title, industry, repr(eligible)))

    assert not offenders[:10]


def test_visible_employer_industry_cues_match_job_titles() -> None:
    people = _sample_people()
    offenders: list[tuple[str, str, str, str, str]] = []

    for person in people:
        for employment in person.employment:
            visible_industry = infer_industry_from_employer_name(employment.employer_name)
            if visible_industry is None:
                continue
            eligible = eligible_industries_for_title(employment.job_title)
            if visible_industry not in eligible:
                offenders.append(
                    (
                        person.profile_id,
                        employment.job_title,
                        employment.employer_name,
                        visible_industry,
                        repr(eligible),
                    )
                )

    assert not offenders[:10]


def test_employer_export_includes_pool_metadata(tmp_path: Path) -> None:
    people = _sample_people()
    metadata = _pool_metadata(people)
    employment_path = tmp_path / "employment.parquet"
    employers_path = tmp_path / "employers.parquet"
    write_employment_parquet(people, employment_path)
    write_employers_parquet(people, employers_path)

    employment = pq.read_table(employment_path).to_pandas()
    employers = pq.read_table(employers_path).to_pandas()

    assert {"industry", "size_label"}.issubset(employers.columns)
    assert employers["industry"].notna().all()
    assert employers["size_label"].notna().all()
    current_employer_ids = set(employment[employment["is_current"]]["employer_id"])
    current_employers = employers[employers["employer_id"].isin(current_employer_ids)]
    assert current_employers["industry"].notna().all()
    assert current_employers["size_label"].notna().all()

    for row in current_employers.itertuples(index=False):
        industry, size_label = metadata[row.employer_id]
        assert row.industry == industry
        assert row.size_label == size_label

    for row in employers.itertuples(index=False):
        current_ids = json.loads(row.current_employee_profile_ids_json)
        if current_ids:
            assert row.industry is not None and row.industry == row.industry
            assert row.size_label is not None and row.size_label == row.size_label
