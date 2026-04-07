---
title: Astrixion SRE Environment
emoji: 🚀
colorFrom: blue
colorTo: green
sdk: docker
pinned: false
app_port: 7860
tags:
  - openenv
  - sre
  - devops
  - reinforcement-learning
  - ai-agents
  - simulation
---

# Astrixion SRE Environment for OpenEnv

Stateful evaluation environment for testing LLM decision-making in autonomous database incident response — with real consequences, multi-step reasoning, and reward-driven scoring.

Built on the OpenEnv framework, this environment provides:

- Deterministic SRE simulation with repeatable, reproducible scenarios
- Structured telemetry observations (logs, metrics, signals) compatible with any LLM
- 3 incident difficulty tiers — easy, medium, and hard (multi-root failure)
- Action-based remediation with a reward system for RL training
- Lifecycle state tracking: `DETECTED → TRIAGED → MITIGATED → RESOLVED`

## What Makes This Different

Traditional benchmarks ask models "what would you do?" Astrixion shows what models **actually do** when:

- **Actions have consequences**: Each action transitions system state — there is no undo
- **Inaction has a cost**: Failing to act correctly reduces reward and prolongs incidents
- **Multi-step reasoning is required**: Full resolution demands a correct sequence of decisions
- **Incorrect actions are penalized**: Wrong choices are scored negatively, not ignored

## Quick Start

```python
import requests

# Reset the environment with a task difficulty
response = requests.post("http://localhost:7860/reset", json={"task": "easy"})
obs = response.json()
print(obs["observation"])

# Take an action
response = requests.post("http://localhost:7860/step", json={"action": "check_locks"})
result = response.json()
print(f"Reward: {result['reward']}, Done: {result['done']}")
```

Point your client at the live Hugging Face Space:

```bash
BASE_URL=https://Abhishek0786-astrixion-env.hf.space
curl -X POST $BASE_URL/reset -H "Content-Type: application/json" -d '{"task":"hard"}'
```

## Scenarios

### Easy — Missing Index

Sequential scan due to a missing index causes elevated query latency.

**Goal**: Diagnose and resolve using `create_index`.

### Medium — CPU Saturation

Inefficient query logic drives CPU utilization to critical levels.

**Goal**: Identify the bottleneck and apply `optimize_query`.

### Hard — Multi-Root Failure

Cascading failure across three root causes simultaneously:

| Layer | Root Cause | Resolution |
|---|---|---|
| Concurrency | Lock contention | `check_locks` → `kill_query` |
| Compute | CPU bottleneck | `optimize_query` |
| Storage | Missing index | `create_index` |

**Goal**: Resolve all three layers in the correct order, then `verify_recovery`.

## Actions

```python
# Inspect lock contention
{"action": "check_locks"}

# Terminate blocking transactions
{"action": "kill_query"}

# Improve inefficient SQL logic
{"action": "optimize_query"}

# Resolve sequential scan bottlenecks
{"action": "create_index"}

# Validate system stability after remediation
{"action": "verify_recovery"}
```

## Observations

Each step returns structured system telemetry across three channels:

**Logs**
- Query planner decisions and execution warnings
- Error signals and anomaly traces

**Metrics**

| Metric | Description |
|---|---|
| `query_latency_ms` | End-to-end query response time |
| `cpu_utilization` | Current CPU load (0–1) |
| `rows_examined_per_exec` | Rows scanned per query execution |
| `index_usage_ratio` | Fraction of queries using indexes |
| `io_wait_ratio` | I/O wait as a fraction of total time |
| `lock_wait_ms` | Average lock wait time |
| `active_connections` | Current active DB connections |

**Signals**
- `sequential_scan_detected`
- `cpu_bottleneck`
- `lock_contention`
- `io_bottleneck`

## Reward System

| Action Outcome | Reward |
|---|---|
| Full resolution | +1.0 |
| Correct remediation step | +0.2 |
| Partial mitigation | +0.1 |
| Neutral / no-op action | −0.05 |
| Wrong action | −0.2 |

