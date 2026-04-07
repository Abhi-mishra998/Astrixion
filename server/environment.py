from __future__ import annotations
import uuid
import copy
from typing import Any, Dict, List, Tuple, Optional
from server.models import TaskType, ActionType, Metrics, Observation
from server.graders import grade_easy, grade_medium, grade_hard

class DBREEnvironment:
    def __init__(self) -> None:
        self.episode_id = str(uuid.uuid4())
        self.step_count = 0
        self.cumulative_reward = 0.0
        self.done = False
        self.task: TaskType = TaskType.EASY
        self.metrics: Metrics = Metrics(
            query_latency_ms=100.0,
            cpu_utilization=0.3,
            rows_examined_per_exec=10.0,
            index_usage_ratio=0.9,
            io_wait_ratio=0.05,
            lock_wait_ms=0.0,
            active_connections=20
        )
        self.signals: List[str] = []
        self.logs: List[str] = []
        self.previous_actions = []
        self.lifecycle = "INIT"

    def reset(self, task: TaskType = TaskType.EASY, seed: Optional[int] = None) -> Observation:
        self.episode_id = str(uuid.uuid4())
        self.step_count = 0
        self.cumulative_reward = 0.0
        self.done = False
        self.task = task
        self.previous_actions = []
        self.lifecycle = "DETECTED"
        self.signals = []
        self.logs = []

        import random
        if seed is not None:
            random.seed(seed)
            
        if task == TaskType.EASY:
            from server.tasks.easy import base_metrics, base_logs
            # EASY: Missing index causing sequential scan
            metrics_dict = base_metrics("missing_index", 0.45, 0)
            metrics_dict.setdefault("active_connections", 20)
            metrics_dict.setdefault("io_wait_ratio", 0.1)
            self.metrics = Metrics(**metrics_dict)
            self.signals = ["sequential_scan_detected"]
            self.logs = base_logs("missing_index", 0.45, 0)
        elif task == TaskType.MEDIUM:
            from server.tasks.medium import base_metrics, base_logs
            # MEDIUM: High CPU usage due to inefficient query
            # We hardcode to cpu_saturation to preserve existing signal assumptions or use random
            rc = "cpu_saturation" 
            metrics_dict = base_metrics(rc, 0.40, 0)
            metrics_dict.setdefault("active_connections", 25)
            metrics_dict.setdefault("lock_wait_ms", 0.0)
            metrics_dict.setdefault("index_usage_ratio", 0.8)
            metrics_dict.setdefault("rows_examined_per_exec", 500000.0)
            self.metrics = Metrics(**metrics_dict)
            self.signals = ["cpu_bottleneck", "inefficient_query"]
            self.logs = base_logs(rc, 0.40, 0)
        elif task == TaskType.HARD:
            from server.tasks.hard import base_metrics, base_logs
            # HARD: Lock contention + IO bottleneck + inefficient query
            metrics_dict = base_metrics("complex_deadlock", 0.35, 0)
            metrics_dict.setdefault("active_connections", 60)
            metrics_dict.setdefault("rows_examined_per_exec", 2000000.0)
            
            # The returned base_metrics might have deadlocks_detected etc, we need only DBRE metrics
            clean_metrics = {}
            for k in ["query_latency_ms", "cpu_utilization", "rows_examined_per_exec", "index_usage_ratio", "io_wait_ratio", "lock_wait_ms", "active_connections"]:
                if k in metrics_dict: clean_metrics[k] = metrics_dict[k]
                
            self.metrics = Metrics(**clean_metrics)
            self.signals = ["lock_contention", "io_bottleneck", "inefficient_query"]
            self.logs = base_logs("complex_deadlock", 0.35, 0)

        return self._get_observation()

    def _get_observation(self) -> Observation:
        for k in ["query_latency_ms", "cpu_utilization", "rows_examined_per_exec", "index_usage_ratio", "io_wait_ratio", "lock_wait_ms"]:
            if hasattr(self.metrics, k):
                val = getattr(self.metrics, k)
                if isinstance(val, (int, float)):
                    setattr(self.metrics, k, round(float(val), 2))
                    
        if hasattr(self.metrics, "active_connections"):
            self.metrics.active_connections = int(self.metrics.active_connections)

        return Observation(
            logs=self.logs,
            metrics=self.metrics,
            signals=self.signals
        )

    def step(self, action: ActionType) -> Tuple[Observation, float, bool, Dict[str, Any]]:
        max_steps = 8 if self.task == TaskType.HARD else 6
        if self.done or self.step_count >= max_steps:
            return self._get_observation(), 0.0, True, {"msg": "Episode already finished"}

        self.step_count += 1
        reward = -0.05  # Step penalty (Requirement 1)
        
        # Repeated Action Penalty
        if action in self.previous_actions:
            reward -= 0.3
        self.previous_actions.append(action)

        # Action Handling and Rewards
        
        # --- DIAGNOSIS & VALIDATION ACTIONS (+0.2) ---
        if action in [ActionType.ANALYZE_QUERY, ActionType.CHECK_INDEXES, ActionType.CHECK_LOCKS, ActionType.INSPECT_METRICS]:
            is_relevant = False
            # Diagnosis
            if action == ActionType.ANALYZE_QUERY and ("sequential_scan_detected" in self.signals or "inefficient_query" in self.signals or "io_bottleneck" in self.signals):
                is_relevant = True
            # Validation
            elif action == ActionType.CHECK_INDEXES and (self.metrics.index_usage_ratio < 0.3 or "io_bottleneck" in self.signals):
                is_relevant = True
            elif action == ActionType.CHECK_LOCKS and "lock_contention" in self.signals:
                is_relevant = True
            elif action in [ActionType.INSPECT_METRICS, ActionType.INSPECT_LOGS]:
                is_relevant = True 
            
            if is_relevant:
                reward += 0.2 # Diagnosis/Validation reward
                if self.lifecycle == "DETECTED":
                    self.lifecycle = "TRIAGED"
            
            self.logs.append(f"DIAG: Action {action} completed. Validated current system state.")

        # --- REMEDIATION ACTIONS (+0.5) ---
        elif action == ActionType.CREATE_INDEX:
            if (self.task == TaskType.EASY and "sequential_scan_detected" in self.signals) or \
               (self.task == TaskType.HARD and "io_bottleneck" in self.signals):
                reward += 0.5 # Fix reward
                self.metrics.index_usage_ratio = 0.92 # > 0.8
                self.metrics.rows_examined_per_exec *= 0.01 # significantly reduced
                
                if "sequential_scan_detected" in self.signals: 
                    self.signals.remove("sequential_scan_detected")
                    self.metrics.query_latency_ms = 85.0
                    
                if "io_bottleneck" in self.signals: 
                    self.signals.remove("io_bottleneck")
                    # Also remove inefficient_query if it was part of the bottleneck
                    if self.task == TaskType.HARD and "inefficient_query" in self.signals:
                        self.signals.remove("inefficient_query")
                    if self.task == TaskType.HARD:
                        self.metrics.io_wait_ratio = 0.05
                        self.metrics.query_latency_ms -= 1600.0 # Huge improvement
                        self.metrics.query_latency_ms = max(85.0, self.metrics.query_latency_ms)
                        # Guarantee it's below the threshold as this is the final step
                        if "lock_contention" not in self.signals:
                            self.metrics.query_latency_ms = 85.0
                    else:
                        self.metrics.query_latency_ms = 85.0
                        
                self.lifecycle = "MITIGATED"
                self.logs.append("SUCCESS: Index created. IO/Scan resolved.")
            else:
                reward -= 0.2 # Wrong action penalty
                self.logs.append("WARN: Index creation attempted but no benefit found.")

        elif action == ActionType.OPTIMIZE_QUERY:
            if "inefficient_query" in self.signals:
                reward += 0.5
                self.metrics.cpu_utilization = 0.38 # reduced
                self.signals.remove("inefficient_query")
                if "cpu_bottleneck" in self.signals: 
                    self.signals.remove("cpu_bottleneck")
                
                if self.task == TaskType.HARD:
                    self.metrics.query_latency_ms -= 400.0 # Partial improvement
                    self.metrics.query_latency_ms = max(85.0, self.metrics.query_latency_ms)
                else:
                    self.metrics.query_latency_ms = 92.0 # improved
                    
                self.lifecycle = "MITIGATED"
                self.logs.append("SUCCESS: Query optimized. CPU normalized.")
            else:
                reward -= 0.2
                self.logs.append("WARN: Query optimization had no measurable effect.")

        elif action == ActionType.KILL_QUERY:
            if "lock_contention" in self.signals:
                reward += 0.5
                self.metrics.lock_wait_ms = 0.0 # becomes 0
                self.metrics.active_connections -= 15 # reduced
                self.signals.remove("lock_contention")
                if "resource_saturation" in self.signals: self.signals.remove("resource_saturation")
                
                if self.task == TaskType.HARD:
                    self.metrics.query_latency_ms -= 800.0 # Partial improvement
                    self.metrics.query_latency_ms = max(85.0, self.metrics.query_latency_ms)
                else:
                    self.metrics.query_latency_ms -= 800.0

                self.lifecycle = "MITIGATED"
                self.logs.append("SUCCESS: Blocker query killed. Locks released.")
            else:
                reward -= 0.2
                self.logs.append("WARN: No blocking queries found to kill.")

        # --- FINALIZATION (+0.2) ---
        elif action == ActionType.VERIFY_RECOVERY:
            threshold = 150 if self.task == TaskType.HARD else 100
            if not self.signals and self.metrics.query_latency_ms < threshold:
                reward += 0.2 # Final verification reward (+0.2)
                
                # Efficiency Bonus (Task 5)
                optimal_steps = {TaskType.EASY: 4, TaskType.MEDIUM: 3, TaskType.HARD: 5}
                if self.step_count <= optimal_steps.get(self.task, 6):
                    reward += 0.1 
                    self.logs.append("BONUS: Efficiency bonus awarded.")
                
                self.done = True
                self.lifecycle = "RESOLVED"
                self.logs.append("FINAL: Recovery verified. System stable.")
            else:
                reward -= 0.2
                self.logs.append("WARN: Recovery verification failed. Issues still present.")

        # Default penalty for other actions
        else:
            reward -= 0.2 # Wrong action penalty

        # Max Steps Control (Requirement 5)
        max_steps = 8 if self.task == TaskType.HARD else 6
        if self.step_count >= max_steps:
            self.done = True
            if self.lifecycle != "RESOLVED":
                reward -= 0.5 # Fail penalty

        reward = min(max(float(reward), -1.0), 1.0)
        self.cumulative_reward += reward
        
        # Expert Reasoning Generation (Elite Senior SRE Standard)
        reasoning = {}
        if action == ActionType.CHECK_LOCKS:
            reasoning = {
                "observation": f"lock_wait_ms={self.metrics.lock_wait_ms} -> blocked execution states -> elevated transaction queue depth; background noise filtered.",
                "diagnosis": "A circular dependency or deadlock halt process is stalling session progress and preventing query execution.",
                "justification": "Lock graph triage prioritized to isolate the root blocker and confirm deadlock topology. Alternative remediations like indexing are rejected as the system is physically blocked and schema optimizations cannot be applied.",
                "expected_outcome": "Identification of the root blocking session and transition of lifecycle to TRIAGED.",
                "confidence": "high"
            }
        elif action == ActionType.KILL_QUERY:
            reasoning = {
                "observation": "Lock graph analysis confirmed a root blocking session sustaining a circular dependency.",
                "diagnosis": "Session-level resource exclusivity is preventing system-wide concurrency and stalling total throughput.",
                "justification": "Immediate termination of the identified blocker query is the most direct path to breaking the cycle and restoring normal execution flow. Alternatives are rejected as they are ineffective while resources are locked.",
                "expected_outcome": "Release of all 15 blocked sessions, lock_wait_ms -> 0.0, and transition to MITIGATED.",
                "confidence": "high"
            }
        elif action == ActionType.OPTIMIZE_QUERY:
            reasoning = {
                "observation": f"cpu_utilization={self.metrics.cpu_utilization} -> compute saturation -> stalled query throughput; no active locks detected.",
                "diagnosis": "Logically inefficient query patterns are consuming excessive compute resources per unit of work.",
                "justification": "Query logic optimization is preferred over schema changes as high CPU usage indicates logical inefficiency rather than missing index structures. Alternatives are rejected until logic is streamlined.",
                "expected_outcome": "Reduction in CPU utilization, restoration of compute headroom, and transition to MITIGATED.",
                "confidence": "high"
            }
        elif action == ActionType.CREATE_INDEX:
            reasoning = {
                "observation": f"index_usage={self.metrics.index_usage_ratio} -> rows_examined={self.metrics.rows_examined_per_exec} -> latency={self.metrics.query_latency_ms}ms.",
                "diagnosis": "Missing index forcing sequential scan on high-volume tables, resulting in physical IO bottlenecks.",
                "justification": "Index creation selected directly since no compute or lock bottlenecks exist, confirming root cause is a physical schema gap rather than logical query design. Logical refactoring rejected as insufficient for scan reduction.",
                "expected_outcome": "Normalization of rows examined, latency < 200ms, and transition to MITIGATED.",
                "confidence": "high"
            }
        elif action == ActionType.VERIFY_RECOVERY:
            # Context-aware verification (Elite Standard)
            if self.task == TaskType.EASY:
                diag = "Incident fully mitigated at schema layer with no residual compute or lock issues."
                just = "Validation ensures index effectiveness and confirms elimination of scan inefficiency."
            elif self.task == TaskType.MEDIUM:
                diag = "Incident fully mitigated at query logic layer with no residual lock or scan inefficiencies."
                just = "Validation confirms compute optimization has stabilized CPU and query latency."
            else:
                diag = "Incident fully mitigated across locking, compute, and schema layers."
                just = "Validation confirms resolution of cascading failures across lock, compute, and storage layers."

            reasoning = {
                "observation": f"query_latency={self.metrics.query_latency_ms}ms -> metrics within target SLA -> zero active signals.",
                "diagnosis": diag,
                "justification": just,
                "expected_outcome": "System transitions from MITIGATED to RESOLVED with stable SLA compliance.",
                "confidence": "high"
            }

        from server.models import StepInfo
        info = StepInfo(
            lifecycle=self.lifecycle,
            step=self.step_count,
            cumulative_reward=self.cumulative_reward,
            task=self.task,
            reasoning=reasoning
        )
        
        return self._get_observation(), float(reward), bool(self.done), info

    def get_state(self) -> Dict[str, Any]:
        return {
            "episode_id": self.episode_id,
            "step_count": self.step_count,
            "cumulative_reward": self.cumulative_reward,
            "done": self.done,
            "lifecycle": self.lifecycle,
            "metrics": self.metrics.model_dump()
        }
