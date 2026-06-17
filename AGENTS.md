# AGENTS.md

## Project Goal

`agent-skill-router` is a Python CLI plus Codex Skill that discovers local AI agent capabilities and recommends missing skills or agents safely.

## Directory Guide

- `src/agent_skill_router/`: Python package.
- `src/agent_skill_router/scanner.py`: Read-only local capability scanner.
- `src/agent_skill_router/detector.py`: Project type detection.
- `src/agent_skill_router/recommender.py`: Local catalog recommendation logic.
- `src/agent_skill_router/risk.py`: Script and skill risk checks.
- `src/agent_skill_router/data/recommendation_catalog.yaml`: Offline recommendation catalog.
- `skills/agent-skill-router/`: Codex Skill distribution.
- `tests/`: pytest coverage for core behavior.

## Development Commands

```bash
pip install -e ".[dev]"
agent-skill-router scan
agent-skill-router detect
agent-skill-router recommend --task "write tests"
agent-skill-router report
pytest
```

## Safety Principles

- Keep scans read-only.
- Do not automatically install third-party skills or agents.
- Do not execute remote scripts.
- Do not upload local scan results.
- Do not read sensitive files such as `.env`, SSH keys, token files, or credential stores.
- Treat MCP configs as inventory only.

## Maintenance Rules

- Run `pytest` after every behavior change.
- Keep JSON output machine-readable and stable.
- Prefer standard library code unless a dependency clearly earns its cost.
- Keep recommendation logic offline by default.
- If future online search is added, gate it behind an explicit `--online` flag.

