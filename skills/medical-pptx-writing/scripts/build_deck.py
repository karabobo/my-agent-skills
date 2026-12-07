#!/usr/bin/env python3
"""Zero-dependency OOXML .pptx builder enforcing medical-pptx-writing house rules.

Why this exists: building a deck from scratch with raw defaults produces Calibri
or 等线 theme fonts, missing `lang="zh-CN"` proofing attributes, fractional
auto-fit sizes, and ad-hoc reference boxes. This builder turns every house rule
into a structural default using stock Python 3 stdlib only (`zipfile` + XML):

  * 16:9 widescreen (`12192000 x 6858000` EMU) with `assets/layouts.json` zones.
  * `ppt/theme/theme1.xml` pre-set to `Arial` (Latin/CS) + `微软雅黑` (East Asian).
  * Every text run authored with explicit whole-point `sz`, dual font slots,
    per-run `lang` (`zh-CN` or `en-US`), matching `<a:endParaRPr>`, and zero
    `noGrp` locks or auto-fit shrink tags.
  * Inline caret superscript syntax (`中位 OS 达到 21.9 个月^1,3。`) parsed into
    bare superscript runs (`baseline="30000"`) one size step below the body copy
    and placed before sentence-ending punctuation.
  * Single bottom-left 8 pt NLM short reference text box (`refs` list).
  * Structured 3-part medical speaker notes (`talking_points`, `boundaries`,
    `source_locators`) emitted to `ppt/notesSlides/notesSlideN.xml`.

Usage:
  python3 scripts/build_deck.py --starter starter.pptx
  python3 scripts/build_deck.py --spec blueprint.json --output deck.pptx
  python3 scripts/build_deck.py --self-test
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import zipfile
from xml.sax.saxutils import escape

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(SCRIPT_DIR)
LAYOUTS_PATH = os.path.join(SKILL_DIR, "assets", "layouts.json")

CJK_RE = re.compile(
    "[\u2e80-\u2fff\u3000-\u303f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff"
    "\uf900-\ufaff\uff00-\uffef]"
)
# Matches inline caret superscripts such as "^1" or "^1,3" or "^1-3".
CARET_SUP_RE = re.compile(r"\^(\d{1,2}(?:[,-]\d{1,2})*)")

ALLOWED_SIZES = (7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32)
STEP_DOWN = {32: 24, 28: 20, 24: 18, 20: 14, 18: 14, 16: 12, 14: 11, 12: 10, 11: 9, 10: 8, 9: 8, 8: 7, 7: 7}
LAYOUT_ORDER = ("cover", "divider", "evidence", "summary")
LAYOUT_INDEX = {"cover": 1, "divider": 2, "evidence": 3, "evidence_full": 3, "summary": 4}


def load_layouts(path: str = LAYOUTS_PATH) -> dict:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def lang_for(text: str) -> str:
    return "zh-CN" if CJK_RE.search(text) else "en-US"


def snap_whole_point(size_pt: int | float) -> int:
    if isinstance(size_pt, float) and not size_pt.is_integer():
        raise ValueError(f"fractional font size {size_pt} pt is forbidden; choose whole points from {ALLOWED_SIZES}")
    val = int(size_pt)
    if val not in ALLOWED_SIZES:
        raise ValueError(f"font size {val} pt is outside allowed ladder {ALLOWED_SIZES}")
    return val


def split_caret_runs(text: str) -> list[tuple[str, bool]]:
    """Split 'OS 21.9 个月^1,3。' into [('OS 21.9 个月', False), ('1,3', True), ('。', False)]."""
    segments: list[tuple[str, bool]] = []
    cursor = 0
    for match in CARET_SUP_RE.finditer(text):
        if match.start() > cursor:
            segments.append((text[cursor : match.start()], False))
        segments.append((match.group(1), True))
        cursor = match.end()
    if cursor < len(text):
        segments.append((text[cursor:], False))
    return segments or [(text, False)]


def _run_xml(
    text: str,
    size_pt: int,
    *,
    bold: bool = False,
    color: str = "1E293B",
    superscript: bool = False,
    latin: str = "Arial",
    ea: str = "微软雅黑",
) -> str:
    whole_pt = snap_whole_point(size_pt)
    actual_pt = STEP_DOWN[whole_pt] if superscript else whole_pt
    lang = "en-US" if superscript else lang_for(text)
    attrs = [f'lang="{lang}"', f'sz="{actual_pt * 100}"', 'dirty="0"']
    if bold and not superscript:
        attrs.append('b="1"')
    if superscript:
        attrs.append('baseline="30000"')
    attr_str = " ".join(attrs)
    return (
        f"<a:r>"
        f"<a:rPr {attr_str}>"
        f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
        f'<a:latin typeface="{escape(latin)}"/>'
        f'<a:ea typeface="{escape(ea)}"/>'
        f'<a:cs typeface="{escape(latin)}"/>'
        f"</a:rPr>"
        f"<a:t>{escape(text)}</a:t>"
        f"</a:r>"
    )


def _paragraph_xml(
    text: str,
    size_pt: int,
    *,
    bold: bool = False,
    color: str = "1E293B",
    latin: str = "Arial",
    ea: str = "微软雅黑",
    parse_superscripts: bool = True,
) -> str:
    whole_pt = snap_whole_point(size_pt)
    segments = split_caret_runs(text) if parse_superscripts else [(text, False)]
    runs = "".join(
        _run_xml(seg, whole_pt, bold=bold, color=color, superscript=is_sup, latin=latin, ea=ea)
        for seg, is_sup in segments
        if seg != ""
    )
    end_lang = lang_for(text)
    end_rpr = (
        f'<a:endParaRPr lang="{end_lang}" sz="{whole_pt * 100}" dirty="0">'
        f'<a:latin typeface="{escape(latin)}"/><a:ea typeface="{escape(ea)}"/><a:cs typeface="{escape(latin)}"/>'
        f"</a:endParaRPr>"
    )
    return f"<a:p>{runs}{end_rpr}</a:p>"


def _shape_xml(
    shape_id: int,
    name: str,
    x: int,
    y: int,
    cx: int,
    cy: int,
    paragraphs: list[str],
    *,
    size_pt: int,
    bold: bool = False,
    color: str = "1E293B",
    ph_type: str = "",
    parse_superscripts: bool = True,
    latin: str = "Arial",
    ea: str = "微软雅黑",
) -> str:
    ph_xml = f'<p:ph type="{escape(ph_type)}"/>' if ph_type else ""
    paras_xml = "".join(
        _paragraph_xml(
            line,
            size_pt,
            bold=bold,
            color=color,
            latin=latin,
            ea=ea,
            parse_superscripts=parse_superscripts,
        )
        for line in paragraphs
        if line is not None and str(line).strip() != ""
    )
    if not paras_xml:
        paras_xml = _paragraph_xml("", size_pt, bold=bold, color=color, latin=latin, ea=ea, parse_superscripts=False)
    # Note: deliberately NO <a:spLocks noGrp="1"/> and NO <a:normAutofit/> shrink!
    return (
        f"<p:sp>"
        f"<p:nvSpPr>"
        f'<p:cNvPr id="{shape_id}" name="{escape(name)}"/>'
        f"<p:cNvSpPr><a:spLocks/></p:cNvSpPr>"
        f"<p:nvPr>{ph_xml}</p:nvPr>"
        f"</p:nvSpPr>"
        f"<p:spPr>"
        f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        f"<a:noFill/>"
        f"</p:spPr>"
        f'<p:txBody><a:bodyPr wrap="square" rtlCol="0"><a:noAutofit/></a:bodyPr><a:lstStyle/>{paras_xml}</p:txBody>'
        f"</p:sp>"
    )


def _zone_emu(zone: dict, width_emu: int, height_emu: int) -> tuple[int, int, int, int]:
    x0, x1 = zone["x"]
    y0, y1 = zone["y"]
    x = int(round(x0 * width_emu))
    y = int(round(y0 * height_emu))
    cx = int(round((x1 - x0) * width_emu))
    cy = int(round((y1 - y0) * height_emu))
    return x, y, cx, cy


def _as_lines(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [line for line in value.splitlines() if line.strip()]
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    return [str(value)]


def _render_slide_xml(slide_spec: dict, config: dict) -> str:
    layout_name = slide_spec.get("layout", "evidence")
    layouts = config["layouts"]
    if layout_name not in layouts:
        raise ValueError(f"unknown layout {layout_name!r}; choose from {sorted(layouts)}")
    layout_cfg = layouts[layout_name]
    width_emu = int(config["canvas"]["width_emu"])
    height_emu = int(config["canvas"]["height_emu"])
    latin = config["typography"]["latin"]
    ea = config["typography"]["ea"]

    shapes_xml: list[str] = []
    next_id = 2
    for zone_name, zone_cfg in layout_cfg["zones"].items():
        raw_val = slide_spec.get(zone_name)
        lines = _as_lines(raw_val)
        if not lines:
            continue
        size_pt = int(slide_spec.get(f"{zone_name}_size_pt", zone_cfg["size_pt"]))
        if zone_name == "title" and size_pt < 20:
            raise ValueError(f"title font size {size_pt} pt violates the 20 pt floor; shorten the title or split the slide")
        if zone_name == "refs" and size_pt not in (7, 8):
            raise ValueError(f"reference box size {size_pt} pt must be 8 pt (or 7 pt floor)")
        x, y, cx, cy = _zone_emu(zone_cfg, width_emu, height_emu)
        shapes_xml.append(
            _shape_xml(
                next_id,
                zone_name,
                x,
                y,
                cx,
                cy,
                lines,
                size_pt=size_pt,
                bold=bool(zone_cfg.get("bold", False)),
                color=zone_cfg.get("color", "1E293B"),
                ph_type=zone_cfg.get("ph_type", ""),
                parse_superscripts=(zone_name != "refs"),
                latin=latin,
                ea=ea,
            )
        )
        next_id += 1

    body = "".join(shapes_xml)
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        "<p:cSld><p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        "<p:grpSpPr><a:xfrm><a:off x=\"0\" y=\"0\"/><a:ext cx=\"0\" cy=\"0\"/>"
        "<a:chOff x=\"0\" y=\"0\"/><a:chExt cx=\"0\" cy=\"0\"/></a:xfrm></p:grpSpPr>"
        f"{body}"
        "</p:spTree></p:cSld>"
        "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>"
        "</p:sld>"
    )


def format_speaker_notes_lines(notes) -> list[str]:
    """Format structured 3-part medical speaker notes or pass plain lines through."""
    if not notes:
        return []
    if isinstance(notes, str):
        return [line for line in notes.splitlines() if line.strip()]
    if isinstance(notes, list):
        return [str(line) for line in notes if str(line).strip()]
    if isinstance(notes, dict):
        lines: list[str] = []
        tp = _as_lines(notes.get("talking_points"))
        if tp:
            lines.append("【口播要点】" + " ".join(tp))
        bounds = _as_lines(notes.get("boundaries"))
        if bounds:
            lines.append("【证据边界与局限】" + " ".join(bounds))
        qa = _as_lines(notes.get("anticipated_qa"))
        if qa:
            lines.append("【预判提问】" + " ".join(qa))
        loc = _as_lines(notes.get("source_locators"))
        if loc:
            lines.append("【原始出处定位】" + "；".join(loc))
        return lines
    return [str(notes)]


def _render_notes_xml(notes_lines: list[str], config: dict) -> str:
    latin = config["typography"]["latin"]
    ea = config["typography"]["ea"]
    shape = _shape_xml(
        2,
        "Notes Placeholder",
        685800,
        685800,
        5486400,
        7772400,
        notes_lines,
        size_pt=12,
        bold=False,
        color="1E293B",
        ph_type="body",
        parse_superscripts=False,
        latin=latin,
        ea=ea,
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        "<p:cSld><p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        "<p:grpSpPr><a:xfrm><a:off x=\"0\" y=\"0\"/><a:ext cx=\"0\" cy=\"0\"/>"
        "<a:chOff x=\"0\" y=\"0\"/><a:chExt cx=\"0\" cy=\"0\"/></a:xfrm></p:grpSpPr>"
        f"{shape}"
        "</p:spTree></p:cSld>"
        "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>"
        "</p:notes>"
    )


def _theme_xml(config: dict) -> str:
    pal = config["palette"]
    latin = escape(config["typography"]["latin"])
    ea = escape(config["typography"]["ea"])
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="MedicalEvidenceTheme">
  <a:themeElements>
    <a:clrScheme name="MedicalRestrained">
      <a:dk1><a:srgbClr val="{pal['dark_anchor']}"/></a:dk1>
      <a:lt1><a:srgbClr val="{pal['background']}"/></a:lt1>
      <a:dk2><a:srgbClr val="{pal['primary']}"/></a:dk2>
      <a:lt2><a:srgbClr val="{pal['surface_grey']}"/></a:lt2>
      <a:accent1><a:srgbClr val="{pal['primary']}"/></a:accent1>
      <a:accent2><a:srgbClr val="{pal['muted_grey']}"/></a:accent2>
      <a:accent3><a:srgbClr val="{pal['warning']}"/></a:accent3>
      <a:accent4><a:srgbClr val="0D9488"/></a:accent4>
      <a:accent5><a:srgbClr val="475569"/></a:accent5>
      <a:accent6><a:srgbClr val="94A3B8"/></a:accent6>
      <a:hlink><a:srgbClr val="{pal['primary']}"/></a:hlink>
      <a:folHlink><a:srgbClr val="{pal['muted_grey']}"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="MedicalYaHeiArial">
      <a:majorFont>
        <a:latin typeface="{latin}"/>
        <a:ea typeface="{ea}"/>
        <a:cs typeface="{latin}"/>
      </a:majorFont>
      <a:minorFont>
        <a:latin typeface="{latin}"/>
        <a:ea typeface="{ea}"/>
        <a:cs typeface="{latin}"/>
      </a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="MedicalClean">
      <a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>
      <a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="25400"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>
      <a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>
      <a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>
    </a:fmtScheme>
  </a:themeElements>
  <a:objectDefaults/>
  <a:extraClrSchemeLst/>
</a:theme>"""


