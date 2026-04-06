from __future__ import annotations

import os
import json
from threading import Lock
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from server.environment import DBREEnvironment
from server.models.action import SupportedAction
from server.models.observation import DBREObservation
from server.models.state import DBREState, TaskName

app = FastAPI(title="Autonomous Database SRE Platform")
_env = DBREEnvironment()
_lock = Lock()

class ResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task: Optional[TaskName] = Field(default=None)
    seed: Optional[int] = Field(default=None, ge=0)

class ResetResponse(BaseModel):
    observation: DBREObservation
    info: Dict[str, Any] = Field(default_factory=dict)

class StepRequest(BaseModel):
    action: SupportedAction

class StepResponse(BaseModel):
    observation: DBREObservation
    reward: float
    done: bool
    info: Dict[str, Any]

@app.post("/reset", response_model=ResetResponse)
def reset_endpoint(req: ResetRequest) -> ResetResponse:
    with _lock:
        try:
            obs = _env.reset(task=req.task, seed=req.seed)
            return ResetResponse(observation=obs, info={"status": "Incident Detected"})
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

@app.post("/step", response_model=StepResponse)
def step_endpoint(req: StepRequest) -> StepResponse:
    with _lock:
        obs, reward, done, info = _env.step(req.action)
        return StepResponse(observation=obs, reward=reward, done=done, info=info)

@app.get("/state", response_model=DBREState)
def state_endpoint() -> DBREState:
    with _lock:
        return _env.get_state()

def main():
    import uvicorn
    uvicorn.run("server.app:app", host="0.0.0.0", port=8000, reload=False)

if __name__ == "__main__":
    main()
