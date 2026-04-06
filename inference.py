from __future__ import annotations

import os
import time
import requests
import logging
import json
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
from dotenv import load_dotenv

# Load .env first
load_dotenv(override=True)

from server.models.observation import DBREObservation
from server.models.action import SupportedAction
from server.llm_client import LLMClient

# Setup basic logging
logger = logging.getLogger(__name__)


class IncidentLifecycle(str, Enum):
    DETECTED = "DETECTED"
    TRIAGED = "TRIAGED"
    MITIGATING = "MITIGATING"
    OBSERVING = "OBSERVING"
    RECOVERING = "RECOVERING"
    STABLE = "STABLE"
    DEGRADED = "DEGRADED"


class AutonomousSREAgent:
    def __init__(self):
        self.history: List[SupportedAction] = []
        self.llm = LLMClient()
        self.lifecycle = IncidentLifecycle.DETECTED

    def extract_signals(self, obs: DBREObservation) -> List[str]:
        signals = []
        logs = " ".join(obs.logs).lower()
        m = obs.metrics

        # Rule: Inefficient Scan detection
        if "sequential scan" in logs or "rows examined" in logs:
            signals.append("inefficient_scan")

        # Rule: High CPU detection
        if m.get("cpu_utilization", 0) > 0.7 or "high compute" in logs or "compute utilization" in logs:
            signals.append("high_compute_load")

        # Rule: Lock Contention detection
        if "deadlock" in logs or "conflict delay" in logs or m.get("lock_wait_ms", 0) > 100:
            signals.append("lock_resource_conflict")

        # Rule: Memory Pressure detection
        if (
            "insufficient memory" in logs
            or "out of memory" in logs
            or "high data load" in logs
            or "oom" in logs
            or m.get("memory_usage", 0) > 0.85
        ):
            signals.append("memory_pressure")

        # Rule: IO Wait detection (B12 fix — io_wait root cause yields no keyword hits)
        if m.get("io_wait_ratio", 0) > 0.4 or "i/o wait" in logs or "disk queue" in logs:
            signals.append("io_wait")

        return signals

    def select_action(self, signals: List[str], step_count: int) -> SupportedAction:
        """Deterministic SRE Decision Engine — Engine-as-Truth."""

        # Rule 1: No signals → system is stable; verify or terminate
        if not signals:
            if "verify_recovery" not in self.history:
                return "verify_recovery"
            return "do_nothing"  # Caller terminates the loop

        # Rule 7: Maximum steps cap — force verify
        if step_count >= 5:
            return "verify_recovery"

        # Step 0: Always triage first
        if step_count == 0:
            return "inspect_logs"

        # Step 1: Targeted analysis based on leading signal
        if step_count == 1:
            if "lock_resource_conflict" in signals and "check_locks" not in self.history:
                return "check_locks"
            if "analyze_query" not in self.history:
                return "analyze_query"
            # B2 FIX: If analyze_query already done, fall through to corrective actions below

        # Rule 5: Corrective actions — ordered by priority
        # Lock contention: optimize first, then kill blocker
        if "lock_resource_conflict" in signals:
            if "optimize_query" not in self.history:
                return "optimize_query"
            if "kill_blocking_session" not in self.history:
                return "kill_blocking_session"

        # Inefficient scan: create index
        if "inefficient_scan" in signals:
            if "create_index" not in self.history:
                return "create_index"

        # High CPU: scale up directly (B14 fix — skip wasted optimize_query step for cpu)
        if "high_compute_load" in signals:
            if "scale_up" not in self.history:
                return "scale_up"

        # Memory pressure: prioritize optimize_query (Deep Inspection rule)
        if "memory_pressure" in signals:
            if "optimize_query" not in self.history:
                return "optimize_query"
            if "scale_up" not in self.history:
                return "scale_up"

        # IO wait: scale up is the correct remediation
        if "io_wait" in signals:
            if "scale_up" not in self.history:
                return "scale_up"

        return "verify_recovery"

    def is_root_cause_fixed(self, signals: List[str], actions: List[str]) -> bool:
        ROOT_CAUSE_FIX = {
            "inefficient_scan": ["create_index", "optimize_query"],
            "memory_pressure": ["optimize_query", "scale_up"],
            "lock_resource_conflict": ["kill_blocking_session"],
            "high_compute_load": ["optimize_query", "scale_up"]
        }
        for signal in signals:
            required_actions = ROOT_CAUSE_FIX.get(signal, [])
            if required_actions and not any(a in actions for a in required_actions):
                return False
        return True

    def compute_truth(self, trajectory: List[Dict[str, Any]]) -> Tuple[str, bool, List[str]]:
        """Deterministic truth layer — LLM must not override this."""
        if not trajectory:
            return "NO_INCIDENT", True, []

        final_signals = trajectory[-1].get("next_signals", [])
        print("FINAL SIGNALS:", final_signals)

        initial_signals = trajectory[0].get("signals_before", [])
        actions = []
        for step in trajectory:
            actions.append(step["action"])
            
        root_cause_fixed = self.is_root_cause_fixed(initial_signals, actions)

        metric_key = "query_latency_ms"
        if "lock_resource_conflict" in initial_signals: metric_key = "lock_wait_ms"
        elif "high_compute_load" in initial_signals: metric_key = "cpu_utilization"
        elif "memory_pressure" in initial_signals: metric_key = "memory_usage"

        before = trajectory[0]["metrics"].get(metric_key, 0)
        after = trajectory[-1]["next_metrics"].get(metric_key, before)
        improvement = ((before - after) / before) * 100 if before else 0.0
        metrics_improved = improvement > 0.0

        if root_cause_fixed and metrics_improved:
            return "RESOLVED", True, []
        elif metrics_improved:
            return "PARTIAL", False, final_signals
        else:
            return "FAILED", False, final_signals

    def _get_truth_severity(self, sigs: List[str]) -> str:
        if "lock_resource_conflict" in sigs or "high_compute_load" in sigs:
            return "HIGH"
        if "inefficient_scan" in sigs or "memory_pressure" in sigs or "io_wait" in sigs:
            return "MEDIUM"
        return "LOW"

    def run_episode(self, task: str, seed: int):
        base_url = "http://localhost:8000"
        self.history = []
        self.lifecycle = IncidentLifecycle.DETECTED
        trajectory = []

        try:
            res = requests.post(f"{base_url}/reset", json={"task": task, "seed": seed}, timeout=10)
            res.raise_for_status()
            obs = DBREObservation(**res.json()["observation"])

            print(f"\n{'='*60}")
            print(f"🚀 SRE DECISION ENGINE: {task.upper()} (Seed: {seed})")
            print(f"{'='*60}")

            done, step_count = False, 0

            while not done and step_count < 6:  # Rule 7: max 6 steps
                signals_before = self.extract_signals(obs)

                # B3/B4 FIX: Always derive `action` deterministically in one place
                if not signals_before and step_count > 0:
                    # System appears stable — verify or terminate
                    if "verify_recovery" not in self.history:
                        action = "verify_recovery"
                    else:
                        print("✅ System STABLE. Terminating.")
                        break
                else:
                    action = self.select_action(signals_before, step_count)

                # Rule 3: Anti-loop guard (same non-verify action repeated ≥ 2 times)
                if self.history.count(action) >= 2 and action != "verify_recovery":
                    action = "verify_recovery"

                # Rule 2: hypothesis must NOT leak final root cause
                # Observations and intent only — no mapping language
                hypothesis = (
                    "Anomaly Pattern Observed — validating system signals for targeted remediation."
                    if signals_before
                    else "System Stability Verification — confirming all signals have cleared."
                )
                reasoning = self.llm.generate_step_reasoning(step_count, action, signals_before, hypothesis)

                # Rule 3: Step-level output — Action + WHY + WHAT (no root cause leakage)
                print(f"\n[STEP {step_count}] [{self.lifecycle.value}]")
                print(f"   Action : {action}")
                print(f"   Reason : {reasoning}")

                # Rule 6: Initial assessment — observed behavior only, no root cause (Rule 2)
                # Rule 3: No raw signal names. Rule 11: Short, precise.
                if step_count == 0 and signals_before:
                    from server.llm_client import _DESCRIPTION
                    primary = signals_before[0]
                    observed_behavior = _DESCRIPTION.get(
                        primary,
                        "Anomalous system behavior detected — degraded performance observed."
                    )
                    print("\n" + "=" * 60)
                    print("INITIAL DEEP INSPECTION ASSESSMENT")
                    print("=" * 60)
                    print(f"   Severity         : {self._get_truth_severity(signals_before)}")
                    print(f"   Observed Behavior: {observed_behavior}")
                    print(f"   First Action     : {action}")
                    print(f"   Reason           : {reasoning}")
                    print("=" * 60)

                res = requests.post(f"{base_url}/step", json={"action": action}, timeout=10)
                res.raise_for_status()
                step_data = res.json()

                info = step_data["info"]
                self.lifecycle = IncidentLifecycle(info["lifecycle"])

                from server.llm_client import sanitize_signals, sanitize_text
                print(f"   Signals Before : {sanitize_signals(signals_before)}")
                print(f"   Signals After  : {sanitize_signals(info['signals_after'])}")

                done, reward = step_data["done"], step_data["reward"]
                print(sanitize_text(f"   Reward: {reward:.3f} | Latency: {round(obs.metrics.get('query_latency_ms', 0), 1)}ms"))

                trajectory.append({
                    "step": step_count,
                    "action": action,
                    "reward": reward,
                    "signals_before": signals_before,
                    "next_signals": info["signals_after"],
                    "metrics": obs.metrics,
                    "next_metrics": step_data["observation"]["metrics"],
                    "state": self.lifecycle.value,
                    "info": info,
                })

                # Rule 6: Terminate immediately on verified stability
                if action == "verify_recovery" and not info["signals_after"]:
                    print("✅ Stability Verified. Terminating.")
                    break

                obs = DBREObservation(**step_data["observation"])
                self.history.append(action)
                step_count += 1

            # ── DETERMINISTIC TRUTH LAYER (Engine-as-Truth) ─────────────────
            computed_final_state, computed_success, computed_final_signals = self.compute_truth(trajectory)

            from server.llm_client import sanitize_signals, sanitize_text
            print("\n" + "=" * 60)
            print("COMPUTED TRUTH (ENGINE — AUTHORITATIVE)")
            print(f"  FINAL SIGNALS : {sanitize_signals(computed_final_signals)}")
            print(f"  FINAL STATE   : {computed_final_state}")
            print(f"  SUCCESS       : {computed_success}")
            print("=" * 60)

            # ── LLM FORMATTING LAYER ─────────────────────────────────────────
            pir = self.llm.generate_pir(
                trajectory,
                final_signals=computed_final_signals,
                final_state_raw=computed_final_state,
                success=computed_success,
            )

            # ── POST-PROCESSING OVERRIDE (Engine-as-Truth) ───────────────────
            # Force Engine truth into every key line, regardless of LLM output.
            # Matches new format: RESOLVED | NOT RESOLVED, new separator style.
            initial_signals  = trajectory[0].get("signals_before", []) if trajectory else []
            truth_severity   = self._get_truth_severity(initial_signals)
            truth_success_str = "TRUE" if computed_success else "FALSE"
            # Rule 2/9: canonical state labels
            truth_state      = computed_final_state

            pir_lines     = pir.split("\n")
            processed_pir = []
            for line in pir_lines:
                stripped = line.strip()
                if stripped.startswith("- Final State:"):
                    processed_pir.append(f"- Final State: {truth_state}")
                elif stripped.startswith("- Success:"):
                    processed_pir.append(f"- Success: {truth_success_str}")
                elif stripped.startswith("- Severity:"):
                    processed_pir.append(f"- Severity: {truth_severity}")
                else:
                    processed_pir.append(line)

            pir = "\n".join(processed_pir)

            print("\n" + sanitize_text(pir))
            print(f"\n{'='*60}")
            print(f"  Final State (Engine Truth): {truth_state}")
            print(f"  Success     (Engine Truth): {'✅' if computed_success else '❌'}")
            print("=" * 60)

        except requests.exceptions.ConnectionError:
            logger.error("Cannot connect to SRE environment server at http://localhost:8000. Is it running?")
        except Exception as e:
            logger.error(f"Engine Error: {e}", exc_info=True)


if __name__ == "__main__":
    agent = AutonomousSREAgent()
    for task in ["easy", "medium", "hard"]:
        agent.run_episode(task, seed=42)
