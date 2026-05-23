# InspectionGame - Review Preparation Progress Challenge System

## Project Background

Hospital grade review (also known as hospital grade assessment) is the core assessment mechanism for standardized hospital management, involving dozens of departments such as medical affairs, nursing, infection control, information technology, and logistics. Traditional methods relying on Excel spreadsheets and manual tracking are inefficient, prone to omissions, and lack transparent progress visibility.

InspectionGame transforms the review preparation process into a "task checkpoint tree", where departments/units unlock preparation tasks to accumulate Readiness Scores. The system predicts the optimal preparation path, outputs a progress dashboard, and enables cross-department comparison, making review preparation clear, quantifiable, and optimizable.

## Core Features

- **Task Checkpoint Tree**: Models review preparation tasks as a Directed Acyclic Graph (DAG), with task nodes containing states (locked/unlocked/in_progress/completed)
- **Readiness Score**: Weighted sum of completed task difficulty, serving as a quantitative indicator of department preparation readiness
- **Path Optimization Engine**: Uses OR-Tools CP-SAT to find optimal challenge paths under resource constraints
- **Cross-Department Comparison**: Horizontally compares preparation progress across departments and generates gap analysis reports
- **Dual Output**: Rich CLI colored progress dashboard + HTML interactive dashboard

## Technical Architecture

```
inspection-game/
├── src/
│   ├── models.py          # Task, department, dependency data models
│   ├── graph_engine.py    # Task dependency graph engine (DAG, topological sort, critical path)
│   ├── challenge_engine.py # Challenge simulation engine (BFS path traversal)
│   ├── path_optimizer.py   # Path optimization engine (OR-Tools CP-SAT)
│   ├── department_tracker.py # Department progress tracker
│   ├── cli_reporter.py     # Rich CLI report generator
│   ├── html_reporter.py    # HTML dashboard generator
│   └── main.py             # CLI entry point (Click)
├── data/
│   └── sample_tasks.json   # Sample task data
└── templates/
    └── report_template.html # HTML dashboard template
```

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Initialize Project

```bash
python -m inspection_game.main --init
```

### View Status

```bash
python -m inspection_game.main --status
```

### Optimize Path

```bash
python -m inspection_game.main --optimize
```

### Generate Report

```bash
python -m inspection_game.main --report
```

### Generate HTML Dashboard

```bash
python -m inspection_game.main --html
```

## Example Output

```
🏥 Review Preparation Progress Challenge System

Department: Medical Affairs
Readiness Score: 450/1000 (45%)
████████░░░░░░░░░░░░░ 45%

Critical Path Tasks:
→ Medical Affairs: Policy Revision (3h)
  → Department Self-Assessment (5h)
    → Submit Review Materials (2h)

Cross-Department Comparison:
  Medical Affairs  ████████░░ 45%
  Nursing Dept    ██████░░░░ 38%
  Infection Ctrl  █████████░ 52%
```

## Dependencies

- Python 3.10+
- OR-Tools (CP-SAT solver)
- Rich (terminal colored output)
- PyYAML (configuration files)
- Click (command-line framework)
- NetworkX (graph engine)

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
