#!/usr/bin/env python3
"""Audit and repair a medical .pptx package against house rules.

Covers both low-level OOXML text hygiene and deck-level medical house rules:
  1. Per-run proofing language (`zh-CN` vs `en-US`) across slides, notes,
     layouts, masters, charts (`ppt/charts/chart*.xml`), diagrams
     (`ppt/diagrams/data*.xml`), and `<a:fld>` fields, plus `<a:endParaRPr>`.
  2. Stale spell-check flags (`err="1"`).
  3. Whole-point font sizes (`sz` divisible by 100) and size floors (slide text
     >= 7 pt; title placeholders >= 20 pt).
  4. Grouping locks (`noGrp="1"` must be 0).
  5. Theme fonts in `ppt/theme/theme*.xml` (`Arial` + `微软雅黑`, unless
     `--allow-template-fonts` is passed for a locked client VI template).
  6. Confidence-interval brackets (`[95% CI ...]` required; `(95% CI ...)` /
     `（95% CI ...）` rejected).
  7. Citation markers (bare superscripts before sentence-ending punctuation;
     bracketed `[1]` or post-punctuation superscripts rejected on slides).
  8. Slide-canvas forbidden wording loaded from `references/evidence-and-claims.md`
     (speaker notes are exempt so limits can be stated plainly there).
  9. Bottom-left reference box rules (no DOI, URL, access-date filler; warn on
     split reference boxes or non-8pt/7pt sizes).

Usage:
  python3 scripts/pptx_text_audit.py deck.pptx
  python3 scripts/pptx_text_audit.py deck.pptx --json
  python3 scripts/pptx_text_audit.py deck.pptx --fix                     # writes deck.fixed.pptx
  python3 scripts/pptx_text_audit.py deck.pptx --fix --output out.pptx
  python3 scripts/pptx_text_audit.py deck.pptx --fix --in-place
  python3 scripts/pptx_text_audit.py --self-test

Exit codes: 0 clean (or fixed cleanly), 1 findings remain, 2 unreadable file.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(SCRIPT_DIR)
CLAIMS_REF_PATH = os.path.join(SKILL_DIR, "references", "evidence-and-claims.md")

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "dgm": "http://schemas.openxmlformats.org/drawingml/2006/diagram",
}

CJK_RE = re.compile(
    "[\u2e80-\u2fff\u3000-\u303f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff"
    "\uf900-\ufaff\uff00-\uffef]"
)
TEXT_PART_RE = re.compile(
    r"^ppt/(?:slides/slide|notesSlides/notesSlide|slideLayouts/slideLayout|"
    r"slideMasters/slideMaster|notesMasters/notesMaster|charts/chart|"
    r"diagrams/data)\d+\.xml$"
)
SLIDE_PART_RE = re.compile(r"^ppt/slides/slide\d+\.xml$")
AUDIENCE_CANVAS_RE = re.compile(r"^ppt/(?:slides/slide|charts/chart|diagrams/data)\d+\.xml$")
THEME_PART_RE = re.compile(r"^ppt/theme/theme\d+\.xml$")

RUN_OR_FLD_RE = re.compile(r"<a:(r|fld)(\b[^>]*)>(.*?)</a:\1>", re.S)
PARA_RE = re.compile(r"<a:p(\b[^>]*)>(.*?)</a:p>", re.S)
SHAPE_RE = re.compile(r"<p:sp\b.*?</p:sp>", re.S)
TITLE_PH_RE = re.compile(r'<p:ph\b[^>]*\btype="(?:title|ctrTitle)"')
T_RE = re.compile(r"(<a:t\b[^>]*>)(.*?)(</a:t>)", re.S)
RPR_OPEN_RE = re.compile(r"<a:rPr\b[^>]*?(?:/>|>)")
LANG_ATTR_RE = re.compile(r'\blang="([^"]*)"')
ERR_ATTR_RE = re.compile(r'\s+err="1"')
ENDPARA_RE = re.compile(r"<a:endParaRPr\b[^>]*?(?:/>|>)")
SZ_ATTR_RE = re.compile(r'\bsz="(\d+)"')
SZ_TAG_RE = re.compile(r"<a:(?:rPr|endParaRPr|defRPr)\b[^>]*?(?:/>|>)")
NOGRP_RE = re.compile(r'\bnoGrp="1"')

WRONG_CI_BRACKET_RE = re.compile(r"[（(]\s*(?:95|90|99)\s*%\s*CI\b", re.I)
BRACKET_CITATION_RE = re.compile(r"\[(\d{1,2}(?:\s*[,，\-–]\s*\d{1,2})*)\]")
SENTENCE_END_PUNCT = tuple("。！？；.!?;")
REF_FORBIDDEN_RE = re.compile(
    r"(?:\b10\.\d{4,9}/\S+|\bdoi\s*:|\bhttps?://|Available from:|accessed on|在线查看|查看原文)",
    re.I,
)
REF_LIKE_TEXT_RE = re.compile(r"\b(?:19|20)\d{2}\s*;|\bet al\b", re.I)

FALLBACK_BANNED_PHRASES = (
    "不能推出", "不能证明", "不能仅凭", "只能证明", "不能据以", "不足以说明",
    "不能简单说", "不能解释", "不能断言", "不能认定", "不能确定", "不能确认",
    "不能保证", "不能承诺", "不能断定", "不能当作", "不能当做", "不能视为",
    "不能直接", "不能只看", "无法说明", "无法证明", "不等于", "不等同于",
    "并非", "并不是", "而不是", "不代表", "不构成", "未必", "尚不能",
    "还不能", "更准确地说", "仅供参考", "仅供内部使用", "本材料不构成医疗建议",
    "请咨询专业医师", "尚需进一步验证", "有待证实", "初步结果显示", "可能有效",
    "for reference only", "not medical advice", "further validation is needed",
    "所有患者", "全人群", "同类药物均可", "class effect", "真实世界同样有效",
)

ZH = "zh-CN"
EN = "en-US"
SLIDE_FLOOR_CENTIPT = 700
TITLE_FLOOR_CENTIPT = 2000
DEFAULT_SLIDE_CY = 6858000


def load_banned_phrases(ref_path: str = CLAIMS_REF_PATH) -> tuple[str, ...]:
    """Parse banned phrases from references/evidence-and-claims.md when present."""
    if not os.path.isfile(ref_path):
        return FALLBACK_BANNED_PHRASES
    with open(ref_path, "r", encoding="utf-8") as handle:
        text = handle.read()
    match = re.search(r"## Forbidden slide wording\s+(.*?)(?:\n### |\n## |\Z)", text, re.S)
    if not match:
        return FALLBACK_BANNED_PHRASES
    phrases: list[str] = []
    for line in match.group(1).splitlines():
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        _, _, payload = stripped.partition(":")
        if not payload:
            continue
        for token in re.split(r"[、；;,]", payload):
            cleaned = token.strip().strip(".。")
            if not cleaned or "…" in cleaned or "..." in cleaned:
                continue
            phrases.append(cleaned)
    # Keep ellipsis prefix patterns explicitly as prefix checks too.
    for extra in ("可推广至",):
        if extra not in phrases:
            phrases.append(extra)
    return tuple(dict.fromkeys(phrases)) if phrases else FALLBACK_BANNED_PHRASES


def _unescape_xml_text(raw: str) -> str:
    return (
        raw.replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&apos;", "'")
        .replace("&amp;", "&")
    )


def expected_lang(text: str) -> str:
    """Chinese text (including mixed CJK/Latin runs) is proofed as Chinese."""
    return ZH if CJK_RE.search(text) else EN


def _tag_without_err(tag: str, stats: dict) -> str:
    if ERR_ATTR_RE.search(tag):
        stats["err_removed"] += 1
        return ERR_ATTR_RE.sub("", tag)
    return tag


def _set_lang(tag: str, lang: str, stats: dict) -> str:
    current = LANG_ATTR_RE.search(tag)
    if current and current.group(1) == lang:
        return tag
    if current:
        stats["lang_changed"] += 1
        return LANG_ATTR_RE.sub('lang="%s"' % lang, tag, count=1)
    stats["lang_added"] += 1
    closed = "/>" if tag.endswith("/>") else ">"
    return tag[: -len(closed)] + ' lang="%s"%s' % (lang, closed)


def _fix_run_or_fld(kind: str, attrs: str, body: str, stats: dict) -> str:
    text_match = T_RE.search(body)
    if not text_match:
        return f"<a:{kind}{attrs}>{body}</a:{kind}>"
    text = _unescape_xml_text(text_match.group(2))
    lang = expected_lang(text)
    rpr = RPR_OPEN_RE.search(body)
    if rpr:
        tag = _tag_without_err(rpr.group(0), stats)
        tag = _set_lang(tag, lang, stats)
        new_body = body[: rpr.start()] + tag + body[rpr.end():]
        return f"<a:{kind}{attrs}>{new_body}</a:{kind}>"
    stats["lang_added"] += 1
    return f'<a:{kind}{attrs}><a:rPr lang="{lang}"/>{body}</a:{kind}>'


def _fix_paragraph(p_attrs: str, body: str, stats: dict) -> str:
    new_body = RUN_OR_FLD_RE.sub(
        lambda m: _fix_run_or_fld(m.group(1), m.group(2), m.group(3), stats),
        body,
    )
    texts = [_unescape_xml_text(t) for t in re.findall(r"<a:t\b[^>]*>(.*?)</a:t>", new_body, re.S)]
    joined = "".join(texts)
    lang = expected_lang(joined)

    if ENDPARA_RE.search(new_body):
        def fix_end(match):
            tag = _tag_without_err(match.group(0), stats)
            return _set_lang(tag, lang, stats)
        new_body = ENDPARA_RE.sub(fix_end, new_body)
    elif texts:
        stats["lang_added"] += 1
        new_body = f'{new_body}<a:endParaRPr lang="{lang}"/>'
    return f"<a:p{p_attrs}>{new_body}</a:p>"


def round_size(value: int, floor_centipt: int = 100) -> int:
    """Whole points only, half up: 10.5 pt -> 11 pt, respecting floor_centipt."""
    rounded = int((value / 100.0) + 0.5) * 100
    return max(floor_centipt, rounded)


def _fix_sizes_in_fragment(xml_fragment: str, stats: dict, floor_centipt: int) -> str:
    def fix_tag(match):
        tag = match.group(0)

        def repl(attr):
            value = int(attr.group(1))
            target = round_size(value, floor_centipt=floor_centipt)
            if target == value:
                return attr.group(0)
            stats["size_rounded"] += 1
            return 'sz="%d"' % target

        return SZ_ATTR_RE.sub(repl, tag)

    return SZ_TAG_RE.sub(fix_tag, xml_fragment)


def fix_sizes(xml: str, stats: dict, *, is_slide: bool = False) -> str:
    if not is_slide:
        return _fix_sizes_in_fragment(xml, stats, floor_centipt=100)

    def fix_shape(match):
        shape_xml = match.group(0)
        floor = TITLE_FLOOR_CENTIPT if TITLE_PH_RE.search(shape_xml) else SLIDE_FLOOR_CENTIPT
        return _fix_sizes_in_fragment(shape_xml, stats, floor_centipt=floor)

    updated = SHAPE_RE.sub(fix_shape, xml)
    # Catch chart/diagram or non-p:sp tags on the part as well.
    if "<p:sp" not in xml:
        updated = _fix_sizes_in_fragment(updated, stats, floor_centipt=SLIDE_FLOOR_CENTIPT)
    return updated


def audit_sizes(xml: str):
    counts: dict[int, int] = {}
    for tag in SZ_TAG_RE.findall(xml):
        for raw in SZ_ATTR_RE.findall(tag):
            value = int(raw)
            counts[value] = counts.get(value, 0) + 1
    fractional = {value: count for value, count in counts.items() if value % 100}
    return counts, fractional


def fix_xml(xml: str, *, is_slide: bool = False):
    stats = {"lang_added": 0, "lang_changed": 0, "err_removed": 0, "size_rounded": 0, "nogrp_removed": 0}
    new_xml = PARA_RE.sub(lambda m: _fix_paragraph(m.group(1), m.group(2), stats), xml)
    new_xml = fix_sizes(new_xml, stats, is_slide=is_slide)
    nogrp_hits = len(NOGRP_RE.findall(new_xml))
    if nogrp_hits:
        new_xml = NOGRP_RE.sub("", new_xml)
        stats["nogrp_removed"] += nogrp_hits
    return new_xml, stats


def audit_xml(xml: str, *, is_audience_canvas: bool = False):
    report = {
        "runs": 0,
        "missing_lang": 0,
        "wrong_lang": 0,
        "err_flags": 0,
        "non_integer_sizes": 0,
        "below_floor_sizes": 0,
        "no_grp_locks": len(NOGRP_RE.findall(xml)),
        "size_examples": [],
        "examples": [],
    }
    for _p_attrs, para in PARA_RE.findall(xml):
        for _kind, _attrs, body in RUN_OR_FLD_RE.findall(para):
            text_match = T_RE.search(body)
            if not text_match:
                continue
            report["runs"] += 1
            text = _unescape_xml_text(text_match.group(2))
            want = expected_lang(text)
            rpr = RPR_OPEN_RE.search(body)
            lang = LANG_ATTR_RE.search(rpr.group(0)) if rpr else None
            if lang is None:
                report["missing_lang"] += 1
                if len(report["examples"]) < 10:
                    report["examples"].append(
                        {"text": text[:40], "issue": "missing lang", "expected": want}
                    )
            elif lang.group(1) != want:
                report["wrong_lang"] += 1
                if len(report["examples"]) < 10:
                    report["examples"].append(
                        {
                            "text": text[:40],
                            "issue": "lang mismatch",
                            "found": lang.group(1),
                            "expected": want,
                        }
                    )
        report["err_flags"] += len(ERR_ATTR_RE.findall(para))
    counts, fractional = audit_sizes(xml)
    report["non_integer_sizes"] = sum(fractional.values())
    if is_audience_canvas:
        report["below_floor_sizes"] = sum(
            count for value, count in counts.items() if value < SLIDE_FLOOR_CENTIPT
        )
    report["size_examples"] = sorted(
        ("%.2f pt x%d" % (value / 100.0, count)) for value, count in fractional.items()
    )[:12]
    return report


def _audit_theme_fonts(xml: str) -> list[str]:
    issues: list[str] = []
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return ["theme XML could not be parsed"]
    for slot_tag, slot_label in (("majorFont", "majorFont"), ("minorFont", "minorFont")):
        node = root.find(f".//a:{slot_tag}", NS)
        if node is None:
            issues.append(f"{slot_label}: missing")
            continue
        latin = node.find("a:latin", NS)
        ea = node.find("a:ea", NS)
        latin_face = latin.attrib.get("typeface", "") if latin is not None else ""
        ea_face = ea.attrib.get("typeface", "") if ea is not None else ""
        if latin_face != "Arial":
            issues.append(f"{slot_label}: latin typeface is {latin_face!r}, expected 'Arial'")
        if ea_face not in ("微软雅黑", "Microsoft YaHei"):
            issues.append(f"{slot_label}: ea typeface is {ea_face!r}, expected '微软雅黑'")
    return issues


def _slide_height(archive: zipfile.ZipFile) -> int:
    if "ppt/presentation.xml" not in archive.namelist():
        return DEFAULT_SLIDE_CY
    try:
        root = ET.fromstring(archive.read("ppt/presentation.xml"))
        sld_sz = root.find("p:sldSz", NS)
        if sld_sz is not None and "cy" in sld_sz.attrib:
            return int(sld_sz.attrib["cy"])
    except (ET.ParseError, ValueError):
        pass
    return DEFAULT_SLIDE_CY


def _audit_slide_house_rules(
    part: str,
    xml: str,
    slide_cy: int,
    banned_phrases: tuple[str, ...],
) -> dict:
    findings = {
        "ci_bracket_violations": [],
        "citation_marker_violations": [],
        "banned_wording_hits": [],
        "reference_box_violations": [],
        "warnings": [],
    }
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return findings

    ref_shapes_on_slide = 0
    for sp in root.findall(".//p:sp", NS):
        ph = sp.find("./p:nvSpPr/p:nvPr/p:ph", NS)
        ph_type = ph.attrib.get("type", "") if ph is not None else ""
        xfrm = sp.find("./p:spPr/a:xfrm", NS)
        off = xfrm.find("a:off", NS) if xfrm is not None else None
        y_pos = int(off.attrib["y"]) if off is not None and "y" in off.attrib else None

        paragraphs_text: list[str] = []
        run_sizes: list[int] = []
        for p_elem in sp.findall(".//a:p", NS):
            runs_info: list[tuple[str, bool]] = []
            for child in list(p_elem):
                local = child.tag.rsplit("}", 1)[-1]
                if local not in ("r", "fld"):
                    continue
                t_elem = child.find("a:t", NS)
                txt = (t_elem.text or "") if t_elem is not None else ""
                rpr = child.find("a:rPr", NS)
                is_super = False
                if rpr is not None:
                    if "sz" in rpr.attrib:
                        try:
                            run_sizes.append(int(rpr.attrib["sz"]))
                        except ValueError:
                            pass
                    baseline = rpr.attrib.get("baseline", "0")
                    try:
                        is_super = int(baseline) > 0
                    except ValueError:
                        is_super = baseline.endswith("%") and not baseline.startswith(("0", "-"))
                runs_info.append((txt, is_super))

            para_str = "".join(t for t, _ in runs_info)
            if not para_str.strip():
                continue
            paragraphs_text.append(para_str)

            # Check superscript position relative to sentence-ending punctuation.
            for idx, (txt, is_super) in enumerate(runs_info):
                if is_super and txt.strip():
                    prev_text = "".join(t for t, _ in runs_info[:idx]).rstrip()
                    if prev_text.endswith(SENTENCE_END_PUNCT):
                        findings["citation_marker_violations"].append(
                            f"{part}: superscript {txt.strip()!r} placed after sentence-ending punctuation in {para_str[:50]!r}"
                        )
                    if re.search(r"[\[\]()（）]", txt):
                        findings["citation_marker_violations"].append(
                            f"{part}: superscript marker {txt.strip()!r} must be bare digits without brackets"
                        )

        full_shape_text = "\n".join(paragraphs_text)
        if not full_shape_text.strip():
            continue

        # Title floor advisory/check.
        if ph_type in ("title", "ctrTitle") and run_sizes and min(run_sizes) < TITLE_FLOOR_CENTIPT:
            findings["warnings"].append(
                f"{part}: title placeholder has font size {min(run_sizes) / 100:.0f} pt (< 20 pt floor)"
            )

        # Determine whether this shape is a bottom reference box.
        is_bottom_zone = y_pos is not None and slide_cy > 0 and (y_pos / slide_cy) >= 0.78
        is_ref_box = is_bottom_zone and (
            REF_LIKE_TEXT_RE.search(full_shape_text) is not None
            or (run_sizes and max(run_sizes) <= 900)
        )

        if is_ref_box:
            ref_shapes_on_slide += 1
            bad_ref = REF_FORBIDDEN_RE.search(full_shape_text)
            if bad_ref:
                findings["reference_box_violations"].append(
                    f"{part}: forbidden identifier/filler {bad_ref.group(0)!r} in bottom reference box"
                )
            bad_ref_sizes = [s for s in run_sizes if s not in (700, 800)]
            if bad_ref_sizes:
                findings["warnings"].append(
                    f"{part}: reference box uses {sorted({s // 100 for s in bad_ref_sizes})} pt (expected 8 pt default, 7 pt minimum)"
                )
        else:
            # Slide copy checks (titles, body, callouts, meaning lines).
            for match in WRONG_CI_BRACKET_RE.finditer(full_shape_text):
                findings["ci_bracket_violations"].append(
                    f"{part}: round brackets around CI ({match.group(0)!r}) in {full_shape_text[:50]!r}"
                )
            for match in BRACKET_CITATION_RE.finditer(full_shape_text):
                findings["citation_marker_violations"].append(
                    f"{part}: bracketed citation marker {match.group(0)!r} in {full_shape_text[:50]!r}"
                )

        # Banned wording check applies to every shape on the slide canvas.
        lowered = full_shape_text.lower()
        for phrase in banned_phrases:
            if phrase.isascii():
                hit = phrase.lower() in lowered
            else:
                hit = phrase in full_shape_text
            if hit:
                findings["banned_wording_hits"].append(
                    f"{part}: banned phrase {phrase!r} in {full_shape_text[:50]!r}"
                )

    if ref_shapes_on_slide > 1:
        findings["reference_box_violations"].append(
            f"{part}: {ref_shapes_on_slide} separate reference text boxes in bottom zone (must be one single text box)"
        )

    return findings


def _audit_chart_or_diagram_rules(
    part: str,
    xml: str,
    banned_phrases: tuple[str, ...],
) -> dict:
    findings = {
        "ci_bracket_violations": [],
        "banned_wording_hits": [],
    }
    texts = [_unescape_xml_text(t) for t in re.findall(r"<(?:a|c):t\b[^>]*>(.*?)</(?:a|c):t>", xml, re.S)]
    joined = " ".join(t.strip() for t in texts if t.strip())
    if not joined:
        return findings
    for match in WRONG_CI_BRACKET_RE.finditer(joined):
        findings["ci_bracket_violations"].append(f"{part}: round brackets around CI ({match.group(0)!r})")
    lowered = joined.lower()
    for phrase in banned_phrases:
        hit = (phrase.lower() in lowered) if phrase.isascii() else (phrase in joined)
        if hit:
            findings["banned_wording_hits"].append(f"{part}: banned phrase {phrase!r}")
    return findings


def _text_parts(names):
    return [name for name in names if TEXT_PART_RE.match(name)]


def _merge(reports):
    total = {
        "runs": 0,
        "missing_lang": 0,
        "wrong_lang": 0,
        "err_flags": 0,
        "non_integer_sizes": 0,
        "below_floor_sizes": 0,
        "no_grp_locks": 0,
        "size_examples": [],
        "examples": [],
    }
    for part, rep in reports.items():
        for key in (
            "runs",
            "missing_lang",
            "wrong_lang",
            "err_flags",
            "non_integer_sizes",
            "below_floor_sizes",
            "no_grp_locks",
        ):
            total[key] += rep[key]
        for item in rep["size_examples"]:
            value_key = item.split(" pt")[0]
            if any(existing.startswith(value_key + " pt") for existing in total["size_examples"]):
                continue
            if len(total["size_examples"]) < 12:
                total["size_examples"].append(item)
        for item in rep["examples"]:
            if len(total["examples"]) < 10:
                total["examples"].append(dict(item, part=part))
    return total


def audit(path: str, *, allow_template_fonts: bool = False) -> dict:
    banned_phrases = load_banned_phrases()
    theme_font_issues: list[str] = []
    ci_bracket_violations: list[str] = []
    citation_marker_violations: list[str] = []
    banned_wording_hits: list[str] = []
    reference_box_violations: list[str] = []
    warnings: list[str] = []

    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        slide_cy = _slide_height(archive)
        reports = {}
        for name in _text_parts(names):
            xml = archive.read(name).decode("utf-8")
            is_canvas = AUDIENCE_CANVAS_RE.match(name) is not None
            reports[name] = audit_xml(xml, is_audience_canvas=is_canvas)
            if SLIDE_PART_RE.match(name):
                hr = _audit_slide_house_rules(name, xml, slide_cy, banned_phrases)
                ci_bracket_violations.extend(hr["ci_bracket_violations"])
                citation_marker_violations.extend(hr["citation_marker_violations"])
                banned_wording_hits.extend(hr["banned_wording_hits"])
                reference_box_violations.extend(hr["reference_box_violations"])
                warnings.extend(hr["warnings"])
            elif is_canvas:
                cr = _audit_chart_or_diagram_rules(name, xml, banned_phrases)
                ci_bracket_violations.extend(cr["ci_bracket_violations"])
                banned_wording_hits.extend(cr["banned_wording_hits"])

        for name in sorted(n for n in names if THEME_PART_RE.match(n)):
            issues = _audit_theme_fonts(archive.read(name).decode("utf-8"))
            if issues:
                tagged = [f"{name}: {issue}" for issue in issues]
                if allow_template_fonts:
                    warnings.extend(tagged)
                else:
                    theme_font_issues.extend(tagged)

    total = _merge(reports)
    total["file"] = path
    total["parts"] = len(reports)
    total["theme_font_issues"] = theme_font_issues
    total["ci_bracket_violations"] = ci_bracket_violations
    total["citation_marker_violations"] = citation_marker_violations
    total["banned_wording_hits"] = banned_wording_hits
    total["reference_box_violations"] = reference_box_violations
    total["warnings"] = warnings
    total["ok"] = (
        total["missing_lang"] == 0
        and total["wrong_lang"] == 0
        and total["err_flags"] == 0
        and total["non_integer_sizes"] == 0
        and total["below_floor_sizes"] == 0
        and total["no_grp_locks"] == 0
        and not theme_font_issues
        and not ci_bracket_violations
        and not citation_marker_violations
        and not banned_wording_hits
        and not reference_box_violations
    )
    return total


def default_fixed_path(path: str) -> str:
    root, ext = os.path.splitext(path)
    return f"{root}.fixed{ext or '.pptx'}"


def repair(path: str, output: str, *, allow_template_fonts: bool = False) -> dict:
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        text_parts = set(_text_parts(names))
        changed = {}
        stats = {
            "lang_added": 0,
            "lang_changed": 0,
            "err_removed": 0,
            "size_rounded": 0,
            "nogrp_removed": 0,
            "parts_changed": 0,
        }
        for name in text_parts:
            original = archive.read(name).decode("utf-8")
            is_slide = AUDIENCE_CANVAS_RE.match(name) is not None
            fixed, part_stats = fix_xml(original, is_slide=is_slide)
            for key in ("lang_added", "lang_changed", "err_removed", "size_rounded", "nogrp_removed"):
                stats[key] += part_stats[key]
            if fixed != original:
                changed[name] = fixed
                stats["parts_changed"] += 1

        if not changed:
            if os.path.abspath(path) != os.path.abspath(output):
                shutil.copyfile(path, output)
            result = audit(output, allow_template_fonts=allow_template_fonts)
            result["fix"] = stats
            return result

        handle, temp_path = tempfile.mkstemp(suffix=".pptx")
        os.close(handle)
        try:
            with zipfile.ZipFile(temp_path, "w") as target:
                for name in names:
                    info = archive.getinfo(name)
                    data = changed[name].encode("utf-8") if name in changed else archive.read(name)
                    target.writestr(info, data)
            shutil.move(temp_path, output)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    result = audit(output, allow_template_fonts=allow_template_fonts)
    result["fix"] = stats
    return result


SLIDE_SAMPLE = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld><p:spTree><p:sp>
    <p:nvSpPr><p:cNvPr id="2" name="Body"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr/></p:nvSpPr>
    <p:spPr><a:xfrm><a:off x="609600" y="900000"/><a:ext cx="10972800" cy="4000000"/></a:xfrm></p:spPr>
    <p:txBody>
      <a:p><a:r><a:rPr sz="2400"/><a:t>中文标题没有写语言</a:t></a:r><a:endParaRPr lang="en-US"/></a:p>
      <a:p><a:r><a:rPr lang="en-US" err="1" sz="1400"/><a:t>mOS 延长 6.2 个月 [95% CI 4.1–8.3]</a:t></a:r><a:r><a:rPr lang="en-US" sz="1200" baseline="30000"/><a:t>1</a:t></a:r><a:r><a:rPr lang="zh-CN" sz="1400"/><a:t>。</a:t></a:r></a:p>
      <a:p><a:r><a:rPr lang="en-US" sz="1400"/><a:t>Objective response rate 68%</a:t></a:r></a:p>
      <a:p><a:r><a:rPr lang="zh-CN" sz="1050"/><a:t>十分之十点五号字</a:t></a:r></a:p>
    </p:txBody>
  </p:sp></p:spTree></p:cSld>
</p:sld>
"""

