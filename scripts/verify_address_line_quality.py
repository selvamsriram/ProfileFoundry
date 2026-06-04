"""Verify address unit markers are normalized into line2.

This is the script companion to
``tests/invariants/test_address_line_quality.py``. It samples deterministic
singleton and household profiles across all supported locales and exits
nonzero if apartment/suite/unit markers remain embedded in address ``line1``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from profilefoundry.generate.factory import make_person  # noqa: E402
from profilefoundry.linkage.orchestrator import iter_households  # noqa: E402
from profilefoundry.schema import Address, Locale, MoveEvent, Person  # noqa: E402

LOCALES: tuple[Locale, ...] = ("US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH")
TODAY = date(2026, 5, 24)

UNIT_IN_LINE1 = re.compile(
    r"\b(Apt\.?|Apartment|Suite|Unit|Flat|Level|Studio)\s+#?"
    r"(?:[A-Z]|(?=[A-Za-z0-9-]*\d)[A-Za-z0-9][A-Za-z0-9-]*)\b",
    re.IGNORECASE,
)
LINE2_UNIT = re.compile(
    r"^(Apt\.|Apartment|Suite|Unit|Flat|Level|Studio)\s+"
    r"(?:[A-Z]|(?=[A-Za-z0-9-]*\d)[A-Za-z0-9][A-Za-z0-9-]*)$",
    re.IGNORECASE,
)
DOUBLED_DESIGNATOR = re.compile(
    r"\b(?:Artery|Brace|Brow|Circus|Crossway|Firetrail|Follow|Footway|Front|Laneway|Lower|Meander|"
    r"Formation|Intersection|Mew|Parkways|Piazza|Promenade|Quad|Reach|Retreat|Riverway|"
    r"Roads|Roadside|Roadway|Ronde|Rosebowl|Stravenue|Strip|Tollway|Tor|Trunkway|Turn|"
    r"Unions|Extensions)\s+Road\b|"
    r"\b(?:Streets|Roads|Avenues|Lanes|Drives|Courts|Ways|Trails|Parkways|Highways|Circles|Parks)\s+Road\b|"
    r"(?:^(?:\d+\s+)?|,\s*)(?:Street|Road|Avenue|Ave\.?|Lane|Drive|Court|Way|Trail|Parkway|Highway)\s+"
    r"(?:Street|Road|Avenue|Ave\.?|Lane|Drive|Court|Way|Trail|Parkway|Highway)\b|"
    r"^P\.?\s*O\.?\s+Box\b.*\sRoad$|^PO\s+Box\b.*\sRoad$",
    re.IGNORECASE,
)
PLURAL_FAKER_TERMINAL = re.compile(
    r"\b(?:Bluffs|Brooks|Burgs|Centers|Corners|Coves|Estates|Fields|Fords|"
    r"Forges|Forks|Glens|Greens|Groves|Harbors|Islands|Junctions|Keys|"
    r"Knolls|Lakes|Locks|Manors|Meadows|Mills|Mountains|Parkways|Pines|"
    r"Plains|Points|Ports|Rapids|Ridges|Roads|Roadside|Shoals|Shores|Squares|"
    r"Springs|Spurs|Streams|Unions|Valleys|Views|Villages|Wells)\b$",
    re.IGNORECASE,
)
ODD_TERMINAL_STEM = re.compile(
    r"\b(?:Loaf|Little|Subway)\s+"
    r"(?:Street|Road|Lane|Avenue|Drive|Way|Court|Place|Terrace|Close|Crescent|Circle|Boulevard)\b",
    re.IGNORECASE,
)
NONRESIDENTIAL_TERMINAL = re.compile(
    r"\b(?:Expressway|Ferry|Formation|Freeway|Intersection|Loaf|Little|Motorway|Overpass|Ramp|"
    r"Retreat|Rosebowl|Skyway|Throughway|Tollway|Trafficway|Trailer|Trunkway|Underpass|Viaduct)\b$",
    re.IGNORECASE,
)
LEADING_ZERO_STREET_NUMBER = re.compile(r"^0\d+(?:\s|,)")
LONG_REPEATED_STREET_NUMBER = re.compile(r"^\d*(\d)\1{4,}\d*(?:\s|,)")
REPEATED_VISIBLE_TOKEN = re.compile(r"\b([A-Za-z][A-Za-z']+)\s+\1\b", re.IGNORECASE)
REPEATED_VISIBLE_TOKEN_ALLOWLIST = {"hibok", "wagga"}
LEADING_ZERO_ADDRESS_LABEL = re.compile(r"\b(?:Block|Lot)\s+0\d+\b", re.IGNORECASE)
SLASH_ZERO_ADDRESS_NUMBER = re.compile(r"(?<!\d)0+\d+/|/0+\d+(?!\d)")
LEADING_ZERO_UNIT_NUMBER = re.compile(
    r"^(Apt\.|Apartment|Suite|Unit|Flat|Level|Studio)\s+0\d+$",
    re.IGNORECASE,
)
ZERO_UNIT_NUMBER = re.compile(
    r"^(Apt\.|Apartment|Suite|Unit|Flat|Level|Studio)\s+0$",
    re.IGNORECASE,
)
US_ZIP_ENDS_00 = re.compile(r"^\d{3}00$")
IN_PIN_ZERO_SUFFIX = re.compile(r"^[1-9]\d{2}000$")
PO_BOX_LINE = re.compile(r"^P\.?\s*O\.?\s+Box\b|^PO\s+Box\b", re.IGNORECASE)
BARE_TOPOGRAPHIC_TERMINAL = re.compile(
    r"\b(?:Brook|Burg|Center|Corner|Cove|Estate|Fall|Flat|Ford|Forge|Fork|Glen|Island|Lake|"
    r"Light|Lock|Lodge|Meadow|Mill|Mission|Mountain|Pine|Plain|Port|Rapid|Shoal|Shore|"
    r"Spring|Spur|Station|Stream|Summit|Tunnel|Union|Village|Well)\b$",
    re.IGNORECASE,
)


def _generate(n_single_per_locale: int, n_households_per_locale: int, seed: int) -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, n_single_per_locale + 1):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=seed, today=TODAY))
        for bundle in iter_households(locale, n_households_per_locale, global_seed=seed, today=TODAY):
            people.extend(bundle.persons)
    return people


def _load_profiles_jsonl(path: Path) -> list[Person]:
    people: list[Person] = []
    with path.open() as fh:
        for line in fh:
            if line.strip():
                people.append(Person.model_validate(json.loads(line)))
    return people


def _addresses(people: Iterable[Person]) -> Iterable[tuple[str, Address]]:
    for person in people:
        for address in person.addresses:
            yield person.profile_id, address
        for event in person.events:
            if isinstance(event, MoveEvent):
                for address in (event.from_address, event.to_address):
                    if address is not None:
                        yield person.profile_id, address


def _check_people(people: list[Person]) -> list[str]:
    errors: list[str] = []
    line2_counts: Counter[str] = Counter()
    current_address_households: dict[tuple[str, str | None, str, str, str, str], set[str]] = defaultdict(set)
    total_addresses = 0
    unit_line2_count = 0
    leading_zero_count = 0
    leading_zero_label_count = 0
    doubled_designator_count = 0
    odd_terminal_stem_count = 0
    long_repeated_street_number_count = 0
    repeated_visible_token_count = 0
    slash_zero_count = 0
    leading_zero_unit_count = 0
    zero_unit_count = 0
    us_zip_00_count = 0
    in_pin_000_count = 0
    po_box_count = 0
    bare_topographic_terminal_count = 0
    nonresidential_terminal_count = 0

    for profile_id, address in _addresses(people):
        total_addresses += 1
        repeated_match = REPEATED_VISIBLE_TOKEN.search(address.line1)
        if UNIT_IN_LINE1.search(address.line1):
            errors.append(f"{profile_id} has unit marker in line1: {address.line1!r} / {address.line2!r}")
        if DOUBLED_DESIGNATOR.search(address.line1):
            doubled_designator_count += 1
            errors.append(f"{profile_id} has doubled street designator: {address.line1!r} / {address.line2!r}")
        if PLURAL_FAKER_TERMINAL.search(address.line1):
            errors.append(f"{profile_id} has plural Faker street suffix: {address.line1!r} / {address.line2!r}")
        if ODD_TERMINAL_STEM.search(address.line1):
            odd_terminal_stem_count += 1
            errors.append(f"{profile_id} has odd terminal street stem: {address.line1!r} / {address.line2!r}")
        if NONRESIDENTIAL_TERMINAL.search(address.line1):
            nonresidential_terminal_count += 1
            errors.append(
                f"{profile_id} has non-residential street terminal: "
                f"{address.line1!r} / {address.line2!r}"
            )
        if BARE_TOPOGRAPHIC_TERMINAL.search(address.line1):
            bare_topographic_terminal_count += 1
            errors.append(
                f"{profile_id} has bare Faker topographic street terminal: "
                f"{address.line1!r} / {address.line2!r}"
            )
        if PO_BOX_LINE.search(address.line1):
            po_box_count += 1
            errors.append(f"{profile_id} has PO Box as residential line1: {address.line1!r}")
        if address.country == "US" and US_ZIP_ENDS_00.fullmatch(address.postcode):
            us_zip_00_count += 1
            errors.append(
                f"{profile_id} has US ZIP with synthetic 00 suffix: "
                f"{address.line1!r}, {address.city!r}, {address.region!r} {address.postcode!r}"
            )
        if address.country == "IN" and IN_PIN_ZERO_SUFFIX.fullmatch(address.postcode):
            in_pin_000_count += 1
            errors.append(
                f"{profile_id} has IN PIN with synthetic 000 suffix: "
                f"{address.line1!r}, {address.city!r}, {address.region!r} {address.postcode!r}"
            )
        if LEADING_ZERO_STREET_NUMBER.search(address.line1):
            leading_zero_count += 1
            errors.append(f"{profile_id} has zero-padded street number: {address.line1!r} / {address.line2!r}")
        if LONG_REPEATED_STREET_NUMBER.search(address.line1):
            long_repeated_street_number_count += 1
            errors.append(
                f"{profile_id} has repeated digit run in street number: {address.line1!r} / {address.line2!r}"
            )
        if repeated_match and repeated_match.group(1).casefold() not in REPEATED_VISIBLE_TOKEN_ALLOWLIST:
            repeated_visible_token_count += 1
            errors.append(f"{profile_id} has repeated visible token in line1: {address.line1!r}")
        if LEADING_ZERO_ADDRESS_LABEL.search(address.line1):
            leading_zero_label_count += 1
            errors.append(f"{profile_id} has zero-padded subdivision label: {address.line1!r}")
        if SLASH_ZERO_ADDRESS_NUMBER.search(address.line1):
            slash_zero_count += 1
            errors.append(f"{profile_id} has zero-padded slash address number: {address.line1!r}")
        if address.line2:
            unit_line2_count += 1
            label = address.line2.split()[0].rstrip(".").title()
            line2_counts[label] += 1
            if not LINE2_UNIT.fullmatch(address.line2):
                errors.append(f"{profile_id} has malformed line2: {address.line1!r} / {address.line2!r}")
            if LEADING_ZERO_UNIT_NUMBER.search(address.line2):
                leading_zero_unit_count += 1
                errors.append(
                    f"{profile_id} has zero-padded unit number: {address.line1!r} / {address.line2!r}"
                )
            if ZERO_UNIT_NUMBER.search(address.line2):
                zero_unit_count += 1
                errors.append(f"{profile_id} has zero unit number: {address.line1!r} / {address.line2!r}")
            if address.line2 in address.line1:
                errors.append(f"{profile_id} duplicates line2 in line1: {address.line1!r} / {address.line2!r}")

    for person in people:
        current = next((address for address in person.addresses if address.valid_to is None), None)
        if current is None:
            errors.append(f"{person.profile_id} has no current address")
            continue
        key = (
            current.line1,
            current.line2,
            current.city,
            current.region,
            current.postcode,
            current.country,
        )
        current_address_households[key].add(person.household_id)
    unrelated_address_collisions = {
        key: households for key, households in current_address_households.items() if len(households) > 1
    }

    print(f"records             = {len(people)}")
    print(f"address_payloads    = {total_addresses}")
    print(f"unit_line2_payloads = {unit_line2_count}")
    print(f"leading_zero_street_numbers = {leading_zero_count}")
    print(f"leading_zero_address_labels = {leading_zero_label_count}")
    print(f"doubled_street_designators = {doubled_designator_count}")
    print(f"odd_terminal_street_stems  = {odd_terminal_stem_count}")
    print(f"long_repeated_street_numbers = {long_repeated_street_number_count}")
    print(f"repeated_visible_line1_tokens = {repeated_visible_token_count}")
    print(f"slash_zero_address_numbers = {slash_zero_count}")
    print(f"leading_zero_unit_numbers   = {leading_zero_unit_count}")
    print(f"zero_unit_numbers           = {zero_unit_count}")
    print(f"us_zip_00_suffixes          = {us_zip_00_count}")
    print(f"in_pin_000_suffixes         = {in_pin_000_count}")
    print(f"po_box_line1_payloads       = {po_box_count}")
    print(f"bare_topographic_terminals  = {bare_topographic_terminal_count}")
    print(f"nonresidential_terminals    = {nonresidential_terminal_count}")
    print(f"unrelated_current_address_collisions = {len(unrelated_address_collisions)}")
    print(f"unit_line2_counts   = {dict(line2_counts.most_common())}")
    for key, households in list(unrelated_address_collisions.items())[:20]:
        errors.append(
            "current address is shared across unrelated households: "
            f"{key!r} households={sorted(households)[:10]!r}"
        )

    if total_addresses <= len(people):
        errors.append(f"too few historical address payloads for a robust check: {total_addresses}")
    if unit_line2_count <= 100:
        errors.append(f"too few unit-bearing addresses for a robust check: {unit_line2_count}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-single-per-locale", type=int, default=500)
    parser.add_argument("--n-households-per-locale", type=int, default=500)
    parser.add_argument("--seed", type=int, default=4321)
    parser.add_argument("--profiles-jsonl", type=Path, help="Audit an existing profiles.jsonl instead of generating.")
    args = parser.parse_args()

    people = _load_profiles_jsonl(args.profiles_jsonl) if args.profiles_jsonl else _generate(
        args.n_single_per_locale,
        args.n_households_per_locale,
        args.seed,
    )
    errors = _check_people(people)
    if errors:
        print("\nFAIL: address-line invariant violations:", file=sys.stderr)
        for error in errors[:50]:
            print(f"- {error}", file=sys.stderr)
        if len(errors) > 50:
            print(f"... {len(errors) - 50} more", file=sys.stderr)
        return 1
    print("\nOK: address-line invariants hold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
