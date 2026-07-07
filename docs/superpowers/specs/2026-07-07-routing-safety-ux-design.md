# Routing, Safety, and UX Refinement Design

## Goal

Improve matching accuracy, online candidate quality, installation safety, and user-facing explanations without adding commands, changing existing command semantics, or breaking existing JSON consumers.

## Scope

### Local matching

- Match aliases as complete words or explicit phrases instead of arbitrary substrings.
- Normalize related terms to canonical concepts, such as `ppt`, `slides`, `deck`, and `presentation` to `presentation`.
- Keep task-description matches strongest, project matches secondary, and name/path matches tertiary.
- Prevent category inference from multiplying the same evidence across unrelated categories.
- Preserve the existing `score` range and selected capability structure.

### Online discovery

- Recognize root, `.agents/skills`, `.codex/skills`, and nested `skills/**/SKILL.md` layouts.
- Expand known catalog repositories into individual skill candidates when their `SKILL.md` files can be inspected.
- Score each catalog skill from its own path and frontmatter metadata rather than only repository metadata.
- Keep repository-level candidates as a fallback when individual skill metadata cannot be read.
- Preserve project relevance as the largest final-score component.

### Risk and installation safety

- Scan additional Windows and Node script types, including `.bat`, `.cmd`, `.mjs`, and `.cjs`.
- Report executable or binary artifacts as findings without executing or inspecting them as text.
- Return all relevant rule matches with line numbers, with bounded duplicate output.
- Treat a skill with no executable files as low static-script risk with an explicit limitation instead of an unexplained unknown result.
- Bound online installation by file count, individual file size, total bytes, and recursion depth.
- Fail closed when a required file cannot be downloaded completely.
- Validate discovery candidate ids and return actionable errors for zero, negative, or out-of-range values.

## Compatibility

- Existing commands and flags remain unchanged.
- Existing JSON fields remain present.
- New candidate metadata is optional and additive if required.
- Existing schemas continue accepting old output while documenting additive fields.
- Offline behavior remains the default; no remote scripts are executed.

## Error Handling

- Unsupported or oversized downloads return a structured non-installed status.
- Invalid candidate ids produce clear CLI errors instead of list tracebacks.
- Catalog metadata failures fall back to repository-level or offline recommendations.
- Risk findings explain what was detected and what static analysis cannot prove.

## Verification

Each behavior change follows test-driven development:

1. Add a focused regression test and confirm it fails for the expected reason.
2. Implement the smallest compatible change.
3. Run the focused test and the full suite.
4. After all increments, run `py -m pytest -p no:cacheprovider` and `py -m build`.

Required regression scenarios include presentation synonym selection, category-contamination prevention, individual catalog skill ranking, nested skill layouts, Windows script findings, multiple matching lines, bounded downloads, invalid candidate ids, and the no-script risk explanation.
