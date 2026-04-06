from __future__ import annotations

from typing import Dict, List

from pydantic import BaseModel, ConfigDict, Field


class DBREObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    logs: List[str] = Field(default_factory=list)
    metrics: Dict[str, float] = Field(default_factory=dict)
    alerts: List[str] = Field(default_factory=list)
    timestamp: float = Field(..., description="Unix timestamp")

