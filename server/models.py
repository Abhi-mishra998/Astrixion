from __future__ import annotations
from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class TaskType(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"

class ActionType(str, Enum):
    # Standard Diagnostics
    INSPECT_LOGS = "inspect_logs"
    INSPECT_METRICS = "inspect_metrics"
    ANALYZE_QUERY = "analyze_query"
    CHECK_INDEXES = "check_indexes"
    CHECK_LOCKS = "check_locks"
    CHECK_CONFIG = "check_config"
    
    # Remediation
    CREATE_INDEX = "create_index"
    KILL_QUERY = "kill_query"
    OPTIMIZE_QUERY = "optimize_query"
    OPTIMIZE_CONFIG = "optimize_config"
    SCALE_UP = "scale_up"
    RETRY_TRANSACTION = "retry_transaction"
    RESTART_DB = "restart_db"
    
    # Finalization
    VERIFY_RECOVERY = "verify_recovery"
    DO_NOTHING = "do_nothing"

class Metrics(BaseModel):
    query_latency_ms: float
    cpu_utilization: float
    rows_examined_per_exec: float
    index_usage_ratio: float
    io_wait_ratio: float = 0.0
    lock_wait_ms: float = 0.0
    active_connections: int = 0

class Observation(BaseModel):
    logs: List[str]
    metrics: Metrics
    signals: List[str]

class ResetRequest(BaseModel):
    task: TaskType = TaskType.EASY
    seed: Optional[int] = None

class ResetResponse(BaseModel):
    observation: Observation

class StepRequest(BaseModel):
    action: ActionType

class StepInfo(BaseModel):
    lifecycle: str
    step: int
    cumulative_reward: float
    task: TaskType
    reasoning: Optional[Dict[str, str]] = None

class StepResponse(BaseModel):
    observation: Observation
    reward: float
    done: bool
    info: StepInfo

class StateResponse(BaseModel):
    episode_id: str
    step_count: int
    cumulative_reward: float
    done: bool
    lifecycle: str
    metrics: Dict[str, Any]
