"""科室进度追踪器 - 追踪各科室任务完成进度，计算 ReadScore 占比，生成科室级进度报告"""
from typing import Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from datetime import datetime

try:
    from .models import Task, TaskGraphData, TaskStatus
    from .graph_engine import TaskGraph
    from .challenge_engine import ChallengeEngine
except ImportError:
    from models import Task, TaskGraphData, TaskStatus
    from graph_engine import TaskGraph
    from challenge_engine import ChallengeEngine


@dataclass
class DepartmentProgress:
    """科室进度数据"""
    department_id: str
    department_name: str
    current_score: float = 0.0
    total_score: float = 0.0
    percentage: float = 0.0
    completed_tasks: int = 0
    total_tasks: int = 0
    tasks_in_progress: int = 0
    locked_tasks: int = 0
    average_difficulty: float = 0.0
    estimated_hours_remaining: float = 0.0

    def to_dict(self) -> Dict:
        return {
            "department_id": self.department_id,
            "department_name": self.department_name,
            "current_score": self.current_score,
            "total_score": self.total_score,
            "percentage": round(self.percentage, 2),
            "completed_tasks": self.completed_tasks,
            "total_tasks": self.total_tasks,
            "tasks_in_progress": self.tasks_in_progress,
            "locked_tasks": self.locked_tasks,
            "average_difficulty": round(self.average_difficulty, 2),
            "estimated_hours_remaining": round(self.estimated_hours_remaining, 2)
        }


@dataclass
class DepartmentAlert:
    """科室告警数据"""
    department_id: str
    department_name: str
    alert_level: str  # "info", "warning", "critical"
    message: str
    details: Dict = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "department_id": self.department_id,
            "department_name": self.department_name,
            "alert_level": self.alert_level,
            "message": self.message,
            "details": self.details
        }


@dataclass
class DepartmentComparison:
    """科室对比数据"""
    department_id: str
    department_name: str
    readiness_percentage: float
    rank: int
    total_departments: int
    compared_to_average: float  # 与平均值差值
    compared_to_leader: float  # 与第一名差值
    score_gap_to_next: float = 0.0  # 与下一名差距

    def to_dict(self) -> Dict:
        return {
            "department_id": self.department_id,
            "department_name": self.department_name,
            "readiness_percentage": round(self.readiness_percentage, 2),
            "rank": self.rank,
            "total_departments": self.total_departments,
            "compared_to_average": round(self.compared_to_average, 2),
            "compared_to_leader": round(self.compared_to_leader, 2),
            "score_gap_to_next": round(self.score_gap_to_next, 2)
        }