def _slide_master_xml(config: dict) -> str:
    latin = escape(config["typography"]["latin"])
    ea = escape(config["typography"]["ea"])
    layout_ids = "".join(
        f'<p:sldLayoutId id="{2147483649 + idx}" r:id="rId{idx + 1}"/>'
        for idx in range(len(LAYOUT_ORDER))
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
             xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
             xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:sldLayoutIdLst>{layout_ids}</p:sldLayoutIdLst>
  <p:txStyles>
    <p:titleStyle>
      <a:lvl1pPr algn="l"><a:defRPr sz="2400" b="1"><a:solidFill><a:schemeClr val="tx1"/></a:solidFill><a:latin typeface="{latin}"/><a:ea typeface="{ea}"/><a:cs typeface="{latin}"/></a:defRPr></a:lvl1pPr>
    </p:titleStyle>
    <p:bodyStyle>
      <a:lvl1pPr algn="l"><a:defRPr sz="1400"><a:solidFill><a:schemeClr val="tx1"/></a:solidFill><a:latin typeface="{latin}"/><a:ea typeface="{ea}"/><a:cs typeface="{latin}"/></a:defRPr></a:lvl1pPr>
    </p:bodyStyle>
    <p:otherStyle>
      <a:lvl1pPr algn="l"><a:defRPr sz="1200"><a:solidFill><a:schemeClr val="tx1"/></a:solidFill><a:latin typeface="{latin}"/><a:ea typeface="{ea}"/><a:cs typeface="{latin}"/></a:defRPr></a:lvl1pPr>
    </p:otherStyle>
  </p:txStyles>
</p:sldMaster>"""


def _notes_master_xml(config: dict) -> str:
    latin = escape(config["typography"]["latin"])
    ea = escape(config["typography"]["ea"])
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:notesMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
               xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
               xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld><p:spTree>
    <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
    <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
  </p:spTree></p:cSld>
  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:notesStyle>
    <a:lvl1pPr algn="l"><a:defRPr sz="1200"><a:latin typeface="{latin}"/><a:ea typeface="{ea}"/><a:cs typeface="{latin}"/></a:defRPr></a:lvl1pPr>
  </p:notesStyle>
</p:notesMaster>"""


def _slide_layout_xml(name: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        f'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">'
        f'<p:cSld name="{escape(name)}"><p:spTree>'
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        "</p:spTree></p:cSld>"
        "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>"
        "</p:sldLayout>"
    )


def build_deck(spec: dict, output_path: str, *, config: dict | None = None) -> str:
    """Build a complete .pptx file from `spec` and return `output_path`."""
    cfg = config or load_layouts()
    slides = spec.get("slides", [])
    if not slides:
        raise ValueError("spec.slides must contain at least one slide")
    width_emu = int(cfg["canvas"]["width_emu"])
    height_emu = int(cfg["canvas"]["height_emu"])

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # 1. Theme, masters, layouts
        zf.writestr("ppt/theme/theme1.xml", _theme_xml(cfg))
        zf.writestr("ppt/slideMasters/slideMaster1.xml", _slide_master_xml(cfg))
        master_rels = [
            f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout{i + 1}.xml"/>'
            for i in range(len(LAYOUT_ORDER))
        ]
        master_rels.append(
            f'<Relationship Id="rId{len(LAYOUT_ORDER) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        )
        zf.writestr(
            "ppt/slideMasters/_rels/slideMaster1.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(master_rels)
            + "</Relationships>",
        )

        for i, layout_key in enumerate(LAYOUT_ORDER, start=1):
            zf.writestr(f"ppt/slideLayouts/slideLayout{i}.xml", _slide_layout_xml(layout_key))
            zf.writestr(
                f"ppt/slideLayouts/_rels/slideLayout{i}.xml.rels",
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
                "</Relationships>",
            )

        zf.writestr("ppt/notesMasters/notesMaster1.xml", _notes_master_xml(cfg))
        zf.writestr(
            "ppt/notesMasters/_rels/notesMaster1.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
            "</Relationships>",
        )

        # 2. Slides & optional speaker notes
        notes_indices: list[int] = []
        for idx, slide_spec in enumerate(slides, start=1):
            zf.writestr(f"ppt/slides/slide{idx}.xml", _render_slide_xml(slide_spec, cfg))
            layout_num = LAYOUT_INDEX.get(slide_spec.get("layout", "evidence"), 3)
            slide_rels = [
                f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout{layout_num}.xml"/>'
            ]
            notes_lines = format_speaker_notes_lines(slide_spec.get("notes"))
            if notes_lines:
                notes_indices.append(idx)
                slide_rels.append(
                    f'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide{idx}.xml"/>'
                )
                zf.writestr(f"ppt/notesSlides/notesSlide{idx}.xml", _render_notes_xml(notes_lines, cfg))
                zf.writestr(
                    f"ppt/notesSlides/_rels/notesSlide{idx}.xml.rels",
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster" Target="../notesMasters/notesMaster1.xml"/>'
                    f'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide{idx}.xml"/>'
                    "</Relationships>",
                )
            zf.writestr(
                f"ppt/slides/_rels/slide{idx}.xml.rels",
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                + "".join(slide_rels)
                + "</Relationships>",
            )

        # 3. Presentation root & supporting parts
        pres_rels = [
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>',
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster" Target="notesMasters/notesMaster1.xml"/>',
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>',
            '<Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/presProps" Target="presProps.xml"/>',
            '<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/viewProps" Target="viewProps.xml"/>',
            '<Relationship Id="rId6" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/tableStyles" Target="tableStyles.xml"/>',
        ]
        sld_ids = []
        for idx in range(1, len(slides) + 1):
            rid = f"rId{6 + idx}"
            pres_rels.append(
                f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{idx}.xml"/>'
            )
            sld_ids.append(f'<p:sldId id="{255 + idx}" r:id="{rid}"/>')

        zf.writestr(
            "ppt/_rels/presentation.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(pres_rels)
            + "</Relationships>",
        )
        zf.writestr(
            "ppt/presentation.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" saveSubsetFonts="1">'
            '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
            '<p:notesMasterIdLst><p:notesMasterId r:id="rId2"/></p:notesMasterIdLst>'
            f'<p:sldSz cx="{width_emu}" cy="{height_emu}"/>'
            '<p:notesSz cx="6858000" cy="9144000"/>'
            f'<p:sldIdLst>{"".join(sld_ids)}</p:sldIdLst>'
            "</p:presentation>",
        )
        zf.writestr(
            "ppt/presProps.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:presProps xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>',
        )
        zf.writestr(
            "ppt/viewProps.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:viewProps xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>',
        )
        zf.writestr(
            "ppt/tableStyles.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>',
        )

        # 4. Package metadata & Content_Types
        title = escape(str(spec.get("title", "Medical Presentation")))
        zf.writestr(
            "docProps/core.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f"<dc:title>{title}</dc:title>"
            "<dc:creator>medical-pptx-writing</dc:creator>"
            "</cp:coreProperties>",
        )
        zf.writestr(
            "docProps/app.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
            "<Application>medical-pptx-writing</Application>"
            f"<Slides>{len(slides)}</Slides>"
            "</Properties>",
        )
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
            "</Relationships>",
        )

        overrides = [
            '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
            '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>',
            '<Override PartName="/ppt/notesMasters/notesMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesMaster+xml"/>',
            '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>',
            '<Override PartName="/ppt/presProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presProps+xml"/>',
            '<Override PartName="/ppt/viewProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.viewProps+xml"/>',
            '<Override PartName="/ppt/tableStyles.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.tableStyles+xml"/>',
            '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
            '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>',
        ]
        for i in range(1, len(LAYOUT_ORDER) + 1):
            overrides.append(
                f'<Override PartName="/ppt/slideLayouts/slideLayout{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
            )
        for idx in range(1, len(slides) + 1):
            overrides.append(
                f'<Override PartName="/ppt/slides/slide{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
            )
        for idx in notes_indices:
            overrides.append(
                f'<Override PartName="/ppt/notesSlides/notesSlide{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>'
            )
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            + "".join(overrides)
            + "</Types>",
        )
    return output_path


