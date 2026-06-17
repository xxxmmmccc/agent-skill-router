# Agent Skill Router Activation Plan

- Task: create a software testing report
- Mode: selected

## Selected Skills

1. `software-testing`
   - Kind: skill
   - Path: `/workspace/demo/.agents/skills/software-testing/SKILL.md`
   - Score: 0.91
   - Why this skill was selected: Matched task and project context.
   - Matched terms: pytest, report, testing
   - Risk warning: low
   - Risk note: No high-risk patterns were found, but static scanning cannot prove safety.

## Execution Steps

1. Read the selected `SKILL.md` file before executing the task.
2. Follow the selected skill workflow when it is relevant to the user task.
3. Treat instruction files and MCP configs as context only, not as selected skills.
4. If scripts are present, run a static risk check first and do not execute untrusted scripts directly.
5. Complete the user's original task using the selected skill instructions.

## Safety Notes

- Do not install third-party skills automatically.
- Do not execute remote scripts.
- If a selected skill includes scripts, run agent-skill-router risk on the skill directory before executing anything.
