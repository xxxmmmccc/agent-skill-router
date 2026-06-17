<!-- agent-skill-router:start -->
## Agent Skill Router Guidance

Before starting a coding task, consider whether a local AI agent skill, agent instruction, MCP tool, or project-specific workflow could improve the result.

When a task may benefit from a reusable workflow, use `agent-skill-router` to:
1. scan local skills and agents;
2. select the best local skill for the current project and task;
3. activate the selected skill by reading and following its `SKILL.md`;
4. if no local skill is suitable and the user explicitly allows online discovery, search GitHub or skill catalogs for the closest real skill;
5. ask for user confirmation before installing any third-party skill;
6. if the user declines installation, continue completing the original task using Codex's normal capabilities.

Never install or run third-party skill scripts without explicit user approval.
Never upload source code or sensitive files for online discovery.
<!-- agent-skill-router:end -->

