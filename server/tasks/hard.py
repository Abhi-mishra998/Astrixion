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
        "ERROR: query planner selected sequential scan path for table orders",
        "WARN: rows examined >> rows returned (ratio: 650:1)",
        "ERROR: I/O wait spike detected; i/o wait latency reaching 150ms on storage tier",
        "INFO: buffer cache hit rate dropped below 40%"
    ]
    
    noise_pool = [
        "INFO: Cache warmed successfully",
        "DEBUG: pinging replica for replication lag",
        "INFO: Background job completed vacuum analysis",
        "DEBUG: Health check passed",
        "INFO: connection pool refreshed",
        "DEBUG: authentication token verified"
    ]
    
    logs = templates.copy()
    logs.extend(random.sample(noise_pool, random.randint(2, 4)))
    random.shuffle(logs)
    return logs[:8]

def base_metrics(root_cause: str, system_health: float, step_count: int) -> Dict[str, float]:
    severity = 1.0 - system_health
    return {
        "deadlocks_detected": random.uniform(5.0, 15.0),
        "blocking_sessions": random.uniform(10.0, 30.0),
        "lock_wait_ms": random.uniform(200.0, 800.0),
        "query_latency_ms": random.uniform(1200.0, 2500.0),
        "cpu_utilization": random.uniform(0.60, 0.85),
        "io_wait_ratio": random.uniform(0.45, 0.70),
        "index_usage_ratio": random.uniform(0.05, 0.15)
    }
