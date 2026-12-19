from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AssetCreate(StrictModel):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    location: str = Field(default="", max_length=120)


class IncidentCreate(StrictModel):
    technician: str = Field(min_length=1, max_length=120)
    symptom: str = Field(min_length=1, max_length=2000)
    severity: str = Field(default="medium", max_length=32)
    occurred_at: str = Field(default="", max_length=64)


class RepairCreate(StrictModel):
    action: str = Field(min_length=1, max_length=2000)
    outcome: str = Field(min_length=1, max_length=2000)
    is_temporary: bool = True
    performed_by: str = Field(min_length=1, max_length=120)


class AskRequest(StrictModel):
    technician: str = Field(min_length=1, max_length=120)
    question: str = Field(min_length=1, max_length=2000)
