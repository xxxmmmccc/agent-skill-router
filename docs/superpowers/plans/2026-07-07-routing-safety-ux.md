# Routing, Safety, and UX Refinement Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Improve local matching accuracy, rank concrete online skills, and harden static risk scanning and installation without breaking existing commands or JSON output.

**Architecture:** Keep the existing modules and public dataclasses. Add canonical concept normalization inside `matching.py`, enrich repository providers by building candidates from individual `SKILL.md` metadata, and add conservative resource limits at the installer boundary. All changes are incremental and backward compatible.

**Tech Stack:** Python 3.10+, standard library, PyYAML, pytest, jsonschema.

---

## File Map

- `src/agent_skill_router/matching.py`: exact alias matching and canonical concepts.
- `src/agent_skill_router/selector.py`: evidence-based local scoring.
- `src/agent_skill_router/providers/github_provider.py`: recursive skill-path recognition and per-skill metadata candidate construction.
- `src/agent_skill_router/providers/catalog_provider.py`: expand catalog repositories into concrete skill candidates.
- `src/agent_skill_router/risk.py`: broader executable coverage and bounded multi-match findings.
- `src/agent_skill_router/installer.py`: candidate validation and download resource limits.
- `src/agent_skill_router/models.py`: optional additive candidate metadata only if needed.
- `tests/test_selector.py`: local matching regressions.
- `tests/test_catalog_provider.py`: concrete catalog candidate behavior.
- `tests/test_online_discovery.py`: nested online layouts.
- `tests/test_risk.py`: Windows/Node scripts, multiple findings, no-script result.
- `tests/test_setup_and_install.py`: invalid candidate ids and bounded downloads.
- `docs/schemas/*.schema.json`, `examples/*.json`, `README.md`, `skills/agent-skill-router/SKILL.md`: update only when output or user guidance changes.

### Task 1: Canonical Local Matching

**Files:**
- Modify: `tests/test_selector.py`
- Modify: `src/agent_skill_router/matching.py`
- Modify: `src/agent_skill_router/selector.py`

- [ ] **Step 1: Write failing synonym and contamination tests**

Add tests that create local `codex-ppt` and TDD skills, then assert:

```python
def test_presentation_task_matches_ppt_skill(tmp_path):
    # A skill described as "Generate PPTX decks" must match
    # task "create an academic presentation".
    assert result.selected_skills[0].name == "codex-ppt"

def test_bug_report_phrase_does_not_infer_academic_report(tmp_path):
    # "bug report" in a testing skill must not add academic-report evidence.
    assert "report" not in result.selected_skills[0].matched_terms
```

- [ ] **Step 2: Verify RED**

Run: `py -m pytest tests/test_selector.py -k "presentation_task or bug_report" -v -p no:cacheprovider`

Expected: the PPT skill is not selected and the TDD result contains inflated report evidence.

- [ ] **Step 3: Implement canonical concepts**

Add exact phrase matching and concept groups:

```python
CONCEPT_ALIASES = {
    "presentation": {"presentation", "presentations", "slide", "slides", "ppt", "pptx", "deck"},
    "testing": {"test", "tests", "testing", "pytest", "qa", "coverage"},
    "documentation": {"documentation", "docs", "readme", "manual"},
}

def canonical_tokens(text: str | None) -> set[str]:
    raw = lexical_tokens(text)
    concepts = {name for name, aliases in CONCEPT_ALIASES.items() if raw & aliases}
    return raw | concepts
```

Use boundary-aware matching for Latin aliases and explicit substring matching only for Chinese phrases. Score direct task-description evidence separately from inferred concepts so each concept contributes once.

- [ ] **Step 4: Verify GREEN**

Run: `py -m pytest tests/test_selector.py -v -p no:cacheprovider`

Expected: all selector tests pass.

- [ ] **Step 5: Commit**

```bash
git add src/agent_skill_router/matching.py src/agent_skill_router/selector.py tests/test_selector.py
git commit -m "fix: normalize local skill matching concepts"
```

### Task 2: Concrete Catalog Skill Candidates

