#!/usr/bin/env python3
"""generate_skill_index.py — 生成根目录的 SKILL-INDEX.md 导航索引。

索引由规范源 ``skills/`` 生成，随技能增删自动同步。它只是导航，
不替代各 skill 的 SKILL.md。

用法：
    python3 scripts/generate_skill_index.py            # 写入 SKILL-INDEX.md
    python3 scripts/generate_skill_index.py --stdout   # 打印而不写入
"""

from __future__ import annotations

import argparse
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, SCRIPT_DIR)

from lib.skill_ir import (  # noqa: E402
    CATALOG_DESCRIPTION_MAX_LENGTH,
    iterate_skills,
    normalize_description,
    parse_skill,
)

TARGET_LABELS = {
    "antigravity": "Google Antigravity",
    "dsh": "DeepSeek Harness",
    "codex": "Codex CLI",
    "cline": "Cline",
    "cursor": "Cursor",
    "gemini": "Gemini CLI",
    "pi": "pi agent",
}


def collect() -> list[dict]:
    records = []
    for path in iterate_skills(os.path.join(REPO_ROOT, "skills")):
        record = parse_skill(path)
        records.append(
            {
                "name": record.name,
                "description": record.description,
                "source": os.path.relpath(path, REPO_ROOT),
            }
        )
    return records


def collect_targets() -> list[str]:
    """按 agents/<target>/ 下实际存在的目录列出目标。"""
    agents_root = os.path.join(REPO_ROOT, "agents")
    if not os.path.isdir(agents_root):
        return []
    return sorted(
        entry for entry in os.listdir(agents_root)
        if os.path.isdir(os.path.join(agents_root, entry))
    )


def render_index(records: list[dict], targets: list[str]) -> str:
    lines = [
        "# SKILL-INDEX.md",
        "",
        "由 `scripts/generate_skill_index.py` 自动生成，请勿手改。",
        "",
        f"共 {len(records)} 个 skill。规范源在 `skills/`；各 agent 的渲染结果"
        "由 `scripts/sync-skills.sh` 生成到 `agents/<agent>/` 下。",
        "",
    ]

    if targets:
        lines.append("## Agent 目录")
        lines.append("")
        lines.append("| 目标 | 目录 |")
        lines.append("| --- | --- |")
        for target in targets:
            label = TARGET_LABELS.get(target, target)
            lines.append(f"| {label} | `agents/{target}/` |")
        lines.append("")

    lines.append("## 技能清单")
    lines.append("")
    lines.append("| 技能 | 说明 |")
    lines.append("| --- | --- |")
    for record in sorted(records, key=lambda r: r["name"]):
        description = normalize_description(record["description"])
        if len(description) > CATALOG_DESCRIPTION_MAX_LENGTH:
            description = description[: CATALOG_DESCRIPTION_MAX_LENGTH - 3] + "..."
        lines.append(f"| `{record['name']}` | {description} |")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate SKILL-INDEX.md.")
    parser.add_argument("--stdout", action="store_true", help="print instead of writing")
    args = parser.parse_args()

    records = collect()
    content = render_index(records, collect_targets())

    if args.stdout:
        print(content)
        return 0

    target = os.path.join(REPO_ROOT, "SKILL-INDEX.md")
    with open(target, "w", encoding="utf-8") as handle:
        handle.write(content)
    print(f"generate_skill_index: wrote {target} ({len(records)} skills)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
