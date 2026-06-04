"""Verify finance realism invariants.

This is the script companion to ``tests/invariants/test_finance_quality.py``.
It checks salary/income consistency, zero-income treatment for non-retired
adults without current work, plausible non-universal credit-file prevalence,
and a retiree-pension education gradient.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.generate.finance_health import _finance_tier_income_compatible  # noqa: E402
from profilefoundry.generate.locales import LOCAL_SALARY_MULTIPLIER, tier_damping  # noqa: E402
from profilefoundry.generate.occupation import TITLE_TO_TIER  # noqa: E402
from profilefoundry.schema import Locale, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)
EXPECTED_CREDIT_SCALE: dict[Locale, str] = {
    "US": "FICO-300-850",
    "UK": "UK-Experian-0-999",
    "CA": "CA-Equifax-300-900",
    "AU": "AU-Equifax-0-1200",
    "NZ": "Centrix-0-1000",
    "IE": "IE-Experian-0-999",
    "IN": "CIBIL-300-900",
    "PH": "CIC-300-850",
}


def _generate(n_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, n_per_locale + 1):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=seed, today=TODAY))
    return people


def _load_profiles_jsonl(path: Path) -> list[Person]:
    people: list[Person] = []
    with path.open() as fh:
        for line in fh:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _age(person: Person) -> int:
    return TODAY.year - person.identity.dob.year - (
        (TODAY.month, TODAY.day) < (person.identity.dob.month, person.identity.dob.day)
    )


def _current_employment(person: Person):
    return next((employment for employment in person.employment if employment.valid_to is None), None)


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[len(ordered) // 2]


def _baseline_income_usd(person: Person) -> float:
    local_income = float(person.finance.annual_income.amount)
    current = _current_employment(person)
    divisor = LOCAL_SALARY_MULTIPLIER[person.locale]
    if current is not None:
        tier = TITLE_TO_TIER.get(current.job_title, "Entry/Service")
        divisor *= tier_damping(person.locale, tier)
    elif _age(person) >= 60:
        divisor *= tier_damping(person.locale, "Professional/Analyst")
    return local_income / divisor


def _baseline_net_worth_usd(person: Person) -> float:
    return float(person.finance.net_worth.amount) / LOCAL_SALARY_MULTIPLIER[person.locale]


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    us_retirees: dict[str, list[float]] = defaultdict(list)
    scale_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    employed_credit_eligible = 0
    employed_credit_present = 0
    nonemployed_credit_eligible = 0
    nonemployed_credit_present = 0
    us_nonemployed_45_59_net_worth: list[float] = []
    income_tier_mismatches = 0

    for person in people:
        if person.finance.credit_score is None:
            if person.finance.credit_score_scale is not None:
                errors.append(f"{person.profile_id} has credit scale without credit score")
        elif person.finance.credit_score_scale != EXPECTED_CREDIT_SCALE[person.locale]:
            errors.append(
                f"{person.profile_id} {person.locale} uses {person.finance.credit_score_scale} "
                f"instead of {EXPECTED_CREDIT_SCALE[person.locale]}"
            )
        if person.finance.credit_score_scale is not None:
            scale_counts[person.locale][person.finance.credit_score_scale] += 1

        if person.finance.finance_status is not None:
            baseline_income = _baseline_income_usd(person)
            if not _finance_tier_income_compatible(person.finance.finance_status, baseline_income):
                income_tier_mismatches += 1
                errors.append(
                    f"{person.profile_id} has income-incompatible finance tier: "
                    f"{person.finance.finance_status} for baseline_income_usd={baseline_income:.2f}"
                )

        current = _current_employment(person)
        age = _age(person)
        if current is not None:
            if person.finance.annual_income.currency != current.salary.currency:
                errors.append(f"{person.profile_id} income currency does not match current salary")
            if abs(float(person.finance.annual_income.amount) - float(current.salary.amount)) > 0.01:
                errors.append(f"{person.profile_id} annual income does not match current salary")
            if 30 <= age < 60:
                employed_credit_eligible += 1
                if person.finance.credit_score is not None:
                    employed_credit_present += 1
        elif age < 60:
            if float(person.finance.annual_income.amount) != 0.0:
                errors.append(f"{person.profile_id} non-retired adult without current job has income")
            if person.finance.finance_status is not None:
                errors.append(f"{person.profile_id} non-retired adult without current job has finance tier")
            if age >= 30:
                nonemployed_credit_eligible += 1
                if person.finance.credit_score is not None:
                    nonemployed_credit_present += 1
            if person.locale == "US" and 45 <= age < 60:
                us_nonemployed_45_59_net_worth.append(_baseline_net_worth_usd(person))

        if person.locale == "US" and current is None and age >= 60:
            degree = person.education[0].degree if person.education else "None"
            us_retirees[degree].append(float(person.finance.annual_income.amount))

    medians = {degree: _median(values) for degree, values in us_retirees.items() if values}
    employed_credit_rate = (
        employed_credit_present / employed_credit_eligible
        if employed_credit_eligible
        else 0.0
    )
    nonemployed_credit_rate = (
        nonemployed_credit_present / nonemployed_credit_eligible
        if nonemployed_credit_eligible
        else 0.0
    )
    print(f"records                  = {len(people)}")
    print(f"credit_scale_counts      = {dict(sorted((loc, dict(scales)) for loc, scales in scale_counts.items()))}")
    print(f"us_retiree_pension_medians = {dict(sorted(medians.items()))}")
    print(
        "employed_30_59_credit_rate = "
        f"{employed_credit_present}/{employed_credit_eligible} ({employed_credit_rate:.3f})"
    )
    print(
        "nonemployed_30_59_credit_rate = "
        f"{nonemployed_credit_present}/{nonemployed_credit_eligible} ({nonemployed_credit_rate:.3f})"
    )
    if us_nonemployed_45_59_net_worth:
        ordered_midlife_net_worth = sorted(us_nonemployed_45_59_net_worth)
        us_nonemployed_45_59_median = _median(ordered_midlife_net_worth)
        us_nonemployed_45_59_p90 = ordered_midlife_net_worth[int(0.9 * (len(ordered_midlife_net_worth) - 1))]
    else:
        us_nonemployed_45_59_median = 0.0
        us_nonemployed_45_59_p90 = 0.0
    print(
        "us_nonemployed_45_59_net_worth = "
        f"n={len(us_nonemployed_45_59_net_worth)} "
        f"median={us_nonemployed_45_59_median:.2f} p90={us_nonemployed_45_59_p90:.2f}"
    )
    print(f"income_tier_mismatches  = {income_tier_mismatches}")
    if employed_credit_eligible < 100:
        errors.append(f"too few employed credit-eligible adults: {employed_credit_eligible}")
    elif not (0.80 <= employed_credit_rate < 0.99):
        errors.append(
            f"employed adults ages 30-59 have implausible credit-file prevalence: {employed_credit_rate:.3f}"
        )
    if nonemployed_credit_eligible < 100:
        errors.append(f"too few non-employed credit-eligible adults: {nonemployed_credit_eligible}")
    elif not (0.70 <= nonemployed_credit_rate < 0.98):
        errors.append(
            f"non-employed adults ages 30-59 have implausible credit-file prevalence: "
            f"{nonemployed_credit_rate:.3f}"
        )
    if len(us_nonemployed_45_59_net_worth) < 100:
        errors.append(
            f"too few US non-employed adults ages 45-59 for net-worth check: "
            f"{len(us_nonemployed_45_59_net_worth)}"
        )
    elif us_nonemployed_45_59_median < 15_000 or us_nonemployed_45_59_p90 < 75_000:
        errors.append(
            "US non-employed adults ages 45-59 have mechanically tiny net worth: "
            f"median={us_nonemployed_45_59_median:.2f} p90={us_nonemployed_45_59_p90:.2f}"
        )

    for degree in ("None", "High School", "Some College", "Bachelor"):
        if len(us_retirees[degree]) < 20:
            errors.append(f"too few US retiree samples for {degree}: {len(us_retirees[degree])}")
    if len(us_retirees["Doctorate"]) < 5:
        errors.append(f"too few US retiree samples for Doctorate: {len(us_retirees['Doctorate'])}")

    if not errors:
        if medians["High School"] < medians["None"] * 0.85:
            errors.append("High School retiree median is implausibly below no-record median")
        if medians["Some College"] > medians["Bachelor"] * 1.25:
            errors.append("Some College retiree median is implausibly above Bachelor median")
        if medians["Doctorate"] <= medians["Bachelor"]:
            errors.append("Doctorate retiree median is not above Bachelor median")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-per-locale", type=int, default=1500)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--profiles-jsonl", type=Path, help="Audit an existing profiles.jsonl instead of generating.")
    args = parser.parse_args()

    people = _load_profiles_jsonl(args.profiles_jsonl) if args.profiles_jsonl else _generate(
        args.n_per_locale,
        args.seed,
    )
    errors = _check_people(people)
    if errors:
        print("\nFAIL: finance-quality invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: finance-quality invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
