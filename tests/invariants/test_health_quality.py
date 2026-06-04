"""Health snapshot invariants."""

from __future__ import annotations

from collections import Counter
from datetime import date

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.schema import Locale, Person

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)


@pytest.fixture(scope="module")
def sample_people() -> list[Person]:
    return [
        make_person(locale=locale, profile_seq=seq, global_seed=4321, today=TODAY)
        for locale in LOCALES
        for seq in range(1, 600)
    ]


def _age(person: Person) -> int:
    return TODAY.year - person.identity.dob.year - (
        (TODAY.month, TODAY.day) < (person.identity.dob.month, person.identity.dob.day)
    )


def test_disability_prevalence_increases_with_age(sample_people: list[Person]) -> None:
    young = [p for p in sample_people if 18 <= _age(p) < 40]
    older = [p for p in sample_people if _age(p) >= 60]
    assert len(young) > 100
    assert len(older) > 100

    young_rate = sum(bool(p.health.disability_status) for p in young) / len(young)
    older_rate = sum(bool(p.health.disability_status) for p in older) / len(older)

    assert older_rate >= young_rate + 0.10, (young_rate, older_rate)


def test_disability_type_mix_is_age_sensitive(sample_people: list[Person]) -> None:
    young_types: Counter[str] = Counter(
        p.health.disability_status
        for p in sample_people
        if 18 <= _age(p) < 40 and p.health.disability_status
    )
    older_types: Counter[str] = Counter(
        p.health.disability_status
        for p in sample_people
        if _age(p) >= 60 and p.health.disability_status
    )
    assert sum(young_types.values()) > 50
    assert sum(older_types.values()) > 50

    young_mobility_hearing = (young_types["Mobility"] + young_types["Hearing"]) / sum(young_types.values())
    older_mobility_hearing = (older_types["Mobility"] + older_types["Hearing"]) / sum(older_types.values())
    young_mental_health = young_types["Mental Health"] / sum(young_types.values())
    older_mental_health = older_types["Mental Health"] / sum(older_types.values())

    assert older_mobility_hearing >= young_mobility_hearing + 0.10, (young_types, older_types)
    assert young_mental_health >= older_mental_health + 0.10, (young_types, older_types)


def test_allergy_prevalence_declines_for_older_adults(sample_people: list[Person]) -> None:
    young = [p for p in sample_people if 18 <= _age(p) < 40]
    older = [p for p in sample_people if _age(p) >= 60]
    assert len(young) > 100
    assert len(older) > 100

    young_rate = sum(bool(p.health.allergies) for p in young) / len(young)
    older_rate = sum(bool(p.health.allergies) for p in older) / len(older)

    assert young_rate >= older_rate + 0.06, (young_rate, older_rate)


def test_allergy_type_mix_varies_by_locale(sample_people: list[Person]) -> None:
    by_locale: dict[Locale, Counter[str]] = {locale: Counter() for locale in LOCALES}
    for person in sample_people:
        by_locale[person.locale].update(person.health.allergies)

    ph_total = sum(by_locale["PH"].values())
    in_total = sum(by_locale["IN"].values())
    assert ph_total > 100
    assert in_total > 100

    ph_seafood = by_locale["PH"]["Seafood"] / ph_total
    ph_pollen = by_locale["PH"]["Pollen"] / ph_total
    in_dust_gluten = (by_locale["IN"]["Dust"] + by_locale["IN"]["Gluten"]) / in_total

    assert ph_seafood >= 0.15, by_locale["PH"]
    assert ph_seafood > ph_pollen, by_locale["PH"]
    assert in_dust_gluten >= 0.35, by_locale["IN"]


def test_blood_type_mix_varies_by_locale(sample_people: list[Person]) -> None:
    by_locale: dict[Locale, Counter[str]] = {locale: Counter() for locale in LOCALES}
    for person in sample_people:
        by_locale[person.locale][person.health.blood_type] += 1

    in_total = sum(by_locale["IN"].values())
    ph_total = sum(by_locale["PH"].values())
    uk_total = sum(by_locale["UK"].values())
    assert in_total > 100
    assert ph_total > 100
    assert uk_total > 100

    in_b_pos = by_locale["IN"]["B+"] / in_total
    in_a_pos = by_locale["IN"]["A+"] / in_total
    ph_o_pos = by_locale["PH"]["O+"] / ph_total
    ph_a_pos = by_locale["PH"]["A+"] / ph_total
    uk_o_neg = by_locale["UK"]["O-"] / uk_total

    assert in_b_pos >= 0.24, by_locale["IN"]
    assert in_b_pos > in_a_pos, by_locale["IN"]
    assert ph_o_pos >= 0.36, by_locale["PH"]
    assert ph_o_pos > ph_a_pos, by_locale["PH"]
    assert uk_o_neg >= 0.08, by_locale["UK"]