THEME_CLEAN_SAMPLE = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="MedicalTheme">
  <a:themeElements>
    <a:fontScheme name="MedicalFonts">
      <a:majorFont><a:latin typeface="Arial"/><a:ea typeface="微软雅黑"/><a:cs typeface="Arial"/></a:majorFont>
      <a:minorFont><a:latin typeface="Arial"/><a:ea typeface="微软雅黑"/><a:cs typeface="Arial"/></a:minorFont>
    </a:fontScheme>
  </a:themeElements>
</a:theme>
"""

CHART_DIRTY_SAMPLE = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"
              xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
  <c:chart><c:title><c:tx><c:rich>
    <a:p><a:r><a:rPr sz="1200"/><a:t>无进展生存期（月）</a:t></a:r></a:p>
  </c:rich></c:tx></c:title></c:chart>
</c:chartSpace>
"""

BAD_RULES_SLIDE = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld><p:spTree>
    <p:sp>
      <p:nvSpPr><p:cNvPr id="2" name="Body"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
      <p:spPr><a:xfrm><a:off x="609600" y="900000"/><a:ext cx="9000000" cy="2000000"/></a:xfrm></p:spPr>
      <p:txBody>
        <a:p><a:r><a:rPr lang="zh-CN" sz="1400"/><a:t>初步结果显示 ORR 68%（95% CI 52–81）[1]。</a:t></a:r><a:endParaRPr lang="zh-CN"/></a:p>
        <a:p><a:r><a:rPr lang="zh-CN" sz="1400"/><a:t>句号后面的角标。</a:t></a:r><a:r><a:rPr lang="en-US" sz="1000" baseline="30000"/><a:t>2</a:t></a:r><a:endParaRPr lang="zh-CN"/></a:p>
      </p:txBody>
    </p:sp>
    <p:sp>
      <p:nvSpPr><p:cNvPr id="3" name="Ref"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>
      <p:spPr><a:xfrm><a:off x="609600" y="5900000"/><a:ext cx="10000000" cy="500000"/></a:xfrm></p:spPr>
      <p:txBody>
        <a:p><a:r><a:rPr lang="en-US" sz="800"/><a:t>1. Smith J, et al. N Engl J Med. 2024;390:1-10. doi:10.1056/NEJMoa123</a:t></a:r><a:endParaRPr lang="en-US"/></a:p>
      </p:txBody>
    </p:sp>
  </p:spTree></p:cSld>
