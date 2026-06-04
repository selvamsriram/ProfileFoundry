"""Finance realism invariants."""

from __future__ import annotations

from collections import defaultdict
from datetime import date

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.generate.finance_health import _finance_tier_income_compatible
from profilefoundry.generate.locales import LOCAL_SALARY_MULTIPLIER, tier_damping
from profilefoundry.generate.occupation import TITLE_TO_TIER
from profilefoundry.schema import Locale, Person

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


@pytest.fixture(scope="module")
def sample_people() -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, 1500):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=4321, today=TODAY))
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


def test_employed_income_matches_current_salary(sample_people: list[Person]) -> None:
    for person in sample_people:
        current = _current_employment(person)
        if current is None:
            continue
        assert person.finance.annual_income.currency == current.salary.currency, person.profile_id
        assert abs(float(person.finance.annual_income.amount) - float(current.salary.amount)) <= 0.01, (
            person.profile_id,
            person.finance.annual_income,
            current.salary,
        )


def test_finance_status_is_compatible_with_visible_income(sample_people: list[Person]) -> None:
    checked = 0
    for person in sample_people:
        tier = person.finance.finance_status
        if tier is None:
            continue
        checked += 1
        assert _finance_tier_income_compatible(tier, _baseline_income_usd(person)), (
            person.profile_id,
            person.locale,
            tier,
            person.finance.annual_income,
        )
    assert checked > 100


def test_nonretired_adults_without_current_job_have_no_income_tier(sample_people: list[Person]) -> None:
    for person in sample_people:
        if _current_employment(person) is not None or _age(person) >= 60:
            continue
        assert float(person.finance.annual_income.amount) == 0.0, person.profile_id
        assert person.finance.finance_status is None, person.profile_id


def test_nonemployed_established_adults_keep_credit_files(sample_people: list[Person]) -> None:
    eligible = [
        person
        for person in sample_people
        if _current_employment(person) is None and 30 <= _age(person) < 60
    ]
    with_credit = [person for person in eligible if person.finance.credit_score is not None]

    assert len(eligible) >= 100
    assert 0.70 <= len(with_credit) / len(eligible) < 0.98


def test_employed_established_adults_do_not_all_have_credit_files(sample_people: list[Person]) -> None:
    eligible = [
        person
        for person in sample_people
        if _current_employment(person) is not None and 30 <= _age(person) < 60
    ]
    with_credit = [person for person in eligible if person.finance.credit_score is not None]

    assert len(eligible) >= 100
    assert 0.80 <= len(with_credit) / len(eligible) < 0.99


def test_midlife_nonemployed_adults_do_not_have_mechanically_tiny_net_worth(
    sample_people: list[Person],
) -> None:
    values = sorted(
        _baseline_net_worth_usd(person)
        for person in sample_people
        if person.locale == "US" and _current_employment(person) is None and 45 <= _age(person) < 60
    )

    assert len(values) >= 100
    assert _median(values) >= 15_000
    assert values[int(0.9 * (len(values) - 1))] >= 75_000


def test_retiree_pension_medians_follow_education_gradient(sample_people: list[Person]) -> None:
    us_retirees: dict[str, list[float]] = defaultdict(list)
    for person in sample_people:
        if person.locale != "US" or _current_employment(person) is not None or _age(person) < 60:
            continue
        degree = person.education[0].degree if person.education else "None"
        us_retirees[degree].append(float(person.finance.annual_income.amount))

    for degree in ("None", "High School", "Some College", "Bachelor"):
        assert len(us_retirees[degree]) >= 20, (degree, len(us_retirees[degree]))
    assert len(us_retirees["Doctorate"]) >= 5, ("Doctorate", len(us_retirees["Doctorate"]))

    med_none = _median(us_retirees["None"])
    med_high_school = _median(us_retirees["High School"])
    med_some_college = _median(us_retirees["Some College"])
    med_bachelor = _median(us_retirees["Bachelor"])
    med_doctorate = _median(us_retirees["Doctorate"])

    assert med_high_school >= med_none * 0.85
    assert med_some_college <= med_bachelor * 1.25
    assert med_doctorate > med_bachelor


def test_credit_score_scales_are_locale_specific(sample_people: list[Person]) -> None:
    seen_credit_locales: set[Locale] = set()
    for person in sample_people:
        scale = person.finance.credit_score_scale
        if person.finance.credit_score is None:
            assert scale is None, person.profile_id
            continue
        seen_credit_locales.add(person.locale)
        assert scale == EXPECTED_CREDIT_SCALE[person.locale], (person.profile_id, person.locale, scale)

    assert seen_credit_locales == set(LOCALES)
