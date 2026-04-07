
title: Astrixion SRE Environment
emoji: 🚀
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860

Autonomous Database SRE Environment 🏆

A production-grade OpenEnv environment simulating real-world database reliability incidents.
Designed for training and evaluating AI agents in SRE (Site Reliability Engineering) workflows.

⸻

🚀 Overview

This environment models how SRE engineers diagnose and resolve database performance issues using system metrics, logs, and signals.

The agent interacts through:
	•	reset() → initialize incident
	•	step(action) → take remediation action
	•	state() → inspect current system state

The goal is to detect → diagnose → mitigate → resolve incidents efficiently.

⸻

⚙️ Action Space

The agent can take the following actions:
	•	check_locks → inspect lock contention
	•	kill_query → terminate blocking queries
	•	optimize_query → improve inefficient SQL logic
	•	create_index → fix missing index issues
	•	verify_recovery → validate system stability

⸻

📊 Observation Space

Each step returns structured system data:

Logs
	•	Database execution logs
	•	Query planner hints
	•	Warning and error signals

Metrics
	•	query_latency_ms
	•	cpu_utilization
	•	rows_examined_per_exec
	•	index_usage_ratio
	•	io_wait_ratio
	•	lock_wait_ms
	•	active_connections

Signals
	•	sequential_scan_detected
	•	high_cpu_usage
	•	lock_contention

⸻

🎯 Tasks

🟢 Task 1 — Easy

Problem: Sequential scan causing high latency
Goal: Improve query performance using indexing

⸻

🟡 Task 2 — Medium

Problem: CPU saturation due to inefficient queries
Goal: Optimize query logic

⸻

🔴 Task 3 — Hard

Problem: Multi-root failure (locks + CPU + missing index)
Goal: Resolve cascading system issues across layers

⸻

🧮 Reward Function

The environment provides continuous feedback:
	•	+0.2 → correct intermediate action
	•	+1.0 → full resolution (RESOLVED state)
	•	+0.1 → partial progress (MITIGATED)
	•	-0.05 → neutral / exploratory action
	•	-0.2 → incorrect or harmful action

Rewards guide the agent toward efficient and correct resolution paths.

⸻

📏 Grading (0.0 → 1.0)

Each task includes a deterministic grader:
	•	1.0 → fully resolved
	•	0.6 → partially mitigated
	•	0.2 → minimal progress
	•	0.0 → failure

⸻

🔄 Lifecycle

Each episode follows:

DETECTED → TRIAGED → MITIGATED → RESOLVED

⸻

🛠️ Project Structure
	•	server/app.py → FastAPI server
	•	server/environment.py → core environment logic
	•	server/tasks/ → task definitions
	•	server/graders.py → scoring logic
	•	inference.py → baseline agent
	•	openenv.yaml → environment metadata

⸻

▶️ Running Locally

Install dependencies

pip install -r requirements.txt

Start server

python -m server.app

Run baseline agent

python inference.py


⸻

🐳 Docker

docker build -t astrixion-env .
docker run -p 7860:7860 astrixion-env


⸻

🌍 Live Deployment

Deployed on Hugging Face Spaces:

👉 https://huggingface.co/spaces/Abhishek0786/astrixion-env

⸻

🧠 Key Design Principles
	•	Real-world SRE simulation
	•	Deterministic and reproducible outcomes
	•	Multi-step reasoning environment
	•	Meaningful reward shaping
	•	Clean OpenEnv API compliance

⸻

🏁 Summary

Astrixion provides a realistic, scalable environment for training AI agents in autonomous incident response and database reliability engineering.

