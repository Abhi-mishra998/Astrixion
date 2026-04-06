from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

TaskName = Literal["easy", "medium", "hard"]

class DBREState(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    episode_id: str
    step_count: int = Field(..., ge=0)
    max_steps: int = Field(..., ge=1)
    cumulative_reward: float = Field(..., ge=-1.0, le=1.0)
    done: bool
