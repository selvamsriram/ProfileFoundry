"""Address line normalization invariants."""

from __future__ import annotations

import re
import random
from collections import defaultdict
from collections.abc import Iterable
from datetime import date

import pytest
from faker import Faker

from profilefoundry.generate.address import _clean_line1, _expand_postcode, _split_unit, _street_address_parts
from profilefoundry.generate.factory import make_person
from profilefoundry.generate.locales import faker_code
from profilefoundry.generate.seeding import stable_int_hash
from profilefoundry.linkage.orchestrator import iter_households
from profilefoundry.schema import Address, Locale, MoveEvent, Person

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


@pytest.fixture(scope="module")
def sample_people() -> list[Person]:
    people: list[Person] = []
    for locale in LOCALES:
        for seq in range(1, 150):
            people.append(make_person(locale=locale, profile_seq=seq, global_seed=4321, today=TODAY))
        for bundle in iter_households(locale, 75, global_seed=4321, today=TODAY):
            people.extend(bundle.persons)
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


def test_unit_markers_are_split_out_of_line1(sample_people: list[Person]) -> None:
    line2_count = 0
    for profile_id, address in _addresses(sample_people):
        assert not UNIT_IN_LINE1.search(address.line1), (profile_id, address.line1, address.line2)
        if address.line2:
            line2_count += 1
            assert LINE2_UNIT.fullmatch(address.line2), (profile_id, address.line1, address.line2)
            assert address.line2 not in address.line1, (profile_id, address.line1, address.line2)
    assert line2_count > 50


def test_street_designators_are_not_doubled(sample_people: list[Person]) -> None:
    for profile_id, address in _addresses(sample_people):
        assert not DOUBLED_DESIGNATOR.search(address.line1), (profile_id, address.line1, address.line2)
        assert not PLURAL_FAKER_TERMINAL.search(address.line1), (profile_id, address.line1, address.line2)
        assert not ODD_TERMINAL_STEM.search(address.line1), (profile_id, address.line1, address.line2)
        assert not NONRESIDENTIAL_TERMINAL.search(address.line1), (
            profile_id,
            address.line1,
            address.line2,
        )
        assert not BARE_TOPOGRAPHIC_TERMINAL.search(address.line1), (
            profile_id,
            address.line1,
            address.line2,
        )


def test_street_numbers_are_not_zero_padded(sample_people: list[Person]) -> None:
    checked = 0
    for profile_id, address in _addresses(sample_people):
        checked += 1
        assert not LEADING_ZERO_STREET_NUMBER.search(address.line1), (
            profile_id,
            address.line1,
            address.line2,
        )
    assert checked > len(sample_people)


def test_street_numbers_do_not_have_long_repeated_runs(sample_people: list[Person]) -> None:
    checked = 0
    for profile_id, address in _addresses(sample_people):
        checked += 1
        assert not LONG_REPEATED_STREET_NUMBER.search(address.line1), (
            profile_id,
            address.line1,
            address.line2,
        )
    assert checked > len(sample_people)


def test_address_lines_do_not_have_repeated_visible_tokens(sample_people: list[Person]) -> None:
    checked = 0
    for profile_id, address in _addresses(sample_people):
        checked += 1
        match = REPEATED_VISIBLE_TOKEN.search(address.line1)
        if match and match.group(1).casefold() in REPEATED_VISIBLE_TOKEN_ALLOWLIST:
            continue
        assert match is None, (profile_id, address.line1, address.line2)
    assert checked > len(sample_people)


def test_subdivision_label_numbers_are_not_zero_padded(sample_people: list[Person]) -> None:
    checked = 0
    for profile_id, address in _addresses(sample_people):
        checked += 1
        assert not LEADING_ZERO_ADDRESS_LABEL.search(address.line1), (
            profile_id,
            address.line1,
            address.line2,
        )
    assert checked > len(sample_people)


def test_slash_address_numbers_are_not_zero_padded(sample_people: list[Person]) -> None:
    checked = 0
    for profile_id, address in _addresses(sample_people):
        checked += 1
        assert not SLASH_ZERO_ADDRESS_NUMBER.search(address.line1), (
            profile_id,
            address.line1,
            address.line2,
        )
    assert checked > len(sample_people)


