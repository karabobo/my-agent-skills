"""End-to-end golden-deck, linter, builder, and render-QA regression tests for medical-pptx-writing."""
from __future__ import annotations

import copy
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PPTX_SKILL_DIR = os.path.join(ROOT, "skills", "medical-pptx-writing")
PPTX_SCRIPTS_DIR = os.path.join(PPTX_SKILL_DIR, "scripts")
sys.path.insert(0, PPTX_SCRIPTS_DIR)

import build_deck  # noqa: E402
import pptx_render_qa  # noqa: E402
import pptx_text_audit  # noqa: E402


def golden_6_slide_spec() -> dict:
    """Representative 6-slide synthetic deck (all data and citations are fictional)."""
    return {
        "title": "Synthetic Condition X Evidence Deck",
        "slides": [
            {
                "layout": "cover",
                "title": "联合方案 A 改善晚期疾病 X 一线生存获益",
                "subtitle": "合成示例课件 · 2026",
                "brand_corner": "学术演示模板",
            },
            {
                "layout": "evidence",
                "title": "亚型 X 既往标准治疗 5 年生存率低于 15%",
                "evidence": [
                    "在疾病 X 人群中，亚型 X 约占确诊患者的 6%–10%^1。",
                    "既往标准单药一线中位 PFS 仅 6.0 个月 [95% CI 5.2–6.8]^1。",
                ],
                "callout": [
                    "中位 OS 15.0 个月 [95% CI 13.0–17.4]（n = 240）^1。",
                    "5 年生存率 12% [95% CI 8–16]^1。",
                ],
                "meaning": "对初治亚型 X 患者而言，既有方案缓解期短，亟需更优一线选择^1。",
                "refs": [
                    "1. Author A, Author B, Author C, et al. Outcomes in subtype X cohort. J Example Med. 2024;18(2):101-109."
                ],
                "notes": {
                    "talking_points": ["开场锚定临床未满足需求，引出后续机制与随机对照证据。"],
                    "boundaries": ["回顾性队列存在选择偏倚，仅供参考，不能直接与随机对照试验做跨研究优效比较。"],
                    "source_locators": ["J Example Med 2024 PDF p.3 Table 2"],
                },
            },
            {
                "layout": "evidence_full",
                "title": "双通路协同抑制靶点 T 信号并下调旁路激活",
                "evidence": [
                    "药物 A 结合靶点 T 催化结构域并阻断下游磷酸化级联反应^1。",
                    "机制研究显示，联合阻断可减少旁路受体代偿上调^1。",
                ],
                "meaning": "双通路协同机制为提升缓解深度与延长疾病控制提供生物学依据^1。",
                "refs": [
                    "1. Researcher D, Researcher E, Researcher F, et al. Dual pathway inhibition in subtype X models. J Preclin Sci. 2024;12(4):220-231."
                ],
            },
            {
                "layout": "evidence",
                "title": "联合方案 A 将一线中位 PFS 延长至 12.0 个月",
                "evidence": [
                    "随机对照 III 期研究（ITT 人群：联合组 n = 150 vs 对照组 n = 150）^1。",
                    "独立评审评估主要终点 PFS，中位随访 15.0 个月^1。",
                ],
                "callout": [
                    "mPFS 12.0 vs 6.5 个月，HR 0.45 [95% CI 0.34–0.59]，P < 0.0001^1。",
                    "ORR 70% [95% CI 62–77]（105/150）vs 46% [95% CI 38–54]^1。",
                    "中期分析时 OS HR 0.74 [95% CI 0.52–1.05]；OS 数据尚未成熟^1。",
                ],
                "meaning": "对一线晚期亚型 X 患者而言，进展或死亡风险下降 55%，支持一线起始应用^1。",
                "refs": [
                    "1. Trialist G, Trialist H, Trialist I, et al. Phase 3 trial of regimen A in condition X. Example Clin J. 2025;42(1):10-22."
                ],
                "notes": {
                    "talking_points": ["突出主要终点 PFS HR 0.45 与 ORR 70%，同时客观交代 OS 成熟度。"],
                    "boundaries": ["中期 OS 成熟度 35%，尚未达到预设显著性边界，不能断言总生存优效。"],
                    "source_locators": ["Example Clin J 2025 PDF p.14 Fig 1A, p.16 Table 2"],
                },
            },
            {
                "layout": "evidence",
                "title": "不良事件以 1–2 级可逆反应为主且可按路径管理",
                "evidence": [
                    "常见不良事件 A 发生率 58%（3 级及以上 6%），多见于治疗前两周期^1。",
                    "不良事件 B 发生率 44%（3 级及以上 9%），经预防管理与剂量调整后可逆^1。",
                ],
                "callout": [
                    "因治疗相关不良事件永久停药率 10%（15/150）^1。",
                ],
                "meaning": "早期监测与分级剂量调整路径有助于维持患者治疗持续性^1。",
                "refs": [
                    "1. Trialist G, Trialist H, Trialist I, et al. Phase 3 trial of regimen A in condition X. Example Clin J. 2025;42(1):10-22."
                ],
            },
            {
                "layout": "summary",
                "title": "三项证据闭环支持一线规范化临床落地",
                "takeaways": [
                    "① 临床痛点明确：既往标准治疗 5 年生存率仅 12%^1。",
                    "② 疗效显著提升：联合方案 A 将中位 PFS 延长至 12.0 个月，HR 0.45 [95% CI 0.34–0.59]^2。",
                    "③ 风险路径清晰：前两周期主动监测与分级管理保障治疗依从性^2。",
                ],
                "outlook": "建议在初诊分型阶段同步识别亚型 X 并纳入标准化随访路径。",
                "refs": [
                    "1. Author A, Author B, Author C, et al. Outcomes in subtype X cohort. J Example Med. 2024;18(2):101-109.",
                    "2. Trialist G, Trialist H, Trialist I, et al. Phase 3 trial of regimen A in condition X. Example Clin J. 2025;42(1):10-22.",
                ],
            },
        ],
    }


