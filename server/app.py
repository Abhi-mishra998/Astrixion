from __future__ import annotations
import os
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, Body
from server.models import (
    ResetRequest, ResetResponse, StepRequest, StepResponse, 
    StateResponse, TaskType, ActionType
)
from server.environment import DBREEnvironment

app = FastAPI(title="Autonomous Database SRE Environment")
env = DBREEnvironment()

@app.post("/reset", response_model=ResetResponse)
async def reset(req: ResetRequest = Body(...)):
    obs = env.reset(task=req.task, seed=req.seed)
    return ResetResponse(observation=obs)

@app.post("/step", response_model=StepResponse)
async def step(req: StepRequest = Body(...)):
    obs, reward, done, info = env.step(req.action)
    return StepResponse(
        observation=obs,
        reward=reward,
        done=done,
        info=info
    )

@app.get("/state", response_model=StateResponse)
async def get_state():
    return env.get_state()

def main() -> None:
    """Entry point for the 'server' console script (see pyproject.toml)."""
    import uvicorn
    uvicorn.run(
        "server.app:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=False,
    )


if __name__ == "__main__":
    main()
