"""Verify health snapshot distributions are not mechanically age-flat."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


def _age(person: Person) -> int:
    return TODAY.year - person.identity.dob.year - (
        (TODAY.month, TODAY.day) < (person.identity.dob.month, person.identity.dob.day)
    )


def _age_band(age: int) -> str:
    if age >= 70:
        return "70+"
    return f"{age // 10 * 10}s"


def _generate(n_per_locale: int, seed: int) -> list[Person]:
    return [
        make_person(locale=locale, profile_seq=seq, global_seed=seed, today=TODAY)
        for locale in LOCALES
        for seq in range(1, n_per_locale + 1)
    ]


def _load_profiles_jsonl(path: Path) -> list[Person]:
    return [Person.model_validate(json.loads(line)) for line in path.read_text().splitlines() if line.strip()]


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    disability_by_band: Counter[str] = Counter()
    records_by_band: Counter[str] = Counter()
    disability_type_by_band: dict[str, Counter[str]] = defaultdict(Counter)
    allergies_by_band: Counter[str] = Counter()
    blood_by_locale: dict[str, Counter[str]] = defaultdict(Counter)

    for person in people:
        band = _age_band(_age(person))
        records_by_band[band] += 1
        blood_by_locale[person.locale][person.health.blood_type] += 1
        if person.health.disability_status:
            disability_by_band[band] += 1
            disability_type_by_band[band][person.health.disability_status] += 1
        if person.health.allergies:
            allergies_by_band[band] += 1

    rates = {
        band: disability_by_band[band] / records_by_band[band]
        for band in sorted(records_by_band)
        if records_by_band[band]
    }
    young = [p for p in people if 18 <= _age(p) < 40]
    older = [p for p in people if _age(p) >= 60]
    young_types: Counter[str] = Counter(p.health.disability_status for p in young if p.health.disability_status)
    older_types: Counter[str] = Counter(p.health.disability_status for p in older if p.health.disability_status)
    young_rate = sum(young_types.values()) / len(young) if young else 0.0
    older_rate = sum(older_types.values()) / len(older) if older else 0.0
    young_allergy_rate = sum(bool(p.health.allergies) for p in young) / len(young) if young else 0.0
    older_allergy_rate = sum(bool(p.health.allergies) for p in older) / len(older) if older else 0.0
    young_mobility_hearing = (
        (young_types["Mobility"] + young_types["Hearing"]) / sum(young_types.values())
        if young_types
        else 0.0
    )
    older_mobility_hearing = (
        (older_types["Mobility"] + older_types["Hearing"]) / sum(older_types.values())
        if older_types
        else 0.0
    )
    young_mental_health = young_types["Mental Health"] / sum(young_types.values()) if young_types else 0.0
    older_mental_health = older_types["Mental Health"] / sum(older_types.values()) if older_types else 0.0

    print(f"records                    = {len(people)}")
    print(f"disability_rate_by_age     = {dict(rates)}")
    print(f"disability_types_young     = {dict(young_types.most_common())}")
    print(f"disability_types_older     = {dict(older_types.most_common())}")
    print(f"allergy_rate_by_age        = {dict((band, allergies_by_band[band] / records_by_band[band]) for band in sorted(records_by_band))}")
    print(f"young_allergy_rate         = {young_allergy_rate:.3f}")
    print(f"older_allergy_rate         = {older_allergy_rate:.3f}")
    print(
        "blood_type_top_by_locale   = "
        f"{dict((locale, dict(counter.most_common(4))) for locale, counter in sorted(blood_by_locale.items()))}"
    )

    if len(young) <= 100 or len(older) <= 100:
        errors.append("too few young/older records for a robust health check")
    if older_rate < young_rate + 0.10:
        errors.append(f"disability prevalence is too age-flat: young={young_rate:.3f} older={older_rate:.3f}")
    if older_mobility_hearing < young_mobility_hearing + 0.10:
        errors.append(
            "mobility/hearing disability mix is too age-flat: "
            f"young={young_mobility_hearing:.3f} older={older_mobility_hearing:.3f}"
        )
    if young_mental_health < older_mental_health + 0.10:
        errors.append(
            "mental-health disability mix is too age-flat: "
            f"young={young_mental_health:.3f} older={older_mental_health:.3f}"
        )
    if young_allergy_rate < older_allergy_rate + 0.06:
        errors.append(
            f"allergy prevalence is too age-flat: young={young_allergy_rate:.3f} older={older_allergy_rate:.3f}"
        )
    if blood_by_locale["IN"]:
        in_total = sum(blood_by_locale["IN"].values())
        in_b_pos = blood_by_locale["IN"]["B+"] / in_total
        in_a_pos = blood_by_locale["IN"]["A+"] / in_total
        if in_b_pos < 0.24 or in_b_pos <= in_a_pos:
            errors.append(f"IN blood-type mix is not B+ weighted: {dict(blood_by_locale['IN'])}")
    if blood_by_locale["PH"]:
        ph_total = sum(blood_by_locale["PH"].values())
        ph_o_pos = blood_by_locale["PH"]["O+"] / ph_total
        ph_a_pos = blood_by_locale["PH"]["A+"] / ph_total
        if ph_o_pos < 0.36 or ph_o_pos <= ph_a_pos:
            errors.append(f"PH blood-type mix is not O+ weighted: {dict(blood_by_locale['PH'])}")
    if blood_by_locale["UK"]:
        uk_total = sum(blood_by_locale["UK"].values())
        uk_o_neg = blood_by_locale["UK"]["O-"] / uk_total
        if uk_o_neg < 0.08:
            errors.append(f"UK blood-type Rh-negative rate is too low: {dict(blood_by_locale['UK'])}")
    allergy_by_locale: dict[str, Counter[str]] = defaultdict(Counter)
    for person in people:
        allergy_by_locale[person.locale].update(person.health.allergies)
    if allergy_by_locale["PH"]:
        ph_allergy_total = sum(allergy_by_locale["PH"].values())
        ph_seafood = allergy_by_locale["PH"]["Seafood"] / ph_allergy_total
        ph_pollen = allergy_by_locale["PH"]["Pollen"] / ph_allergy_total
        if ph_seafood < 0.15 or ph_seafood <= ph_pollen:
            errors.append(f"PH allergy mix is not seafood-weighted: {dict(allergy_by_locale['PH'])}")
    if allergy_by_locale["IN"]:
        in_allergy_total = sum(allergy_by_locale["IN"].values())
        in_dust_gluten = (
            allergy_by_locale["IN"]["Dust"] + allergy_by_locale["IN"]["Gluten"]
        ) / in_allergy_total
        if in_dust_gluten < 0.35:
            errors.append(f"IN allergy mix is not dust/gluten-weighted: {dict(allergy_by_locale['IN'])}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-per-locale", type=int, default=600)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--profiles-jsonl", type=Path, help="Audit an existing profiles.jsonl instead of generating.")
    args = parser.parse_args()

    people = _load_profiles_jsonl(args.profiles_jsonl) if args.profiles_jsonl else _generate(
        args.n_per_locale,
        args.seed,
    )
    errors = _check_people(people)
    if errors:
        print("\nFAIL: health-quality invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: health-quality invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
