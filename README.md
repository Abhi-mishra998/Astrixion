
title: Astrixion SRE Environment
emoji: 🚀
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
tags:
	•	openenv
	•	sre
	•	devops
	•	reinforcement-learning
	•	ai-agents
	•	simulation

⸻

Astrixion: Autonomous Database SRE Environment

Astrixion is a deterministic SRE simulation environment designed to evaluate and train AI agents in database incident response scenarios.

It models real-world reliability engineering workflows using structured telemetry, action-based remediation, and reward-driven evaluation.

⸻

What This Environment Does

Traditional benchmarks evaluate what an AI says it would do.
Astrixion evaluates what an AI actually does when:
	•	Actions have consequences (state transitions)
	•	Decisions affect system health metrics
	•	Incorrect actions reduce reward
	•	Multi-step reasoning is required

⸻

Core Capabilities
	•	Deterministic SRE simulation (repeatable scenarios)
	•	Multi-root incident modeling (locks, CPU, schema)
	•	Structured observations (logs + metrics + signals)
	•	Action-based remediation system
	•	Reward-driven evaluation (RL compatible)
	•	Lifecycle tracking (DETECTED → RESOLVED)

⸻

Environment API

The system exposes a simple HTTP interface:

POST /reset
POST /step
GET  /state

Example

curl -X POST http://localhost:7860/reset \
-H "Content-Type: application/json" \
-d '{"task":"easy"}'


⸻

Action Space

The agent can take the following actions:
	•	check_locks — inspect lock contention
	•	kill_query — terminate blocking transactions
	•	optimize_query — improve inefficient SQL logic
	•	create_index — resolve sequential scan bottlenecks
	•	verify_recovery — validate system stability

⸻

Observation Space

Each step returns structured system data:

Logs
	•	Query planner decisions
	•	Execution warnings
	•	Error signals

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
	•	cpu_bottleneck
	•	lock_contention
	•	io_bottleneck

⸻

Tasks

Easy

Sequential scan due to missing index
Goal: Improve performance using indexing

Medium

CPU saturation due to inefficient queries
Goal: Optimize query logic

Hard

Multi-root failure:
	•	Lock contention
	•	CPU bottleneck
	•	Missing index

Goal: Resolve cascading failures across layers

⸻

Execution Model

The environment follows a structured SRE lifecycle:

DETECTED → TRIAGED → MITIGATED → RESOLVED

	•	Each action transitions system state
	•	Incorrect actions reduce reward
	•	Optimal decisions minimize steps

⸻

Reward System

Action Outcome	Reward
Correct step	+0.2
Full resolution	+1.0
Partial mitigation	+0.1
Neutral step	-0.05
Wrong action	-0.2


⸻

Example Agent Output

[STEP 0] action=check_locks
[STEP 1] action=kill_query
[STEP 2] action=optimize_query
[STEP 3] action=create_index
[STEP 4] action=verify_recovery


⸻

Project Structure

server/
  app.py              # FastAPI server
  environment.py      # Core simulation logic
  tasks/              # Scenario definitions
  graders.py          # Reward & scoring logic

inference.py          # Baseline SRE agent
openenv.yaml          # Environment metadata
Dockerfile            # Deployment configuration


⸻

Running Locally

Install dependencies

pip install -r requirements.txt

Start server

python -m server.app

Run agent

python inference.py


⸻

Docker Deployment

docker build -t astrixion-env .
docker run -p 7860:7860 astrixion-env


⸻

Live Deployment

Hugging Face Space:

https://huggingface.co/spaces/Abhishek0786/astrixion-env

⸻

Design Principles
	•	Deterministic and reproducible execution
	•	Realistic SRE decision modeling
	•	Multi-step reasoning environment
	•	Reward-driven learning compatibility
	•	Clean API for agent interaction

⸻

Limitations
	•	Uses simulated telemetry (not real databases)
	•	No real-time monitoring integration
	•	Rule-based baseline agent (not fully LLM-driven)
	•	Single-agent environment (no distributed coordination)

⸻

Future Work
	•	Integration with real databases (PostgreSQL)
	•	Prometheus / observability pipeline support
	•	LLM-based decision agents
	•	Multi-agent coordination
	•	Benchmark leaderboard

⸻

Summary

Astrixion provides a structured environment for training and evaluating AI systems in autonomous database reliability engineering.

It bridges the gap between static benchmarks and real-world decision systems by introducing action-based, stateful evaluation.

⸻



⸻
