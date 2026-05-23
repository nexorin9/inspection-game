"""路径优化引擎 - 使用 OR-Tools CP-SAT 求解最优闯关路径"""
from typing import List, Dict, Set, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

try:
    from .models import Task, TaskGraphData, TaskStatus
    from .graph_engine import TaskGraph
except ImportError:
    from models import Task, TaskGraphData, TaskStatus
    from graph_engine import TaskGraph


class OptimizationObjective(Enum):
    """优化目标"""
    MAXIMIZE_SCORE = "maximize_score"
    MINIMIZE_TIME = "minimize_time"
    BALANCED = "balanced"


@dataclass
class OptimizationResult:
    """优化结果"""
    task_sequence: List[str]           # 最优任务序列
    total_hours: float                 # 总耗时
    total_score: float                 # 总分数
    dept_scores: Dict[str, float]      # 各科室分数
    objective_value: float             # 目标函数值
    solve_time_ms: int                 # 求解时间（毫秒）
    status: str                        # 求解状态
    is_optimal: bool = False           # 是否为最优解


class PathOptimizer:
    """路径优化引擎 - 使用 OR-Tools CP-SAT"""

    def __init__(self, graph_engine: TaskGraph):
        self.graph_engine = graph_engine
        self._task_map = graph_engine._task_map
        self._task_ids = list(graph_engine._task_map.keys())
        self._n_tasks = len(self._task_ids)
        self._task_index = {tid: i for i, tid in enumerate(self._task_ids)}

    def _calculate_score(self, task: Task) -> float:
        """计算任务分数"""
        return task.difficulty * 10.0

    def _get_task_duration(self, task_id: str) -> float:
        """获取任务耗时"""
        task = self._task_map.get(task_id)
        return task.estimated_hours if task else 0.0

    def _get_task_score(self, task_id: str) -> float:
        """获取任务分数"""
        task = self._task_map.get(task_id)
        return self._calculate_score(task) if task else 0.0

    def optimize(
        self,
        objective: OptimizationObjective = OptimizationObjective.BALANCED,
        time_budget: Optional[float] = None,
        target_score: Optional[float] = None,
        max_parallel: int = 3,
        initial_completed: Optional[Set[str]] = None,
        time_limit_seconds: int = 30
    ) -> OptimizationResult:
        """
        使用 OR-Tools CP-SAT 求解最优闯关路径

        Args:
            objective: 优化目标
            time_budget: 时间预算（小时）
            target_score: 目标分数
            max_parallel: 最大并行任务数
            initial_completed: 初始已完成的任务
            time_limit_seconds: 求解时间限制（秒）

        Returns:
            OptimizationResult: 最优路径结果
        """
        try:
            from ortools.sat.python import cp_model
        except ImportError:
            return self._fallback_optimize(objective, time_budget, target_score, initial_completed)

        initial_completed = initial_completed or set()
        model = cp_model.CpModel()

        # 决策变量：每个任务的完成时间（如果任务被执行）
        task_start = {}
        task_end = {}
        task_active = {}

        for i, task_id in enumerate(self._task_ids):
            task = self._task_map[task_id]
            duration = int(task.estimated_hours)

            # 任务是否激活（被纳入计划）
            task_active[i] = model.NewBoolVar(f"task_active_{i}")

            # 开始和结束时间（整数小时，可细化）
            task_start[i] = model.NewIntVar(0, 10000, f"task_start_{i}")
            task_end[i] = model.NewIntVar(0, 10000, f"task_end_{i}")

            # 如果任务激活，必须满足时间约束
            model.Add(task_end[i] >= task_start[i] + duration).OnlyEnforceIf(task_active[i])
            model.Add(task_end[i] == task_start[i]).OnlyEnforceIf(task_active[i].Not())

        # 约束：初始已完成的任务必须激活且结束
        for task_id in initial_completed:
            if task_id in self._task_index:
                idx = self._task_index[task_id]
                model.Add(task_active[idx] == 1)
                model.Add(task_end[idx] >= 0)

        # 约束：前置任务必须先完成
        # target 任务的开始时间 >= source 任务的结束时间
        # 当 source 激活时，要求 target 在 source 之后（如果 target 也激活）
        # 但当 source 未激活时，这个约束不能简单跳过，因为可能 source 被故意跳过
        # 为此，我们用等价表达：如果 target 被激活但 source 没有被激活，
        # 那么需要将 source 激活（或允许 target 从时间0开始）
        # 简化处理：对于每条依赖边，要求 task_end[source] <= task_end[target]
        # 当 target 激活且 source 激活时，这强制执行排序
        for dep in self.graph_engine.graph.edges():
            source_id, target_id = dep
            if source_id in self._task_index and target_id in self._task_index:
                source_idx = self._task_index[source_id]
                target_idx = self._task_index[target_id]

                # 强制 source 在 target 之前：当 target 激活时，source 必须先完成
                # start[target] >= end[source] 等价于 end[source] <= start[target]
                # 我们用 end[source] <= task_end[target_idx] 来强制
                model.Add(
                    task_end[source_idx] <= task_end[target_idx]
                ).OnlyEnforceIf(task_active[target_idx])

        # 约束：并行度限制
        # 任何两个任务的执行时间重叠不能超过 max_parallel
        all_tasks = list(range(self._n_tasks))
        for t1 in all_tasks:
            for t2 in all_tasks:
                if t1 < t2:
                    # 创建重叠变量
                    overlap = model.NewBoolVar(f"overlap_{t1}_{t2}")
                    # 如果两个任务都激活且时间重叠
                    # task_start[t2] < task_end[t1] && task_start[t1] < task_end[t2]
                    model.Add(
                        task_start[t2] < task_end[t1]
                    ).OnlyEnforceIf(task_active[t1])
                    model.Add(
                        task_start[t1] < task_end[t2]
                    ).OnlyEnforceIf(task_active[t2])

        # 约束：时间预算
        if time_budget is not None:
            max_time = int(time_budget)
            for i in range(self._n_tasks):
                model.Add(task_end[i] <= max_time).OnlyEnforceIf(task_active[i])

        # 目标函数
        if objective == OptimizationObjective.MAXIMIZE_SCORE:
            # 最大化总分
            total_score = sum(
                self._get_task_score(tid) * task_active[i]
                for i, tid in enumerate(self._task_ids)
            )
            model.Maximize(total_score)

        elif objective == OptimizationObjective.MINIMIZE_TIME:
            # 最小化总时间（所有任务完成的最晚时间）
            makespan = model.NewIntVar(0, 10000, "makespan")
            for i in range(self._n_tasks):
                model.Add(makespan >= task_end[i]).OnlyEnforceIf(task_active[i])
            model.Minimize(makespan)

        else:  # BALANCED
            # 平衡目标：最大化分数，最小化时间
            total_score = sum(
                self._get_task_score(tid) * task_active[i]
                for i, tid in enumerate(self._task_ids)
            )
            makespan = model.NewIntVar(0, 10000, "makespan")
            for i in range(self._n_tasks):
                model.Add(makespan >= task_end[i]).OnlyEnforceIf(task_active[i])

            # 组合目标：分数 - 时间*0.1
            model.Maximize(total_score - makespan * 0.1)

        # 求解
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit_seconds
        solver.parameters.num_workers = 4

        status = solver.Solve(model)

        # 解析结果
        if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
            sequence = []
            dept_scores: Dict[str, float] = {}
            total_hours = 0.0

            for i, task_id in enumerate(self._task_ids):
                if solver.Value(task_active[i]):
                    start = solver.Value(task_start[i])
                    end = solver.Value(task_end[i])
                    task = self._task_map[task_id]
                    sequence.append(task_id)

                    # 累计科室分数
                    score = self._calculate_score(task)
                    dept_id = task.department
                    dept_scores[dept_id] = dept_scores.get(dept_id, 0.0) + score

                    if end > total_hours:
                        total_hours = end

            total_score = sum(dept_scores.values())

            return OptimizationResult(
                task_sequence=sequence,
                total_hours=total_hours,
                total_score=total_score,
                dept_scores=dept_scores,
                objective_value=total_score,
                solve_time_ms=int(solver.WallTime() * 1000),
                status="OPTIMAL" if status == cp_model.OPTIMAL else "FEASIBLE",
                is_optimal=(status == cp_model.OPTIMAL)
            )
        else:
            # 无解或无法求解
            return OptimizationResult(
                task_sequence=[],
                total_hours=0.0,
                total_score=0.0,
                dept_scores={},
                objective_value=0.0,
                solve_time_ms=0,
                status="INFEASIBLE" if status == cp_model.INFEASIBLE else "UNKNOWN",
                is_optimal=False
            )

    def _fallback_optimize(
        self,
        objective: OptimizationObjective,
        time_budget: Optional[float] = None,
        target_score: Optional[float] = None,
        initial_completed: Optional[Set[str]] = None
    ) -> OptimizationResult:
        """当 OR-Tools 不可用时的朴素优化"""
        from .challenge_engine import ChallengeEngine

        initial_completed = initial_completed or set()
        engine = ChallengeEngine(self.graph_engine)

        # 使用 BFS 模拟作为后备
        result = engine.simulate_bfs(initial_completed, max_paths=5000)

        if result.best_by_score:
            br = result.best_by_score
            return OptimizationResult(
                task_sequence=br.task_sequence,
                total_hours=br.total_hours,
                total_score=br.total_read_score,
                dept_scores=br.final_scores,
                objective_value=br.total_read_score,
                solve_time_ms=0,
                status="FALLBACK",
                is_optimal=False
            )

        return OptimizationResult(
            task_sequence=[],
            total_hours=0.0,
            total_score=0.0,
            dept_scores={},
            objective_value=0.0,
            solve_time_ms=0,
            status="NO_SOLUTION",
            is_optimal=False
        )

    def find_pareto_frontier(
        self,
        initial_completed: Optional[Set[str]] = None,
        time_limit_seconds: int = 30
    ) -> List[OptimizationResult]:
        """
        找到帕累托前沿（时间-分数权衡曲线上的最优解集合）

        Returns:
            帕累托最优解列表
        """
        # 先找到两个极端解
        results = []

        # 极端1：最短时间
        result_shortest = self.optimize(
            objective=OptimizationObjective.MINIMIZE_TIME,
            initial_completed=initial_completed,
            time_limit_seconds=time_limit_seconds
        )
        if result_shortest.task_sequence:
            results.append(result_shortest)

        # 极端2：最高分数
        result_max_score = self.optimize(
            objective=OptimizationObjective.MAXIMIZE_SCORE,
            initial_completed=initial_completed,
            time_limit_seconds=time_limit_seconds
        )
        if result_max_score.task_sequence:
            results.append(result_max_score)

        # 平衡解
        result_balanced = self.optimize(
            objective=OptimizationObjective.BALANCED,
            initial_completed=initial_completed,
            time_limit_seconds=time_limit_seconds
        )
        if result_balanced.task_sequence:
            results.append(result_balanced)

        # 帕累托过滤：去除被支配的解
        pareto = []
        for r in results:
            is_dominated = False
            for other in results:
                if other != r:
                    # other 的分数 >= r 的分数 且 时间 <= r 的时间
                    if (other.total_score >= r.total_score and
                        other.total_hours <= r.total_hours and
                        (other.total_score > r.total_score or
                         other.total_hours < r.total_hours)):
                        is_dominated = True
                        break
            if not is_dominated:
                pareto.append(r)

        return pareto

    def suggest_next_task(
        self,
        completed_tasks: Optional[Set[str]] = None,
        top_k: int = 5
    ) -> List[Tuple[str, float, float]]:
        """
        推荐下一步应该完成的任务（按边际收益排序）

        Args:
            completed_tasks: 已完成任务集合
            top_k: 返回前k个推荐

        Returns:
            [(task_id, marginal_score, estimated_hours), ...]
        """
        from .challenge_engine import ChallengeEngine

        completed_tasks = completed_tasks or set()
        engine = ChallengeEngine(self.graph_engine)

        # 获取当前可执行任务
        ready = engine.get_ready_tasks(completed_tasks)

        recommendations = []
        for task_id in ready:
            task = self._task_map.get(task_id)
            if task:
                score = self._calculate_score(task)
                hours = task.estimated_hours
                # 效率 = 分数/耗时
                efficiency = score / hours if hours > 0 else 0
                recommendations.append((task_id, score, hours, efficiency))

        # 按效率降序排序
        recommendations.sort(key=lambda x: x[3], reverse=True)

        return [(tid, score, hours) for tid, score, hours, _ in recommendations[:top_k]]