## Execution Model

Astrixion runs a deterministic incident lifecycle with single-session state:

**Structured lifecycle**: The incident progresses through defined phases — `DETECTED → TRIAGED → MITIGATED → RESOLVED`. Each action advances or regresses the phase depending on correctness.

**Single connection**: Each environment instance handles one session at a time. For concurrent evaluations, deploy multiple instances (separate Spaces or Docker containers).

## Examples

The `inference.py` script provides a baseline SRE agent that connects to `http://localhost:7860` by default — pass `--base-url` for the live Space.

**Baseline Agent**

```bash
python inference.py
python inference.py --task hard --base-url https://Abhishek0786-astrixion-env.hf.space
```

**Expected agent trace:**

```
[STEP 0] action=check_locks        reward=+0.2
[STEP 1] action=kill_query         reward=+0.2
[STEP 2] action=optimize_query     reward=+0.2
[STEP 3] action=create_index       reward=+0.2
[STEP 4] action=verify_recovery    reward=+1.0
```

## Environment API

```
POST /reset     # Initialize a new episode
POST /step      # Submit an action, receive observation + reward
GET  /state     # Inspect current environment state
```

**Reset:**

```bash
curl -X POST http://localhost:7860/reset \
  -H "Content-Type: application/json" \
  -d '{"task": "hard"}'
```

**Step:**

```bash
curl -X POST http://localhost:7860/step \
  -H "Content-Type: application/json" \
  -d '{"action": "check_locks"}'
```

## Project Structure

```
server/
  app.py              # FastAPI server
  environment.py      # Core simulation logic
  tasks/              # Scenario definitions (easy, medium, hard)
  graders.py          # Reward & scoring logic

inference.py          # Baseline SRE agent
openenv.yaml          # Environment metadata
Dockerfile            # Deployment configuration
```

## Deployment

**Hugging Face Spaces:**

```bash
openenv push envs/astrixion_env --repo-id username/astrixion-env
# Configure Space settings with CPU or GPU runtime
```

**Local Docker:**

```bash
docker build -t astrixion-env:latest .
docker run -p 7860:7860 astrixion-env:latest
```

Live Space: [Abhishek0786/astrixion-env](https://huggingface.co/spaces/Abhishek0786/astrixion-env)

## Specifications

| | Value |
|---|---|
| Runtime | CPU (no GPU required) |
| Framework | FastAPI + Docker |
| Startup time | ~5 seconds |
| Simulation mode | Deterministic (rule-based telemetry) |
| RL compatibility | OpenAI Gym-style step/reset API |

## Testing

```bash
pip install -r requirements.txt
python -m pytest tests/ -v
```

For pipeline validation without a running server, set `ENV_MODE=mock` to use the simulated backend directly:

```bash
ENV_MODE=mock python inference.py
```

## Limitations

- Uses simulated telemetry — not a live database backend
- No integration with real observability pipelines (Prometheus, Grafana, etc.)
- Baseline agent is rule-based, not LLM-driven
- Single-agent only — no distributed or multi-agent coordination

## Future Work

- Integration with real PostgreSQL databases
- Prometheus / observability pipeline support
- LLM-based decision agents with full reasoning traces
- Multi-agent coordination scenarios
- Public benchmark leaderboard

## Resources

- **OpenEnv Framework**: [github.com/meta-pytorch/OpenEnv](https://github.com/meta-pytorch/OpenEnv)
- **Live Space**: [Abhishek0786/astrixion-env](https://huggingface.co/spaces/Abhishek0786/astrixion-env)

## Citation

```bibtex
@software{astrixion_env,
  title  = {Astrixion: Autonomous Database SRE Environment for OpenEnv},
  author = {Abhishek0786},
  year   = {2026},
  url    = {https://huggingface.co/spaces/Abhishek0786/astrixion-env}
}
```

## License

BSD-3-Clause License (see LICENSE)
