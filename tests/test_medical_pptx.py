"""End-to-end golden-deck, adversarial linter, builder, and render-QA tests for medical-pptx-writing."""
from __future__ import annotations

import copy
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PPTX_SKILL_DIR = os.path.join(ROOT, "skills", "medical-pptx-writing")
PPTX_SCRIPTS_DIR = os.path.join(PPTX_SKILL_DIR, "scripts")
sys.path.insert(0, PPTX_SCRIPTS_DIR)

import build_deck  # noqa: E402
import pptx_render_qa  # noqa: E402
import pptx_text_audit  # noqa: E402


def _make_png(width: int, height: int) -> bytes:
    """Create a valid minimal RGB PNG of (width x height) using Python stdlib only."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    row = b"\x00" + (b"\x0f\x4c\x81" * width)
    idat = zlib.compress(row * height)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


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
                "title": "不良事件以 1–2 级为主且可按路径管理",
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
        self.assertEqual(audit_rep["off_ladder_sizes"], 0)
        self.assertEqual(audit_rep["sizeless_runs"], 0)

        qa_rep = pptx_render_qa.run_qa(golden_path)
        self.assertTrue(qa_rep["ok"], qa_rep)
        self.assertEqual(qa_rep["slides"], 6)
        self.assertEqual(qa_rep["out_of_bounds"], [])
        self.assertEqual(qa_rep["text_overlaps"], [])
        self.assertEqual(qa_rep["text_overflows"], [])

        repaired_path = os.path.join(self.tmp.name, "golden.repaired.pptx")
        fix_rep = pptx_text_audit.repair(golden_path, repaired_path)
        self.assertTrue(fix_rep["ok"], fix_rep)
        self.assertEqual(fix_rep["fix"]["parts_changed"], 0)

    def test_native_table_and_aspect_preserving_image_with_credit(self):
        img_path = os.path.join(self.tmp.name, "km_plot.png")
        with open(img_path, "wb") as fh:
            fh.write(_make_png(240, 120))  # exact 2:1 aspect ratio

        spec = {
            "title": "Table and Image Deck",
            "slides": [
                {
                    "layout": "evidence",
                    "title": "联合方案 A 在主要与次要终点均展现获益",
                    "evidence": {
                        "table": {
                            "headers": ["终点指标", "联合组 (n = 150)", "对照组 (n = 150)"],
                            "rows": [
                                ["中位 PFS", "12.0 个月 [95% CI 10.2–14.1]^1", "6.5 个月 [95% CI 5.6–7.4]^1"],
                                ["ORR", "70% [95% CI 62–77]^1", "46% [95% CI 38–54]^1"],
                            ],
                            "col_weights": [1.2, 1.4, 1.4],
                            "size_pt": 11,
                        }
                    },
                    "callout": {
                        "image": {
                            "path": img_path,
                            "credit": "Adapted from Author A et al., 2024^1",
                        }
                    },
                    "meaning": "终点表格与生存曲线一致支持一线起始治疗^1。",
                    "refs": [
                        "1. Author A, Author B, et al. Phase 3 study in condition X. Example Clin J. 2024;40(2):101-112."
                    ],
                }
            ],
        }
        out = os.path.join(self.tmp.name, "table_img.pptx")
        build_deck.build_deck(spec, out)

        self.assertTrue(pptx_text_audit.audit(out)["ok"], pptx_text_audit.audit(out))
        qa_rep = pptx_render_qa.run_qa(out)
        self.assertTrue(qa_rep["ok"], qa_rep)

        with zipfile.ZipFile(out) as zf:
            self.assertIn("ppt/media/image1.png", zf.namelist())
            root = ET.fromstring(zf.read("ppt/slides/slide1.xml"))
        ext = root.find(".//{http://schemas.openxmlformats.org/presentationml/2006/main}pic"
                        "//{http://schemas.openxmlformats.org/drawingml/2006/main}ext")
        self.assertIsNotNone(ext)
        ratio = int(ext.attrib["cx"]) / int(ext.attrib["cy"])
        self.assertAlmostEqual(ratio, 2.0, places=2)

    def test_bad_spec_leaves_zero_partial_file_and_truncated_zip_fails_both_gates(self):
        guard = os.path.join(self.tmp.name, "guard.pptx")
        bad = golden_6_slide_spec()
        bad["slides"][2]["layout"] = "nonexistent_layout"
        with self.assertRaises(ValueError):
            build_deck.build_deck(bad, guard)
        self.assertFalse(os.path.exists(guard), "failed build must not leave a partial .pptx file")

        # Simulate a truncated zip with slide1.xml & slide2.xml but missing presentation.xml
        trunc = os.path.join(self.tmp.name, "trunc.pptx")
        valid = os.path.join(self.tmp.name, "valid.pptx")
        build_deck.build_deck(build_deck.starter_spec(), valid)
        with zipfile.ZipFile(valid) as src, zipfile.ZipFile(trunc, "w") as dst:
            for part in ("ppt/theme/theme1.xml", "ppt/slides/slide1.xml", "ppt/slides/slide2.xml"):
                dst.writestr(part, src.read(part))
        self.assertFalse(pptx_text_audit.audit(trunc)["ok"])
        self.assertTrue(pptx_text_audit.audit(trunc)["package_integrity_issues"])
        self.assertFalse(pptx_render_qa.run_qa(trunc)["ok"])
        self.assertTrue(pptx_render_qa.run_qa(trunc)["package_integrity_issues"])

    def test_refs_overflow_caught_by_textfit(self):
        over = golden_6_slide_spec()
        over["slides"][1]["refs"] = [
            f"{i}. Author A, Author B, Author C, Author D, Author E, Author F, et al. Multicentre trial report {i} in condition X. Example Clin J. 2024;40({i}):100-118."
            for i in range(1, 7)
        ]
        over_path = os.path.join(self.tmp.name, "over_refs.pptx")
        build_deck.build_deck(over, over_path)
        qa = pptx_render_qa.run_qa(over_path)
        self.assertFalse(qa["ok"])
        self.assertTrue(any("refs" in msg for msg in qa["text_overflows"]), qa["text_overflows"])

    def test_table_cell_violations_caught_by_house_rules_linter(self):
        spec = copy.deepcopy(golden_6_slide_spec())
        spec["slides"][1]["evidence"] = {
            "table": {
                "headers": ["组别", "结果"],
                "rows": [["对照组", "并非所有患者获益 (95% CI 1.0–2.0) [1]"]],
            }
        }
        path = os.path.join(self.tmp.name, "bad_table.pptx")
        build_deck.build_deck(spec, path)
        rep = pptx_text_audit.audit(path)
        self.assertFalse(rep["ok"])
        self.assertTrue(rep["ci_bracket_violations"])
        self.assertTrue(rep["citation_marker_violations"])
        self.assertTrue(rep["banned_wording_hits"])

    def test_sizeless_runs_off_ladder_13pt_and_18pt_title_are_hard_errors(self):
        base = os.path.join(self.tmp.name, "base.pptx")
        build_deck.build_deck(build_deck.starter_spec(), base)
        with zipfile.ZipFile(base) as zf:
            entries = {n: zf.read(n) for n in zf.namelist()}

        # 1. Off-ladder 13pt (sz="1300")
        p_13 = os.path.join(self.tmp.name, "off13.pptx")
        e13 = dict(entries)
        e13["ppt/slides/slide3.xml"] = e13["ppt/slides/slide3.xml"].replace(b'sz="1400"', b'sz="1300"', 1)
        with zipfile.ZipFile(p_13, "w") as zf:
            for k, v in e13.items():
                zf.writestr(k, v)
        rep13 = pptx_text_audit.audit(p_13)
        self.assertFalse(rep13["ok"])
        self.assertGreater(rep13["off_ladder_sizes"], 0)
        self.assertTrue(pptx_text_audit.audit(p_13, allow_inherited_sizes=True)["ok"])

        # 2. Sizeless run
        p_nosz = os.path.join(self.tmp.name, "nosz.pptx")
        enosz = dict(entries)
        enosz["ppt/slides/slide3.xml"] = enosz["ppt/slides/slide3.xml"].replace(b' sz="1400"', b"", 1)
        with zipfile.ZipFile(p_nosz, "w") as zf:
            for k, v in enosz.items():
                zf.writestr(k, v)
        rep_nosz = pptx_text_audit.audit(p_nosz)
        self.assertFalse(rep_nosz["ok"])
        self.assertGreater(rep_nosz["sizeless_runs"], 0)
        self.assertTrue(pptx_text_audit.audit(p_nosz, allow_inherited_sizes=True)["ok"])

        # 3. 18pt title placeholder stays a hard error even with allow_inherited_sizes
        p_t18 = os.path.join(self.tmp.name, "title18.pptx")
        et18 = dict(entries)
        et18["ppt/slides/slide3.xml"] = et18["ppt/slides/slide3.xml"].replace(b'sz="2400"', b'sz="1800"', 1)
        with zipfile.ZipFile(p_t18, "w") as zf:
            for k, v in et18.items():
                zf.writestr(k, v)
        rep_t18 = pptx_text_audit.audit(p_t18, allow_inherited_sizes=True)
        self.assertFalse(rep_t18["ok"])
        self.assertTrue(rep_t18["title_floor_violations"])

    def test_overlong_title_rejected_in_preflight(self):
        spec = copy.deepcopy(golden_6_slide_spec())
        spec["slides"][1]["title"] = "这是一个远远超过二十个汉字上限的超长医学幻灯片标题用来测试构建器预检拦截能力"
        out = os.path.join(self.tmp.name, "long_title.pptx")
        with self.assertRaises(ValueError):
            build_deck.build_deck(spec, out)
        self.assertFalse(os.path.exists(out))
        build_deck.build_deck(spec, out, allow_long_titles=True)
        self.assertTrue(os.path.isfile(out))

    def test_fix_cli_writes_fixed_copy_by_default_without_clobbering_input(self):
        dirty_path = os.path.join(self.tmp.name, "dirty.pptx")
        with zipfile.ZipFile(dirty_path, "w") as zf:
            zf.writestr("[Content_Types].xml", pptx_text_audit.MINIMAL_CONTENT_TYPES)
            zf.writestr("ppt/presentation.xml", pptx_text_audit.MINIMAL_PRESENTATION_1)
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
        bad_copy = copy.deepcopy(golden_6_slide_spec())
        bad_copy["slides"][3]["meaning"] = "初步结果显示这并不等于总生存获益^1。"
        bad_copy_path = os.path.join(self.tmp.name, "bad_copy.pptx")
        build_deck.build_deck(bad_copy, bad_copy_path)
        rep = pptx_text_audit.audit(bad_copy_path)
        self.assertFalse(rep["ok"])
        self.assertGreaterEqual(len(rep["banned_wording_hits"]), 1)

        bad_fmt = copy.deepcopy(golden_6_slide_spec())
        bad_fmt["slides"][3]["callout"] = ["mPFS 12.0 个月（95% CI 9.2–14.6）[1]。"]
        bad_fmt["slides"][3]["refs"] = ["1. Trialist G et al. Example Clin J. 2025;42:10. https://doi.org/10.1000/example-2025"]
        bad_fmt_path = os.path.join(self.tmp.name, "bad_fmt.pptx")
        build_deck.build_deck(bad_fmt, bad_fmt_path)
        rep2 = pptx_text_audit.audit(bad_fmt_path)
        self.assertFalse(rep2["ok"])
        self.assertTrue(rep2["ci_bracket_violations"])
        self.assertTrue(rep2["citation_marker_violations"])
        self.assertTrue(rep2["reference_box_violations"])

    def test_docs_zone_alignment_schema_and_gate6_require_render(self):
        schema_path = os.path.join(PPTX_SKILL_DIR, "assets", "blueprint.schema.json")
        self.assertTrue(os.path.isfile(schema_path))

        with open(os.path.join(PPTX_SKILL_DIR, "references", "page-kit.md"), encoding="utf-8") as fh:
            page_kit = fh.read()
        self.assertIn("house-rules.md", page_kit)
        self.assertIn("layouts.json", page_kit)
        for stale in ("0–12%", "12–76%", "86–94%"):
            self.assertNotIn(stale, page_kit)

        for rel in (("SKILL.md",), ("references", "house-rules.md"), ("references", "delivery-and-qa.md")):
            with open(os.path.join(PPTX_SKILL_DIR, *rel), encoding="utf-8") as fh:
                content = fh.read()
            self.assertIn("--require-render", content, rel)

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
