"""Phase 5 — validation suite tests."""

from __future__ import annotations

from datetime import date

import pytest

from profilefoundry.generate.factory import make_person
from profilefoundry.validate.consistency import aggregate_consistency
from profilefoundry.validate.distributional import validate_age_sex, validate_locale
from profilefoundry.validate.leakage import (
    email_kanonymity_check,
    self_collision_audit,
    wikidata_leakage_scan,
)
from profilefoundry.validate.replay import replay_batch, replay_validate

TODAY = date(2026, 5, 23)
N = 200  # batch size per locale for validation tests


def _persons(locale: str, n: int = N):
    return [make_person(locale=locale, profile_seq=i, global_seed=4321, today=TODAY) for i in range(1, n + 1)]


@pytest.mark.parametrize("locale", ["US", "UK", "IN", "CA", "AU"])
def test_ks_gaps_within_smoke_bounds(locale):
    """Small generated batches should stay near the disclosed release gaps.

    The full v1.0 release intentionally discloses several age gaps above the
    locked 0.10 target after realism/linkage fixes, so this unit test is a
    regression smoke check rather than proof that the release target is met.
    """
    persons = _persons(locale)
    ks = validate_locale(persons, locale, today=TODAY)  # type: ignore[arg-type]
    if ks.age_ks_male is not None:
        assert ks.age_ks_male < 0.18, f"{locale} age_ks_male {ks.age_ks_male:.3f} > 0.18"
        assert ks.age_ks_female < 0.18, f"{locale} age_ks_female {ks.age_ks_female:.3f} > 0.18"
    if ks.education_ks is not None:
        # 0.20 threshold absorbs (a) sampling noise at n=200, (b) the lower-bucket
        # merge collapsing two reference rows into one observed row.
        assert ks.education_ks < 0.20, f"{locale} education_ks {ks.education_ks:.3f} > 0.20"
    if ks.marital_ks is not None:
        assert ks.marital_ks < 0.15, f"{locale} marital_ks {ks.marital_ks:.3f} > 0.15"


@pytest.mark.parametrize("locale", ["US", "UK", "IN", "CA", "AU"])
def test_replay_validation_passes(locale):
    """All generated profiles must satisfy replay invariants."""
    persons = _persons(locale)
    ok, total, failed = replay_batch(persons)
    assert ok == total, f"{locale}: {len(failed)}/{total} replay failures (first: {failed[0].errors if failed else None})"


def test_consistency_rate_above_target():
    """Aggregate consistency rate should be ≥ 99.5% (DECISIONS §Q12)."""
    all_persons = []
    for loc in ["US", "UK", "IN", "CA", "AU"]:
        all_persons.extend(_persons(loc, n=100))
    report = aggregate_consistency(all_persons, today=TODAY)
    assert report.rate >= 0.995, (
        f"Consistency rate {100*report.rate:.2f}% below 99.5% target.\n"
        f"Failures: {report.failures}"
    )


def test_consistency_aggregator_uses_requested_year_for_age_gating():
    person = make_person(locale="US", profile_seq=48, global_seed=4321, today=date(2027, 5, 24))

    stale = aggregate_consistency([person], today_year=2026)
    current = aggregate_consistency([person], today_year=2027)

    assert stale.n_pass == 0
    assert "minor_has_employment" in stale.failures
    assert current.n_pass == 1
    assert current.failures == {}


def test_consistency_aggregator_uses_exact_snapshot_date_for_age_gating():
    person = make_person(locale="US", profile_seq=48, global_seed=4321, today=date(2027, 5, 24))
    person.identity.dob = date(2008, 12, 31)
    for event in person.events:
        if event.event_type == "birth":
            event.date = person.identity.dob
            break

    before_birthday = aggregate_consistency([person], today=date(2026, 1, 2))
    after_birthday = aggregate_consistency([person], today=date(2026, 12, 31))

    assert before_birthday.n_pass == 0
    assert "minor_has_employment" in before_birthday.failures
    assert "minor_has_work_email" in before_birthday.failures
    assert "minor_has_finance_status" in before_birthday.failures
    assert after_birthday.n_pass == 1
    assert after_birthday.failures == {}


def test_distributional_validator_uses_exact_snapshot_date_for_age_buckets(monkeypatch):
    person = make_person(locale="US", profile_seq=48, global_seed=4321, today=date(2027, 5, 24))
    person.identity.gender = "Male"
    person.identity.dob = date(2008, 12, 31)

    def fake_load_table(locale, table):  # noqa: ANN001
        assert locale == "US"
        assert table == "age_sex"
        return {
            "age_buckets": ["0-17", "18-24"],
            "male": [1.0, 0.0],
            "female": [1.0, 0.0],
        }

    monkeypatch.setattr("profilefoundry.validate.distributional.loader.load_table", fake_load_table)

    exact_male_ks, _ = validate_age_sex([person], "US", today=date(2026, 1, 2))  # type: ignore[arg-type]
    year_only_male_ks, _ = validate_age_sex([person], "US", today_year=2026)  # type: ignore[arg-type]

    assert exact_male_ks == 0.0
    assert year_only_male_ks == 1.0


def test_no_self_collisions_on_quasi_ids():
    """A 500-profile US batch should have essentially zero (name+dob) collisions."""
    persons = _persons("US", n=500)
    report = self_collision_audit(persons)
    # Birthday-paradox expectation < 5 in 500. Allow modest slack.
    assert report.n_collisions < 10, f"too many self-collisions: {report.details}"


def test_no_wikidata_leakage_demo():
    """Demo public-figure list should not appear in a small generator batch.

    Note: when the real Wikidata bloom is installed (after running
    ``scripts/ingest_wikidata_persons.py``), a small (~0.1-1%) name+city
    coincidence rate is expected — those are real public figures with names
    common enough to collide with Faker output. We assert an upper bound
    rather than zero. The demo (no-bloom) path still must report zero hits.
    """
    persons = _persons("US", n=200)
    report = wikidata_leakage_scan(persons)
    mode = report.metadata.get("mode")
    if mode == "demo":
        assert report.n_leaks == 0, f"demo leak: {report.details}"
    else:
        # Real bloom path: tolerate up to 2% common-name coincidence.
        assert report.n_leaks / max(report.n_profiles, 1) < 0.02, \
            f"leakage rate too high: {report.details}"


def test_emails_are_syntactically_valid():
    persons = _persons("US", n=200) + _persons("UK", n=200) + _persons("IN", n=200)
    report = email_kanonymity_check(persons, use_hibp=False)
    assert report.n_leaks == 0, f"malformed emails: {report.details[:5]}"