def test_unit_numbers_are_not_zero_padded(sample_people: list[Person]) -> None:
    unit_count = 0
    for profile_id, address in _addresses(sample_people):
        if not address.line2:
            continue
        unit_count += 1
        assert not LEADING_ZERO_UNIT_NUMBER.search(address.line2), (
            profile_id,
            address.line1,
            address.line2,
        )
    assert unit_count > 50


def test_unit_numbers_are_not_zero(sample_people: list[Person]) -> None:
    unit_count = 0
    for profile_id, address in _addresses(sample_people):
        if not address.line2:
            continue
        unit_count += 1
        assert not ZERO_UNIT_NUMBER.search(address.line2), (
            profile_id,
            address.line1,
            address.line2,
        )
    assert unit_count > 50


def test_us_postcodes_do_not_use_zero_suffix(sample_people: list[Person]) -> None:
    us_count = 0
    for profile_id, address in _addresses(sample_people):
        if address.country != "US":
            continue
        us_count += 1
        assert not US_ZIP_ENDS_00.fullmatch(address.postcode), (
            profile_id,
            address.line1,
            address.city,
            address.region,
            address.postcode,
        )
    assert us_count > 500


def test_in_postcodes_do_not_use_all_zero_suffix(sample_people: list[Person]) -> None:
    in_count = 0
    for profile_id, address in _addresses(sample_people):
        if address.country != "IN":
            continue
        in_count += 1
        assert not IN_PIN_ZERO_SUFFIX.fullmatch(address.postcode), (
            profile_id,
            address.line1,
            address.city,
            address.region,
            address.postcode,
        )
    assert in_count > 500


def test_residential_addresses_do_not_use_po_boxes(sample_people: list[Person]) -> None:
    checked = 0
    for profile_id, address in _addresses(sample_people):
        checked += 1
        assert not PO_BOX_LINE.search(address.line1), (profile_id, address.line1, address.city, address.country)
    assert checked > len(sample_people)


def test_address_cleaner_removes_new_manual_artifacts() -> None:
    assert _clean_line1("11111 Joshua Drive") == "11112 Joshua Drive"
    assert _clean_line1("18887 Nicole Motorway") == "18887 Nicole Road"
    assert _clean_line1("37363 Jennifer Ramp") == "37363 Jennifer Road"
    assert _clean_line1("75176 Makayla Viaduct") == "75176 Makayla Road"
    assert _clean_line1("8858 Espinoza Ferry") == "8858 Espinoza Road"
    assert _clean_line1("3565 Michael Freeway") == "3565 Michael Road"
    assert _clean_line1("7775 Tran Expressway") == "7775 Tran Road"
    assert _clean_line1("22 Wiggins Formation") == "22 Wiggins Road"
    assert _clean_line1("22 Wiggins Formation Road") == "22 Wiggins Road"
    assert _clean_line1("78475 Brown Overpass") == "78475 Brown Road"
    assert _clean_line1("622 Tyler Intersection") == "622 Tyler Road"
    assert _clean_line1("622 Tyler Intersection Road") == "622 Tyler Road"
    assert _clean_line1("553 Regina Underpass") == "553 Regina Road"
    assert _clean_line1("880 Nelson Throughway") == "880 Nelson Road"
    assert _clean_line1("14213 Pugh Trafficway") == "14213 Pugh Road"
    assert _clean_line1("8749 Kevin Skyway") == "8749 Kevin Road"
    assert _clean_line1("871 Victor Retreat") == "871 Victor Road"
    assert _clean_line1("871 Victor Retreat Road") == "871 Victor Road"
    assert _clean_line1("1 Rebecca Rosebowl") == "1 Rebecca Road"
    assert _clean_line1("1 Rebecca Rosebowl Road") == "1 Rebecca Road"
    assert _clean_line1("597 Nichols Trunkway") == "597 Nichols Road"
    assert _clean_line1("597 Nichols Trunkway Road") == "597 Nichols Road"
    assert _clean_line1("53 Kimberly Trailer") == "53 Kimberly Road"
    assert _clean_line1("113 Heidi Tollway") == "113 Heidi Road"
    assert _clean_line1("113 Heidi Tollway Road") == "113 Heidi Road"
    assert _clean_line1("40605 Green Loaf") == "40605 Green Road"
    assert _clean_line1("Cross Loaf") == "Cross Road"
    assert _clean_line1("212 Green Little") == "212 Green Road"
    assert _clean_line1("7 Field") == "7 Field Road"
    assert _clean_line1("58/766, Nagar Nagar") == "58/766, Central Nagar"
    assert _clean_line1("5572 Green Green") == "5572 Central Green"
    assert _clean_line1("3906-A Hibok-Hibok Extension") == "3906-A Hibok-Hibok Extension"
    assert _clean_line1("04/008, Dhaliwal Road") == "4/8, Dhaliwal Road"
    assert _clean_line1("00/05, Brar Circle") == "1/5, Brar Circle"
    assert _clean_line1("12/00 Mukherjee Circle") == "12/1 Mukherjee Circle"
    assert _clean_line1("540/78 Brown Highway") == "540/78 Brown Highway"