class TestMedicalPptxEngineering(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_golden_6_slide_deck_passes_audit_geometry_and_idempotent_fix(self):
        golden_path = os.path.join(self.tmp.name, "golden.pptx")
        build_deck.build_deck(golden_6_slide_spec(), golden_path)

        audit_rep = pptx_text_audit.audit(golden_path)
        self.assertTrue(audit_rep["ok"], audit_rep)
        self.assertEqual(audit_rep["warnings"], [], audit_rep["warnings"])
        self.assertEqual(audit_rep["no_grp_locks"], 0)

        qa_rep = pptx_render_qa.run_qa(golden_path)
        self.assertTrue(qa_rep["ok"], qa_rep)
        self.assertEqual(qa_rep["slides"], 6)
        self.assertEqual(qa_rep["out_of_bounds"], [])
        self.assertEqual(qa_rep["text_overlaps"], [])

        # Repair on an already-clean golden deck must be a zero-diff idempotent no-op.
        repaired_path = os.path.join(self.tmp.name, "golden.repaired.pptx")
        fix_rep = pptx_text_audit.repair(golden_path, repaired_path)
        self.assertTrue(fix_rep["ok"], fix_rep)
        self.assertEqual(fix_rep["fix"]["parts_changed"], 0)

    def test_fix_cli_writes_fixed_copy_by_default_without_clobbering_input(self):
        dirty_path = os.path.join(self.tmp.name, "dirty.pptx")
        with zipfile.ZipFile(dirty_path, "w") as zf:
            zf.writestr("ppt/slides/slide1.xml", pptx_text_audit.SLIDE_SAMPLE)
            zf.writestr("ppt/theme/theme1.xml", pptx_text_audit.THEME_CLEAN_SAMPLE)
        with open(dirty_path, "rb") as fh:
            before_bytes = fh.read()

        script = os.path.join(PPTX_SCRIPTS_DIR, "pptx_text_audit.py")
        res = subprocess.run([sys.executable, script, dirty_path, "--fix", "--json"], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        expected_fixed = os.path.join(self.tmp.name, "dirty.fixed.pptx")
        self.assertTrue(os.path.isfile(expected_fixed))
        with open(dirty_path, "rb") as fh:
            after_bytes = fh.read()
        self.assertEqual(after_bytes, before_bytes, "input deck must not be overwritten without --in-place")

    def test_template_font_override_flag_downgrades_theme_mismatch_to_warning(self):
        deck_path = os.path.join(self.tmp.name, "client_vi.pptx")
        build_deck.build_deck(golden_6_slide_spec(), deck_path)
        # Replace theme1.xml with a client VI theme using Calibri +思源黑体
        with zipfile.ZipFile(deck_path, "r") as src:
            entries = {n: src.read(n) for n in src.namelist()}
        entries["ppt/theme/theme1.xml"] = (
            entries["ppt/theme/theme1.xml"]
            .decode("utf-8")
            .replace('typeface="Arial"', 'typeface="Calibri"')
            .replace('typeface="微软雅黑"', 'typeface="思源黑体"')
            .encode("utf-8")
        )
        with zipfile.ZipFile(deck_path, "w") as dst:
            for name, payload in entries.items():
                dst.writestr(name, payload)

        strict_rep = pptx_text_audit.audit(deck_path, allow_template_fonts=False)
        self.assertFalse(strict_rep["ok"])
        self.assertTrue(strict_rep["theme_font_issues"])

        vi_rep = pptx_text_audit.audit(deck_path, allow_template_fonts=True)
        self.assertTrue(vi_rep["ok"], vi_rep)
        self.assertEqual(vi_rep["theme_font_issues"], [])
        self.assertTrue(any("majorFont" in w for w in vi_rep["warnings"]))

    def test_negative_cases_caught_by_house_rules_linter(self):
        # 1. Slide banned phrase fails, whereas notes banned phrase was already allowed in golden_6_slide_spec.
        bad_copy = copy.deepcopy(golden_6_slide_spec())
        bad_copy["slides"][3]["meaning"] = "初步结果显示这并不等于总生存获益^1。"
        bad_copy_path = os.path.join(self.tmp.name, "bad_copy.pptx")
        build_deck.build_deck(bad_copy, bad_copy_path)
        rep = pptx_text_audit.audit(bad_copy_path)
        self.assertFalse(rep["ok"])
        self.assertGreaterEqual(len(rep["banned_wording_hits"]), 1)

        # 2. Round brackets around CI + bracketed citation [1] + DOI in reference box.
        bad_fmt = copy.deepcopy(golden_6_slide_spec())
        bad_fmt["slides"][3]["callout"] = ["mPFS 11.4 个月（95% CI 9.2–13.6）[1]。"]
        bad_fmt["slides"][3]["refs"] = ["1. Trialist G et al. Example Clin J. 2025;42:10. https://doi.org/10.1000/example-2025"]
        bad_fmt_path = os.path.join(self.tmp.name, "bad_fmt.pptx")
        build_deck.build_deck(bad_fmt, bad_fmt_path)
        rep2 = pptx_text_audit.audit(bad_fmt_path)
        self.assertFalse(rep2["ok"])
        self.assertTrue(rep2["ci_bracket_violations"])
        self.assertTrue(rep2["citation_marker_violations"])
        self.assertTrue(rep2["reference_box_violations"])

    def test_builder_rejects_fractional_and_sub_floor_sizes(self):
        with self.assertRaises(ValueError):
            build_deck.snap_whole_point(10.5)
        bad_title = copy.deepcopy(golden_6_slide_spec())
        bad_title["slides"][1]["title_size_pt"] = 16
        with self.assertRaises(ValueError):
            build_deck.build_deck(bad_title, os.path.join(self.tmp.name, "bad_title.pptx"))

    def test_new_scripts_self_tests_pass(self):
        for script_name in ("build_deck.py", "pptx_render_qa.py", "pptx_text_audit.py"):
            script_path = os.path.join(PPTX_SCRIPTS_DIR, script_name)
            res = subprocess.run([sys.executable, script_path, "--self-test"], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"{script_name} failed:\n{res.stdout}\n{res.stderr}")
            self.assertIn('"ok": true', res.stdout)


if __name__ == "__main__":
    unittest.main()
