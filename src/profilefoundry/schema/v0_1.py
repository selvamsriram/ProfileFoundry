"""Person Object schema, version 0.1.

This module is the canonical, in-memory source of truth for the Person Object
data model. JSON Schema is auto-exported from these Pydantic classes via
``scripts/export_schema.py`` into ``schemas/person_v0_1.schema.json`` and is
the citable artifact for non-Python consumers.

Versioning policy:
    - The ``schema_version`` literal in :class:`Person` is the SemVer string
      that gates compatibility. Adding optional fields is a patch bump;
      changing a field type or removing a field is a minor bump for 0.x.
    - The JSON Schema is regenerated whenever this file changes (CI checks).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal, Optional, Union
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

# ---------------------------------------------------------------------------
# Locale convention
#
# We deliberately use the project's "user-facing locale label" set, not strict
# ISO-3166 alpha-2 codes. The Faker locales in the legacy PANORAMA pipeline
# use the same labels (``en_US`` -> ``US``, ``en_GB`` -> ``UK``, ...), so this
# preserves continuity. Mapping to ISO/Census codes happens in the locale
# providers under ``profilefoundry/generate/locales/``.
# ---------------------------------------------------------------------------

SchemaVersion = Literal["0.1"]

Locale = Literal["US", "UK", "CA", "AU", "NZ", "IE", "IN", "PH"]

# Branded ID types kept as ``str`` for JSON-roundtrip simplicity. Format is
# documented per type rather than enforced via regex so that downstream
# consumers can produce IDs with their own conventions if they wish.
ProfileID = str          # e.g. "pf_us_0000001"
HouseholdID = str        # e.g. "hh_us_00000001"
EmployerID = str         # e.g. "emp_us_00000001"

Gender = Literal["Male", "Female", "Non-Binary", "Other"]

MaritalStatus = Literal[
    "Single",
    "Married",
    "Cohabiting",
    "Divorced",
    "Widowed",
    "Separated",
]

EducationLevel = Literal[
    "None",
    "Less than High School",
    "High School",
    "Some College",
    "Associate",
    "Vocational",
    "Diploma",
    "Professional Certificate",
    "Bachelor",
    "Master",
    "Doctorate",
]

FinanceTier = Literal["Very Low", "Low", "Medium", "High", "Very High"]

BloodType = Literal["O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"]

EventType = Literal[
    "birth",
    "education",
    "move",
    "job_change",
    "marriage",
    "divorce",
    "name_change",
    "credit_event",
]

DocumentType = Literal["resume", "rental_app", "intake", "scenario", "other"]


# ---------------------------------------------------------------------------
# Value types
# ---------------------------------------------------------------------------


class Money(BaseModel):
    """An amount + ISO-4217 currency code."""

    model_config = ConfigDict(frozen=True)

    amount: float
    currency: str = Field(..., min_length=3, max_length=3)


class Address(BaseModel):
    """A bi-temporal-lite address. ``valid_to is None`` means current."""

    line1: str
    line2: Optional[str] = None
    city: str
    region: str           # state / province / county / region
    postcode: str
    country: Locale
    valid_from: date
    valid_to: Optional[date] = None


# ---------------------------------------------------------------------------
# Profile sub-models
# ---------------------------------------------------------------------------


class Identity(BaseModel):
    given_name: str
    family_name: str
    middle_names: list[str] = Field(default_factory=list)
    dob: date
    gender: Gender
    race_ethnicity: Optional[str] = None
    marital_status: MaritalStatus
    nationality: Locale
    birth_city: Optional[str] = None
    birth_country: Optional[Locale] = None


class Contact(BaseModel):
    personal_email: Optional[str] = None
    work_email: Optional[str] = None
    phone_mobile: Optional[str] = None
    phone_home: Optional[str] = None
    phone_work: Optional[str] = None
    social_handles: dict[str, str] = Field(default_factory=dict)


class EmploymentRecord(BaseModel):
    employer_id: EmployerID
    employer_name: str         # denormalized snapshot of employer name
    job_title: str
    salary: Money
    valid_from: date
    valid_to: Optional[date] = None


class EducationRecord(BaseModel):
    institution: str
    degree: EducationLevel
    field_of_study: Optional[str] = None
    start_date: Optional[date] = None
    completion_date: Optional[date] = None


class FinanceSnapshot(BaseModel):
    # Minors and zero-income individuals have ``finance_status = None``.
    # finance_status reflects an adult's economic standing; it is not a
    # classification applicable to children. (Resolves PF-028.)
    finance_status: Optional[FinanceTier] = None
    annual_income: Money
    net_worth: Money
    # Minors and adults without a credit file have ``credit_score = None``;
    # ``credit_score_scale`` is correspondingly absent. Both are required
    # together when present.
    credit_score: Optional[int] = Field(default=None, ge=0, le=1200)
    credit_score_scale: Optional[
        Literal[
            "FICO-300-850",
            "VantageScore-300-850",
            "CA-Equifax-300-900",
            "AU-Equifax-0-1200",
            "CIBIL-300-900",
            "UK-Experian-0-999",
            "IE-Experian-0-999",
            "Centrix-0-1000",
            "CIC-300-850",
        ]
    ] = None

    @model_validator(mode="after")
    def _credit_pair(self) -> "FinanceSnapshot":
        if (self.credit_score is None) != (self.credit_score_scale is None):
            raise ValueError("credit_score and credit_score_scale must be set or unset together")
        if self.credit_score is not None and self.credit_score_scale is not None:
            ranges = {
                "FICO-300-850": (300, 850),
                "VantageScore-300-850": (300, 850),
                "CA-Equifax-300-900": (300, 900),
                "AU-Equifax-0-1200": (0, 1200),
                "CIBIL-300-900": (300, 900),
                "UK-Experian-0-999": (0, 999),
                "IE-Experian-0-999": (0, 999),
                "Centrix-0-1000": (0, 1000),
                "CIC-300-850": (300, 850),
            }
            low, high = ranges[self.credit_score_scale]
            if not (low <= self.credit_score <= high):
                raise ValueError(
                    f"credit_score {self.credit_score} outside {self.credit_score_scale} range [{low}, {high}]"
                )
        return self


class HealthSnapshot(BaseModel):
    blood_type: BloodType
    allergies: list[str] = Field(default_factory=list)
    disability_status: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None


class GovernmentIDs(BaseModel):
    national_id: Optional[str] = None
    passport_number: Optional[str] = None
    drivers_license: Optional[str] = None


class FamilyGraph(BaseModel):
    """Family edges by ProfileID. ``"external"`` is a reserved sentinel for an
    edge to a person not represented in the dataset (e.g. an out-of-scope
    parent of a v1.0-included child).
    """

    parents: list[ProfileID] = Field(default_factory=list)
    spouse: Optional[ProfileID] = None
    children: list[ProfileID] = Field(default_factory=list)
    siblings: list[ProfileID] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Event payloads (discriminated union on ``event_type``)
# ---------------------------------------------------------------------------


class _EventBase(BaseModel):
    event_id: UUID
    date: date


class BirthEvent(_EventBase):
    event_type: Literal["birth"] = "birth"
    birth_city: Optional[str] = None
    birth_country: Optional[Locale] = None


class EducationEvent(_EventBase):
    event_type: Literal["education"] = "education"
    institution: str
    degree: EducationLevel
    field_of_study: Optional[str] = None


class MoveEvent(_EventBase):
    event_type: Literal["move"] = "move"
    from_address: Optional[Address] = None
    to_address: Address


class JobChangeEvent(_EventBase):
    event_type: Literal["job_change"] = "job_change"
    from_employment: Optional[EmploymentRecord] = None
    to_employment: EmploymentRecord


class MarriageEvent(_EventBase):
    event_type: Literal["marriage"] = "marriage"
    spouse_id: Optional[ProfileID] = None
    spouse_name: str
    name_change_to: Optional[str] = None


class DivorceEvent(_EventBase):
    event_type: Literal["divorce"] = "divorce"
    spouse_id: Optional[ProfileID] = None
    spouse_name: str


class NameChangeEvent(_EventBase):
    event_type: Literal["name_change"] = "name_change"
    from_name: str
    to_name: str
    reason: Optional[Literal["marriage", "divorce", "personal", "legal"]] = None


class CreditEvent(_EventBase):
    event_type: Literal["credit_event"] = "credit_event"
    delta: int               # change in credit score
    reason: Optional[str] = None


Event = Annotated[
    Union[
        BirthEvent,
        EducationEvent,
        MoveEvent,
        JobChangeEvent,
        MarriageEvent,
        DivorceEvent,
        NameChangeEvent,
        CreditEvent,
    ],
    Field(discriminator="event_type"),
]


# ---------------------------------------------------------------------------
# Document refs
# ---------------------------------------------------------------------------


class DocumentRef(BaseModel):
    document_id: UUID
    doc_type: DocumentType
    location: str            # path or HF dataset URI
    span_count: int = 0


# ---------------------------------------------------------------------------
# Provenance
# ---------------------------------------------------------------------------


class GenerationMetadata(BaseModel):
    """Per-profile provenance. Together with the reproducibility hash these
    fields make the dataset bit-reproducible from a given (seed, sdk_version,
    reference-data manifest hash)."""

    global_seed: int
    profile_seed: int
    sdk_version: str
    reference_manifest_hash: Optional[str] = None
    llm_models_used: list[str] = Field(default_factory=list)
    prompt_cache_key: Optional[str] = None
    generated_at: datetime


# ---------------------------------------------------------------------------
# Top-level Person
# ---------------------------------------------------------------------------


class Person(BaseModel):
    """A single Person Object.

    The denormalized fields under ``identity``..``ids`` are a snapshot. The
    ``events`` list is the temporal source of truth — replaying it must
    reconstruct the snapshot. The replay invariant is **not** enforced by
    Pydantic itself (because partially-constructed profiles during generation
    are intermediate states); it is enforced by
    :mod:`profilefoundry.validate.invariants` and ``tests/invariants/``.
    """

    model_config = ConfigDict(extra="forbid")

    schema_version: SchemaVersion = "0.1"
    profile_id: ProfileID
    locale: Locale

    identity: Identity
    contact: Contact
    addresses: list[Address] = Field(default_factory=list)
    employment: list[EmploymentRecord] = Field(default_factory=list)
    education: list[EducationRecord] = Field(default_factory=list)
    finance: FinanceSnapshot
    health: HealthSnapshot
    ids: GovernmentIDs

    household_id: HouseholdID
    family: FamilyGraph = Field(default_factory=FamilyGraph)

    events: list[Event] = Field(default_factory=list)

    documents: list[DocumentRef] = Field(default_factory=list)

    generation: GenerationMetadata

    # ---- light structural validators (semantic replay lives in invariants.py) ----

    @model_validator(mode="after")
    def _check_event_order(self) -> "Person":
        if self.events:
            dates = [e.date for e in self.events]
            if dates != sorted(dates):
                raise ValueError("events[] must be date-ordered ascending")
        return self

    @model_validator(mode="after")
    def _check_address_temporal_coherence(self) -> "Person":
        opens = [a for a in self.addresses if a.valid_to is None]
        if len(opens) > 1:
            raise ValueError(
                f"profile {self.profile_id!r} has {len(opens)} open addresses; "
                "exactly one address may be current (valid_to=None)"
            )
        return self

    @model_validator(mode="after")
    def _check_employment_temporal_coherence(self) -> "Person":
        opens = [e for e in self.employment if e.valid_to is None]
        if len(opens) > 1:
            raise ValueError(
                f"profile {self.profile_id!r} has {len(opens)} open employments; "
                "at most one employment may be current (valid_to=None)"
            )
        return self

    @model_validator(mode="after")
    def _check_dob_before_events(self) -> "Person":
        dob = self.identity.dob
        for ev in self.events:
            if ev.date < dob:
                raise ValueError(
                    f"profile {self.profile_id!r}: event {ev.event_type!r} at "
                    f"{ev.date} is before dob {dob}"
                )
        return self


__all__ = [
    "SchemaVersion",
    "Locale",
    "ProfileID",
    "HouseholdID",
    "EmployerID",
    "Gender",
    "MaritalStatus",
    "EducationLevel",
    "FinanceTier",
    "BloodType",
    "EventType",
    "DocumentType",
    "Money",
    "Address",
    "Identity",
    "Contact",
    "EmploymentRecord",
    "EducationRecord",
    "FinanceSnapshot",
    "HealthSnapshot",
    "GovernmentIDs",
    "FamilyGraph",
    "BirthEvent",
    "EducationEvent",
    "MoveEvent",
    "JobChangeEvent",
    "MarriageEvent",
    "DivorceEvent",
    "NameChangeEvent",
    "CreditEvent",
    "Event",
    "DocumentRef",
    "GenerationMetadata",
    "Person",
]
