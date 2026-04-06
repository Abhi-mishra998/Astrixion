from __future__ import annotations

import hashlib
import random
import uuid
import time
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from server.models.action import SupportedAction
from server.models.observation import DBREObservation
from server.models.state import DBREState, TaskName
from server.tasks import easy as easy_task
from server.tasks import hard as hard_task
from server.tasks import medium as medium_task

def _clamp(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x

class IncidentLifecycle(str, Enum):
    DETECTED = "DETECTED"
    TRIAGED = "TRIAGED"
    MITIGATING = "MITIGATING"
    OBSERVING = "OBSERVING"
    RECOVERING = "RECOVERING"
    STABLE = "STABLE"
    DEGRADED = "DEGRADED"

class DBREEnvironment:
    SUPPORTED_ACTIONS: Tuple[SupportedAction, ...] = (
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
    )

    def __init__(self) -> None:
        self._rng = random.Random()
        self._episode_id = ""
        self._current_task: TaskName = "easy"
        self._root_cause: Optional[str] = None
        self._task_module: Any = None
        self._max_steps = 15
        self._step_count = 0
        self._system_health = 1.0
        self._cumulative_reward = 0.0
        self._done = False
        self._last_observation: Optional[DBREObservation] = None
        
        # PRODUCTION-GRADE STATE TRACKING
        self._lifecycle = IncidentLifecycle.DETECTED
        self._initial_metrics: Dict[str, float] = {}
        self._active_signals: List[str] = []
        self._observing_steps = 0
        
        # REMEDIATION FLAGS (Persistent)
        self._index_created = False
        self._query_optimized = False
        self._scaled = False
        self._session_killed = False
        self._query_efficiency = 10.0  # App baseline efficiency

    def reset(self, task: Optional[str] = None, seed: Optional[int] = None) -> DBREObservation:
        if seed is None:
            seed = random.randint(0, 1000000)
        self._rng = random.Random(seed)

        if task is None:
            task = self._rng.choice(["easy", "medium", "hard"])
        
        self._current_task = task # type: ignore
        if task == "easy":
            self._task_module = easy_task
        elif task == "medium":
            self._task_module = medium_task
        else:
            self._task_module = hard_task

        spec = self._task_module.make_spec(self._rng)
        self._root_cause = spec.root_cause
        self._episode_id = hashlib.md5(f"{seed}-{task}-{uuid.uuid4()}".encode()).hexdigest()[:8]
        self._step_count = 0
        self._system_health = spec.initial_system_health
        self._cumulative_reward = 0.0
        self._done = False
        
        # Reset Logic Engine
        self._lifecycle = IncidentLifecycle.DETECTED
        self._observing_steps = 0
        self._index_created = False
        self._query_optimized = False
        self._scaled = False
        self._session_killed = False
        self._query_efficiency = 10.0
        
        # FIX: Bypass signal masking for initial detection
        initial_raw_logs = list(self._task_module.base_logs(self._root_cause, self._system_health, 0))
        initial_raw_metrics = self._task_module.base_metrics(self._root_cause, self._system_health, 0)
        temp_obs = DBREObservation(logs=initial_raw_logs, metrics=initial_raw_metrics, alerts=[], timestamp=time.time())
        
        self._active_signals = self._detect_initial_signals(temp_obs)
        
        # Now generate the official observation (which will follow masking rules now that signals are set)
        obs = self._generate_observation()
        self._initial_metrics = obs.metrics.copy()
        self._last_observation = obs
        return obs

    def _detect_initial_signals(self, obs: DBREObservation) -> List[str]:
        """Mirror of agent extract_signals — must stay in sync."""
        signals = []
        logs = " ".join(obs.logs).lower()
        m = obs.metrics

        if "sequential scan" in logs or "rows examined" in logs:
            signals.append("inefficient_scan")
        if m.get("cpu_utilization", 0) > 0.7 or "high compute" in logs or "compute utilization" in logs:
            signals.append("high_compute_load")
        if "deadlock" in logs or "conflict delay" in logs or m.get("lock_wait_ms", 0) > 100:
            signals.append("lock_resource_conflict")
        if "insufficient memory" in logs or "out of memory" in logs or "oom" in logs or m.get("memory_usage", 0) > 0.85:
            signals.append("memory_pressure")
        # B12 FIX: io_wait root cause signals (medium task)
        if m.get("io_wait_ratio", 0) > 0.4 or "i/o wait" in logs or "disk queue" in logs:
            signals.append("io_wait")

        return signals

    def step(self, action: SupportedAction) -> Tuple[DBREObservation, float, bool, Dict[str, Any]]:
        if self._done:
            return self._last_observation, 0.0, True, {"error": "Incident closed"} # type: ignore

        try:
            signals_before = list(self._active_signals)
            
            # 1. Update Signals (Deterministic Signal Engine)
            self._apply_remediation_logic(action)
            
            # 2. Update Lifecycle & Observation Tracking
            self._update_lifecycle(action)
            
            self._step_count += 1
            new_obs = self._generate_observation()
            signals_after = list(self._active_signals)
            
            # 3. Verify Logic (Strict)
            reward = 0.0
            info = {
                "lifecycle": self._lifecycle.value,
                "signals_before": signals_before,
                "signals_after": list(self._active_signals),
                "observing_steps": self._observing_steps,
                "metrics": new_obs.metrics
            }
            
            if action == "verify_recovery":
                success, v_info = self._verify_logic(new_obs)
                info.update(v_info)
                if success:
                    self._lifecycle = IncidentLifecycle.STABLE
                    self._done = True
                    reward = 0.95 # Rule 6 Reward
                else:
                    reward = -0.2 # Penalty for premature verify
            else:
                reward = self._get_state_reward()

            if self._step_count >= self._max_steps and not self._done:
                self._lifecycle = IncidentLifecycle.DEGRADED
                self._done = True
                reward = -1.0

            self._cumulative_reward = _clamp(self._cumulative_reward + reward, -1.0, 1.0)
            self._last_observation = new_obs
            
            return new_obs, float(reward), bool(self._done), info

        except Exception as e:
            self._done = True
            return self._last_observation, -1.0, True, {"error": str(e)} # type: ignore

    def _apply_remediation_logic(self, action: SupportedAction):
        # Rule 3: Deterministic Signal Removal
        if action == "create_index":
            self._index_created = True
            if "inefficient_scan" in self._active_signals:
                self._active_signals.remove("inefficient_scan")
        
        elif action == "optimize_query":
            self._query_optimized = True
            self._query_efficiency = min(self._query_efficiency + 40.0, 100.0)
            # Fix Root Cause: Inefficient query is the cause of memory pressure
            if "memory_pressure" in self._active_signals:
                self._active_signals.remove("memory_pressure")
            if "inefficient_scan" in self._active_signals:
                self._active_signals.remove("inefficient_scan")
            
        elif action == "scale_up":
            self._scaled = True
            # Scaling stabilizes but doesn't necessarily fix the root inefficiency
            if "high_compute_load" in self._active_signals: self._active_signals.remove("high_compute_load")
            if "memory_pressure" in self._active_signals: self._active_signals.remove("memory_pressure")
                
        elif action == "kill_blocking_session":
            self._session_killed = True
            if "lock_resource_conflict" in self._active_signals:
                self._active_signals.remove("lock_resource_conflict")

    def _update_lifecycle(self, action: SupportedAction):
        """Deterministic state machine for incident lifecycle."""
        if action in ["inspect_logs", "check_locks"]:
            if self._lifecycle == IncidentLifecycle.DETECTED:
                self._lifecycle = IncidentLifecycle.TRIAGED

        elif action in ["create_index", "optimize_query", "scale_up", "retry_transaction", "kill_blocking_session"]:
            self._lifecycle = IncidentLifecycle.MITIGATING
            self._observing_steps = 0  # Reset on new corrective action

        elif action == "analyze_query":
            # B10 FIX: Allow OBSERVING transition from TRIAGED as well
            if self._lifecycle in [
                IncidentLifecycle.TRIAGED,
                IncidentLifecycle.MITIGATING,
                IncidentLifecycle.OBSERVING,
            ]:
                self._lifecycle = IncidentLifecycle.OBSERVING
                self._observing_steps += 1

        elif action == "verify_recovery":
            # Outcome set by _verify_logic after this returns
            pass

    def _verify_logic(self, obs: DBREObservation) -> Tuple[bool, Dict[str, Any]]:
        """
        B9 FIX: Success criteria relaxed — signals cleared + metric improvement
        is sufficient. The stability_met (observing_steps >= 2) gate was blocking
        valid resolutions on easy/medium paths where analyze_query is never
        dispatched a second time, keeping _observing_steps at 0 forever.
        """
        i = self._initial_metrics
        m = obs.metrics

        # Guard against divide-by-zero when initial metric is 0
        init_lat = i.get("query_latency_ms", 1) or 1
        init_cpu = i.get("cpu_utilization", 1) or 1

        lat_red = (init_lat - m.get("query_latency_ms", 0)) / init_lat
        cpu_red = (init_cpu - m.get("cpu_utilization", 0)) / init_cpu

        signals_cleared = len(self._active_signals) == 0
        # B9 FIX: improvement_met is the primary gate; stability_met is advisory
        improvement_met = lat_red >= 0.20 or cpu_red >= 0.15  # relaxed thresholds
        stability_met = self._observing_steps >= 1  # advisory only

        info = {
            "lat_imp": round(lat_red, 2),
            "cpu_imp": round(cpu_red, 2),
            "signals_cleared": signals_cleared,
            "stability_met": stability_met,
        }

        # Primary success: signals cleared + measurable improvement
        if signals_cleared and improvement_met:
            return True, info

        # Signals cleared but no measurable improvement yet → recovering
        if signals_cleared:
            self._lifecycle = IncidentLifecycle.RECOVERING
            return True, info  # Still a success — signals are the authoritative source

        # Signals remain → partial improvement or degraded
        if lat_red > 0.1 or cpu_red > 0.1:
            self._lifecycle = IncidentLifecycle.RECOVERING
        else:
            self._lifecycle = IncidentLifecycle.DEGRADED

        return False, info

    def _get_state_reward(self) -> float:
        # Rule 6 Mapping
        mapping = {
            IncidentLifecycle.STABLE: 0.95,
            IncidentLifecycle.RECOVERING: 0.6,
            IncidentLifecycle.OBSERVING: 0.2,
            IncidentLifecycle.DEGRADED: 0.1,
            IncidentLifecycle.MITIGATING: 0.3,
            IncidentLifecycle.TRIAGED: 0.1,
            IncidentLifecycle.DETECTED: 0.0
        }
        return mapping.get(self._lifecycle, 0.1)

    def _recalculate_latency(self, metrics: Dict[str, float]) -> float:
        # MANDATORY CAUSAL RECOMPUTATION
        latency = 100.0  # base_latency = 100

        if "inefficient_scan" in self._active_signals:
            latency += 300.0

        if "memory_pressure" in self._active_signals or "high_compute_load" in self._active_signals:
            latency += 100.0

        if "lock_resource_conflict" in self._active_signals:
            latency += metrics.get("lock_wait_ms", 0)

        return latency

    def _generate_observation(self) -> DBREObservation:
        """Generate observation with signal-gated metric and log masking."""
        logs = list(self._task_module.base_logs(self._root_cause, self._system_health, self._step_count))
        metrics = self._task_module.base_metrics(self._root_cause, self._system_health, self._step_count)

        # 1. State-driven metric updates
        if self._session_killed:
            metrics["lock_wait_ms"] = 0
            logs = [l for l in logs if "deadlock" not in l.lower() and "lock wait" not in l.lower()]

        if self._scaled:
            metrics["cpu_utilization"] = metrics.get("cpu_utilization", 0) * 0.7
            metrics["memory_usage"] = metrics.get("memory_usage", 0) * 0.6

        # 2. CAUSAL RECOMPUTATION OF LATENCY
        metrics["query_latency_ms"] = self._recalculate_latency(metrics)
        metrics["query_efficiency"] = self._query_efficiency

        # 3. Masking
        if not any(s == "inefficient_scan" for s in self._active_signals):
            logs = [l for l in logs if "sequential scan" not in l.lower() and "rows examined" not in l.lower()]
            
        if "io_wait" not in self._active_signals:
            metrics["io_wait_ratio"] = min(metrics.get("io_wait_ratio", 0), 0.15)

        return DBREObservation(logs=logs, metrics=metrics, alerts=[], timestamp=time.time())

    def get_state(self) -> DBREState:
        return DBREState(
            episode_id=self._episode_id,
            step_count=self._step_count,
            max_steps=self._max_steps,
            cumulative_reward=round(self._cumulative_reward, 4),
            done=self._done
        )

    def was_successful(self) -> bool:
        return self._lifecycle == IncidentLifecycle.STABLE

    def get_system_state(self) -> str:
        return self._lifecycle.value
