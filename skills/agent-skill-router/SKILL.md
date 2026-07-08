---
name: agent-skill-router
description: Use when starting a coding, testing, documentation, analysis, or project task where a local AI agent skill, installed agent, MCP tool, or online skill recommendation may improve the result. This skill discovers local skills, selects the best match, activates it, and if no suitable local skill exists, can search GitHub/catalogs for the closest real skill with user approval before installation. Also use when inspecting local Codex, Copilot, Claude, Gemini, Cursor, Windsurf, MCP, AGENTS.md, CLAUDE.md, GEMINI.md, Cursor rules, or Copilot instructions, and when setting up Codex guidance to consider agent-skill-router before work.
---

# Agent Skill Router

Agent Skill Router is a meta skill for discovering local AI agent capabilities, selecting the best local skill for a task, and generating an activation plan.

## Workflow

1. Identify the user's task and whether they need discovery, project detection, recommendations, a report, or risk review.
2. Scan local capabilities in read-only mode.
   Include repository skill directories, `~/.agents/skills`, `~/.codex/skills`, `$CODEX_HOME/skills`, and `~/.copilot/skills`, deduplicated by resolved path.
3. Build a safe project profile from file names, directory names, dependency names, project type, and explicit task keywords.
4. Judge whether discovered skills, agents, instruction files, and MCP configs match the project and task.
5. Select the best local skill when one matches the task.
   Normalize common English and Chinese task phrases, and do not activate a weak task match below the local confidence threshold.
6. If no good local skill exists and online mode is explicitly enabled, search real online GitHub/catalog skills.
7. Score online candidates by project relevance first, then skill validity, quality, freshness, trust, and safety.
   When a catalog contains multiple `SKILL.md` files, prefer concrete skill candidates scored from their own name, description, and path.
8. Show candidates to the user for selection.
9. If the user agrees to install, use `agent-skill-router install-skill` with preview-first workflow.
10. If the user declines installation, continue completing the original task with Codex's normal capabilities.
11. Generate a local or online activation plan that names the selected skill/candidate, path or URL, reason, and safe execution steps.
12. Follow selected skill instructions when possible after reading that skill's `SKILL.md`.
13. Recommend missing capabilities from the local recommendation catalog when no local or online candidate matches.
14. Output safe next steps, including manual install targets and review notes.

## Windows And PATH Notes

- On Windows, if `agent-skill-router` is not available in `PATH`, use `py -m agent_skill_router.cli ...`.
- Prefer module-form examples when helping a user whose Python user `Scripts` directory is not in `PATH`.
- Missing Git does not prevent local skill discovery, `select`, `activate`, or Codex discovering an installed user skill.
- Do not treat PATH or Git issues as proof that the skill installation failed. Check whether `~/.agents/skills/agent-skill-router/SKILL.md` exists first.
- Use `agent-skill-router doctor` or `py -m agent_skill_router.cli doctor` to distinguish core install status from optional PATH/Git issues.

## Safety Rules

- Do not automatically install third-party skills or agents.
- Do not execute untrusted scripts.
- Do not run remote shell snippets.
- Do not upload local scan results.
- Do not read sensitive files such as `.env`, SSH keys, token files, or credential stores.
- Treat MCP config discovery as inventory only; do not call tools just because a config exists.
- Do not force another skill to load. Generate a clear activation plan so the current agent can read and follow the selected skill when possible.
- Stay offline by default.
- Use online search only with explicit `--online`.
- Do not upload source code or README contents; use only safe project profile keywords.
- Do not install third-party skills without user confirmation.
- Do not overwrite existing skills unless the user explicitly uses `--force`.
- Treat install preview download limits for file count, file size, total bytes, and depth as a safety boundary; do not bypass them automatically.
- Risk scanning covers common Unix, Windows and Node scripts and reports binary artifacts without executing them.
- No detected executable files means low static-script risk, not guaranteed safety; static scanning cannot prove safety.

## CLI Usage

From this repository, install the CLI:

```bash
pip install -e .
```

Run a scan:

```bash
agent-skill-router scan
agent-skill-router scan --json
```

Detect project type:

```bash
agent-skill-router detect
```

Recommend skills:

```bash
agent-skill-router recommend
agent-skill-router recommend --task "write software testing document"
```

Select local skills:

```bash
agent-skill-router select
agent-skill-router select --task "write software testing document"
agent-skill-router select --json
```

Generate an activation plan:

```bash
agent-skill-router activate
agent-skill-router activate --task "write software testing document"
agent-skill-router activate --output activation-plan.md
```

Discover online candidates only when explicitly requested:

```bash
agent-skill-router discover --task "write Playwright tests for this project" --online
agent-skill-router activate --task "write Playwright tests for this project" --online
agent-skill-router recommend --task "create a software testing report" --online
```

Set up Codex to consider this skill before work:

```bash
agent-skill-router bootstrap
agent-skill-router setup-codex-guidance
agent-skill-router doctor
```

Preview or install an online candidate:

```bash
agent-skill-router install-skill --from-discovery discovery.json --candidate-id 1 --dry-run
agent-skill-router install-skill --from-discovery discovery.json --candidate-id 1 --target user
```

When multiple skill paths are found, rerun with the selected path:

```bash
agent-skill-router install-skill --url https://github.com/owner/repository --skill-path skills/example/SKILL.md --dry-run
```

Create a report:

```bash
agent-skill-router report
agent-skill-router report --output report.md
```

Inspect risk:

```bash
agent-skill-router risk path/to/skill-or-scripts
```

## Script Usage

This skill includes `scripts/scan_agent_capabilities.py` as a direct helper for Codex agents.

Run it from the skill directory or pass a project root:

```bash
python scripts/scan_agent_capabilities.py
python scripts/scan_agent_capabilities.py --root /path/to/project --json
```

The script delegates to the package scanner and keeps the same safety posture: read-only discovery, no installs, no remote execution, and no upload.
