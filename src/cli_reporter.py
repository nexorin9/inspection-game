"""Rich CLI 报告生成器 - 使用 Rich 库生成彩色进度看板"""
from typing import Dict, List, Optional, Set, Any
from datetime import datetime

try:
    from .models import Task, TaskStatus
    from .graph_engine import TaskGraph
    from .challenge_engine import ChallengeEngine
    from .department_tracker import DepartmentTracker
except ImportError:
    from models import Task, TaskStatus
    from graph_engine import TaskGraph
    from challenge_engine import ChallengeEngine
    from department_tracker import DepartmentTracker


class CLIReporter:
    """Rich CLI 报告生成器"""

    def __init__(
        self,
        graph_engine: TaskGraph,
        challenge_engine: Optional[ChallengeEngine] = None,
        department_tracker: Optional[DepartmentTracker] = None
    ):
        self.graph_engine = graph_engine
        self.challenge_engine = challenge_engine or ChallengeEngine(graph_engine)
        self.department_tracker = department_tracker or DepartmentTracker(graph_engine, self.challenge_engine)
        self._task_map = graph_engine._task_map

    def _get_status_color(self, status: TaskStatus) -> str:
        """获取状态对应的颜色"""
        color_map = {
            TaskStatus.LOCKED: "dim",
            TaskStatus.UNLOCKED: "cyan",
            TaskStatus.IN_PROGRESS: "yellow",
            TaskStatus.COMPLETED: "green"
        }
        return color_map.get(status, "white")

    def _get_status_icon(self, status: TaskStatus) -> str:
        """获取状态对应的图标"""
        icon_map = {
            TaskStatus.LOCKED: "🔒",
            TaskStatus.UNLOCKED: "⬜",
            TaskStatus.IN_PROGRESS: "🔶",
            TaskStatus.COMPLETED: "✅"
        }
        return icon_map.get(status, "⬜")

    def _get_difficulty_stars(self, difficulty: int) -> str:
        """获取难度星级"""
        return "★" * difficulty + "☆" * (5 - difficulty)

    def print_task_tree(
        self,
        completed_tasks: Optional[Set[str]] = None,
        show_details: bool = False
    ) -> None:
        """打印任务状态树状展示"""
        try:
            from rich.console import Console
            from rich.tree import Tree
            from rich.panel import Panel
        except ImportError:
            print("ERROR: Rich library not installed. Run: pip install rich")
            return

        console = Console()
        completed_tasks = completed_tasks or set()

        # 构建任务树
        tree = Tree("📋 任务清单", guide_style="dim")

        # 按科室组织任务
        dept_tasks: Dict[str, List[Task]] = {}
        for task_id, task in self._task_map.items():
            if task.department not in dept_tasks:
                dept_tasks[task.department] = []
            dept_tasks[task.department].append(task)

        for dept_id, tasks in sorted(dept_tasks.items()):
            # 科室分支
            dept_name = self.department_tracker.get_department_name(dept_id)
            dept_tree = tree.add(f"[bold]{dept_name}[/bold] ({len(tasks)}个任务)")

            # 排序：已完成 > 进行中 > 已解锁 > 已锁定
            def sort_key(t: Task):
                order = {TaskStatus.COMPLETED: 0, TaskStatus.IN_PROGRESS: 1, TaskStatus.UNLOCKED: 2, TaskStatus.LOCKED: 3}
                return order.get(t.status, 4)

            for task in sorted(tasks, key=sort_key):
                status = task.status
                if task.id in completed_tasks:
                    status = TaskStatus.COMPLETED

                color = self._get_status_color(status)
                icon = self._get_status_icon(status)

                if show_details:
                    info = f"{task.estimated_hours}h {self._get_difficulty_stars(task.difficulty)}"
                    task_line = f"{icon} [{color}]{task.name}[/{color}] [{color}]{info}[/{color}]"
                    if task.prerequisites:
                        task_line += f" [dim]| 前置: {len(task.prerequisites)}项[/dim]"
                else:
                    task_line = f"{icon} [{color}]{task.name}[/{color}]"

                dept_tree.add(task_line)

        console.print(tree)

    def print_progress_bar(
        self,
        current_score: float,
        total_score: float,
        label: str = "总体进度",
        width: int = 50
    ) -> None:
        """打印 ReadScore 进度条"""
        try:
            from rich.console import Console
            from rich.progress import Progress, BarColumn, TextColumn, MofNCompleteColumn
        except ImportError:
            print("ERROR: Rich library not installed. Run: pip install rich")
            return

        console = Console()
        percentage = (current_score / total_score * 100) if total_score > 0 else 0

        console.print(f"\n[bold]{label}[/bold]")
        console.print(f"[cyan]{current_score:.0f}[/cyan] / [cyan]{total_score:.0f}[/cyan] ({percentage:.1f}%)")

        # 简单ASCII进度条
        filled = int(width * percentage / 100)
        bar = "█" * filled + "░" * (width - filled)
        console.print(f"[green]{bar}[/green]")

    def print_department_comparison(
        self,
        completed_tasks: Optional[Set[str]] = None
    ) -> None:
        """打印科室对比表"""
        try:
            from rich.console import Console
            from rich.table import Table
        except ImportError:
            print("ERROR: Rich library not installed. Run: pip install rich")
            return

        console = Console()
        completed_tasks = completed_tasks or set()

        # 获取科室对比数据
        comparisons = self.department_tracker.compare_departments(completed_tasks)

        if not comparisons:
            console.print("[yellow]暂无科室数据[/yellow]")
            return

        # 创建表格
        table = Table(title="🏥 科室准备度对比", show_header=True, header_style="bold magenta")

        table.add_column("排名", style="cyan", justify="center")
        table.add_column("科室", style="white")
        table.add_column("进度", style="green", justify="right")
        table.add_column("差距", style="yellow", justify="right")
        table.add_column("状态", style="white")

        for comp in comparisons:
            # 状态标记
            if comp.readiness_percentage >= 80:
                status = "✅ 优秀"
            elif comp.readiness_percentage >= 60:
                status = "🔶 良好"
            elif comp.readiness_percentage >= 40:
                status = "🔴 需加强"
            else:
                status = "🚨 严重滞后"

            # 差距显示
            gap_text = ""
            if comp.compared_to_leader > 0:
                gap_text = f"落后 {comp.compared_to_leader:.1f}%"

            table.add_row(
                f"{comp.rank}",
                comp.department_name,
                f"{comp.readiness_percentage:.1f}%",
                gap_text if gap_text else "-",
                status
            )

        console.print(table)

        # 打印总体统计
        total = len(comparisons)
        avg = sum(c.readiness_percentage for c in comparisons) / total if total > 0 else 0
        leader = max(c.readiness_percentage for c in comparisons) if comparisons else 0
        console.print(f"\n[dim]平均进度: {avg:.1f}% | 最高进度: {leader:.1f}%[/dim]")

    def print_alerts(
        self,
        completed_tasks: Optional[Set[str]] = None
    ) -> None:
        """打印预警信息"""
        try:
            from rich.console import Console
            from rich.panel import Panel
        except ImportError:
            print("ERROR: Rich library not installed. Run: pip install rich")
            return

        console = Console()
        completed_tasks = completed_tasks or set()

        alerts = self.department_tracker.identify_lagging_departments(completed_tasks)

        if not alerts:
            console.print("[green]✅ 暂无预警信息[/green]")
            return

        # 按告警级别分组
        critical = [a for a in alerts if a.alert_level == "critical"]
        warning = [a for a in alerts if a.alert_level == "warning"]

        if critical:
            console.print("\n[bold red]🚨 严重告警[/bold red]")
            for alert in critical:
                console.print(f"  ❌ {alert.department_name}: {alert.message}")

        if warning:
            console.print("\n[bold yellow]⚠️ 警告[/bold yellow]")
            for alert in warning:
                console.print(f"  ⚠️ {alert.department_name}: {alert.message}")

    def print_next_best_tasks(
        self,
        completed_tasks: Optional[Set[str]] = None,
        top_n: int = 5
    ) -> None:
        """打印下一步最优任务推荐"""
        try:
            from rich.console import Console
            from rich.table import Table
        except ImportError:
            print("ERROR: Rich library not installed. Run: pip install rich")
            return

        console = Console()
        completed_tasks = completed_tasks or set()

        recommendations = self.challenge_engine.get_next_best_task(completed_tasks)

        if not recommendations:
            console.print("[yellow]暂无可执行任务[/yellow]")
            return

        table = Table(title=f"🎯 下一步最优任务 (Top {top_n})", show_header=True, header_style="bold cyan")
        table.add_column("任务", style="white")
        table.add_column("科室", style="blue")
        table.add_column("预计工时", style="yellow", justify="right")
        table.add_column("难度", style="red")
        table.add_column("评分", style="green", justify="right")

        for task_id, marginal_score in recommendations[:top_n]:
            task = self._task_map.get(task_id)
            if task:
                table.add_row(
                    task.name,
                    self.department_tracker.get_department_name(task.department),
                    f"{task.estimated_hours}h",
                    self._get_difficulty_stars(task.difficulty),
                    f"+{marginal_score:.0f}"
                )

        console.print(table)

    def print_critical_path(
        self,
        completed_tasks: Optional[Set[str]] = None
    ) -> None:
        """打印关键路径"""
        try:
            from rich.console import Console
            from rich.panel import Panel
        except ImportError:
            print("ERROR: Rich library not installed. Run: pip install rich")
            return

        console = Console()
        completed_tasks = completed_tasks or set()

        critical_path = self.graph_engine.get_critical_path()
        critical_hours = self.graph_engine.get_critical_path_hours()

        if not critical_path:
            console.print("[yellow]无法计算关键路径（可能存在循环依赖）[/yellow]")
            return

        # 过滤掉已完成的任务
        remaining_path = [t for t in critical_path if t not in completed_tasks]

        if not remaining_path:
            console.print("[green]✅ 关键路径任务已全部完成[/green]")
            return

        console.print(f"\n[bold red]🔴 关键路径[/bold red] (剩余 {len(remaining_path)} 项，预计 {critical_hours:.0f}h)")

        for i, task_id in enumerate(remaining_path, 1):
            task = self._task_map.get(task_id)
            if task:
                console.print(f"  {i}. [{task.department}] {task.name} ({task.estimated_hours}h)")

    def print_full_report(
        self,
        completed_tasks: Optional[Set[str]] = None,
        show_details: bool = False
    ) -> None:
        """打印完整报告"""
        try:
            from rich.console import Console
            from rich.panel import Panel
        except ImportError:
            print("ERROR: Rich library not installed. Run: pip install rich")
            return

        console = Console()
        completed_tasks = completed_tasks or set()

        # 标题
        console.print("\n[bold cyan]========================================[/bold cyan]")
        console.print("[bold cyan]   等级评审准备进度看板[/bold cyan]")
        console.print(f"[bold cyan]   生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/bold cyan]")
        console.print("[bold cyan]========================================[/bold cyan]")

        # 1. 任务树
        console.print("\n")
        self.print_task_tree(completed_tasks, show_details)

        # 2. 总体进度条
        total_score = sum(t.difficulty * 10 for t in self._task_map.values())
        current_score = sum(
            t.difficulty * 10 for t in self._task_map.values()
            if t.status == TaskStatus.COMPLETED or t.id in completed_tasks
        )
        self.print_progress_bar(current_score, total_score)

        # 3. 科室对比
        console.print("\n")
        self.print_department_comparison(completed_tasks)

        # 4. 预警信息
        console.print("\n")
        self.print_alerts(completed_tasks)

        # 5. 下一步最优任务
        console.print("\n")
        self.print_next_best_tasks(completed_tasks)

        # 6. 关键路径
        console.print("\n")
        self.print_critical_path(completed_tasks)

        console.print("\n[dim]========================================[/dim]\n")

    def print_simple_status(
        self,
        completed_tasks: Optional[Set[str]] = None
    ) -> None:
        """打印简洁状态（单行摘要）"""
        try:
            from rich.console import Console
        except ImportError:
            print("ERROR: Rich library not installed. Run: pip install rich")
            return

        console = Console()
        completed_tasks = completed_tasks or set()

        total = len(self._task_map)
        completed = len([t for t in self._task_map.values()
                        if t.status == TaskStatus.COMPLETED or t.id in completed_tasks])
        locked = len([t for t in self._task_map.values() if t.status == TaskStatus.LOCKED])

        percentage = (completed / total * 100) if total > 0 else 0

        console.print(
            f"[green]✅ {completed}/{total}[/green] "
            f"[yellow]🔶 {locked}[/yellow] "
            f"[cyan]进度: {percentage:.1f}%[/cyan]"
        )


def create_reporter(
    graph_engine: TaskGraph,
    challenge_engine: Optional[ChallengeEngine] = None,
    department_tracker: Optional[DepartmentTracker] = None
) -> CLIReporter:
    """创建 CLI Reporter 实例的工厂函数"""
    return CLIReporter(graph_engine, challenge_engine, department_tracker)