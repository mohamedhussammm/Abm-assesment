"""
FastAPI Server for reCAPTCHA v3 Solving Service
Exposes /recaptcha/in and /recaptcha/res endpoints for task-based solving.
"""

import os
import sys
import uuid
import asyncio
import threading
import logging
from datetime import datetime
from typing import Optional
from enum import Enum

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import uvicorn

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from task1_automation.stealth_solver import StealthSolver

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# FastAPI Application
# ──────────────────────────────────────────────
app = FastAPI(
    title="reCAPTCHA v3 Solving API",
    description="API for submitting and retrieving reCAPTCHA v3 solving tasks",
    version="1.0.0",
)


# ──────────────────────────────────────────────
# Models
# ──────────────────────────────────────────────
class TaskStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    ERROR = "error"


class RecaptchaInRequest(BaseModel):
    """Input payload for creating a new solving task."""
    url: str = Field(
        default="https://cd.captchaaiplus.com/recaptcha-v3-2.php",
        description="Target URL containing reCAPTCHA v3",
    )
    sitekey: Optional[str] = Field(
        default=None,
        description="reCAPTCHA site key (auto-detected if not provided)",
    )
    action: Optional[str] = Field(
        default="submit",
        description="reCAPTCHA action name (e.g., 'submit', 'login')",
    )
    proxy: Optional[str] = Field(
        default=None,
        description="Proxy URL (e.g., http://user:pass@host:port)",
    )
    headless: bool = Field(
        default=True,
        description="Run browser in headless mode",
    )


class RecaptchaInResponse(BaseModel):
    """Response after creating a new solving task."""
    status: str = "ok"
    taskId: str
    message: str = "Task created successfully"


class RecaptchaResRequest(BaseModel):
    """Input payload for checking task result."""
    taskId: str = Field(description="Task ID returned from /recaptcha/in")


class RecaptchaResResponse(BaseModel):
    """Response with task result."""
    status: str
    taskId: str
    token: Optional[str] = None
    score: Optional[float] = None
    success_text: Optional[str] = None
    error: Optional[str] = None


# ──────────────────────────────────────────────
# In-Memory Task Store
# ──────────────────────────────────────────────
tasks: dict[str, dict] = {}


def solve_in_background(task_id: str, request: RecaptchaInRequest):
    """Background worker that solves reCAPTCHA and updates the task store."""
    try:
        tasks[task_id]["status"] = TaskStatus.PROCESSING
        logger.info(f"[{task_id}] Starting solve...")

        solver = StealthSolver(
            proxy=request.proxy,
            headless=request.headless,
        )

        result = solver.solve()

        tasks[task_id].update({
            "status": TaskStatus.READY if result["success"] else TaskStatus.ERROR,
            "token": result.get("token"),
            "score": result.get("score"),
            "success_text": result.get("success_text"),
            "error": result.get("error"),
            "completed_at": datetime.now().isoformat(),
        })

        logger.info(f"[{task_id}] Solve completed. Score: {result.get('score')}")

    except Exception as e:
        tasks[task_id].update({
            "status": TaskStatus.ERROR,
            "error": str(e),
            "completed_at": datetime.now().isoformat(),
        })
        logger.error(f"[{task_id}] Solve failed: {e}")


# ──────────────────────────────────────────────
# Endpoints
# ──────────────────────────────────────────────
@app.post("/recaptcha/in", response_model=RecaptchaInResponse)
async def create_task(request: RecaptchaInRequest):
    """
    Create a new reCAPTCHA v3 solving task.

    Accepts target URL, optional sitekey, action name, proxy, and headless flag.
    Returns a taskId to poll for results.
    """
    task_id = str(uuid.uuid4())

    tasks[task_id] = {
        "status": TaskStatus.PENDING,
        "token": None,
        "score": None,
        "success_text": None,
        "error": None,
        "created_at": datetime.now().isoformat(),
        "completed_at": None,
        "request": request.model_dump(),
    }

    # Launch solver in background thread
    thread = threading.Thread(
        target=solve_in_background,
        args=(task_id, request),
        daemon=True,
    )
    thread.start()

    logger.info(f"Task created: {task_id}")

    return RecaptchaInResponse(taskId=task_id)


@app.post("/recaptcha/res", response_model=RecaptchaResResponse)
async def get_result(request: RecaptchaResRequest):
    """
    Check the result of a reCAPTCHA solving task.

    Returns the current status. When status is 'ready', the token and score are included.
    """
    task_id = request.taskId

    if task_id not in tasks:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    task = tasks[task_id]

    return RecaptchaResResponse(
        status=task["status"].value,
        taskId=task_id,
        token=task.get("token"),
        score=task.get("score"),
        success_text=task.get("success_text"),
        error=task.get("error"),
    )


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "ok",
        "active_tasks": len(tasks),
        "pending": len([t for t in tasks.values() if t["status"] == TaskStatus.PENDING]),
        "processing": len([t for t in tasks.values() if t["status"] == TaskStatus.PROCESSING]),
    }


@app.get("/tasks")
async def list_tasks():
    """List all tasks with their statuses (for debugging)."""
    return {
        task_id: {
            "status": task["status"].value,
            "score": task.get("score"),
            "created_at": task.get("created_at"),
            "completed_at": task.get("completed_at"),
        }
        for task_id, task in tasks.items()
    }


# ──────────────────────────────────────────────
# Run Server
# ──────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
