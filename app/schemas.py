"""Pydantic schemas: every LLM output that software consumes must validate against one of these."""
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

Category = Literal["hostel", "it_network", "maintenance", "transport", "cafeteria", "academics", "security", "other"]
Urgency = Literal["low", "medium", "high", "critical"]
Language = Literal["en", "ur", "roman_ur", "mixed"]

_EMPTY = {"", "null", "none", "n/a", "na", "unknown", "not mentioned", "not specified", "-"}


def _clean(v):
    if v is None:
        return None
    v = str(v).strip()
    return None if v.lower() in _EMPTY else v


class Triage(BaseModel):
    """Structured result of classifying + extracting a complaint."""
    category: Category
    secondary_categories: list[Category] = Field(default_factory=list,
                                                 description="Other departments genuinely involved, else []")
    urgency: Urgency
    sensitive: bool = Field(False, description="Harassment, discrimination, misconduct, medical or personal matter")
    sensitivity_reason: Optional[str] = None
    location: Optional[str] = Field(None, description="Specific place (building/room/block/gate/lab), or null")
    route: Optional[str] = Field(None, description="Bus route, e.g. 'Route 7', or null")
    course: Optional[str] = Field(None, description="Course name, or null")
    system: Optional[str] = Field(None, description="IT system or device (LMS, portal, WiFi, printer...), or null")
    language: Language
    summary: str = Field(..., min_length=5, max_length=300, description="One-line English summary")
    confidence: float = Field(0.5, ge=0, le=1, description="Confidence in category, 0-1")

    @field_validator("location", "route", "course", "system", "sensitivity_reason", mode="before")
    @classmethod
    def _clean_optional(cls, v):
        return _clean(v)

    @field_validator("secondary_categories", mode="before")
    @classmethod
    def _sec(cls, v):
        return [x for x in (v or []) if x]

    def extracted(self) -> dict:
        return {"location": self.location, "route": self.route, "course": self.course, "system": self.system}


class DraftReply(BaseModel):
    reply: str = Field(..., min_length=10)
    citations: list[str] = Field(default_factory=list, description="Source ids like S1, S2")
    no_relevant_source: bool = False


class ClaimCheck(BaseModel):
    claims: list[dict] = Field(default_factory=list,
                               description="[{claim: str, source: 'S1'|null, supported: bool}]")
