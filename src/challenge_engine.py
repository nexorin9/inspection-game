"""闯关模拟引擎 - 模拟闯关过程，枚举所有可能路径并计算最优解"""
from typing import List, Dict, Set, Optional, Tuple
from collections import deque
from dataclasses import dataclass, field
from enum import Enum

try:
    from .models import Task, TaskGraphData, TaskStatus
    from .graph_engine import TaskGraph
except ImportError:
    from models import Task, TaskGraphData, TaskStatus
    from graph_engine import TaskGraph


class PathStatus(Enum):
    """路径状态"""
    VALID = "valid"
    INCOMPLETE = "incomplete"  # 未完成所有任务
    PRUNED = "pruned"         # 被剪枝


@dataclass
class PathResult:
    """单条闯关路径的结果"""
    task_sequence: List[str]           # 任务完成序列
    final_scores: Dict[str, float]     # 各科室最终ReadScore {dept_id: score}
    total_read_score: float            # 总ReadScore
    total_hours: float                 # 总耗时
    completed_tasks: Set[str]          # 已完成任务集合
    status: PathStatus = PathStatus.VALID

    def to_dict(self) -> Dict:
        return {
            "task_sequence": self.task_sequence,
            "final_scores": self.final_scores,
            "total_read_score": self.total_read_score,
            "total_hours": self.total_hours,
            "completed_tasks": list(self.completed_tasks),
            "status": self.status.value
        }


@dataclass
class ChallengeResult:
    """完整闯关模拟结果"""
    paths: List[PathResult]            # 所有有效路径
    best_by_score: Optional[PathResult] = None  # 最高分路径
    best_by_time: Optional[PathResult] = None   # 最短时间路径
    total_paths_explored: int = 0       # 探索的总路径数
    paths_pruned: int = 0               # 剪枝路径数

    def to_dict(self) -> Dict:
        return {
            "paths": [p.to_dict() for p in self.paths],
            "best_by_score": self.best_by_score.to_dict() if self.best_by_score else None,
            "best_by_time": self.best_by_time.to_dict() if self.best_by_time else None,
            "total_paths_explored": self.total_paths_explored,
            "paths_pruned": self.paths_pruned
        }


