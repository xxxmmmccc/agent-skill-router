# agent-skill-router

A meta-skill that helps AI agents discover what skills they already have — and what skills they should install next.

一个帮助 AI Agent 发现本机已有能力，并在能力不足时推荐最合适 Skill / Agent 的元技能。

## What It Is

`agent-skill-router` acts as a local-first skill dispatcher for Codex and other AI coding agents. It discovers, selects, activates, and safely installs user-approved skills without running third-party scripts.

It scans project and user-level skill directories, instruction files, MCP configs, and project markers; selects the best local skill for the current task; and generates an activation plan that Codex can follow in the current session.

It is designed for developers who ask:

- Do I already have a skill or agent for this project?
- Which skill fits this repository?
- Are my `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, Cursor rules, Copilot instructions, or MCP configs present?
- Which local skill should Codex use for this task?
- What should Codex do when there are zero local skills?
- What should Codex do when there are many local skills?

## What It Is Not

- It is not an auto-installer.
- It does not run remote scripts.
- It does not upload local scan results.
- It does not read secrets such as `.env`, SSH keys, tokens, or credential stores.
- It does not access GitHub or any network unless the user explicitly passes `--online`.

## Install As A CLI

From a local checkout:

```bash
pip install -e .
```

For development:

```bash
pip install -e ".[dev]"
pytest
```

On Windows, if `python` points to the Microsoft Store shim, use:

```powershell
py -m pip install -e ".[dev]"
py -m pytest
```

If `agent-skill-router.exe` is not on `PATH`, either add the Python `Scripts` directory to `PATH` or run the module form:

```powershell
py -m agent_skill_router.cli scan
py -m agent_skill_router.cli recommend --task "write tests"
```

`doctor` reports the detected Python `Scripts` directory and a PowerShell command you can copy if you choose to add it to your user `PATH`. The tool never edits `PATH` automatically.

The scanner checks repository-level skill directories plus user-level `~/.agents/skills`, `~/.codex/skills`, `$CODEX_HOME/skills`, and `~/.copilot/skills`. Duplicate paths are reported once.

## Git Is Optional

Git is not required for local skill discovery or activation. If Git is not installed or not in `PATH`, these commands still work:

```powershell
py -m agent_skill_router.cli scan
py -m agent_skill_router.cli select --task "write a software testing report"
py -m agent_skill_router.cli activate --task "write a software testing report"
```

Missing Git only affects GitHub publishing, `git clone`, and git-based install flows. It does not affect Codex discovering a user skill installed at `~/.agents/skills/agent-skill-router/`.

## Install As A Codex Skill

Copy or symlink the skill directory into your Codex skills location:

```text
skills/agent-skill-router/
```

The skill includes:

- `SKILL.md`
- `scripts/scan_agent_capabilities.py`
- `references/skill-locations.md`
- `references/recommendation-rubric.md`
- `references/safety-policy.md`

The helper script can be called directly:

```bash
python skills/agent-skill-router/scripts/scan_agent_capabilities.py --root . --json
```

## How To Make Codex Consider It Automatically

Codex decides when to invoke skills based on installed skill metadata and task context. This tool cannot force Codex's runtime to always invoke another skill.

To make Codex consistently consider agent-skill-router before starting work, install the skill and write global guidance:

```bash
agent-skill-router bootstrap
agent-skill-router setup-codex-guidance
agent-skill-router doctor
```

Then restart Codex. The guidance is written to `~/.codex/AGENTS.md` inside a managed marker section, preserving your existing content.

On Windows, use the module form if the executable is not in `PATH`:

```powershell
py -m agent_skill_router.cli bootstrap
py -m agent_skill_router.cli setup-codex-guidance
py -m agent_skill_router.cli doctor
```

### Windows Quick Verification

```powershell
py -m agent_skill_router.cli doctor
py -m agent_skill_router.cli setup-codex-guidance
py -m agent_skill_router.cli scan
py -m agent_skill_router.cli select --task "write a software testing report"
py -m agent_skill_router.cli activate --task "write a software testing report"
```

Restart Codex after `setup-codex-guidance`.

Installation is healthy when:

- `doctor` reports `User skill installed: yes`.
- `doctor` reports `Codex guidance installed: yes`, or you intentionally skipped global guidance.
- `scan`, `select`, and `activate` produce normal output.

## CLI Usage

Scan local capabilities:

```bash
agent-skill-router scan
agent-skill-router scan --json
```

Detect project type:

```bash
agent-skill-router detect
agent-skill-router detect --json
```

Recommend skills:

```bash
agent-skill-router recommend
agent-skill-router recommend --task "write software testing document"
agent-skill-router recommend --json
```

Select the best local skills:

```bash
agent-skill-router select
agent-skill-router select --task "create a software testing report"
agent-skill-router select --json
```

Generate a Markdown activation plan:

```bash
agent-skill-router activate
agent-skill-router activate --task "create a software testing report"
agent-skill-router activate --json
agent-skill-router activate --output activation-plan.md
```

Discover project-aware online candidates:

```bash
agent-skill-router discover --task "write Playwright tests for this project" --online
agent-skill-router discover --task "create a software testing report" --online
agent-skill-router discover --task "create a software testing report" --online --json
agent-skill-router discover --task "create a software testing report" --online --output discovery.json
agent-skill-router discover --task "create a software testing report" --online --no-cache
```

Use online discovery from existing flows:

```bash
agent-skill-router activate --task "write Playwright tests for this project" --online
agent-skill-router recommend --task "create an academic presentation" --online
```

Bootstrap and setup:

```bash
agent-skill-router doctor
agent-skill-router bootstrap
agent-skill-router bootstrap --dry-run
agent-skill-router setup-codex-guidance
agent-skill-router setup-codex-guidance --remove
```

Preview or install an online candidate after discovery:

```bash
agent-skill-router discover --task "write Playwright tests" --online --output discovery.json
agent-skill-router install-skill --from-discovery discovery.json --candidate-id 1 --dry-run
agent-skill-router install-skill --from-discovery discovery.json --candidate-id 1 --target user
agent-skill-router activate --task "write Playwright tests"
```

If a repository contains multiple `SKILL.md` files, the installer lists them instead of silently choosing one. Select explicitly:

```bash
agent-skill-router install-skill --url https://github.com/owner/repository --skill-path skills/testing/SKILL.md --dry-run
```

Generate a report:

```bash
agent-skill-router report
agent-skill-router report --output report.md
agent-skill-router report --json
agent-skill-router report --json --output report.json
```

Assess script risk:

```bash
agent-skill-router risk path/to/skill-or-scripts
agent-skill-router risk path/to/skill-or-scripts --json
```

## JSON Output

JSON output is intended for other AI agents, CI jobs, and automation scripts. Schemas live in `docs/schemas/`:

- `scan.schema.json`
- `detect.schema.json`
- `recommend.schema.json`
- `select.schema.json`
- `activate.schema.json`
- `discover.schema.json`
- `report.schema.json`

Example payloads live in `examples/`:

- `examples/example-scan.json`
- `examples/example-recommend.json`
- `examples/example-select.json`
- `examples/example-activate.json`
- `examples/example-activation-plan.md`
- `examples/example-discover-online.json`
- `examples/example-online-activation-plan.md`
- `examples/example-report.md`

Recommendation JSON includes `already_installed`, `matched_reason`, `missing_capability`, and `beginner_friendly` so downstream agents can explain whether a skill should actually be installed.

Risk JSON includes `level`, `findings`, `files`, and `recommendation`. Each finding includes `rule_id`, `severity`, `file`, `line`, and `reason`.

## Project-aware Online Discovery

Online discovery is disabled by default. The CLI only contacts GitHub or catalog providers when you pass `--online`.

This is not a "popular skills" recommender. Before searching, agent-skill-router builds a safe Project Profile from local signals:

- project type
- languages
- frameworks
- package managers
- test tools
- build tools
- documentation tools
- ML tools
- frontend/backend tools
- CI tools
- important file names and directory names
- dependency names from `package.json`, `pyproject.toml`, and `requirements.txt`
- task keywords from the explicit `--task` value

The online query uses only these safe profile keywords. It does not upload source code, README contents, `.env`, SSH keys, token files, credentials, or private configuration. It does not clone repositories, install third-party skills, or execute remote scripts.

GitHub and configured official catalog sources are lightly verified without cloning:

- check whether repository root has `SKILL.md`
- verify whether each reported `skills/*/SKILL.md` actually exists
- check whether README mentions `SKILL.md`, Agent Skills, Codex Skills, Claude Skills, Copilot Skills, Cursor rules, or MCP
- mark `has_skill_md` as `unknown` when structure cannot be confirmed

When a catalog repository contains multiple `SKILL.md` files, the router expands them into concrete skill candidates. Each concrete skill is ranked from its own name, description, and path, so a focused Playwright or pytest skill can outrank the catalog repository's generic metadata. Recognized layouts include root `SKILL.md`, `skills/**/SKILL.md`, `.agents/skills/*/SKILL.md`, and `.codex/skills/*/SKILL.md`.

Ranking is explainable and project-aware:

```text
final_score =
  project_relevance_score * 0.50
  + skill_validity_score * 0.20
  + quality_score * 0.10
  + freshness_score * 0.08
  + trust_score * 0.07
  + safety_score * 0.05
