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


class HRCreate(Login):
    real_name: str = Field(min_length=1, max_length=200)

    @field_validator("real_name")
    @classmethod
    def valid_real_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A real name is required.")
        return value


class HRUpdate(StrictModel):
    is_active: bool | None = None
    real_name: str | None = Field(default=None, min_length=1, max_length=200)

    @field_validator("real_name")
    @classmethod
    def valid_real_name(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("A real name is required.")
        return value

    @model_validator(mode="after")
    def require_update(self):
        if not self.model_fields_set or any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Provide a valid account update.")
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
