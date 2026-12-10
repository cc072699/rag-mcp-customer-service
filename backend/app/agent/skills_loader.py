from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.app.core.config import get_settings


@dataclass
class AgentSkill:
    name: str
    title: str
    triggers: list[str]
    tools: list[str]
    risk_level: str
    body: str
    token_estimate: int

    def summary_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "title": self.title,
            "triggers": self.triggers,
            "tools": self.tools,
            "risk_level": self.risk_level,
            "token_estimate": self.token_estimate,
        }


def _parse_skill_file(path: Path) -> AgentSkill | None:
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.DOTALL)
    if not m:
        return None
    header, body = m.group(1), m.group(2).strip()
    meta: dict[str, Any] = {}
    for line in header.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if v.startswith("["):
            try:
                meta[k] = json.loads(v)
            except Exception:
                meta[k] = []
        else:
            meta[k] = v.strip('"').strip("'")
    return AgentSkill(
        name=str(meta.get("name", path.parent.name)),
        title=str(meta.get("title", path.parent.name)),
        triggers=[str(x).lower() for x in meta.get("triggers", [])],
        tools=[str(x) for x in meta.get("tools", [])],
        risk_level=str(meta.get("risk_level", "low")),
        body=body,
        token_estimate=max(30, len(body) // 2),
    )


class SkillsRegistry:
    """Progressive-disclosure Skill loader (inspired by Anthropic Agent Skills)."""

    def __init__(self) -> None:
        self._skills: list[AgentSkill] = []
        self.reload()

    def reload(self) -> None:
        skills_dir = get_settings().skills_dir
        loaded: list[AgentSkill] = []
        if skills_dir.exists():
            for path in sorted(skills_dir.glob("*/SKILL.md")):
                sk = _parse_skill_file(path)
                if sk:
                    loaded.append(sk)
        self._skills = loaded

    def list_skills(self) -> list[dict[str, Any]]:
        return [s.summary_dict() for s in self._skills]

    def match_skill(self, query: str) -> tuple[AgentSkill | None, int]:
        """Match best skill by trigger hits and return (skill, saved_prompt_tokens)."""
        q_low = query.lower()
        total_tokens = sum(s.token_estimate for s in self._skills)
        best_skill: AgentSkill | None = None
        best_hits = 0

        for sk in self._skills:
            hits = sum(1 for kw in sk.triggers if kw in q_low)
            if hits > best_hits:
                best_hits = hits
                best_skill = sk

        if best_skill is None:
            # No skill needed; saved all skill body tokens
            return None, total_tokens

        saved = max(0, total_tokens - best_skill.token_estimate)
        return best_skill, saved


_skills_singleton: SkillsRegistry | None = None


def get_skills_registry() -> SkillsRegistry:
    global _skills_singleton
    if _skills_singleton is None:
        _skills_singleton = SkillsRegistry()
    return _skills_singleton