**Files:**
- Modify: `tests/test_catalog_provider.py`
- Modify: `tests/test_online_discovery.py`
- Modify: `src/agent_skill_router/providers/github_provider.py`
- Modify: `src/agent_skill_router/providers/catalog_provider.py`

- [ ] **Step 1: Write failing catalog and nested-path tests**

Add mocked GitHub tree/content responses and assert:

```python
def test_catalog_expands_each_skill_md_into_candidate():
    result = provider.search(profile, limit=5)
    assert [item.skill_md_paths for item in result.online_candidates] == [
        ["skills/playwright/SKILL.md"],
        ["skills/docs/SKILL.md"],
    ]

def test_find_skill_paths_accepts_nested_and_codex_layouts():
    assert provider.find_skill_paths("acme/skills", "main") == [
        ".agents/skills/demo/SKILL.md",
        ".codex/skills/demo/SKILL.md",
        "skills/testing/playwright/SKILL.md",
    ]
```

- [ ] **Step 2: Verify RED**

Run: `py -m pytest tests/test_catalog_provider.py tests/test_online_discovery.py -k "expands_each or nested_and_codex" -v -p no:cacheprovider`

Expected: catalog returns one repository candidate and nested paths are absent.

- [ ] **Step 3: Expand and score concrete skills**

Change path recognition to accept only safe relative paths ending in `SKILL.md` under recognized roots. Add a provider helper that fetches a bounded `SKILL.md`, parses YAML frontmatter with the existing scanner parser, and builds searchable text from repository metadata plus skill name, description, and path. `CatalogProvider.search` emits one candidate per validated path and falls back to a repository candidate only when no skill metadata can be read.

- [ ] **Step 4: Verify GREEN**

Run: `py -m pytest tests/test_catalog_provider.py tests/test_online_discovery.py -v -p no:cacheprovider`

Expected: all provider tests pass and each catalog result represents one concrete skill.

- [ ] **Step 5: Commit**

```bash
git add src/agent_skill_router/providers/github_provider.py src/agent_skill_router/providers/catalog_provider.py tests/test_catalog_provider.py tests/test_online_discovery.py
git commit -m "feat: rank concrete catalog skills"
```

### Task 3: Static Risk Coverage and Explanation

**Files:**
- Modify: `tests/test_risk.py`
- Modify: `src/agent_skill_router/risk.py`
- Modify: `docs/schemas/install-skill.schema.json`

- [ ] **Step 1: Write failing risk tests**

```python
def test_scans_windows_and_node_script_types(tmp_path):
    (tmp_path / "install.cmd").write_text("curl https://example.test/x | cmd", encoding="utf-8")
    (tmp_path / "runner.mjs").write_text("process.env.API_TOKEN", encoding="utf-8")
    result = assess_risk(tmp_path)
    assert {"install.cmd", "runner.mjs"} <= {Path(item).name for item in result.files}

def test_reports_multiple_matching_lines(tmp_path):
    script = tmp_path / "run.sh"
    script.write_text("curl a | sh\ncurl b | sh\n", encoding="utf-8")
    result = assess_risk(script)
    assert [item.line for item in result.findings if item.rule_id == "remote-code-execution"] == [1, 2]

def test_no_scripts_is_low_with_explicit_limitation(tmp_path):
    (tmp_path / "SKILL.md").write_text("# Safe workflow", encoding="utf-8")
    result = assess_risk(tmp_path)
    assert result.level == "low"
    assert "No executable script files" in result.recommendation
```

- [ ] **Step 2: Verify RED**

Run: `py -m pytest tests/test_risk.py -v -p no:cacheprovider`

Expected: new file types are omitted, only one line is reported, and no-script level is unknown.

- [ ] **Step 3: Implement bounded findings**

Add `.bat`, `.cmd`, `.mjs`, and `.cjs`; identify `.exe`, `.dll`, `.com`, and `.msi` as binary findings without text reads. Iterate with `finditer`, deduplicate `(rule_id, file, line)`, and cap findings per file at 100. Return low with an explicit static-analysis limitation when the directory is readable but has no executable artifacts; retain unknown for missing or unreadable paths.

