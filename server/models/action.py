from __future__ import annotations

from typing import Dict, Literal

from pydantic import BaseModel, ConfigDict, Field

SupportedAction = Literal[
    "inspect_logs",
    "check_locks",
    "analyze_query",
    "create_index",
    "scale_up",
    "optimize_query",
    "kill_query",
    "retry_transaction",
    "verify_recovery",
    "restart_db",
    "do_nothing",
    "kill_blocking_session",
]


class DBREAction(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    action: SupportedAction = Field(..., description="The DBRE action to execute")
    metadata: Dict[str, object] = Field(default_factory=dict)