class DepartmentTracker:
    """科室进度追踪器"""

    def __init__(self, graph_engine: TaskGraph, challenge_engine: Optional[ChallengeEngine] = None):
        self.graph_engine = graph_engine
        self.challenge_engine = challenge_engine or ChallengeEngine(graph_engine)
        self._task_map = graph_engine._task_map
        self._dept_names: Dict[str, str] = {}
        self._history: List[Dict] = []

    def set_department_names(self, names: Dict[str, str]) -> None:
        """设置科室名称映射"""
        self._dept_names = names

    def get_department_name(self, dept_id: str) -> str:
        """获取科室名称"""
        return self._dept_names.get(dept_id, dept_id)

    def calculate_department_progress(
        self,
        completed_tasks: Optional[Set[str]] = None
    ) -> Dict[str, DepartmentProgress]:
        """
        计算各科室进度

        Args:
            completed_tasks: 已完成任务集合

        Returns:
            {dept_id: DepartmentProgress}
        """
        completed_tasks = completed_tasks or set()
        # 补充从任务状态获取的已完成任务
        for task_id, task in self._task_map.items():
            if task.status == TaskStatus.COMPLETED and task_id not in completed_tasks:
                completed_tasks.add(task_id)

        dept_progress: Dict[str, DepartmentProgress] = {}

        # 按科室分组任务
        dept_tasks: Dict[str, List[Task]] = {}
        for task_id, task in self._task_map.items():
            if task.department not in dept_tasks:
                dept_tasks[task.department] = []
            dept_tasks[task.department].append(task)

        # 计算每个科室的进度
        for dept_id, tasks in dept_tasks.items():
            progress = DepartmentProgress(
                department_id=dept_id,
                department_name=self.get_department_name(dept_id)
            )

            total_score = 0.0
            current_score = 0.0
            total_difficulty = 0.0
            remaining_hours = 0.0

            for task in tasks:
                task_score = task.difficulty * 10.0
                total_score += task_score
                total_difficulty += task.difficulty

                if task.status == TaskStatus.COMPLETED or task.id in completed_tasks:
                    current_score += task_score
                    progress.completed_tasks += 1
                elif task.status == TaskStatus.IN_PROGRESS:
                    progress.tasks_in_progress += 1
                    remaining_hours += task.estimated_hours
                else:
                    progress.locked_tasks += 1
                    remaining_hours += task.estimated_hours

            progress.total_tasks = len(tasks)
            progress.current_score = current_score
            progress.total_score = total_score
            progress.percentage = (current_score / total_score * 100) if total_score > 0 else 0.0
            progress.average_difficulty = total_difficulty / len(tasks) if tasks else 0.0
            progress.estimated_hours_remaining = remaining_hours

            dept_progress[dept_id] = progress

        return dept_progress

    def calculate_department_readiness(
        self,
        completed_tasks: Optional[Set[str]] = None
    ) -> Dict[str, Dict]:
        """
        获取各科室准备就绪情况（兼容旧接口）

        Returns:
            {dept_id: {"current": score, "total": score, "percentage": float, ...}}
        """
        progress = self.calculate_department_progress(completed_tasks)
        result = {}
        for dept_id, prog in progress.items():
            result[dept_id] = {
                "current": prog.current_score,
                "total": prog.total_score,
                "percentage": prog.percentage,
                "completed_tasks": prog.completed_tasks,
                "total_tasks": prog.total_tasks,
                "tasks_in_progress": prog.tasks_in_progress,
                "locked_tasks": prog.locked_tasks,
                "estimated_hours_remaining": prog.estimated_hours_remaining
            }
        return result

    def compare_departments(
        self,
        completed_tasks: Optional[Set[str]] = None
    ) -> List[DepartmentComparison]:
        """
        横向对比各科室准备进度

        Args:
            completed_tasks: 已完成任务集合

        Returns:
            按准备度排序的科室对比列表
        """
        progress = self.calculate_department_progress(completed_tasks)

        if not progress:
            return []

        # 计算平均值
        total_percentage = sum(p.percentage for p in progress.values())
        avg_percentage = total_percentage / len(progress)

        # 找出最高分
        leader_percentage = max(p.percentage for p in progress.values())

        # 排序
        sorted_depts = sorted(
            progress.values(),
            key=lambda x: x.percentage,
            reverse=True
        )

        comparisons = []
        prev_percentage = None

        for rank, dept in enumerate(sorted_depts, 1):
            comparison = DepartmentComparison(
                department_id=dept.department_id,
                department_name=dept.department_name,
                readiness_percentage=dept.percentage,
                rank=rank,
                total_departments=len(progress),
                compared_to_average=dept.percentage - avg_percentage,
                compared_to_leader=leader_percentage - dept.percentage
            )

            # 与下一名差距（只对非第一名计算）
            if prev_percentage is not None:
                comparison.score_gap_to_next = prev_percentage - dept.percentage

            comparisons.append(comparison)
            prev_percentage = dept.percentage

        return comparisons

    def identify_lagging_departments(
        self,
        completed_tasks: Optional[Set[str]] = None,
        threshold_percentage: float = 50.0,
        alert_threshold_percentage: float = 30.0
    ) -> List[DepartmentAlert]:
        """
        识别落后科室

        Args:
            completed_tasks: 已完成任务集合
            threshold_percentage: 告警阈值（低于此百分比告警）
            alert_threshold_percentage: 严重告警阈值

        Returns:
            科室告警列表
        """
        progress = self.calculate_department_progress(completed_tasks)
        comparisons = self.compare_departments(completed_tasks)

        # 建立 rank 映射
        rank_map = {c.department_id: c.rank for c in comparisons}
        comparisons_dict = {c.department_id: c for c in comparisons}

        alerts = []

        for dept_id, prog in progress.items():
            if prog.total_tasks == 0:
                continue

            alert = None
            alert_level = "info"
            message = ""
            details = {}

            # 检查是否低于告警阈值
            if prog.percentage < alert_threshold_percentage:
                alert_level = "critical"
                message = f"科室准备严重滞后，当前进度仅 {prog.percentage:.1f}%"
                details = {
                    "current_score": prog.current_score,
                    "total_score": prog.total_score,
                    "gap": prog.total_score - prog.current_score,
                    "rank": rank_map.get(dept_id, 0)
                }
            elif prog.percentage < threshold_percentage:
                alert_level = "warning"
                message = f"科室进度偏慢，当前进度 {prog.percentage:.1f}%，低于平均"
                comparison = comparisons_dict.get(dept_id)
                if comparison and comparison.compared_to_average < 0:
                    message += f"（低于平均 {abs(comparison.compared_to_average):.1f}%）"
                details = {
                    "current_score": prog.current_score,
                    "total_score": prog.total_score,
                    "gap": prog.total_score - prog.current_score,
                    "rank": rank_map.get(dept_id, 0)
                }

            # 检查是否有大量锁定任务
            if prog.total_tasks > 0:
                locked_ratio = prog.locked_tasks / prog.total_tasks
                if locked_ratio > 0.8 and prog.percentage < 20.0:
                    alert_level = "critical"
                    message = f"科室 {prog.locked_tasks}/{prog.total_tasks} 个任务被锁定，无法推进"
                    details = {
                        "locked_tasks": prog.locked_tasks,
                        "total_tasks": prog.total_tasks,
                        "locked_ratio": locked_ratio
                    }

            if message or alert_level != "info":
                alert = DepartmentAlert(
                    department_id=dept_id,
                    department_name=prog.department_name,
                    alert_level=alert_level,
                    message=message,
                    details=details
                )
                alerts.append(alert)

        # 按告警级别排序（critical > warning > info）
        level_order = {"critical": 0, "warning": 1, "info": 2}
        alerts.sort(key=lambda x: level_order.get(x.alert_level, 2))

        return alerts

    def get_department_gap_analysis(
        self,
        department_id: str,
        completed_tasks: Optional[Set[str]] = None
    ) -> Dict:
        """
        科室差距分析：找出拖后腿的任务

        Args:
            department_id: 科室ID
            completed_tasks: 已完成任务集合

        Returns:
            差距分析报告
        """
        progress = self.calculate_department_progress(completed_tasks)
        dept_progress = progress.get(department_id)

        if not dept_progress:
            return {}

        # 获取该科室所有任务
        dept_tasks = [
            (task_id, task) for task_id, task in self._task_map.items()
            if task.department == department_id
        ]

        # 找出未完成且难度较高的任务
        unfinished = []
        for task_id, task in dept_tasks:
            if task.status != TaskStatus.COMPLETED and task_id not in (completed_tasks or set()):
                # 检查是否被锁定（前置任务未完成）
                prerequisites = self.graph_engine.get_prerequisites(task_id)
                locked_by = [p for p in prerequisites if p not in (completed_tasks or set())
                            and self._task_map.get(p, None) is not None
                            and self._task_map[p].status != TaskStatus.COMPLETED]

                unfinished.append({
                    "task_id": task_id,
                    "task_name": task.name,
                    "difficulty": task.difficulty,
                    "estimated_hours": task.estimated_hours,
                    "locked": bool(locked_by),
                    "locked_by": [self._task_map[p].name for p in locked_by] if locked_by else []
                })

        # 按难度降序排序
        unfinished.sort(key=lambda x: (not x["locked"], -x["difficulty"]))

        # 找出能解锁该科室的关键前置任务（跨科室依赖）
        blocking_tasks = []
        for task_id, task in dept_tasks:
            if task.status == TaskStatus.LOCKED:
                prerequisites = self.graph_engine.get_prerequisites(task_id)
                for prereq_id in prerequisites:
                    prereq_task = self._task_map.get(prereq_id)
                    if prereq_task and prereq_task.department != department_id:
                        blocking_tasks.append({
                            "task_id": task_id,
                            "task_name": task.name,
                            "blocking_dept": prereq_task.department,
                            "blocking_task_id": prereq_id,
                            "blocking_task_name": prereq_task.name
                        })

        return {
            "department_id": department_id,
            "department_name": dept_progress.department_name,
            "current_score": dept_progress.current_score,
            "total_score": dept_progress.total_score,
            "percentage": dept_progress.percentage,
            "remaining_score": dept_progress.total_score - dept_progress.current_score,
            "unfinished_tasks": unfinished[:10],  # 最多10个
            "blocking_tasks": blocking_tasks[:10],  # 最多10个跨科室阻塞
            "suggestions": self._generate_suggestions(dept_progress, unfinished)
        }

    def _generate_suggestions(
        self,
        dept_progress: DepartmentProgress,
        unfinished_tasks: List[Dict]
    ) -> List[str]:
        """生成改进建议"""
        suggestions = []

        if dept_progress.percentage < 30:
            suggestions.append("进度严重滞后，建议优先完成高难度任务以快速提升 ReadScore")

        if dept_progress.locked_tasks > dept_progress.total_tasks * 0.5:
            suggestions.append("大量任务被锁定，建议优先解决跨科室依赖，疏通任务链路")

        # 找出高难度未完成任务
        high_diff_unfinished = [t for t in unfinished_tasks if t["difficulty"] >= 4 and not t["locked"]]
        if high_diff_unfinished:
            task_names = [t["task_name"] for t in high_diff_unfinished[:3]]
            suggestions.append(f"建议优先完成：{', '.join(task_names)}")

        # 按时完成建议
        if dept_progress.estimated_hours_remaining > 100:
            suggestions.append(f"剩余工时较多（{dept_progress.estimated_hours_remaining:.0f}h），建议评估是否可以并行推进")

        if not suggestions:
            suggestions.append("进度正常，保持当前节奏")

        return suggestions

    def generate_department_report(
        self,
        completed_tasks: Optional[Set[str]] = None
    ) -> Dict:
        """
        生成科室级进度报告

        Args:
            completed_tasks: 已完成任务集合

        Returns:
            完整的科室进度报告
        """
        progress = self.calculate_department_progress(completed_tasks)
        comparisons = self.compare_departments(completed_tasks)
        alerts = self.identify_lagging_departments(completed_tasks)

        # 计算总体进度
        total_current = sum(p.current_score for p in progress.values())
        total_score = sum(p.total_score for p in progress.values())
        overall_percentage = (total_current / total_score * 100) if total_score > 0 else 0.0

        # 找出最佳和最差科室
        sorted_progress = sorted(progress.values(), key=lambda x: x.percentage, reverse=True)
        best_dept = sorted_progress[0] if sorted_progress else None
        worst_dept = sorted_progress[-1] if sorted_progress else None

        return {
            "timestamp": datetime.now().isoformat(),
            "overall": {
                "total_score": total_score,
                "current_score": total_current,
                "percentage": round(overall_percentage, 2),
                "total_departments": len(progress)
            },
            "departments": {dept_id: p.to_dict() for dept_id, p in progress.items()},
            "rankings": [c.to_dict() for c in comparisons],
            "alerts": [a.to_dict() for a in alerts],
            "highlights": {
                "best_department": best_dept.to_dict() if best_dept else None,
                "worst_department": worst_dept.to_dict() if worst_dept else None
            }
        }

    def record_history(
        self,
        completed_tasks: Optional[Set[str]] = None,
        note: str = ""
    ) -> None:
        """
        记录当前进度到历史

        Args:
            completed_tasks: 已完成任务集合
            note: 备注信息
        """
        progress = self.calculate_department_progress(completed_tasks)

        record = {
            "timestamp": datetime.now().isoformat(),
            "note": note,
            "progress": {dept_id: p.to_dict() for dept_id, p in progress.items()}
        }

        self._history.append(record)

    def get_history(self) -> List[Dict]:
        """获取历史记录"""
        return self._history

    def get_progress_trend(
        self,
        department_id: str
    ) -> List[Dict]:
        """
        获取科室进度趋势

        Args:
            department_id: 科室ID

        Returns:
            进度变化历史
        """
        trend = []
        for record in self._history:
            if department_id in record["progress"]:
                prog = record["progress"][department_id]
                trend.append({
                    "timestamp": record["timestamp"],
                    "percentage": prog["percentage"],
                    "current_score": prog["current_score"],
                    "completed_tasks": prog["completed_tasks"],
                    "total_tasks": prog["total_tasks"]
                })
        return trend