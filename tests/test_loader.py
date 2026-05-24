"""Smoke tests for the reference-data loader."""

from __future__ import annotations

import pytest

from profilefoundry.data import loader


def test_us_age_sex_loads_and_sums_close_to_one():
    data = loader.load_table("US", "age_sex")
    total = sum(data["male"]) + sum(data["female"])
    assert 0.98 <= total <= 1.02, f"US age_sex shares sum to {total}"


def test_all_validation_locales_have_age_sex():
    for locale in ("US", "UK", "IN", "CA", "AU"):
        data = loader.load_table(locale, "age_sex")
        assert "age_buckets" in data
        assert "male" in data
        assert "female" in data
        assert len(data["male"]) == len(data["age_buckets"])
        assert len(data["female"]) == len(data["age_buckets"])


def test_all_validation_locales_have_household():
    for locale in ("US", "UK", "IN", "CA", "AU"):
        data = loader.load_table(locale, "household")
        comps = data["compositions"]
        total_share = sum(c["share"] for c in comps)
        assert 0.95 <= total_share <= 1.05, f"{locale} household shares sum to {total_share}"


def test_us_household_compositions_have_required_keys():
    comps = loader.load_table("US", "household")["compositions"]
    for c in comps:
        assert "type" in c
        assert "size" in c
        assert "share" in c


def test_missing_table_raises():
    with pytest.raises(loader.ReferenceDataMissing):
        loader.load_table("US", "this_table_does_not_exist")


def test_source_metadata_exposed():
    meta = loader.load_source_metadata("US", "age_sex")
    assert "title" in meta
    assert "url" in meta
    assert meta.get("tier") in {"bootstrap_approximation", "derived"}


def test_available_tables_lists_us_set():
    tables = loader.available_tables("US")
    expected = {"age_sex", "race_ethnicity", "education", "marital", "household", "income", "regions"}
    assert expected.issubset(set(tables))
