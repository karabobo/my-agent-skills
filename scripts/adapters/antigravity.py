"""Google Antigravity target renderer.

Antigravity discovers workspace skills under ``.agents/skills/<name>/SKILL.md``
and machine-global skills under ``~/.gemini/config/skills/<name>/SKILL.md``.
Its progressive-disclosure catalog consumes ``name`` and ``description`` from
YAML frontmatter and resolves ``scripts/`` and ``references/`` relative to each
skill directory; Codex-only ``agents/openai.yaml`` and non-Antigravity
frontmatter hints (``model``, ``whenToUse``) are omitted.
"""
from __future__ import annotations

import os
import shutil

from lib.skill_ir import SkillIR
from .target import render_skill_directory


def render_all(records: list[SkillIR], output_root: str, max_length: int = 0) -> list[str]:
    if os.path.isdir(output_root):
        shutil.rmtree(output_root)
    os.makedirs(output_root, exist_ok=True)
    return [
        render_skill_directory(
            record,
            output_root,
            include_model=False,
            include_agents=False,
            include_when_to_use=False,
        )
        for record in records
    ]