```

Project relevance has the highest weight. GitHub results are not pre-filtered by stars: repositories are broadly retrieved, deduplicated, shortlisted by project metadata, structurally verified, and then reranked. A small repository that matches your Python + pytest project can rank above a popular but unrelated frontend repository.

Use `GITHUB_TOKEN` to raise GitHub API limits:

```bash
GITHUB_TOKEN=ghp_... agent-skill-router discover --task "write Playwright tests for this project" --online
```

Network failures are non-fatal. If online discovery fails, the tool returns the error in `network_status.error` and falls back to the offline recommendation catalog.

Online results are cached for six hours:

- Linux/macOS: `~/.cache/agent-skill-router/online-discovery.json`
- Windows: `%LOCALAPPDATA%/agent-skill-router/cache/online-discovery.json`

Use `--no-cache` to bypass the cache.

Recommended workflow for online candidates:

1. Open the repository.
2. Inspect `SKILL.md`.
3. Check whether scripts exist.
4. Do not run install scripts automatically.
5. Run `agent-skill-router install-skill --url <github-url> --dry-run`.
6. Review the downloaded files and static risk report.
7. Install only after explicit confirmation.
8. Restart Codex and rerun `agent-skill-router activate --task "<your task>"`.

Important limitation: agent-skill-router cannot force Codex's underlying runtime to internally invoke another skill. It discovers, scores, and generates an activation plan so the current Codex session can read and follow the best matching skill safely.

## Online Install Flow

Online installation is preview-first and confirmation-gated.

```bash
agent-skill-router discover --task "write Playwright tests" --online --output discovery.json
agent-skill-router install-skill --from-discovery discovery.json --candidate-id 1 --dry-run
agent-skill-router install-skill --from-discovery discovery.json --candidate-id 1 --target user
agent-skill-router activate --task "write Playwright tests"
```

`install-skill` does not clone the repository. It uses the GitHub API to download the selected skill folder or root `SKILL.md` resources, writes them to a temporary directory, runs `agent-skill-router risk`, and only copies into `.agents/skills/` after confirmation. Conservative download limits bound file count, individual file size, total bytes, and directory depth; exceeding a limit stops the preview without installing anything.

In non-interactive mode, installation requires `--yes`. Without `--yes`, it returns `needs-confirmation` and does not write to the target.

## Decline Install Flow

If you do not want to install any skill:

```text
Do not install anything. Continue the original task with Codex's normal capabilities.
```

The online activation plan explicitly includes this option so discovery never blocks the original task.

## Select And Activate

`select` ranks existing local skills against the current project type and user task. It uses local `SKILL.md` frontmatter, skill names, directory names, project markers, and static risk findings. Instruction files and MCP configs are treated as supporting context, not as skills.

`activate` calls `select` and prints a Markdown activation plan. The plan tells Codex which skill to use, where the skill lives, why it was selected, and what safety checks to run before using bundled scripts.

This tool cannot force every AI tool to dynamically load another skill. Instead, it creates a concrete activation plan that the current Codex session can follow by reading the selected `SKILL.md` and applying that workflow.

### Zero Local Skills

If no matching local skill exists, `select` returns an empty `selected_skills` list and includes `fallback_recommendations` from the offline catalog. `activate` then produces a fallback plan with safe general rules and manual install suggestions. It does not install anything.

### Many Local Skills

If many skills exist, `select` scores and sorts them. Task-to-description matches receive the highest weight, project-type matches receive medium-high weight, and skill name or directory matches receive medium weight. High-risk script findings lower the ranking and are shown as `risk_warning`.

English and common Chinese task phrases are normalized into the same capability categories. With an explicit task, local matches below `0.30` are treated as too weak and the tool returns fallback recommendations instead of activating an unrelated skill.

## Example Output

```text
- software-testing-skill [software-testing] recommended: Helps agents design and run tests before claiming work is complete.
  matched_reason: Matched requested task to software-testing.
  missing_capability: Missing local capability for Test strategy, pytest, unit and integration coverage.
  beginner_friendly: True
