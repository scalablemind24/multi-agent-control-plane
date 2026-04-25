"""
FastAPI application for agent orchestration.
"""

from typing import Dict, List, Optional

from fastapi import FastAPI
from pydantic import BaseModel

from src.core.orchestrator import AgentOrchestrator, Agent, Task, AgentStatus

app = FastAPI(title="Multi-Agent Control Plane", version="1.0.0")

orchestrator = AgentOrchestrator()


class AgentRegistration(BaseModel):
    name: str
    capabilities: List[str]
    metadata: Optional[dict] = {}


class TaskSubmission(BaseModel):
    goal: str
    priority: str = "medium"
    metadata: Optional[dict] = {}


class SubTaskResponse(BaseModel):
    subtask_id: str
    agent_id: Optional[str]
    action: str
    status: str
    dependencies: List[str]


class TaskResponse(BaseModel):
    task_id: str
    goal: str
    status: str
    subtasks: List[SubTaskResponse]
    priority: str
    progress: float


@app.on_event("startup")
async def startup():
    # Register default agents
    orchestrator.register_agent(
        "analyzer",
        ["analyze", "process", "compute"],
        {"type": "computation"}
    )
    orchestrator.register_agent(
        "writer",
        ["write", "summarize", "report"],
        {"type": "generation"}
    )
    orchestrator.register_agent(
        "researcher",
        ["research", "search", "fetch"],
        {"type": "retrieval"}
    )


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "registered_agents": len(orchestrator.list_agents())
    }


@app.post("/api/v1/agents")
async def register_agent(request: AgentRegistration):
    """Register a new agent."""
    agent = orchestrator.register_agent(
        request.name,
        request.capabilities,
        request.metadata
    )
    return {
        "agent_id": agent.agent_id,
        "name": agent.name,
        "status": agent.status.value
    }


@app.get("/api/v1/agents")
async def list_agents():
    """List all agents."""
    agents = orchestrator.list_agents()
    return {
        "agents": [
            {
                "agent_id": a.agent_id,
                "name": a.name,
                "capabilities": a.capabilities,
                "status": a.status.value,
                "current_task": a.current_task
            }
            for a in agents
        ]
    }


@app.post("/api/v1/tasks", response_model=TaskResponse)
async def submit_task(request: TaskSubmission):
    """Submit a new task."""
    task = orchestrator.submit_task(
        request.goal,
        request.priority,
        request.metadata
    )
    
    # Auto-execute for demo
    orchestrator.execute_task(task.task_id)
    
    return _task_to_response(task)


@app.get("/api/v1/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str):
    """Get task status."""
    task = orchestrator.get_task(task_id)
    if not task:
        return {"error": "Task not found"}
    
    return _task_to_response(task)


@app.get("/api/v1/logs")
async def get_logs(task_id: str = None, agent_id: str = None, limit: int = 100):
    """Get execution logs."""
    logs = orchestrator.get_logs(task_id, agent_id, limit)
    return {
        "logs": [
            {
                "timestamp": l.timestamp.isoformat(),
                "task_id": l.task_id,
                "subtask_id": l.subtask_id,
                "agent_id": l.agent_id,
                "event": l.event,
                "details": l.details
            }
            for l in logs
        ]
    }


def _task_to_response(task: Task) -> TaskResponse:
    """Convert Task to response model."""
    completed = sum(1 for s in task.subtasks if s.status.value in ["completed"])
    progress = completed / len(task.subtasks) if task.subtasks else 0
    
    return TaskResponse(
        task_id=task.task_id,
        goal=task.goal,
        status=task.status.value,
        subtasks=[
            SubTaskResponse(
                subtask_id=s.subtask_id,
                agent_id=s.agent_id,
                action=s.action,
                status=s.status.value,
                dependencies=s.dependencies
            )
            for s in task.subtasks
        ],
        priority=task.priority,
        progress=round(progress, 2)
    )