class ChallengeEngine:
    """闯关模拟引擎"""

    def __init__(self, graph_engine: TaskGraph):
        self.graph_engine = graph_engine
        self._task_map = graph_engine._task_map
        self._dept_scores: Dict[str, float] = {}

    def _calculate_read_score(self, task: Task) -> float:
        """计算单个任务的ReadScore（difficulty加权）"""
        return task.difficulty * 10.0

    def _calculate_dept_read_scores(self, completed_tasks: Set[str]) -> Dict[str, float]:
        """计算各科室的ReadScore"""
        dept_scores = {}
        for task_id in completed_tasks:
            task = self._task_map.get(task_id)
            if task:
                dept_id = task.department
                score = self._calculate_read_score(task)
                dept_scores[dept_id] = dept_scores.get(dept_id, 0.0) + score
        return dept_scores

    def _calculate_total_hours(self, task_ids: List[str]) -> float:
        """计算总耗时"""
        total = 0.0
        for task_id in task_ids:
            task = self._task_map.get(task_id)
            if task:
                total += task.estimated_hours
        return total

    def get_ready_tasks(self, completed_tasks: Set[str]) -> List[str]:
        """
        获取当前可解锁的任务（前置任务全部完成但尚未执行）
        """
        ready = []
        for task_id, task in self._task_map.items():
            if task.status == TaskStatus.COMPLETED:
                continue
            if task_id in completed_tasks:
                continue
            # 检查所有前置任务是否已完成
            prerequisites = self.graph_engine.get_prerequisites(task_id)
            if all(p in completed_tasks for p in prerequisites):
                ready.append(task_id)
        return ready

    def simulate_bfs(
        self,
        initial_completed: Optional[Set[str]] = None,
        max_paths: int = 10000,
        max_depth: int = 50
    ) -> ChallengeResult:
        """
        BFS遍历所有可能的闯关路径

        Args:
            initial_completed: 初始已完成的任务集合
            max_paths: 最大探索路径数（防止组合爆炸）
            max_depth: 最大深度

        Returns:
            ChallengeResult: 包含所有路径和最优路径
        """
        initial_completed = initial_completed or set()
        result = ChallengeResult(paths=[])

        # BFS队列：(当前已完成任务集合, 可执行任务队列, 已完成序列)
        # 队列元素: (completed, ready_queue, sequence)
        queue = deque()
        queue.append((
            frozenset(initial_completed),
            tuple(self.get_ready_tasks(initial_completed)),
            tuple(initial_completed)
        ))

        # 用于剪枝：记录已经见过的 (ready_tasks_frozen, completed_frozen) 组合
        seen_states = set()
        seen_states.add((
            frozenset(self.get_ready_tasks(initial_completed)),
            frozenset(initial_completed)
        ))

        path_count = 0

        while queue and path_count < max_paths:
            completed_frozen, ready_queue, sequence = queue.popleft()
            completed = set(completed_frozen)
            ready = list(ready_queue)

            result.total_paths_explored += 1

            # 如果没有可执行的任务，记录当前路径
            if not ready:
                dept_scores = self._calculate_dept_read_scores(completed)
                total_score = sum(dept_scores.values())
                total_hours = self._calculate_total_hours(list(sequence))

                path_result = PathResult(
                    task_sequence=list(sequence),
                    final_scores=dept_scores,
                    total_read_score=total_score,
                    total_hours=total_hours,
                    completed_tasks=completed,
                    status=PathStatus.INCOMPLETE if len(completed) < len(self._task_map) else PathStatus.VALID
                )
                result.paths.append(path_result)
                path_count += 1
                continue

            # 对每个可执行任务，模拟执行
            for i, task_id in enumerate(ready):
                new_completed = set(completed)
                new_completed.add(task_id)
                new_sequence = tuple(list(sequence) + [task_id])
                new_ready = self.get_ready_tasks(new_completed)

                # 状态剪枝：如果已经探索过相同状态，跳过
                state_key = (frozenset(new_ready), frozenset(new_completed))
                if state_key in seen_states:
                    result.paths_pruned += 1
                    continue
                seen_states.add(state_key)

                # 深度剪枝
                if len(new_sequence) >= max_depth:
                    result.paths_pruned += 1
                    continue

                queue.append((
                    frozenset(new_completed),
                    tuple(new_ready),
                    new_sequence
                ))

        # 计算最优路径
        if result.paths:
            # 最高分路径
            result.best_by_score = max(result.paths, key=lambda p: p.total_read_score)
            # 最短时间路径（在完成所有任务的前提下）
            valid_paths = [p for p in result.paths if p.status == PathStatus.VALID]
            if valid_paths:
                result.best_by_time = min(valid_paths, key=lambda p: p.total_hours)
            elif result.paths:
                # 如果没有有效路径，选择完成最多的
                result.best_by_time = max(result.paths, key=lambda p: len(p.completed_tasks))

        return result

    def calculate_path_score(
        self,
        task_sequence: List[str],
        initial_completed: Optional[Set[str]] = None
    ) -> PathResult:
        """
        计算单条路径的ReadScore和耗时

        Args:
            task_sequence: 任务完成序列
            initial_completed: 初始已完成的任务集合

        Returns:
            PathResult: 路径结果
        """
        initial_completed = initial_completed or set()
        completed = set(initial_completed)
        completed.update(task_sequence)

        dept_scores = self._calculate_dept_read_scores(completed)
        total_score = sum(dept_scores.values())
        total_hours = self._calculate_total_hours(list(initial_completed) + task_sequence)

        return PathResult(
            task_sequence=task_sequence,
            final_scores=dept_scores,
            total_read_score=total_score,
            total_hours=total_hours,
            completed_tasks=completed,
            status=PathStatus.VALID
        )

    def find_best_sequence(
        self,
        target_score: Optional[float] = None,
        time_budget: Optional[float] = None,
        initial_completed: Optional[Set[str]] = None
    ) -> Optional[PathResult]:
        """
        找到最优闯关序列

        Args:
            target_score: 目标ReadScore（找到达标的最小时间路径）
            time_budget: 时间预算（找到时间内最高分路径）
            initial_completed: 初始已完成的任务集合

        Returns:
            最佳路径结果，如果无解返回None
        """
        if target_score is not None:
            # 目标：最短时间内达到目标分数
            all_results = self.simulate_bfs(initial_completed)
            valid = [r for r in all_results.paths if r.total_read_score >= target_score]
            if valid:
                return min(valid, key=lambda r: r.total_hours)
            return None

        elif time_budget is not None:
            # 目标：时间预算内最高分
            all_results = self.simulate_bfs(initial_completed)
            valid = [r for r in all_results.paths if r.total_hours <= time_budget]
            if valid:
                return max(valid, key=lambda r: r.total_read_score)
            return None

        else:
            # 默认：最高分路径
            all_results = self.simulate_bfs(initial_completed)
            return all_results.best_by_score

    def get_next_best_task(
        self,
        completed_tasks: Optional[Set[str]] = None
    ) -> List[Tuple[str, float]]:
        """
        获取下一步最优任务推荐（按对总分的边际贡献排序）

        Returns:
            List of (task_id, marginal_score) sorted by marginal_score descending
        """
        completed_tasks = completed_tasks or set()
        ready = self.get_ready_tasks(completed_tasks)

        marginal_scores = []
        for task_id in ready:
            task = self._task_map.get(task_id)
            if task:
                # 边际贡献 = 任务本身的分数
                marginal = self._calculate_read_score(task)
                marginal_scores.append((task_id, marginal))

        # 按边际贡献降序排序
        marginal_scores.sort(key=lambda x: x[1], reverse=True)
        return marginal_scores

    def estimate_time_to_completion(
        self,
        completed_tasks: Optional[Set[str]] = None,
        parallel_workers: int = 1
    ) -> float:
        """
        估算完成所有任务的预计时间

        Args:
            completed_tasks: 已完成任务集合
            parallel_workers: 并行工作人数

        Returns:
            预计总时间（小时）
        """
        completed_tasks = completed_tasks or set()
        remaining_hours = 0.0

        for task_id, task in self._task_map.items():
            if task_id not in completed_tasks and task.status != TaskStatus.COMPLETED:
                remaining_hours += task.estimated_hours

        if parallel_workers > 0:
            return remaining_hours / parallel_workers
        return remaining_hours

    def get_department_readiness(self, completed_tasks: Optional[Set[str]] = None) -> Dict[str, Dict]:
        """
        获取各科室准备就绪情况

        Returns:
            {dept_id: {"current": score, "total": score, "percentage": float}}
        """
        completed_tasks = completed_tasks or set()
        dept_stats = {}

        # 初始化各科室统计
        for task_id, task in self._task_map.items():
            dept_id = task.department
            if dept_id not in dept_stats:
                dept_stats[dept_id] = {"current": 0.0, "total": 0.0, "tasks": 0, "completed": 0}

            task_score = self._calculate_read_score(task)
            dept_stats[dept_id]["total"] += task_score
            dept_stats[dept_id]["tasks"] += 1

            if task_id in completed or task.status == TaskStatus.COMPLETED:
                dept_stats[dept_id]["current"] += task_score
                dept_stats[dept_id]["completed"] += 1

        # 计算百分比
        for dept_id in dept_stats:
            total = dept_stats[dept_id]["total"]
            if total > 0:
                dept_stats[dept_id]["percentage"] = (dept_stats[dept_id]["current"] / total) * 100
            else:
                dept_stats[dept_id]["percentage"] = 0.0

        return dept_stats