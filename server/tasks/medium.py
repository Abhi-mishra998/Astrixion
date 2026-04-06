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
    root_cause = rng.choice(["cpu_saturation", "io_wait", "memory_pressure"])
    return TaskSpec(
        task_name="medium",
        root_cause=root_cause,
        max_steps=12,
        initial_system_health=0.40,
        fix_threshold=0.85,
    )

def base_logs(root_cause: str, system_health: float, step_count: int) -> List[str]:
    cpu_templates = [
        "ERROR: compute utilization at 94% on worker node cluster-1",
        "INFO: kernel scheduler reporting high context switch rate",
        "WARN: garbage collection taking > 20% of compute time",
        "INFO: high load average: 15.4 (8 cores)"
    ]
    # B12 FIX: io_templates must contain keywords matched by extract_signals
    # ("i/o wait" and "disk queue" are checked in both environment and agent)
    io_templates = [
        "ERROR: I/O wait spike detected; i/o wait latency reaching 150ms on storage tier",
        "INFO: buffer cache hit rate dropped below 40%",
        "DEBUG: disk queue length > 12; storage subsystem saturated",
        "INFO: storage read throughput bottleneck detected"
    ]
    mem_templates = [
        "ERROR: insufficient memory - OOM killer active for worker threads",
        "WARN: high data load causing swap usage to exceed 4GB",
        "INFO: jemalloc reporting high memory fragmentation",
        "CRITICAL: process memory usage approaching physical limit"
    ]
    if root_cause == "cpu_saturation": return cpu_templates
    if root_cause == "io_wait": return io_templates
    return mem_templates

def base_metrics(root_cause: str, system_health: float, step_count: int) -> Dict[str, float]:
    severity = 1.0 - system_health
    metrics = {
        "cpu_utilization": 0.5 + severity * 0.45 if root_cause == "cpu_saturation" else 0.4,
        "io_wait_ratio": 0.5 + severity * 0.45 if root_cause == "io_wait" else 0.25,
        "memory_usage": 0.75 + severity * 0.20 if root_cause == "memory_pressure" else 0.5,
        "query_latency_ms": 300.0 + severity * 1200.0,
        "active_sessions": 20.0 + severity * 80.0
    }
    return metrics