def test_alpha_unit_markers_are_split_from_line1() -> None:
    line1, line2 = _split_unit("1134 Unit A Kamias Avenue Extension")
    assert line1 == "1134 Kamias Avenue Extension"
    assert line2 == "Unit A"
    assert _clean_line1("9 Snyder Roadside") == "9 Snyder Road"
    assert _clean_line1("395 Amy Loaf Road") == "395 Amy Road"
    assert _clean_line1("Rosemary Loaf Road") == "Rosemary Road"
    assert _clean_line1("5 Jones Little Road") == "5 Jones Road"
    assert _clean_line1("9 Little Road") == "9 Main Road"
    assert _clean_line1("2 Mcconnell Subway Road") == "2 Mcconnell Road"
    assert _clean_line1("824 Gomez Roadway Road") == "824 Gomez Roadway"
    assert _clean_line1("89 Brian Promenade Road") == "89 Brian Promenade"
    assert _clean_line1("28 Huffman Crossway Road") == "28 Huffman Crossway"
    assert _clean_line1("678 Jeremy Footway Road") == "678 Jeremy Footway"
    assert _clean_line1("356 Brown Mountain") == "356 Brown Mountain Road"
    assert _clean_line1("91 Jade Rapid") == "91 Jade Rapid Road"
    assert _clean_line1("Stone Rapid") == "Stone Rapid Road"
    assert _split_unit(_clean_line1("1174 Hart Drives Apt. 432")) == ("1174 Hart Drive", "Apt. 432")
    assert _split_unit(_clean_line1("1796 Lori Streets Suite 756")) == ("1796 Lori Street", "Suite 756")
    assert _split_unit(_clean_line1("753 Bryan Circles Apt. 12")) == ("753 Bryan Circle", "Apt. 12")
    assert _split_unit(_clean_line1("29221 Angela Parks Suite 7")) == ("29221 Angela Park", "Suite 7")


def test_indian_postcode_expansion_avoids_all_zero_suffix() -> None:
    rng = random.Random(4321)
    postcodes = [_expand_postcode(rng, "IN", "400") for _ in range(5000)]
    assert all(not IN_PIN_ZERO_SUFFIX.fullmatch(postcode) for postcode in postcodes)


def test_nz_street_lines_have_sufficient_diversity() -> None:
    fake = Faker(faker_code("NZ"))
    fake.seed_instance(stable_int_hash(4321, "nz-address-diversity", "faker"))
    rng = random.Random(stable_int_hash(4321, "nz-address-diversity", "rng"))
    line1_values = [_street_address_parts(fake, "NZ", "Auckland", rng)[0] for _ in range(2500)]
    counts = defaultdict(int)
    for line1 in line1_values:
        counts[line1] += 1
    assert len(counts) >= 2490
    assert max(counts.values()) <= 2


def test_current_addresses_do_not_collide_across_unrelated_households(sample_people: list[Person]) -> None:
    address_households: dict[tuple[str, str | None, str, str, str, str], set[str]] = defaultdict(set)
    for person in sample_people:
        current = next((address for address in person.addresses if address.valid_to is None), None)
        assert current is not None
        key = (
            current.line1,
            current.line2,
            current.city,
            current.region,
            current.postcode,
            current.country,
        )
        address_households[key].add(person.household_id)

    collisions = {key: households for key, households in address_households.items() if len(households) > 1}
    assert collisions == {}
