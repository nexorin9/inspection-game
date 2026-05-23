"""任务数据模型"""
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Dict, Any


class TaskStatus(Enum):
    """任务状态枚举"""
    LOCKED = "locked"      # 已锁定（前置任务未完成）
    UNLOCKED = "unlocked"  # 已解锁（可执行）
    IN_PROGRESS = "in_progress"  # 进行中
    COMPLETED = "completed"      # 已完成


@dataclass
class Department:
    """科室节点"""
    id: str
    name: str
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description
        }


@dataclass
class Dependency:
    """依赖关系"""
    source_task_id: str
    target_task_id: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_task_id": self.source_task_id,
            "target_task_id": self.target_task_id
        }


@dataclass
class Task:
    """任务节点"""
    id: str
    name: str
    department: str
    prerequisites: List[str] = field(default_factory=list)
    estimated_hours: float = 1.0
    difficulty: int = 1  # 1-5 难度系数
    status: TaskStatus = TaskStatus.LOCKED
    description: str = ""
    assignee: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "department": self.department,
            "prerequisites": self.prerequisites,
            "estimated_hours": self.estimated_hours,
            "difficulty": self.difficulty,
            "status": self.status.value,
            "description": self.description,
            "assignee": self.assignee
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Task":
        """从字典构造 Task 对象"""
        status = TaskStatus(data.get("status", "locked"))
        return cls(
            id=data["id"],
            name=data["name"],
            department=data["department"],
            prerequisites=data.get("prerequisites", []),
            estimated_hours=data.get("estimated_hours", 1.0),
            difficulty=data.get("difficulty", 1),
            status=status,
            description=data.get("description", ""),
            assignee=data.get("assignee", "")
        )

    def update_status(self, new_status: TaskStatus) -> None:
        """更新任务状态"""
        self.status = new_status

    def is_completed(self) -> bool:
        return self.status == TaskStatus.COMPLETED

    def is_locked(self) -> bool:
        return self.status == TaskStatus.LOCKED

    def is_unlocked(self) -> bool:
        return self.status == TaskStatus.UNLOCKED or self.status == TaskStatus.IN_PROGRESS


@dataclass
class TaskGraphData:
    """任务图数据容器"""
    tasks: Dict[str, Task] = field(default_factory=dict)
    departments: Dict[str, Department] = field(default_factory=dict)
    dependencies: List[Dependency] = field(default_factory=list)

    def add_task(self, task: Task) -> None:
        self.tasks[task.id] = task

    def add_department(self, dept: Department) -> None:
        self.departments[dept.id] = dept

    def add_dependency(self, dep: Dependency) -> None:
        self.dependencies.append(dep)

    def get_task(self, task_id: str) -> Optional[Task]:
        return self.tasks.get(task_id)

    def get_department(self, dept_id: str) -> Optional[Department]:
        return self.departments.get(dept_id)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tasks": {tid: t.to_dict() for tid, t in self.tasks.items()},
            "departments": {did: d.to_dict() for did, d in self.departments.items()},
            "dependencies": [d.to_dict() for d in self.dependencies]
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TaskGraphData":
        """从字典批量构造"""
        instance = cls()
        for dept_data in data.get("departments", []):
            dept = Department(
                id=dept_data["id"],
                name=dept_data["name"],
                description=dept_data.get("description", "")
            )
            instance.add_department(dept)

        for task_data in data.get("tasks", []):
            task = Task.from_dict(task_data)
            instance.add_task(task)

        for dep_data in data.get("dependencies", []):
            dep = Dependency(
                source_task_id=dep_data["source_task_id"],
                target_task_id=dep_data["target_task_id"]
            )
            instance.add_dependency(dep)

        return instance