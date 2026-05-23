# InspectionGame - 评审准备进度闯关系统

## 项目背景

等级评审（又称医院等级评审）是医院规范化管理的核心考核机制，涉及医务、护理、院感、信息、后勤等数十个科室，准备材料纷繁复杂，任务依赖关系盘根错节。传统方式靠 Excel 表格 + 人工追踪，效率低、易遗漏、进度不透明。

InspectionGame 将评审准备过程设计为「任务关卡树」，科室/部门解锁准备任务积累 Readiness Score，系统预测最优准备路径，输出进度看板与邻科对比，让评审准备工作变得清晰、可量化、可优化。

## 核心功能

- **任务关卡树**：将评审准备任务建模为有向无环图（DAG），任务节点包含状态（locked/unlocked/in_progress/completed）
- **Readiness Score**：完成任务的难度加权求和，作为科室/部门准备就绪度的量化指标
- **路径优化引擎**：基于 OR-Tools CP-SAT 在资源约束下找最优闯关路径
- **邻科对比**：横向对比各科室准备进度，生成差距分析报告
- **双轨输出**：Rich CLI 彩色进度看板 + HTML 交互式看板

## 技术架构

```
inspection-game/
├── src/
│   ├── models.py          # 任务、科室、依赖关系数据模型
│   ├── graph_engine.py    # 任务依赖图引擎（DAG、拓扑排序、关键路径）
│   ├── challenge_engine.py # 闯关模拟引擎（BFS 路径遍历）
│   ├── path_optimizer.py   # 路径优化引擎（OR-Tools CP-SAT）
│   ├── department_tracker.py # 科室进度追踪器
│   ├── cli_reporter.py     # Rich CLI 报告生成器
│   ├── html_reporter.py    # HTML 看板生成器
│   └── main.py             # CLI 入口（Click）
├── data/
│   └── sample_tasks.json   # 示例任务数据
└── templates/
    └── report_template.html # HTML 看板模板
```

## 安装

```bash
pip install -r requirements.txt
```

## 使用方法

### 初始化项目

```bash
python -m inspection_game.main --init
```

### 查看状态

```bash
python -m inspection_game.main --status
```

### 优化路径

```bash
python -m inspection_game.main --optimize
```

### 生成报告

```bash
python -m inspection_game.main --report
```

### 生成 HTML 看板

```bash
python -m inspection_game.main --html
```

## 示例输出

```
🏥 评审准备进度闯关系统

科室: 医务科
Readiness Score: 450/1000 (45%)
████████░░░░░░░░░░░░░░ 45%

关键路径任务:
→ 医务科: 制度修订 (3h)
  → 科室自评 (5h)
    → 提交评审材料 (2h)

邻科对比:
  医务科  ████████░░ 45%
  护理部  ██████░░░░ 38%
  院感科  █████████░ 52%
```

## 依赖

- Python 3.10+
- OR-Tools (CP-SAT 求解器)
- Rich (终端彩色输出)
- PyYAML (配置文件)
- Click (命令行框架)
- NetworkX (图引擎)

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |