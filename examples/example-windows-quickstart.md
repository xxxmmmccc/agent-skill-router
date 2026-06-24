# Windows Quickstart

Use the module form when `agent-skill-router.exe` is not available in `PATH`.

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

Git is optional for local use. Missing Git does not affect local `scan`, `select`, or `activate`, and it does not stop Codex from discovering an installed user skill. Git is only needed for GitHub publishing, `git clone`, or git-based install flows.
