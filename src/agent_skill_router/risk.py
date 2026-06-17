from __future__ import annotations

import re
from pathlib import Path

from .models import RiskFinding, RiskResult

SCRIPT_SUFFIXES = {".sh", ".bash", ".zsh", ".ps1", ".py", ".js", ".ts"}
SENSITIVE_NAMES = {".env", "id_rsa", "id_ed25519", "known_hosts"}
PATTERNS = [
    ("remote-code-execution", re.compile(r"curl\b.*\|\s*(sh|bash|zsh)", re.I), "possible remote code execution via curl pipe", "high"),
    ("remote-code-execution", re.compile(r"wget\b.*\|\s*(sh|bash|zsh)", re.I), "possible remote code execution via wget pipe", "high"),
    ("recursive-delete", re.compile(r"\brm\s+-rf\b|shutil\.rmtree|Remove-Item\s+.*-Recurse", re.I), "script may delete files recursively", "high"),
    ("credential-reference", re.compile(r"\b(token|secret|credential|api[_-]?key)\b", re.I), "script references token/secret/credential terms", "high"),
    ("environment-access", re.compile(r"os\.environ|getenv|\$env:|\bprintenv\b|\benv\b", re.I), "script accesses environment variables", "medium"),
    ("shell-config-modification", re.compile(r"(~/.bashrc|~/.zshrc|profile\.ps1|Microsoft.PowerShell_profile)", re.I), "script may modify shell configuration", "high"),
    ("package-install", re.compile(r"\b(pip install|npm install|pnpm add|yarn add|brew install|apt-get install|choco install)\b", re.I), "script installs packages", "medium"),
    ("remote-download", re.compile(r"\b(curl|wget)\b", re.I), "script downloads remote content", "medium"),
]


def _iter_risk_files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    if not path.exists() or not path.is_dir():
        return []
    files: list[Path] = []
    for item in path.rglob("*"):
        if item.is_file() and item.name not in SENSITIVE_NAMES and item.suffix.lower() in SCRIPT_SUFFIXES:
            files.append(item)
    return files


def _line_for_match(text: str, start: int) -> int:
    return text.count("\n", 0, start) + 1


def _recommendation(level: str) -> str:
    if level == "high":
        return "Do not run this skill or script until a human reviews each high severity finding."
    if level == "medium":
        return "Review the findings and run only in a disposable environment if execution is necessary."
    if level == "low":
        return "No high-risk patterns were found, but static scanning cannot prove safety."
    return "No readable script files were found; inspect the path manually before trusting it."


def assess_risk(path: str | Path) -> RiskResult:
    target = Path(path).expanduser().resolve()
    files = _iter_risk_files(target)
    findings: list[RiskFinding] = []
    levels: list[str] = []
    for file in files:
        suffix = file.suffix.lower()
        if suffix in {".sh", ".bash", ".zsh", ".ps1"}:
            findings.append(RiskFinding("shell-script", "medium", str(file), 1, "contains shell script"))
            levels.append("medium")
        if suffix == ".py":
            findings.append(RiskFinding("python-script", "low", str(file), 1, "contains Python script"))
            levels.append("low")
        try:
            text = file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            findings.append(RiskFinding("read-error", "unknown", str(file), None, "could not be read"))
            levels.append("unknown")
            continue
        for rule_id, pattern, reason, level in PATTERNS:
            match = pattern.search(text)
            if match:
                findings.append(RiskFinding(rule_id, level, str(file), _line_for_match(text, match.start()), reason))
                levels.append(level)

    if not files:
        return RiskResult(str(target), "unknown", [], [], _recommendation("unknown"))
    if "high" in levels:
        level = "high"
    elif "medium" in levels:
        level = "medium"
    elif "low" in levels:
        level = "low"
    else:
        level = "unknown"
    return RiskResult(str(target), level, findings, [str(file) for file in files], _recommendation(level))

