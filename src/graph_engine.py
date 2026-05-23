"""任务依赖图引擎 - 基于 NetworkX 构建有向无环图（DAG）"""
import networkx as nx
from typing import List, Dict, Set, Optional, Tuple

# 处理相对导入和绝对导入
try:
    from .models import Task, TaskGraphData, TaskStatus
except ImportError:
    from models import Task, TaskGraphData, TaskStatus


class TaskGraph:
    """任务依赖图引擎"""

    def __init__(self, graph_data: Optional[TaskGraphData] = None):
        self.graph = nx.DiGraph()
        self._task_map: Dict[str, Task] = {}
        if graph_data:
            self.build_graph(graph_data)

    def build_graph(self, graph_data: TaskGraphData) -> None:
        """从 TaskGraphData 构建 NetworkX 有向图"""
        self._task_map = {task.id: task for task in graph_data.tasks.values()}

        # 添加节点
        for task_id, task in graph_data.tasks.items():
            self.graph.add_node(
                task_id,
                task=task,
                department=task.department,
                difficulty=task.difficulty,
                estimated_hours=task.estimated_hours,
                status=task.status
            )

        # 添加边（依赖关系：source -> target 表示 source 是 target 的前置）
        for dep in graph_data.dependencies:
            self.graph.add_edge(
                dep.source_task_id,
                dep.target_task_id,
                type="prerequisite"
            )

    def add_task(self, task: Task) -> None:
        """添加任务节点"""
        if task.id in self._task_map:
            raise ValueError(f"Task {task.id} already exists")
        self._task_map[task.id] = task
        self.graph.add_node(
            task.id,
            task=task,
            department=task.department,
            difficulty=task.difficulty,
            estimated_hours=task.estimated_hours,
            status=task.status
        )

    def add_dependency(self, source_id: str, target_id: str) -> None:
        """添加依赖边"""
        if source_id not in self._task_map:
            raise ValueError(f"Source task {source_id} not found")
        if target_id not in self._task_map:
            raise ValueError(f"Target task {target_id} not found")
        self.graph.add_edge(source_id, target_id, type="prerequisite")

    def topological_sort(self) -> List[str]:
        """
        拓扑排序（Kahn算法）
        返回任务ID列表，按依赖顺序排列
        """
        if not self.has_cycle():
            return list(nx.topological_sort(self.graph))
        return []

    def detect_cycles(self) -> List[List[str]]:
        """
        检测环（循环依赖）
        返回所有环的列表，每个环是一个任务ID列表
        """
        try:
            cycles = list(nx.simple_cycles(self.graph))
            return cycles
        except Exception:
            return []

    def has_cycle(self) -> bool:
        """检查是否存在循环依赖"""
        return not nx.is_directed_acyclic_graph(self.graph)

    def get_critical_path(self) -> List[str]:
        """
        计算关键路径（最长依赖链）
        关键路径是从起点到终点的最长路径
        返回任务ID列表
        """
        if self.has_cycle():
            return []

        # 计算每个节点的最长路径
        longest_paths = {}
        topo_order = self.topological_sort()

        # 初始化：没有前置节点的任务路径长度为0
        for node in topo_order:
            predecessors = list(self.graph.predecessors(node))
            if not predecessors:
                longest_paths[node] = [node]
            else:
                max_path = []
                for pred in predecessors:
                    pred_path = longest_paths.get(pred, [])
                    if len(pred_path) > len(max_path):
                        max_path = pred_path
                longest_paths[node] = max_path + [node]

        # 找到最长路径
        if not longest_paths:
            return []

        critical_path = max(longest_paths.values(), key=len)
        return critical_path

    def get_critical_path_hours(self) -> float:
        """计算关键路径的总工时"""
        critical_path = self.get_critical_path()
        total_hours = 0.0
        for task_id in critical_path:
            if task_id in self._task_map:
                total_hours += self._task_map[task_id].estimated_hours
        return total_hours

    def is_reachable(self, source_id: str, target_id: str) -> bool:
        """检查从 source 能否到达 target"""
        if source_id not in self._task_map or target_id not in self._task_map:
            return False
        if self.has_cycle():
            return False
        try:
            return nx.has_path(self.graph, source_id, target_id)
        except Exception:
            return False

    def get_reachable_tasks(self, task_id: str) -> Set[str]:
        """获取从指定任务可到达的所有任务"""
        if task_id not in self._task_map:
            return set()
        try:
            return set(nx.descendants(self.graph, task_id))
        except Exception:
            return set()

    def get_dependent_tasks(self, task_id: str) -> Set[str]:
        """获取依赖指定任务的所有任务（即前置为该任务的任务）"""
        if task_id not in self._task_map:
            return set()
        try:
            return set(nx.ancestors(self.graph, task_id))
        except Exception:
            return set()

    def get_prerequisites(self, task_id: str) -> List[str]:
        """获取任务的前置任务列表"""
        if task_id not in self._task_map:
            return []
        return list(self.graph.predecessors(task_id))

    def get_dependents(self, task_id: str) -> List[str]:
        """获取任务的后续任务列表"""
        if task_id not in self._task_map:
            return []
        return list(self.graph.successors(task_id))

    def get_entry_tasks(self) -> List[str]:
        """获取入口任务（没有前置的任务）"""
        entry_tasks = []
        for node in self.graph.nodes():
            if not list(self.graph.predecessors(node)):
                entry_tasks.append(node)
        return entry_tasks

    def get_exit_tasks(self) -> List[str]:
        """获取出口任务（没有后续的任务）"""
        exit_tasks = []
        for node in self.graph.nodes():
            if not list(self.graph.successors(node)):
                exit_tasks.append(node)
        return exit_tasks

    def get_ready_tasks(self, completed_tasks: Set[str]) -> List[str]:
        """
        获取当前可执行的任务（前置任务全部完成但尚未执行）
        """
        ready = []
        for node in self.graph.nodes():
            task = self._task_map.get(node)
            if task is None:
                continue
            if task.status in (TaskStatus.COMPLETED, TaskStatus.IN_PROGRESS):
                continue

            # 检查所有前置任务是否已完成
            prerequisites = self.get_prerequisites(node)
            if all(p in completed_tasks for p in prerequisites):
                ready.append(node)
        return ready

    def get_task_depth(self, task_id: str) -> int:
        """获取任务的深度（从入口任务到该任务的最长路径长度）"""
        if task_id not in self._task_map:
            return -1

        depths = {}
        topo_order = self.topological_sort()

        for node in topo_order:
            preds = list(self.graph.predecessors(node))
            if not preds:
                depths[node] = 0
            else:
                depths[node] = max(depths.get(p, 0) for p in preds) + 1

        return depths.get(task_id, -1)

    def get_all_paths(self, source_id: str, target_id: str) -> List[List[str]]:
        """获取从 source 到 target 的所有路径（用于分析）"""
        if not self.is_reachable(source_id, target_id):
            return []
        try:
            return list(nx.all_simple_paths(self.graph, source_id, target_id))
        except Exception:
            return []

    def get_statistics(self) -> Dict:
        """获取图的统计信息"""
        return {
            "total_tasks": self.graph.number_of_nodes(),
            "total_dependencies": self.graph.number_of_edges(),
            "has_cycle": self.has_cycle(),
            "entry_tasks": len(self.get_entry_tasks()),
            "exit_tasks": len(self.get_exit_tasks()),
            "critical_path_length": len(self.get_critical_path()),
            "critical_path_hours": self.get_critical_path_hours()
        }