</p:sld>
"""


def self_test() -> int:
    checks = []
    with tempfile.TemporaryDirectory() as workdir:
        source = os.path.join(workdir, "sample.pptx")
        fixed = os.path.join(workdir, "fixed.pptx")
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("ppt/slides/slide1.xml", SLIDE_SAMPLE)
            archive.writestr("ppt/charts/chart1.xml", CHART_DIRTY_SAMPLE)
            archive.writestr("ppt/theme/theme1.xml", THEME_CLEAN_SAMPLE)

        report = audit(source)
        checks.append(("detects missing lang incl chart", report["missing_lang"] == 2))
        checks.append(("detects wrong lang", report["wrong_lang"] == 1))
        checks.append(("detects err flag", report["err_flags"] == 1))
        checks.append(("detects fractional size", report["non_integer_sizes"] == 1))
        checks.append(("detects noGrp lock", report["no_grp_locks"] == 1))
        checks.append(("clean theme passes", report["theme_font_issues"] == []))
        checks.append(("not ok before fix", report["ok"] is False))

        result = repair(source, fixed)
        checks.append(("clean after fix", result["ok"] is True))
        checks.append(("kept run count", result["runs"] == 7))

        with zipfile.ZipFile(fixed) as zf:
            text = zf.read("ppt/slides/slide1.xml").decode("utf-8")
            chart_text = zf.read("ppt/charts/chart1.xml").decode("utf-8")
        checks.append(("no err left", 'err="1"' not in text))
        checks.append(("no noGrp left", 'noGrp="1"' not in text))
        checks.append(("chinese run is zh-CN", 'lang="zh-CN"' in text))
        checks.append(("chart run got zh-CN and endParaRPr", 'lang="zh-CN"' in chart_text and "endParaRPr" in chart_text))
        checks.append(("latin run stays en-US", text.count('lang="en-US"') >= 1))
        checks.append(("text preserved", "中文标题没有写语言" in text and "Objective response rate 68%" in text))
        checks.append(("endParaRPr re-languaged", '<a:endParaRPr lang="zh-CN"' in text))
        checks.append(("fractional size rounded", 'sz="1100"' in text and 'sz="1050"' not in text))

        bad = os.path.join(workdir, "bad_rules.pptx")
        with zipfile.ZipFile(bad, "w") as archive:
            archive.writestr("ppt/slides/slide1.xml", BAD_RULES_SLIDE)
            # Notes may contain plain limitation wording without triggering slide banned-wording failure.
            archive.writestr(
                "ppt/notesSlides/notesSlide1.xml",
                SLIDE_SAMPLE.replace("中文标题没有写语言", "初步结果显示仅限探索性参考").replace('noGrp="1"', ""),
            )
        bad_rep = audit(bad)
        checks.append(("catches round CI brackets", len(bad_rep["ci_bracket_violations"]) == 1))
        checks.append(("catches bracketed and post-punct citations", len(bad_rep["citation_marker_violations"]) == 2))
        checks.append(("catches slide banned wording only", len(bad_rep["banned_wording_hits"]) >= 1))
        checks.append(("catches DOI in reference box", len(bad_rep["reference_box_violations"]) == 1))

    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    print(json.dumps({"ok": not failed, "checks": len(checks), "failed": failed}, ensure_ascii=False))
    return 0 if not failed else 1


def main(argv):
    parser = argparse.ArgumentParser(
        description="Audit or repair medical .pptx text hygiene and house rules."
    )
    parser.add_argument("deck", nargs="?", help="path to the .pptx file")
    parser.add_argument(
        "--output",
        help="write the repaired deck here (default with --fix: <deck>.fixed.pptx)",
    )
    parser.add_argument("--fix", action="store_true", help="repair languages, err flags, fractional sizes, and noGrp locks")
    parser.add_argument("--in-place", action="store_true", help="with --fix, overwrite the input file directly")
    parser.add_argument("--allow-template-fonts", action="store_true", help="downgrade client-template theme font differences to warnings")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--self-test", action="store_true", help="run the built-in checks")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.deck:
        parser.error("a .pptx path is required (or use --self-test)")

    try:
        if args.fix:
            output = args.output or (args.deck if args.in_place else default_fixed_path(args.deck))
            report = repair(args.deck, output, allow_template_fonts=args.allow_template_fonts)
        else:
            report = audit(args.deck, allow_template_fonts=args.allow_template_fonts)
    except (OSError, zipfile.BadZipFile, KeyError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False))
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            "runs={runs} missing_lang={missing_lang} wrong_lang={wrong_lang} "
            "err_flags={err_flags} non_integer_sizes={non_integer_sizes} "
            "below_floor_sizes={below_floor_sizes} no_grp_locks={no_grp_locks}".format(**report)
        )
        for item in report.get("size_examples", []):
            print("  - fractional size: %s" % item)
        for item in report["examples"]:
            print("  - {issue}: {text!r}".format(**item))
        for key in (
            "theme_font_issues",
            "ci_bracket_violations",
            "citation_marker_violations",
            "banned_wording_hits",
            "reference_box_violations",
        ):
            for item in report.get(key, []):
                print(f"  - {key}: {item}")
        for item in report.get("warnings", []):
            print(f"  - warning: {item}")
        if report.get("fix"):
            print(
                "fixed -> {file}: {lang_added} lang added, {lang_changed} changed, "
                "{err_removed} err flags removed, {size_rounded} sizes rounded, "
                "{nogrp_removed} noGrp removed".format(file=report["file"], **report["fix"])
            )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
