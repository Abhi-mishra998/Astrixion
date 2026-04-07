from typing import Any, List, Dict

# STEP 3 - DEFINE OPTIMAL PATH (FOR GRADER)
def grade_easy(state: Dict[str, Any]) -> float:
    """
    EASY: Missing index causing sequential scan.
    """
    metrics = state.get("metrics", {})
    signals = state.get("signals", [])
    
    if not signals and metrics.get("query_latency_ms", 1000) < 150:
        return 1.0
    if len(signals) < 1 or metrics.get("query_latency_ms", 1000) < 500:
        return 0.5
    return 0.0

def grade_medium(state: Dict[str, Any]) -> float:
    """
    MEDIUM: Inefficient query / CPU Bottleneck.
    """
    metrics = state.get("metrics", {})
    signals = state.get("signals", [])

    if not signals and metrics.get("cpu_utilization", 1.0) < 0.6:
        return 1.0
    if len(signals) < 2 or metrics.get("cpu_utilization", 1.0) < 0.8:
        return 0.5
    return 0.0

def grade_hard(state: Dict[str, Any]) -> float:
    """
    HARD: Lock contention + IO bottleneck + inefficient query.
    """
    metrics = state.get("metrics", {})
    signals = state.get("signals", [])

    if not signals and metrics.get("query_latency_ms", 3000) < 150 and metrics.get("lock_wait_ms", 1000) == 0:
        return 1.0
    if len(signals) < 3 or metrics.get("lock_wait_ms", 1000) == 0:
        return 0.5
    return 0.0