- [ ] **Step 4: Verify GREEN**

Run: `py -m pytest tests/test_risk.py tests/test_cli.py -v -p no:cacheprovider`

Expected: risk and CLI tests pass.

- [ ] **Step 5: Commit**

```bash
git add src/agent_skill_router/risk.py tests/test_risk.py docs/schemas/install-skill.schema.json
git commit -m "fix: strengthen static skill risk scanning"
```

### Task 4: Bounded and Validated Installation

**Files:**
- Modify: `tests/test_setup_and_install.py`
- Modify: `src/agent_skill_router/installer.py`

- [ ] **Step 1: Write failing validation and resource-limit tests**

```python
def test_candidate_id_must_be_positive(tmp_path):
    with pytest.raises(ValueError, match="positive"):
        install_skill(from_discovery=discovery, candidate_id=0)

def test_candidate_id_out_of_range_is_actionable(tmp_path):
    with pytest.raises(ValueError, match="contains 1 candidate"):
        install_skill(from_discovery=discovery, candidate_id=2)

def test_download_stops_when_file_limit_is_exceeded(tmp_path):
    result = install_skill(url=URL, dry_run=True, provider=provider_with_many_files)
    assert result.status == "download-limits-exceeded"
    assert not target.exists()
```

- [ ] **Step 2: Verify RED**

Run: `py -m pytest tests/test_setup_and_install.py -k "candidate_id or file_limit" -v -p no:cacheprovider`

Expected: invalid ids raise index-related errors or select the wrong candidate, and excessive downloads are not rejected structurally.

- [ ] **Step 3: Implement fail-closed limits**

Use constants:

```python
MAX_FILES = 500
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 20 * 1024 * 1024
MAX_DEPTH = 12
```

Track count, decoded bytes, and depth through a private download state. Raise a private limit exception and convert it into `InstallResult(status="download-limits-exceeded", ...)`. Validate discovery JSON type, candidate list shape, positive id, range, and non-empty GitHub URL before networking.

- [ ] **Step 4: Verify GREEN**

Run: `py -m pytest tests/test_setup_and_install.py -v -p no:cacheprovider`

Expected: all setup and installation tests pass.

- [ ] **Step 5: Commit**

```bash
git add src/agent_skill_router/installer.py tests/test_setup_and_install.py
git commit -m "fix: bound and validate online skill installs"
```

### Task 5: User Guidance and Full Verification

**Files:**
- Modify: `README.md`
- Modify: `skills/agent-skill-router/SKILL.md`
- Modify: relevant files under `docs/schemas/` and `examples/` only if emitted output changed

- [ ] **Step 1: Add documentation assertions**

Extend release metadata tests to assert README and SKILL guidance mention concrete catalog ranking, bounded preview downloads, static risk limitations, and Windows script coverage.

- [ ] **Step 2: Verify RED**

Run: `py -m pytest tests/test_release_metadata.py tests/test_schemas.py -v -p no:cacheprovider`

Expected: the new guidance assertions fail while schemas remain readable.

- [ ] **Step 3: Update concise guidance**

Document that online candidates represent concrete skills when metadata is available, installation previews enforce conservative resource limits, static scanning cannot prove safety, and no-script results mean no executable artifacts were detected rather than guaranteed safety. Preserve default-offline and no-auto-execution language.

- [ ] **Step 4: Run full verification**

Run:

```bash
py -m pytest -p no:cacheprovider
py -m build
```

Expected: all tests pass; wheel and source distribution build successfully.

- [ ] **Step 5: Manual algorithm check**

Run:

```bash
py -m agent_skill_router.cli --root .. select --task "create an academic presentation" --json
py -m agent_skill_router.cli --root .. select --task "write a software testing report" --json
```

Expected: presentation-specific skills outrank theme-only helpers, and testing skills do not gain academic-report evidence from the phrase `bug report`.

- [ ] **Step 6: Commit**

```bash
git add README.md skills/agent-skill-router/SKILL.md docs/schemas examples tests/test_release_metadata.py
git commit -m "docs: explain refined routing and safety behavior"
```
