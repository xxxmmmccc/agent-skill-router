from __future__ import annotations

import re

STOPWORDS = {"a", "an", "and", "for", "the", "to", "with", "create", "write", "make", "current"}

CONCEPT_ALIASES: dict[str, set[str]] = {
    "presentation": {"presentation", "presentations", "slide", "slides", "ppt", "pptx", "deck", "decks"},
    "testing": {"test", "tests", "testing", "pytest", "qa", "coverage"},
    "documentation": {"documentation", "docs", "readme", "manual"},
    "report": {"report", "reports", "paper", "thesis"},
}

_NON_DOMAIN_PHRASES = ("bug report", "bug reports", "issue report", "issue reports")

CATEGORY_ALIASES: dict[str, tuple[str, ...]] = {
    "software-testing": ("软件测试", "自动化测试", "单元测试", "质量保证", "测试", "test", "testing", "pytest", "qa", "coverage"),
    "slides-presentation": ("演示文稿", "幻灯片", "汇报ppt", "ppt", "slides", "presentation", "deck"),
    "documentation": ("开发文档", "使用手册", "说明文档", "文档", "readme", "docs", "documentation", "manual"),
    "academic-report": ("学术报告", "毕业论文", "毕业设计", "开题报告", "论文", "报告", "paper", "thesis", "academic", "report"),
    "web-frontend": ("前端", "用户界面", "网页", "frontend", "react", "vue", "browser", "ui"),
    "node-backend": ("后端", "接口开发", "node", "express", "nestjs", "backend", "api"),
    "python-package": ("python包", "命令行工具", "python", "package", "cli"),
    "python-data": ("数据分析", "数据处理", "数据可视化", "pandas", "notebook", "analysis"),
    "machine-learning": ("机器学习", "深度学习", "模型训练", "ml", "model", "training"),
    "devops": ("持续集成", "持续部署", "运维", "部署", "容器", "docker", "deploy", "workflow", "kubernetes"),
}

CATEGORY_TOKENS: dict[str, set[str]] = {
    "software-testing": {"software", "test", "testing", "pytest", "qa", "quality", "coverage"},
    "slides-presentation": {"slide", "slides", "ppt", "pptx", "presentation", "deck"},
    "documentation": {"doc", "docs", "documentation", "readme", "manual"},
    "academic-report": {"report", "paper", "thesis", "citation", "academic"},
    "web-frontend": {"frontend", "ui", "react", "vue", "browser"},
    "node-backend": {"node", "backend", "api", "express", "nestjs"},
    "python-package": {"python", "package", "cli", "pytest"},
    "python-data": {"data", "pandas", "notebook", "analysis"},
    "machine-learning": {"ml", "model", "training", "evaluation"},
    "devops": {"docker", "ci", "deploy", "workflow", "kubernetes"},
}

CATEGORY_MATCH_TOKENS: dict[str, set[str]] = {
    "software-testing": {"test", "testing", "qa"},
    "slides-presentation": {"presentation"},
    "documentation": {"documentation"},
    "academic-report": {"report"},
    "web-frontend": {"frontend"},
    "node-backend": {"backend"},
    "python-package": {"python"},
    "python-data": {"data"},
    "machine-learning": {"ml"},
    "devops": {"devops"},
}


def task_categories(text: str | None) -> list[str]:
    lowered = (text or "").lower()
    scored: list[tuple[int, int, str]] = []
    for order, (category, aliases) in enumerate(CATEGORY_ALIASES.items()):
        score = sum(1 for alias in aliases if _alias_matches(lowered, alias))
        if score:
            scored.append((score, -order, category))
    return [category for _, _, category in sorted(scored, reverse=True)]


def _alias_matches(text: str, alias: str) -> bool:
    if re.fullmatch(r"[a-z0-9 -]+", alias):
        pattern = rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])"
        return re.search(pattern, text) is not None
    return alias in text


def lexical_tokens(text: str | None) -> set[str]:
    lowered = (text or "").lower()
    for phrase in _NON_DOMAIN_PHRASES:
        lowered = lowered.replace(phrase, "bug")
    return {
        token
        for token in re.findall(r"[a-z0-9]+", lowered)
        if token not in STOPWORDS and len(token) > 1
    }


def canonical_tokens(text: str | None) -> set[str]:
    tokens = lexical_tokens(text)
    concepts = {
        concept
        for concept, aliases in CONCEPT_ALIASES.items()
        if tokens & aliases
    }
    return tokens | concepts


def task_tokens(text: str | None) -> set[str]:
    tokens = canonical_tokens(text)
    for category in task_categories(text):
        tokens.update(CATEGORY_MATCH_TOKENS[category])
    return tokens