def starter_spec() -> dict:
    """A 4-slide starter skeleton covering cover, divider, evidence, and summary."""
    return {
        "title": "Medical Starter Deck",
        "slides": [
            {
                "layout": "cover",
                "title": "靶向联合方案重塑一线治疗生存获益",
                "subtitle": "合成示例课件 · 2026",
                "brand_corner": "学术演示模板",
            },
            {
                "layout": "divider",
                "chapter_num": "01",
                "title": "深度缓解能否转化为更持久的总生存获益？",
            },
            {
                "layout": "evidence",
                "title": "联合方案将中位 OS 延长至 21.9 个月",
                "evidence": [
                    "主要终点 OS（ITT 人群，n=312 vs n=310）",
                    "中位随访 24.0 个月时事件成熟度 68%",
                ],
                "callout": [
                    "mOS 21.9 个月 [95% CI 18.4–25.6]^1。",
                    "HR 0.62 [95% CI 0.48–0.80]，P = 0.0003^1。",
                    "ORR 68% [95% CI 62–74]（212/312）^1,2。",
                ],
                "meaning": "对一线晚期患者而言，生存延长支持将联合方案作为起始标准选择^1。",
                "refs": [
                    "1. Author A, Author B, Author C, et al. Phase 3 trial of combination regimen. Example Clin J. 2024;40(2):101-112.",
                    "2. Author D, Author E, Author F, et al. Updated response analysis. J Example Med. 2025;19(3):215-226.",
                ],
                "notes": {
                    "talking_points": ["强调主要终点 OS 与次要终点 ORR 方向一致。"],
                    "boundaries": ["亚组样本量有限，初步结果显示仅供参考，不可外推至未经筛选人群。"],
                    "source_locators": ["Example Clin J 2024 PDF p.4 Fig 2A & Table 2"],
                },
            },
            {
                "layout": "summary",
                "title": "三项核心证据确立一线临床应用路径",
                "takeaways": [
                    "① 未满足需求明确：既往单药 2 年生存率不足 35%",
                    "② 生存获益确证：联合方案将中位 OS 提升至 21.9 个月^1。",
                    "③ 安全性可管理：3 级不良事件按既定路径监测与调整剂量^1。",
                ],
                "outlook": "围绕早期识别与规范随访建立标准化门诊管理路径。",
                "refs": [
                    "1. Author A, Author B, Author C, et al. Phase 3 trial of combination regimen. Example Clin J. 2024;40(2):101-112."
                ],
            },
        ],
    }


