from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ApplicationStatus = Literal["New", "In Review", "Shortlisted", "Interview", "Offer", "Hired", "Not Proceeding"]
ExperienceLabel = Literal["Within range", "Below range", "Above range", "Not stated / not comparable"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(StrictModel):
    login_name: str = Field(min_length=1)
    password: str = Field(min_length=1)


class HRCreate(Login):
    pass


class HRUpdate(StrictModel):
    is_active: bool


class SkillCreate(StrictModel):
    name: str = Field(min_length=1)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A skill name is required.")
        return value


class JobSkillInput(StrictModel):
    catalog_skill_id: str = Field(min_length=1)
    requirement_type: Literal["must_have", "nice_to_have"]
    weight: float = Field(gt=0, allow_inf_nan=False, strict=True)


class JobInput(StrictModel):
    title: str = Field(min_length=1)
    skills: list[JobSkillInput] = Field(min_length=1)
    min_experience_years: float = Field(ge=0, allow_inf_nan=False)
    max_experience_years: float = Field(ge=0, allow_inf_nan=False)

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


class StatusUpdate(VersionInput):
    status: ApplicationStatus


class MatchItem(StrictModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    required_skill: str
    status: Literal["matched", "not_found"]
    evidence_passage_id: str | None
    evidence_quote: str | None


class MatchOutput(StrictModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    results: list[MatchItem]


class SummaryOutput(StrictModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    summary_text: str = Field(min_length=1)
    evidence_ids: list[str] = Field(json_schema_extra={"uniqueItems": True})

    @field_validator("summary_text")
    @classmethod
    def summary_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Summary cannot be blank.")
        return value

    @field_validator("evidence_ids")
    @classmethod
    def unique_evidence_ids(cls, values: list[str]) -> list[str]:
        if len(set(values)) != len(values):
            raise ValueError("Evidence IDs cannot be duplicated.")
        return values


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
