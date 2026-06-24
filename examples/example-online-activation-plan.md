# Online Skill Discovery Activation Plan

No high-confidence local skill was found for this project.

## Current project profile

- Project type: python-package
- Languages: python
- Frameworks: none
- Test tools: pytest
- Task: create a software testing report

## Recommended online skills closest to this project

### 1. acme/pytest-skill
- URL: https://github.com/acme/pytest-skill
- Final score: 0.84
- Why closest:
  - matched language: python
  - matched tool: pytest
  - matched task keyword: testing
  - repository contains SKILL.md
- Safety note: Inspect SKILL.md and scripts before installing. Do not run remote install scripts automatically.

## Recommended next actions

1. Install candidate 1:
   `agent-skill-router install-skill --url https://github.com/acme/pytest-skill --target user`
2. Preview candidate 1:
   `agent-skill-router install-skill --url https://github.com/acme/pytest-skill --dry-run`
3. Decline installation:
   Continue with Codex's normal capabilities for the original task.

## Safe installation workflow

1. Open the repository.
2. Inspect `SKILL.md`.
3. Check whether scripts exist.
4. Do not run install scripts automatically.
5. Preview the selected skill with `agent-skill-router install-skill --url <github-url> --dry-run`.
6. Review the static risk result and downloaded file list.
7. Install only after explicit confirmation.
8. Restart Codex and run:
   `agent-skill-router activate --task "create a software testing report"`
9. Let Codex read and follow the installed skill's `SKILL.md`.

## Important limitation

agent-skill-router does not force Codex to internally invoke another skill. It discovers, selects, and generates an activation plan so the current agent can read and follow the best matching skill safely.