```

Activation example:

```bash
agent-skill-router activate --task "create a software testing report"
```

The output is Markdown and can be handed directly to Codex as a session plan.

## Safety Principles

- Default behavior is read-only.
- Default behavior is offline; no network search is performed.
- Third-party skills are suggested, not installed.
- Remote scripts are never executed.
- Local scan results stay local and are not uploaded.
- The scanner does not read sensitive file contents such as `.env`, SSH keys, token files, or credential stores.
- `risk` statically scans common Unix, Windows and Node script types, reports binary artifacts without executing them, and can show multiple suspicious lines per file.
- A documentation-only skill with no detected executable files is reported as low static-script risk, but static scanning cannot prove safety.

## Recommended Workflow

1. Run `agent-skill-router scan`.
2. Run `agent-skill-router detect`.
3. Run `agent-skill-router select --task "<your task>"`.
4. Run `agent-skill-router activate --task "<your task>"`.
5. Read the selected `SKILL.md` before doing the work.
6. Run `agent-skill-router risk <skill-path>` before trusting scripts.
7. If no local skill matches, review fallback recommendations and install only after human review.

## Roadmap

- Additional official and community catalog sources.
- More project detectors for Java, Go, Rust, and mobile projects.
- Stronger semantic matching for existing skills.
- SARIF output for security tooling.
- Integration examples for Codex, Claude Code, Cursor, and Copilot.
