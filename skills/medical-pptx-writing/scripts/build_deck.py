#!/usr/bin/env python3
"""Zero-dependency OOXML .pptx builder enforcing medical-pptx-writing house rules.

Features (stock Python 3 stdlib only):
  * Pre-flight validation before touching disk + atomic temp-file `os.replace`
    so bad inputs never leave a partial `.pptx` behind.
  * 16:9 widescreen (`12192000 x 6858000` EMU) with `assets/layouts.json` zones
    and `assets/blueprint.schema.json` contract.
  * `ppt/theme/theme1.xml` pre-set to `Arial` (Latin/CS) + `微软雅黑` (East Asian).
  * Title budget enforcement (<=20 CJK characters / <=15 English words unless
    `--allow-long-titles` or `"allow_long_titles": true`).
  * Every text run authored with explicit whole-point `sz`, dual font slots,
    per-run `lang` (`zh-CN` or `en-US`), matching `<a:endParaRPr>`, and zero
    `noGrp` locks or auto-fit shrink tags.
  * Inline caret superscripts (`中位 OS 达到 21.9 个月^1,3。`) converted into
    bare superscript runs (`baseline="30000"`) before sentence-ending punctuation.
  * Native editable OOXML tables (`{"table": {"headers": [...], "rows": [...]}}`)
    and aspect-preserving images (`{"image": {"path": "...", "credit": "..."}}`).
  * Single bottom-left 8 pt NLM short reference box + 3-part speaker notes.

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
import struct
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
CJK_CHAR_RE = re.compile("[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
CARET_SUP_RE = re.compile(r"\^(\d{1,2}(?:[,-]\d{1,2})*)")

ALLOWED_SIZES = (7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32)
STEP_DOWN = {32: 24, 28: 20, 24: 18, 20: 14, 18: 14, 16: 12, 14: 11, 12: 10, 11: 9, 10: 8, 9: 8, 8: 7, 7: 7}
LAYOUT_ORDER = ("cover", "divider", "evidence", "summary")
LAYOUT_INDEX = {"cover": 1, "divider": 2, "evidence": 3, "evidence_full": 3, "summary": 4}
IMAGE_MIME = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif"}


def load_layouts(path: str = LAYOUTS_PATH) -> dict:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def lang_for(text: str) -> str:
    return "zh-CN" if CJK_RE.search(text) else "en-US"


def snap_whole_point(size_pt: int | float, allowed: tuple[int, ...] = ALLOWED_SIZES) -> int:
    if isinstance(size_pt, bool) or not isinstance(size_pt, (int, float)):
        raise ValueError(f"font size must be a number, got {size_pt!r}")
    if isinstance(size_pt, float) and not size_pt.is_integer():
        raise ValueError(f"fractional font size {size_pt} pt is forbidden; choose whole points from {allowed}")
    val = int(size_pt)
    if val not in allowed:
        raise ValueError(f"font size {val} pt is outside allowed ladder {allowed}")
    return val


def validate_title_budget(title: str, *, max_zh_chars: int = 20, max_en_words: int = 15) -> None:
    cleaned = CARET_SUP_RE.sub("", title).strip()
    if not cleaned:
        raise ValueError("slide title must not be empty")
    if CJK_CHAR_RE.search(cleaned):
        cjk_count = len(CJK_CHAR_RE.findall(cleaned))
        latin_tokens = re.findall(r"[A-Za-z0-9]+(?:[.\-–/%][A-Za-z0-9%]+)*", cleaned)
        if cjk_count > max_zh_chars or (cjk_count + len(latin_tokens)) > max_zh_chars + 3:
            raise ValueError(
                f"Chinese title exceeds {max_zh_chars}-character budget ({cjk_count} CJK chars, "
                f"{len(latin_tokens)} numeric/Latin tokens): {title!r} — shorten the title or split the slide"
            )
    else:
        words = [w for w in re.split(r"\s+", cleaned) if w]
        if len(words) > max_en_words:
            raise ValueError(
                f"English title exceeds {max_en_words}-word budget ({len(words)} words): {title!r} — "
                "shorten the title or split the slide"
            )


def _probe_image_size(data: bytes) -> tuple[int, int, str]:
    """Return (width_px, height_px, ext) for PNG, JPEG, or GIF bytes using stdlib only."""
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        w, h = struct.unpack(">II", data[16:24])
        return int(w), int(h), "png"
    if len(data) >= 10 and data[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", data[6:10])
        return int(w), int(h), "gif"
    if len(data) >= 4 and data[:2] == b"\xff\xd8":
        idx = 2
        while idx + 9 < len(data):
            if data[idx] != 0xFF:
                idx += 1
                continue
            marker = data[idx + 1]
            idx += 2
            if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7):
                continue
            if idx + 2 > len(data):
                break
            seg_len = struct.unpack(">H", data[idx : idx + 2])[0]
            if seg_len < 2 or idx + seg_len > len(data):
                break
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[idx + 3 : idx + 7])
                return int(w), int(h), "jpg"
            idx += seg_len
    raise ValueError("unsupported or corrupt image (expected PNG, JPEG, or GIF)")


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


def _table_xml(
    shape_id: int,
    name: str,
    x: int,
    y: int,
    cx: int,
    cy: int,
    table_spec: dict,
    *,
    config: dict,
) -> str:
    headers = [str(h) for h in table_spec.get("headers", [])]
    rows = [[str(c) for c in row] for row in table_spec.get("rows", [])]
    n_cols = len(headers)
    if n_cols == 0 or not rows:
        raise ValueError(f"table in zone {name!r} requires non-empty headers and rows")
    for r_idx, row in enumerate(rows, start=1):
        if len(row) != n_cols:
            raise ValueError(f"table in zone {name!r} row {r_idx} has {len(row)} cells, expected {n_cols}")

    weights = table_spec.get("col_weights")
    if weights is not None:
        if len(weights) != n_cols or any(w <= 0 for w in weights):
            raise ValueError(f"table col_weights in zone {name!r} must have {n_cols} positive numbers")
        total_w = float(sum(weights))
        col_widths = [int(round(cx * (w / total_w))) for w in weights]
    else:
        col_widths = [cx // n_cols] * n_cols
    col_widths[-1] = cx - sum(col_widths[:-1])

    size_pt = snap_whole_point(int(table_spec.get("size_pt", 11)))
    latin = config["typography"]["latin"]
    ea = config["typography"]["ea"]
    pal = config["palette"]
    border_clr = pal.get("border_grey", "CBD5E1")
    total_rows = 1 + len(rows)
    row_h = max(228600, cy // total_rows)

    grid_xml = "".join(f'<a:gridCol w="{w}"/>' for w in col_widths)

    def build_cell(text: str, *, is_header: bool, stripe: bool) -> str:
        fg = "FFFFFF" if is_header else pal["dark_anchor"]
        bg = pal["primary"] if is_header else (pal["surface_grey"] if stripe else "FFFFFF")
        p_xml = _paragraph_xml(text, size_pt, bold=is_header, color=fg, latin=latin, ea=ea, parse_superscripts=True)
        ln = f'w="6350" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:srgbClr val="{border_clr}"/></a:solidFill>'
        return (
            f"<a:tc>"
            f"<a:txBody><a:bodyPr/><a:lstStyle/>{p_xml}</a:txBody>"
            f'<a:tcPr marL="68580" marR="68580" marT="36576" marB="36576" anchor="ctr">'
            f"<a:lnL {ln}</a:lnL><a:lnR {ln}</a:lnR><a:lnT {ln}</a:lnT><a:lnB {ln}</a:lnB>"
            f'<a:solidFill><a:srgbClr val="{bg}"/></a:solidFill>'
            f"</a:tcPr>"
            f"</a:tc>"
        )

    tr_list = [
        f'<a:tr h="{row_h}">' + "".join(build_cell(h, is_header=True, stripe=False) for h in headers) + "</a:tr>"
    ]
    for r_i, row in enumerate(rows):
        tr_list.append(
            f'<a:tr h="{row_h}">'
            + "".join(build_cell(c, is_header=False, stripe=(r_i % 2 == 1)) for c in row)
            + "</a:tr>"
        )

    return (
        f"<p:graphicFrame>"
        f"<p:nvGraphicFramePr>"
        f'<p:cNvPr id="{shape_id}" name="{escape(name)}_table"/>'
        f"<p:cNvGraphicFramePr><a:graphicFrameLocks/></p:cNvGraphicFramePr>"
        f"<p:nvPr/>"
        f"</p:nvGraphicFramePr>"
        f'<p:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></p:xfrm>'
        f"<a:graphic><a:graphicData uri=\"http://schemas.openxmlformats.org/drawingml/2006/table\">"
        f"<a:tbl><a:tblPr firstRow=\"1\" bandRow=\"1\"/><a:tblGrid>{grid_xml}</a:tblGrid>{''.join(tr_list)}</a:tbl>"
        f"</a:graphicData></a:graphic>"
        f"</p:graphicFrame>"
    )


def _picture_xml(
    shape_id: int,
    name: str,
    rel_id: str,
    x: int,
    y: int,
    cx: int,
    cy: int,
) -> str:
    return (
        f"<p:pic>"
        f"<p:nvPicPr>"
        f'<p:cNvPr id="{shape_id}" name="{escape(name)}_image"/>'
        f"<p:cNvPicPr><a:picLocks noChangeAspect=\"1\"/></p:cNvPicPr>"
        f"<p:nvPr/>"
        f"</p:nvPicPr>"
        f"<p:blipFill>"
        f'<a:blip r:embed="{escape(rel_id)}"/>'
        f"<a:stretch><a:fillRect/></a:stretch>"
        f"</p:blipFill>"
        f"<p:spPr>"
        f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        f"</p:spPr>"
        f"</p:pic>"
    )


def _fit_aspect(box_x: int, box_y: int, box_cx: int, box_cy: int, px_w: int, px_h: int) -> tuple[int, int, int, int]:
    if px_w <= 0 or px_h <= 0:
        return box_x, box_y, box_cx, box_cy
    scale = min(box_cx / px_w, box_cy / px_h)
    w = max(1, int(round(px_w * scale)))
    h = max(1, int(round(px_h * scale)))
    x = box_x + (box_cx - w) // 2
    y = box_y + (box_cy - h) // 2
    return x, y, w, h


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


def _prepare_slide(
    slide_idx: int,
    slide_spec: dict,
    config: dict,
    *,
    allow_long_titles: bool,
    spec_base_dir: str,
    media_items: list[tuple[str, bytes]],
) -> tuple[str, list[tuple[str, str, str]]]:
    """Validate and compile one slide into (slide_xml, extra_rels[(rId, type, target)])."""
    if not isinstance(slide_spec, dict):
        raise ValueError(f"slide {slide_idx}: spec entry must be a JSON object")
    layout_name = slide_spec.get("layout", "evidence")
    layouts = config["layouts"]
    if layout_name not in layouts:
        raise ValueError(f"slide {slide_idx}: unknown layout {layout_name!r}; choose from {sorted(layouts)}")
    layout_cfg = layouts[layout_name]
    zones_cfg = layout_cfg["zones"]

    allowed_keys = {"layout", "notes"} | set(zones_cfg) | {f"{z}_size_pt" for z in zones_cfg}
    unknown_keys = sorted(set(slide_spec) - allowed_keys)
    if unknown_keys:
        raise ValueError(
            f"slide {slide_idx} ({layout_name}): unknown field(s) {unknown_keys}; allowed fields: {sorted(allowed_keys)}"
        )

    title_val = slide_spec.get("title")
    title_lines = _as_lines(title_val)
    if not title_lines:
        raise ValueError(f"slide {slide_idx} ({layout_name}): 'title' is required")
    if not allow_long_titles:
        validate_title_budget(
            " ".join(title_lines),
            max_zh_chars=int(config["typography"].get("title_max_zh_chars", 20)),
            max_en_words=int(config["typography"].get("title_max_en_words", 15)),
        )

    width_emu = int(config["canvas"]["width_emu"])
    height_emu = int(config["canvas"]["height_emu"])
    latin = config["typography"]["latin"]
    ea = config["typography"]["ea"]
    allowed_ladder = tuple(int(s) for s in config["typography"]["allowed_sizes_pt"])

    shapes_xml: list[str] = []
    extra_rels: list[tuple[str, str, str]] = []
    next_id = 2
    next_rel_num = 3  # rId1 = slideLayout, rId2 reserved for notesSlide when present

    for zone_name, zone_cfg in zones_cfg.items():
        raw_val = slide_spec.get(zone_name)
        if raw_val is None:
            continue
        size_pt = snap_whole_point(int(slide_spec.get(f"{zone_name}_size_pt", zone_cfg["size_pt"])), allowed_ladder)
        if zone_name == "title" and size_pt < 20:
            raise ValueError(f"slide {slide_idx}: title font size {size_pt} pt violates the 20 pt floor")
        if zone_name == "refs" and size_pt not in (7, 8):
            raise ValueError(f"slide {slide_idx}: reference box size {size_pt} pt must be 8 pt (or 7 pt floor)")
        x, y, cx, cy = _zone_emu(zone_cfg, width_emu, height_emu)

        if isinstance(raw_val, dict):
            if "table" in raw_val and len(raw_val) == 1:
                shapes_xml.append(_table_xml(next_id, zone_name, x, y, cx, cy, raw_val["table"], config=config))
                next_id += 1
                continue
            if "image" in raw_val and len(raw_val) == 1:
                img_spec = raw_val["image"]
                if not isinstance(img_spec, dict) or not img_spec.get("path"):
                    raise ValueError(f"slide {slide_idx} ({zone_name}): image requires a 'path'")
                raw_path = str(img_spec["path"])
                img_path = raw_path if os.path.isabs(raw_path) else os.path.join(spec_base_dir, raw_path)
                if not os.path.isfile(img_path):
                    raise ValueError(f"slide {slide_idx} ({zone_name}): image file not found: {img_path}")
                with open(img_path, "rb") as fh:
                    img_bytes = fh.read()
                px_w, px_h, ext = _probe_image_size(img_bytes)
                credit = str(img_spec.get("credit", "")).strip()
                credit_h = 260000 if credit else 0
                avail_cy = max(100000, cy - credit_h)
                ix, iy, icx, icy = _fit_aspect(x, y, cx, avail_cy, px_w, px_h)

                media_name = f"image{len(media_items) + 1}.{ext}"
                media_items.append((media_name, img_bytes))
                rid = f"rId{next_rel_num}"
                next_rel_num += 1
                extra_rels.append(
                    (
                        rid,
                        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image",
                        f"../media/{media_name}",
                    )
                )
                shapes_xml.append(_picture_xml(next_id, zone_name, rid, ix, iy, icx, icy))
                next_id += 1
                if credit:
                    shapes_xml.append(
                        _shape_xml(
                            next_id,
                            f"{zone_name}_credit",
                            x,
                            iy + icy + 12700,
                            cx,
                            credit_h - 12700,
                            [credit],
                            size_pt=8,
                            bold=False,
                            color=config["palette"]["muted_grey"],
                            parse_superscripts=True,
                            latin=latin,
                            ea=ea,
                        )
                    )
                    next_id += 1
                continue
            raise ValueError(f"slide {slide_idx} ({zone_name}): dict content must be {{'table': ...}} or {{'image': ...}}")

        lines = _as_lines(raw_val)
        if not lines:
            continue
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
    slide_xml = (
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
    return slide_xml, extra_rels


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


def build_deck(
    spec: dict,
    output_path: str,
    *,
    config: dict | None = None,
    allow_long_titles: bool = False,
    spec_base_dir: str | None = None,
) -> str:
    """Validate `spec` completely in memory, then atomically write `output_path`."""
    if not isinstance(spec, dict):
        raise ValueError("spec must be a JSON object")
    cfg = config or load_layouts()
    slides = spec.get("slides", [])
    if not isinstance(slides, list) or not slides:
        raise ValueError("spec.slides must be a non-empty list")

    effective_allow_long = bool(allow_long_titles or spec.get("allow_long_titles", False))
    base_dir = spec_base_dir or os.getcwd()

    # 1. Pre-flight compile EVERY slide, table, image, and notes slide in memory BEFORE opening disk output!
    compiled_slides: list[tuple[str, list[tuple[str, str, str]], str | None]] = []
    media_items: list[tuple[str, bytes]] = []
    for idx, slide_spec in enumerate(slides, start=1):
        slide_xml, extra_rels = _prepare_slide(
            idx,
            slide_spec,
            cfg,
            allow_long_titles=effective_allow_long,
            spec_base_dir=base_dir,
            media_items=media_items,
        )
        notes_lines = format_speaker_notes_lines(slide_spec.get("notes"))
        notes_xml = _render_notes_xml(notes_lines, cfg) if notes_lines else None
        compiled_slides.append((slide_xml, extra_rels, notes_xml))

    width_emu = int(cfg["canvas"]["width_emu"])
    height_emu = int(cfg["canvas"]["height_emu"])
    out_abs = os.path.abspath(output_path)
    out_dir = os.path.dirname(out_abs)
    os.makedirs(out_dir, exist_ok=True)

    # 2. Write to temporary file in destination directory and os.replace atomically.
    fd, temp_path = tempfile.mkstemp(dir=out_dir, prefix=".build_deck_", suffix=".pptx.tmp")
    os.close(fd)
    try:
        with zipfile.ZipFile(temp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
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

            for media_name, media_bytes in media_items:
                zf.writestr(f"ppt/media/{media_name}", media_bytes)

            notes_indices: list[int] = []
            for idx, (slide_spec, (slide_xml, extra_rels, notes_xml)) in enumerate(
                zip(slides, compiled_slides), start=1
            ):
                zf.writestr(f"ppt/slides/slide{idx}.xml", slide_xml)
                layout_num = LAYOUT_INDEX.get(slide_spec.get("layout", "evidence"), 3)
                slide_rels = [
                    f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout{layout_num}.xml"/>'
                ]
                if notes_xml is not None:
                    notes_indices.append(idx)
                    slide_rels.append(
                        f'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide{idx}.xml"/>'
                    )
                    zf.writestr(f"ppt/notesSlides/notesSlide{idx}.xml", notes_xml)
                    zf.writestr(
                        f"ppt/notesSlides/_rels/notesSlide{idx}.xml.rels",
                        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesMaster" Target="../notesMasters/notesMaster1.xml"/>'
                        f'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide{idx}.xml"/>'
                        "</Relationships>",
                    )
                for rid, rtype, rtarget in extra_rels:
                    slide_rels.append(f'<Relationship Id="{rid}" Type="{rtype}" Target="{rtarget}"/>')
                zf.writestr(
                    f"ppt/slides/_rels/slide{idx}.xml.rels",
                    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    + "".join(slide_rels)
                    + "</Relationships>",
                )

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

            media_exts = sorted({name.rsplit(".", 1)[-1] for name, _ in media_items})
            defaults = [
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
                '<Default Extension="xml" ContentType="application/xml"/>',
            ]
            for ext in media_exts:
                defaults.append(f'<Default Extension="{ext}" ContentType="{IMAGE_MIME[ext]}"/>')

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
                + "".join(defaults)
                + "".join(overrides)
                + "</Types>",
            )
        os.replace(temp_path, out_abs)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
    return output_path


def starter_spec() -> dict:
    """A 4-slide synthetic starter skeleton covering cover, divider, evidence, and summary."""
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
                    "主要终点 OS（ITT 人群，n = 312 vs n = 310）",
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

        # Verify bad slide 3 leaves NO partial file behind
        guard = os.path.join(tmp, "guard.pptx")
        bad_spec = starter_spec()
        bad_spec["slides"].append({"layout": "nonexistent_layout", "title": "坏页"})
        try:
            build_deck(bad_spec, guard)
        except ValueError:
            pass
        checks.append(("bad spec leaves zero partial file", not os.path.exists(guard)))

    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    print(json.dumps({"ok": not failed, "checks": len(checks), "failed": failed}, ensure_ascii=False))
    return 0 if not failed else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Build a house-rule-compliant 16:9 medical .pptx deck.")
    parser.add_argument("--starter", help="write a 4-slide starter .pptx skeleton to this path")
    parser.add_argument("--spec", help="JSON blueprint path to render (see assets/blueprint.schema.json)")
    parser.add_argument("--output", help="output .pptx path when using --spec")
    parser.add_argument("--layouts", default=LAYOUTS_PATH, help="override layouts.json path")
    parser.add_argument("--allow-long-titles", action="store_true", help="bypass the 20-char / 15-word action-title budget")
    parser.add_argument("--self-test", action="store_true", help="run offline self-test against pptx_text_audit")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    cfg = load_layouts(args.layouts)
    if args.starter:
        build_deck(starter_spec(), args.starter, config=cfg, allow_long_titles=args.allow_long_titles)
        print(json.dumps({"ok": True, "output": args.starter, "slides": 4}, ensure_ascii=False))
        return 0
    if args.spec:
        if not args.output:
            parser.error("--output is required with --spec")
        spec_abs = os.path.abspath(args.spec)
        with open(spec_abs, "r", encoding="utf-8") as handle:
            spec = json.load(handle)
        build_deck(
            spec,
            args.output,
            config=cfg,
            allow_long_titles=args.allow_long_titles,
            spec_base_dir=os.path.dirname(spec_abs),
        )
        print(json.dumps({"ok": True, "output": args.output, "slides": len(spec.get("slides", []))}, ensure_ascii=False))
        return 0
    parser.error("pass --starter PATH, --spec SPEC.json --output OUT.pptx, or --self-test")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
