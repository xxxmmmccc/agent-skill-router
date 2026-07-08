from __future__ import annotations

from .models import ActivationPlan, OnlineDiscoveryResult, SelectionResult


def create_activation_plan(selection: SelectionResult, task: str | None = None) -> ActivationPlan:
    task_text = task or selection.task
    safety_notes = [
        "Do not install third-party skills automatically.",
        "Do not execute remote scripts.",
        "If a selected skill includes scripts, run agent-skill-router risk on the skill directory before executing anything.",
    ]
    if selection.selected_skills:
        steps = [
            "Read the selected `SKILL.md` file before executing the task.",
            "Follow the selected skill workflow when it is relevant to the user task.",
            "Treat instruction files and MCP configs as context only, not as selected skills.",
            "If scripts are present, run a static risk check first and do not execute untrusted scripts directly.",
            "Complete the user's original task using the selected skill instructions.",
        ]
        mode = "selected"
    else:
        steps = [
            "No suitable local skill was selected for this task.",
            "Review the fallback recommendations and install skills manually only after source review.",
            "For this session, proceed with general safe agent rules: inspect files first, keep changes scoped, test before completion, and avoid remote script execution.",
            "Do not automatically install third-party skills.",
            "Complete the user's original task using the best available built-in reasoning and local project context.",
        ]
        mode = "fallback"
    return ActivationPlan(
        mode=mode,
        task=task_text,
        selected_skills=selection.selected_skills,
        fallback_recommendations=selection.fallback_recommendations,
        steps=steps,
        safety_notes=safety_notes,
    )


def render_activation_markdown(plan: ActivationPlan) -> str:
    lines = ["# Agent Skill Router Activation Plan", "", f"- Task: {plan.task or '(not specified)'}", f"- Mode: {plan.mode}", ""]
    if plan.selected_skills:
        lines.append("## Selected Skills")
        for index, skill in enumerate(plan.selected_skills, start=1):
            lines.append(f"{index}. `{skill.name}`")
            lines.append(f"   - Kind: {skill.kind}")
            lines.append(f"   - Path: `{skill.path}`")
            lines.append(f"   - Score: {skill.score:.2f}")
            lines.append(f"   - Why this skill was selected: {skill.why}")
            lines.append(f"   - Matched terms: {', '.join(skill.matched_terms) if skill.matched_terms else 'none'}")
            lines.append(f"   - Risk warning: {skill.risk_warning}")
            lines.append(f"   - Risk note: {skill.risk_recommendation}")
        lines.append("")
    else:
        lines.append("## No Local Skill Selected")
        lines.append("")
        lines.append("Current local skills did not match the task strongly enough.")
        lines.append("")
        lines.append("## Fallback Recommendations")
        for rec in plan.fallback_recommendations:
            lines.append(f"- `{rec.name}` ({rec.category}, confidence {rec.confidence:.2f}): {rec.why}")
        lines.append("")

    lines.append("## Execution Steps")
    for index, step in enumerate(plan.steps, start=1):
        lines.append(f"{index}. {step}")
    lines.append("")
    lines.append("## Safety Notes")
    for note in plan.safety_notes:
        lines.append(f"- {note}")
    return "\n".join(lines) + "\n"


def render_online_activation_markdown(result: OnlineDiscoveryResult, task: str | None = None) -> str:
    profile = result.project_profile
    lines = [
        "# Online Skill Discovery Activation Plan",
        "",
        "No high-confidence local skill was found for this project.",
        "",
        "## Current project profile",
        "",
        f"- Project type: {profile.project_type}",
        f"- Languages: {', '.join(profile.languages) if profile.languages else 'unknown'}",
        f"- Frameworks: {', '.join(profile.frameworks) if profile.frameworks else 'none'}",
        f"- Test tools: {', '.join(profile.test_tools) if profile.test_tools else 'none'}",
        f"- Task: {task or ''}",
        "",
        "## Recommended online skills closest to this project",
        "",
    ]
    if result.online_candidates:
        for index, candidate in enumerate(result.online_candidates, start=1):
            lines.append(f"### {index}. {candidate.name}")
            lines.append(f"- URL: {candidate.url}")
            lines.append(f"- Final score: {candidate.final_score:.2f}")
            lines.append("- Why closest:")
            for signal in candidate.matched_project_signals or ["Inspect manually; weak metadata match."]:
                lines.append(f"  - {signal}")
            lines.append(f"- Safety note: {candidate.safety_note}")
            lines.append("")
    else:
        lines.append("No online candidates were found. Use fallback recommendations and inspect any source manually.")
        if result.fallback_recommendations:
            lines.append("")
            lines.append("## Offline fallback recommendations")
            lines.append("")
            for rec in result.fallback_recommendations:
                lines.append(f"- `{rec.name}` ({rec.category}): {rec.why}")
        lines.append("")
    if result.online_candidates:
        candidate = result.online_candidates[0]
        skill_path_arg = (
            f" --skill-path {candidate.skill_md_paths[0]}"
            if len(candidate.skill_md_paths) == 1
            else ""
        )
        lines.extend(
            [
                "## Recommended next actions",
                "",
                "1. Install candidate 1:",
                f"   `agent-skill-router install-skill --url {candidate.url}{skill_path_arg} --target user`",
                "",
                "2. Preview candidate 1:",
                f"   `agent-skill-router install-skill --url {candidate.url}{skill_path_arg} --dry-run`",
                "",
                "3. Decline installation:",
                "   Continue with Codex's normal capabilities for the original task.",
                "",
                "If you do not want to install any skill, continue the original task directly with Codex's built-in capabilities.",
                "",
                "## Safe installation workflow",
                "",
                "1. Open the repository.",
                "2. Inspect `SKILL.md`.",
                "3. Check whether scripts exist.",
                "4. Do not run install scripts automatically.",
                "5. Preview the selected skill with `agent-skill-router install-skill --url <github-url> --dry-run`.",
                "6. Review the static risk result and downloaded file list.",
                "7. Install only after explicit confirmation.",
                "8. Restart Codex.",
                "9. Run:",
                f"   `agent-skill-router activate --task \"{task or ''}\"`",
                "10. Let Codex read and follow the installed skill's `SKILL.md`.",
                "",
            ]
        )
    else:
        lines.extend(
            [
                "## Recommended next action",
                "",
                "If you do not install a skill, continue the original task directly with Codex's built-in capabilities.",
                "Online discovery did not find an installable candidate, so no install command was generated.",
                "",
            ]
        )
    lines.extend(
        [
            "## Important limitation",
            "",
            "agent-skill-router does not force Codex to internally invoke another skill. It discovers, selects, and generates an activation plan so the current agent can read and follow the best matching skill safely.",
        ]
    )
    return "\n".join(lines) + "\n"
