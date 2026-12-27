import re
from email import policy
from email.errors import HeaderParseError, NonASCIILocalPartDefect
from email.parser import Parser
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ApplicationStatus = Literal["New", "In Review", "Shortlisted", "Interview", "Offer", "Hired", "Not Proceeding"]
ExperienceLabel = Literal["Within range", "Below range", "Above range", "Not stated / not comparable"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReviewInput(StrictModel):
    pass


class Login(StrictModel):
    login_name: str = Field(min_length=1)
    password: str = Field(min_length=1)


def required_text(value: str, limit: int) -> str:
    if any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in value):
        raise ValueError("Control characters are not allowed.")
    value = value.strip()
    if not value or len(value) > limit:
        raise ValueError(f"Enter nonempty text of at most {limit} characters without control characters.")
    return value


def optional_text(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    if any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in value):
        raise ValueError("Control characters are not allowed.")
    if not value.strip():
        return None
    return required_text(value, limit)


def valid_phone(value: str) -> str:
    value = required_text(value, 40)
    if not re.fullmatch(r"\+?[0-9(). -]+", value) or not 7 <= sum(char.isdigit() for char in value) <= 15:
        raise ValueError("Enter a phone number containing 7 to 15 digits.")
    return value


def valid_email(value: str) -> str:
    value = required_text(value, 254)
    try:
        header = Parser(policy=policy.SMTPUTF8).parsestr(f"To: {value}\n\n")["To"]
        if (len(header.addresses) != 1
                or any(not isinstance(defect, NonASCIILocalPartDefect) for defect in header.defects)):
            raise ValueError("Enter a valid email address.")
        address = header.addresses[0]
    except (ValueError, IndexError, HeaderParseError):
        raise ValueError("Enter a valid email address.") from None
    if (address.addr_spec != value or address.display_name or not address.username or len(address.username) > 64
            or not address.domain or "." not in address.domain
            or any(not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
                   for label in address.domain.split("."))):
        raise ValueError("Enter a valid email address.")
    return value


class AccessRequestInput(StrictModel):
    full_name: str
    work_email: str
    phone: str
    employee_id: str
    department: str
    designation: str
    manager_name: str
    manager_email: str
    office_location: str | None = None
    reason: str | None = None
    password: str = Field(min_length=12, max_length=128)
    password_confirmation: str

    @field_validator("full_name", "department", "designation", "manager_name")
    @classmethod
    def validate_names(cls, value: str) -> str:
        return required_text(value, 200)

    @field_validator("employee_id")
    @classmethod
    def validate_employee_id(cls, value: str) -> str:
        return required_text(value, 100)

    @field_validator("work_email", "manager_email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return valid_email(value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return valid_phone(value)

    @field_validator("office_location")
    @classmethod
    def validate_office(cls, value: str | None) -> str | None:
        return optional_text(value, 200)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str | None) -> str | None:
        return optional_text(value, 2000)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.password_confirmation:
            raise ValueError("Passwords must match.")
        return self


class AccessDecision(StrictModel):
    decision: Literal["Approve", "Reject"]
    verified: bool = Field(strict=True)

    @model_validator(mode="after")
    def require_verification(self):
        if not self.verified:
            raise ValueError("Confirm that the person has been verified.")
        return self


class RoleChange(StrictModel):
    role: Literal["admin", "hr"]
    password: str = Field(min_length=1, max_length=128)
    confirmed: bool = Field(strict=True)

    @model_validator(mode="after")
    def require_confirmation(self):
        if not self.confirmed:
            raise ValueError("Confirm the role change.")
        return self


class ActiveChange(StrictModel):
    is_active: bool = Field(strict=True)


