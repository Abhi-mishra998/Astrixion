from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List

@dataclass(frozen=True)
class TaskSpec:
    task_name: str
    root_cause: str
    max_steps: int
    initial_system_health: float
    fix_threshold: float

def make_spec(rng: random.Random) -> TaskSpec:
    return TaskSpec(
        task_name="easy",
        root_cause="missing_index",
        max_steps=10,
        initial_system_health=0.45,
        fix_threshold=0.85,
    )

def base_logs(root_cause: str, system_health: float, step_count: int) -> List[str]:
    severity = 1.0 - system_health
    logs = [
        "INFO: query planner selected sequential scan path for table orders",
        "WARNING: rows examined >> rows returned (ratio: 450:1)",
        "DEBUG: index candidates evaluated; none match predicate on customer_id",
        "ERROR: query latency breaching SLA for dashboard requests",
        "INFO: scan cost estimated at 10k units; index scan would be < 100",
    ]
    if severity > 0.6:
        logs.append("CRITICAL: database performance severely degraded; table scan on orders table is hot")
    return logs

def base_metrics(root_cause: str, system_health: float, step_count: int) -> Dict[str, float]:
    severity = 1.0 - system_health
    # FIX 1: Never allow latency/cpu = 0
    return {
        "query_latency_ms": 200.0 + severity * 800.0,
        "cpu_utilization": 0.15 + severity * 0.45,
        "rows_examined_per_exec": 50000.0 + severity * 200000.0,
        "index_usage_ratio": max(0.05, min(0.95, 1.0 - severity))
    }
