# Agent Skill Router Report

- Project root: `/workspace/demo`
- Project type: `python-package`

## Discovered Skills

- `software-testing-skill` at `/workspace/demo/.agents/skills/software-testing-skill/SKILL.md`

## Agent Instruction Files

- `agents` at `/workspace/demo/AGENTS.md`

## MCP Configs

- None found.

## Missing Capabilities And Recommendations

- `software-testing-skill` (software-testing, already installed, confidence 0.95)
  - Best for: Test strategy, pytest, unit and integration coverage
  - Why: Helps agents design and run tests before claiming work is complete.
  - Matched reason: Matched requested task to software-testing.
  - Missing capability: No missing capability; related skill is already installed.
  - Beginner friendly: true
  - Install target: `.agents/skills/`
  - Safety: Already installed; no install needed. Inspect generated test commands before running them.

## Risk Reminders

- Default behavior is read-only.
- No third-party skill is installed automatically.
- No remote script is executed.
- No local scan results are uploaded.
- Risk checks are static scans and cannot prove absolute safety.

## Next Steps

- Review existing instruction files before adding new ones.
- Inspect any recommended skill scripts before installation.
- Run `agent-skill-router risk <path>` before trusting a skill directory.