class HRUpdate(StrictModel):
    is_active: bool | None = None
    real_name: str | None = Field(default=None, min_length=1, max_length=200)
    work_email: str | None = None
    phone: str | None = None
    employee_id: str | None = None
    department: str | None = None
    designation: str | None = None
    manager_name: str | None = None
    manager_email: str | None = None
    office_location: str | None = None

    @field_validator("real_name")
    @classmethod
    def valid_real_name(cls, value: str | None) -> str | None:
        if value is not None:
            value = required_text(value, 200)
        return value

    @field_validator("department", "designation", "manager_name")
    @classmethod
    def validate_names(cls, value: str | None) -> str | None:
        return required_text(value, 200) if value is not None else None

    @field_validator("employee_id")
    @classmethod
    def validate_employee_id(cls, value: str | None) -> str | None:
        return required_text(value, 100) if value is not None else None

    @field_validator("work_email", "manager_email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        return valid_email(value) if value is not None else None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return valid_phone(value) if value is not None else None

    @field_validator("office_location")
    @classmethod
    def validate_office(cls, value: str | None) -> str | None:
        return optional_text(value, 200)

    @model_validator(mode="after")
    def require_update(self):
        if not self.model_fields_set or any(
            getattr(self, field) is None for field in self.model_fields_set if field != "office_location"
        ):
            raise ValueError("Provide a valid account update.")
        return self


class HRProfileUpdate(StrictModel):
    phone: str | None = None
    office_location: str | None = None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return valid_phone(value) if value is not None else None

    @field_validator("office_location")
    @classmethod
    def validate_office(cls, value: str | None) -> str | None:
        return optional_text(value, 200)

    @model_validator(mode="after")
    def require_update(self):
        if not self.model_fields_set or ("phone" in self.model_fields_set and self.phone is None):
            raise ValueError("Provide a valid profile update.")
        return self


class SkillCreate(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    aliases: list[str] = Field(default_factory=list, max_length=12)
    category: str | None = Field(default=None, max_length=60)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A skill name is required.")
        return value

    @field_validator("aliases")
    @classmethod
    def valid_aliases(cls, values: list[str]) -> list[str]:
        if any(not value.strip() or len(value.strip()) > 100 for value in values):
            raise ValueError("Aliases must be nonempty and at most 100 characters.")
        return [value.strip() for value in values]

    @field_validator("category")
    @classmethod
    def valid_category(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Category must not be empty.")
        return value.strip() if value is not None else None


class SkillSuggestionRequest(StrictModel):
    term: str = Field(min_length=1, max_length=100)

    @field_validator("term")
    @classmethod
    def valid_term(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A skill term is required.")
        return value


class SkillSuggestion(SkillCreate):
    aliases: list[str] = Field(max_length=11)
    category: str = Field(min_length=1, max_length=60)


class JobSkillInput(StrictModel):
    catalog_skill_id: str = Field(min_length=1)
    requirement_type: Literal["must_have", "nice_to_have"]
    weight: float = Field(gt=0, allow_inf_nan=False, strict=True)


class JobInput(StrictModel):
    title: str = Field(min_length=1)
    skills: list[JobSkillInput] = Field(min_length=1)
    min_experience_years: float = Field(ge=0, allow_inf_nan=False)
    max_experience_years: float = Field(ge=0, allow_inf_nan=False)
    vacancies: int | None = Field(default=None, gt=0, le=9223372036854775807, strict=True)

    @field_validator("title")
    @classmethod
    def valid_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A job title is required.")
        return value

    @field_validator("skills")
    @classmethod
    def valid_skills(cls, values: list[JobSkillInput]) -> list[JobSkillInput]:
        if len({value.catalog_skill_id for value in values}) != len(values):
            raise ValueError("Skills cannot be duplicated.")
        return values

    @model_validator(mode="after")
    def valid_range(self):
        if self.min_experience_years > self.max_experience_years:
            raise ValueError("Minimum experience cannot exceed maximum experience.")
        return self


class JobUpdate(JobInput):
    expected_version: int = Field(ge=1)


class VersionInput(StrictModel):
    expected_version: int = Field(ge=1)


class JobArchiveInput(VersionInput):
    is_archived: bool = Field(strict=True)


class ThemeSettingInput(VersionInput):
    default_theme: Literal["light", "dark", "system"]


class NotificationReadInput(StrictModel):
    is_read: bool = Field(strict=True)


class StatusUpdate(VersionInput):
    status: ApplicationStatus
    confirmed: bool | None = Field(default=None, strict=True)
    reason: str | None = None


class MatchItem(StrictModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    required_skill: str
    status: Literal["matched", "not_found"]
    evidence_passage_id: str | None
    evidence_quote: str | None


class MatchOutput(StrictModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    results: list[MatchItem]


class Extraction(StrictModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    name: str | None
    email: str | None
    phone: str | None
    total_experience_years: float | None = Field(ge=0, allow_inf_nan=False)
    skills: list[str]
    experience_evidence: str | None


class DetailsUpdate(StrictModel):
    expected_version: int = Field(ge=1)
    candidate_expected_version: int | None = Field(default=None, ge=1)
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    total_experience_years: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    skills: list[str] | None = None

    @model_validator(mode="after")
    def email_requires_candidate_version(self):
        if "email" in self.model_fields_set and self.candidate_expected_version is None:
            raise ValueError("Candidate version is required when editing email.")
        return self
