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
        task_name="hard",
        root_cause="complex_deadlock",
        max_steps=15,
        initial_system_health=0.35,
        fix_threshold=0.90,
    )

def base_logs(root_cause: str, system_health: float, step_count: int) -> List[str]:
    templates = [
        "CRITICAL: deadlock detected; T1 waiting for T2 (lock_X), T2 waiting for T1 (lock_Y)",
        "ERROR: blocking timeout exceeded after 5s",
        "WARN: 15 sessions currently blocked by transaction ID 12345",
        "DEBUG: lock manager reported 3-way cycle in dependency graph",
    ]
    return templates

def base_metrics(root_cause: str, system_health: float, step_count: int) -> Dict[str, float]:
    severity = 1.0 - system_health
    # FIX 1: lock_resource_conflict: latency: 800–1500 ms, compute usage: 0.6–0.9
    return {
        "deadlocks_detected": 2.0 + severity * 8.0,
        "blocking_sessions": 5.0 + severity * 25.0,
        "lock_wait_ms": 2000.0 + severity * 8000.0,
        "query_latency_ms": 800.0 + severity * 700.0,
        "cpu_utilization": 0.6 + severity * 0.3
    }
