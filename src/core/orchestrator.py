"""
Multi-agent orchestration engine.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Callable


class TaskStatus(Enum):
    PENDING = "pending"
    PLANNING = "planning"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentStatus(Enum):
    IDLE = "idle"
    BUSY = "busy"
    OFFLINE = "offline"
    ERROR = "error"


@dataclass
class Agent:
    """Agent definition."""
    agent_id: str
    name: str
    capabilities: List[str]
    status: AgentStatus = AgentStatus.IDLE
    current_task: Optional[str] = None
    metadata: Dict = field(default_factory=dict)


@dataclass
class SubTask:
    """Individual subtask."""
    subtask_id: str
    agent_id: Optional[str]
    action: str
    status: TaskStatus
    dependencies: List[str] = field(default_factory=list)
    result: Optional[Dict] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


@dataclass
class Task:
    """Main task containing subtasks."""
    task_id: str
    goal: str
    status: TaskStatus
    subtasks: List[SubTask] = field(default_factory=list)
    priority: str = "medium"
    created_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    metadata: Dict = field(default_factory=dict)


@dataclass
class ExecutionLog:
    """Execution log entry."""
    timestamp: datetime
    task_id: str
    subtask_id: Optional[str]
    agent_id: Optional[str]
    event: str
    details: Dict


class TaskPlanner:
    """
    Decomposes high-level goals into executable subtasks.
    """
    
    def plan_task(self, goal: str, available_agents: List[Agent]) -> List[SubTask]:
        """
        Create execution plan from goal.
        
        Args:
            goal: High-level task description
            available_agents: Available agents with capabilities
            
        Returns:
            List of subtasks
        """
        subtasks = []
        
        # Simple goal-based planning (production would use LLM)
        goal_lower = goal.lower()
        
        if "analyze" in goal_lower and "report" in goal_lower:
            # Analysis + report flow
            subtasks.append(SubTask(
                subtask_id=f"sub_{uuid.uuid4().hex[:6]}",
                agent_id=None,
                action="analyze_data",
                status=TaskStatus.PENDING,
                dependencies=[]
            ))
            subtasks.append(SubTask(
                subtask_id=f"sub_{uuid.uuid4().hex[:6]}",
                agent_id=None,
                action="generate_report",
                status=TaskStatus.PENDING,
                dependencies=[subtasks[0].subtask_id]
            ))
        
        elif "research" in goal_lower:
            subtasks.append(SubTask(
                subtask_id=f"sub_{uuid.uuid4().hex[:6]}",
                agent_id=None,
                action="research_topic",
                status=TaskStatus.PENDING
            ))
        
        else:
            # Generic single task
            subtasks.append(SubTask(
                subtask_id=f"sub_{uuid.uuid4().hex[:6]}",
                agent_id=None,
                action="process",
                status=TaskStatus.PENDING
            ))
        
        # Assign agents based on capabilities
        for subtask in subtasks:
            subtask.agent_id = self._select_agent(subtask.action, available_agents)
        
        return subtasks
    
    def _select_agent(self, action: str, agents: List[Agent]) -> Optional[str]:
        """Select best agent for action based on capabilities."""
        for agent in agents:
            if agent.status == AgentStatus.IDLE:
                # Check capability matching
                if any(cap in action for cap in agent.capabilities):
                    return agent.agent_id
        
        # Return first idle agent if no match
        for agent in agents:
            if agent.status == AgentStatus.IDLE:
                return agent.agent_id
        
        return None


class AgentOrchestrator:
    """
    Central orchestrator for multi-agent systems.
    
    Manages task planning, agent assignment, execution, and monitoring.
    """
    
    def __init__(self):
        self.agents: Dict[str, Agent] = {}
        self.tasks: Dict[str, Task] = {}
        self.logs: List[ExecutionLog] = []
        self.planner = TaskPlanner()
    
    def register_agent(
        self,
        name: str,
        capabilities: List[str],
        metadata: Dict = None
    ) -> Agent:
        """
        Register a new agent.
        
        Args:
            name: Agent name
            capabilities: List of capability strings
            metadata: Additional agent metadata
            
        Returns:
            Registered agent
        """
        agent = Agent(
            agent_id=f"agent_{uuid.uuid4().hex[:8]}",
            name=name,
            capabilities=capabilities,
            metadata=metadata or {}
        )
        
        self.agents[agent.agent_id] = agent
        self._log(None, None, agent.agent_id, "agent_registered", {"name": name})
        
        return agent
    
    def submit_task(
        self,
        goal: str,
        priority: str = "medium",
        metadata: Dict = None
    ) -> Task:
        """
        Submit a new task for execution.
        
        Args:
            goal: Task goal description
            priority: Task priority (low, medium, high)
            metadata: Additional task metadata
            
        Returns:
            Created task
        """
        task_id = f"task_{uuid.uuid4().hex[:8]}"
        
        task = Task(
            task_id=task_id,
            goal=goal,
            status=TaskStatus.PLANNING,
            priority=priority,
            metadata=metadata or {}
        )
        
        # Create execution plan
        available_agents = [a for a in self.agents.values() if a.status == AgentStatus.IDLE]
        task.subtasks = self.planner.plan_task(goal, available_agents)
        
        task.status = TaskStatus.PENDING if task.subtasks else TaskStatus.FAILED
        
        self.tasks[task_id] = task
        self._log(task_id, None, None, "task_submitted", {"goal": goal})
        
        return task
    
    def execute_task(self, task_id: str) -> Task:
        """
        Execute a task by running its subtasks.
        
        Args:
            task_id: Task to execute
            
        Returns:
            Updated task
        """
        task = self.tasks.get(task_id)
        if not task:
            return None
        
        if task.status not in [TaskStatus.PENDING, TaskStatus.PLANNING]:
            return task
        
        task.status = TaskStatus.RUNNING
        self._log(task_id, None, None, "task_started", {})
        
        # Execute subtasks in dependency order
        completed_subtasks = set()
        
        while len(completed_subtasks) < len(task.subtasks):
            for subtask in task.subtasks:
                if subtask.subtask_id in completed_subtasks:
                    continue
                
                # Check dependencies
                deps_satisfied = all(
                    d in completed_subtasks for d in subtask.dependencies
                )
                
                if not deps_satisfied:
                    continue
                
                # Execute subtask
                self._execute_subtask(task, subtask)
                completed_subtasks.add(subtask.subtask_id)
        
        # Check if all completed
        if all(s.status == TaskStatus.COMPLETED for s in task.subtasks):
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            self._log(task_id, None, None, "task_completed", {})
        elif any(s.status == TaskStatus.FAILED for s in task.subtasks):
            task.status = TaskStatus.FAILED
            self._log(task_id, None, None, "task_failed", {})
        
        return task
    
    def _execute_subtask(self, task: Task, subtask: SubTask):
        """Execute a single subtask."""
        subtask.status = TaskStatus.RUNNING
        subtask.started_at = datetime.utcnow()
        
        agent = self.agents.get(subtask.agent_id) if subtask.agent_id else None
        
        if agent:
            agent.status = AgentStatus.BUSY
            agent.current_task = subtask.subtask_id
        
        self._log(task.task_id, subtask.subtask_id, subtask.agent_id, "subtask_started", {})
        
        # Simulate execution (production would call actual agent)
        import time
        time.sleep(0.1)  # Simulate work
        
        # Mock result
        subtask.result = {
            "status": "success",
            "output": f"Completed {subtask.action}"
        }
        subtask.status = TaskStatus.COMPLETED
        subtask.completed_at = datetime.utcnow()
        
        if agent:
            agent.status = AgentStatus.IDLE
            agent.current_task = None
        
        self._log(
            task.task_id,
            subtask.subtask_id,
            subtask.agent_id,
            "subtask_completed",
            subtask.result
        )
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get task status."""
        return self.tasks.get(task_id)
    
    def get_agent_status(self, agent_id: str) -> Optional[Agent]:
        """Get agent status."""
        return self.agents.get(agent_id)
    
    def list_agents(self) -> List[Agent]:
        """List all registered agents."""
        return list(self.agents.values())
    
    def get_logs(
        self,
        task_id: str = None,
        agent_id: str = None,
        limit: int = 100
    ) -> List[ExecutionLog]:
        """Get execution logs."""
        filtered = self.logs
        
        if task_id:
            filtered = [l for l in filtered if l.task_id == task_id]
        
        if agent_id:
            filtered = [l for l in filtered if l.agent_id == agent_id]
        
        return filtered[-limit:]
    
    def _log(
        self,
        task_id: Optional[str],
        subtask_id: Optional[str],
        agent_id: Optional[str],
        event: str,
        details: Dict
    ):
        """Add execution log entry."""
        log = ExecutionLog(
            timestamp=datetime.utcnow(),
            task_id=task_id or "",
            subtask_id=subtask_id,
            agent_id=agent_id,
            event=event,
            details=details
        )
        self.logs.append(log)