def self_test() -> int:
    sys.path.insert(0, SCRIPT_DIR)
    import pptx_text_audit

    checks = []
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "starter.pptx")
        build_deck(starter_spec(), out)
        checks.append(("file created", os.path.isfile(out) and os.path.getsize(out) > 2000))
        report = pptx_text_audit.audit(out)
        checks.append(("passes full house-rules audit", report["ok"] is True))
        checks.append(("zero warnings on starter", report["warnings"] == []))
        with zipfile.ZipFile(out) as zf:
            slide3 = zf.read("ppt/slides/slide3.xml").decode("utf-8")
            notes3 = zf.read("ppt/notesSlides/notesSlide3.xml").decode("utf-8")
        checks.append(("caret turned into bare superscript", 'baseline="30000"' in slide3 and "^1" not in slide3))
        checks.append(("structured 3-part notes emitted", "【口播要点】" in notes3 and "【证据边界与局限】" in notes3))

    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    print(json.dumps({"ok": not failed, "checks": len(checks), "failed": failed}, ensure_ascii=False))
    return 0 if not failed else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Build a house-rule-compliant 16:9 medical .pptx deck.")
    parser.add_argument("--starter", help="write a 4-slide starter .pptx skeleton to this path")
    parser.add_argument("--spec", help="JSON blueprint path to render")
    parser.add_argument("--output", help="output .pptx path when using --spec")
    parser.add_argument("--layouts", default=LAYOUTS_PATH, help="override layouts.json path")
    parser.add_argument("--self-test", action="store_true", help="run offline self-test against pptx_text_audit")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    cfg = load_layouts(args.layouts)
    if args.starter:
        build_deck(starter_spec(), args.starter, config=cfg)
        print(json.dumps({"ok": True, "output": args.starter, "slides": 4}, ensure_ascii=False))
        return 0
    if args.spec:
        if not args.output:
            parser.error("--output is required with --spec")
        with open(args.spec, "r", encoding="utf-8") as handle:
            spec = json.load(handle)
        build_deck(spec, args.output, config=cfg)
        print(json.dumps({"ok": True, "output": args.output, "slides": len(spec.get("slides", []))}, ensure_ascii=False))
        return 0
    parser.error("pass --starter PATH, --spec SPEC.json --output OUT.pptx, or --self-test")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
