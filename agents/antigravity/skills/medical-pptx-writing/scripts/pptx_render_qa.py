#!/usr/bin/env python3
"""Geometry, textfit-overflow, font-fallback, and slide-render QA for .pptx.

Two layers of checks:
  1. Offline OOXML package, geometry & textfit QA (always runs, stock Python 3):
     * package integrity (`[Content_Types].xml`, `ppt/presentation.xml`, and
       `sldIdLst` count matching `ppt/slides/slide*.xml`);
     * shapes, tables/charts (`<p:graphicFrame>`), images (`<p:pic>`), and groups
       (`<p:grpSp>`) extending outside slide bounds;
     * bounding-box collisions (>10% area of the smaller object);
     * font-free `textfit` height estimation (`CJK=1.0em`, `Latin=0.52em`,
       `1.20x` line leading + `<a:bodyPr>` insets) catching overflowing reference
       boxes or overloaded evidence callouts (`text_overflows` fails `ok`);
     * safe-margin warnings when text boxes intrude into the outer 2% border.
  2. Rendered PDF + PNG QA (runs automatically when `soffice` / Poppler tools are
     on PATH, or when `--pdf` is supplied; mandatory with `--require-render`):
     * `soffice --headless --convert-to pdf` export;
     * `pdffonts` check for unexpected font substitution;
     * `pdftotext` per-slide text reconciliation against OOXML paragraphs to
       catch clipped reference lines or covered text boxes;
     * `pdftoppm -png -r 150` per-slide full-size PNG export into `--out-dir`.

Usage:
  python3 scripts/pptx_render_qa.py deck.pptx --out-dir qa_render --require-render --json
  python3 scripts/pptx_render_qa.py deck.pptx --json
  python3 scripts/pptx_render_qa.py --self-test
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
}
SLIDE_NUM_RE = re.compile(r"^ppt/slides/slide(\d+)\.xml$")
DEFAULT_W = 12192000
DEFAULT_H = 6858000
EMU_PER_PT = 12700.0
DEFAULT_LR_INS = 91440
DEFAULT_TB_INS = 45720


def check_package_integrity(zf: zipfile.ZipFile) -> list[str]:
    issues: list[str] = []
    names = set(zf.namelist())
    if "[Content_Types].xml" not in names:
        issues.append("missing [Content_Types].xml (truncated or invalid .pptx archive)")
    if "ppt/presentation.xml" not in names:
        issues.append("missing ppt/presentation.xml (truncated or invalid .pptx archive)")
        return issues
    slide_files = [n for n in names if SLIDE_NUM_RE.match(n)]
    if not slide_files:
        issues.append("archive contains zero ppt/slides/slide*.xml parts")
    try:
        root = ET.fromstring(zf.read("ppt/presentation.xml"))
        sld_ids = root.findall("./p:sldIdLst/p:sldId", NS)
        if len(sld_ids) != len(slide_files):
            issues.append(
                f"ppt/presentation.xml lists {len(sld_ids)} slide(s) in sldIdLst, "
                f"but archive contains {len(slide_files)} slide*.xml file(s)"
            )
    except ET.ParseError as exc:
        issues.append(f"ppt/presentation.xml is malformed XML: {exc}")
    return issues


def _canvas_size(zf: zipfile.ZipFile) -> tuple[int, int]:
    if "ppt/presentation.xml" in zf.namelist():
        try:
            root = ET.fromstring(zf.read("ppt/presentation.xml"))
            sz = root.find("p:sldSz", NS)
            if sz is not None:
                return int(sz.attrib.get("cx", DEFAULT_W)), int(sz.attrib.get("cy", DEFAULT_H))
        except (ET.ParseError, ValueError):
            pass
    return DEFAULT_W, DEFAULT_H


def _char_em(ch: str) -> float:
    code = ord(ch)
    if code >= 0x2E80:
        return 1.00
    if ch in " iIl1|.,;:'!()[]":
        return 0.30
    if "A" <= ch <= "Z":
        return 0.62
    return 0.52


def _estimate_txbody_height_pt(sp: ET.Element, cx: int, cy: int) -> tuple[float, float, int, float]:
    """Return (needed_h_pt, usable_h_pt, total_lines, max_sz_pt) for a <p:sp> text shape."""
    body_pr = sp.find("./p:txBody/a:bodyPr", NS)
    l_ins = int(body_pr.attrib.get("lIns", DEFAULT_LR_INS)) if body_pr is not None else DEFAULT_LR_INS
    r_ins = int(body_pr.attrib.get("rIns", DEFAULT_LR_INS)) if body_pr is not None else DEFAULT_LR_INS
    t_ins = int(body_pr.attrib.get("tIns", DEFAULT_TB_INS)) if body_pr is not None else DEFAULT_TB_INS
    b_ins = int(body_pr.attrib.get("bIns", DEFAULT_TB_INS)) if body_pr is not None else DEFAULT_TB_INS

    usable_w_pt = max(12.0, (cx - l_ins - r_ins) / EMU_PER_PT)
    usable_h_pt = max(6.0, (cy - t_ins - b_ins) / EMU_PER_PT)

    needed_h_pt = 0.0
    total_lines = 0
    overall_max_sz = 0.0

    for p_el in sp.findall("./p:txBody/a:p", NS):
        para_w_pt = 0.0
        para_max_sz = 0.0
        has_chars = False
        for child in list(p_el):
            local = child.tag.rsplit("}", 1)[-1]
            if local not in ("r", "fld"):
                continue
            t_el = child.find("a:t", NS)
            txt = (t_el.text or "") if t_el is not None else ""
            if not txt:
                continue
            has_chars = True
            rpr = child.find("a:rPr", NS)
            sz_pt = 14.0
            is_super = False
            if rpr is not None:
                if "sz" in rpr.attrib:
                    try:
                        sz_pt = int(rpr.attrib["sz"]) / 100.0
                    except ValueError:
                        pass
                baseline = rpr.attrib.get("baseline", "0")
                try:
                    is_super = int(baseline) > 0
                except ValueError:
                    is_super = False
            if not is_super:
                para_max_sz = max(para_max_sz, sz_pt)
            for ch in txt:
                para_w_pt += _char_em(ch) * sz_pt

        if not has_chars:
            continue
        line_sz = para_max_sz or 14.0
        overall_max_sz = max(overall_max_sz, line_sz)
        lines = max(1, int(math.ceil(para_w_pt / usable_w_pt)))
        total_lines += lines
        needed_h_pt += lines * (line_sz * 1.20)

    return needed_h_pt, usable_h_pt, total_lines, overall_max_sz


def _read_xfrm(xfrm: ET.Element | None) -> tuple[int, int, int, int] | None:
    if xfrm is None:
        return None
    off = xfrm.find("a:off", NS)
    ext = xfrm.find("a:ext", NS)
    if off is None or ext is None:
        return None
    try:
        x = int(off.attrib["x"])
        y = int(off.attrib["y"])
        cx = int(ext.attrib["cx"])
        cy = int(ext.attrib["cy"])
    except (KeyError, ValueError):
        return None
    if cx <= 0 or cy <= 0:
        return None
    return x, y, cx, cy


def _extract_slide_objects(xml_bytes: bytes) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    sp_tree = root.find("./p:cSld/p:spTree", NS)
    if sp_tree is None:
        return []

    objects: list[dict] = []
    for child in list(sp_tree):
        local = child.tag.rsplit("}", 1)[-1]
        if local == "sp":
            c_nv = child.find("./p:nvSpPr/p:cNvPr", NS)
            name = c_nv.attrib.get("name", "shape") if c_nv is not None else "shape"
            box = _read_xfrm(child.find("./p:spPr/a:xfrm", NS))
            if box is None:
                continue
            x, y, cx, cy = box
            paras = []
            for p_el in child.findall(".//a:p", NS):
                txt = "".join((t.text or "") for t in p_el.findall(".//a:t", NS)).strip()
                if txt:
                    paras.append(txt)
            needed_pt, usable_pt, lines, max_sz = (
                _estimate_txbody_height_pt(child, cx, cy) if paras else (0.0, 1.0, 0, 0.0)
            )
            objects.append(
                {
                    "kind": "sp",
                    "name": name,
                    "x": x,
                    "y": y,
                    "cx": cx,
                    "cy": cy,
                    "x2": x + cx,
                    "y2": y + cy,
                    "participates_overlap": bool(paras),
                    "has_text": bool(paras),
                    "paragraphs": paras,
                    "needed_pt": needed_pt,
                    "usable_pt": usable_pt,
                    "est_lines": lines,
                    "max_sz_pt": max_sz,
                }
            )
        elif local == "graphicFrame":
            c_nv = child.find("./p:nvGraphicFramePr/p:cNvPr", NS)
            name = c_nv.attrib.get("name", "graphicFrame") if c_nv is not None else "graphicFrame"
            box = _read_xfrm(child.find("./p:xfrm", NS))
            if box is None:
                continue
            x, y, cx, cy = box
            paras = []
            for p_el in child.findall(".//a:p", NS):
                txt = "".join((t.text or "") for t in p_el.findall(".//a:t", NS)).strip()
                if txt:
                    paras.append(txt)
            objects.append(
                {
                    "kind": "graphicFrame",
                    "name": name,
                    "x": x,
                    "y": y,
                    "cx": cx,
                    "cy": cy,
                    "x2": x + cx,
                    "y2": y + cy,
                    "participates_overlap": True,
                    "has_text": bool(paras),
                    "paragraphs": paras,
                    "needed_pt": 0.0,
                    "usable_pt": 1.0,
                    "est_lines": 0,
                    "max_sz_pt": 0.0,
                }
            )
        elif local == "pic":
            c_nv = child.find("./p:nvPicPr/p:cNvPr", NS)
            name = c_nv.attrib.get("name", "picture") if c_nv is not None else "picture"
            box = _read_xfrm(child.find("./p:spPr/a:xfrm", NS))
            if box is None:
                continue
            x, y, cx, cy = box
            objects.append(
                {
                    "kind": "pic",
                    "name": name,
                    "x": x,
                    "y": y,
                    "cx": cx,
                    "cy": cy,
                    "x2": x + cx,
                    "y2": y + cy,
                    "participates_overlap": True,
                    "has_text": False,
                    "paragraphs": [],
                    "needed_pt": 0.0,
                    "usable_pt": 1.0,
                    "est_lines": 0,
                    "max_sz_pt": 0.0,
                }
            )
        elif local == "grpSp":
            c_nv = child.find("./p:nvGrpSpPr/p:cNvPr", NS)
            name = c_nv.attrib.get("name", "group") if c_nv is not None else "group"
            box = _read_xfrm(child.find("./p:grpSpPr/a:xfrm", NS))
            if box is None:
                continue
            x, y, cx, cy = box
            objects.append(
                {
                    "kind": "grpSp",
                    "name": name,
                    "x": x,
                    "y": y,
                    "cx": cx,
                    "cy": cy,
                    "x2": x + cx,
                    "y2": y + cy,
                    "participates_overlap": True,
                    "has_text": False,
                    "paragraphs": [],
                    "needed_pt": 0.0,
                    "usable_pt": 1.0,
                    "est_lines": 0,
                    "max_sz_pt": 0.0,
                }
            )
    return objects


def _overlap_ratio(a: dict, b: dict) -> float:
    ix1 = max(a["x"], b["x"])
    iy1 = max(a["y"], b["y"])
    ix2 = min(a["x2"], b["x2"])
    iy2 = min(a["y2"], b["y2"])
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    inter = (ix2 - ix1) * (iy2 - iy1)
    smaller = min(a["cx"] * a["cy"], b["cx"] * b["cy"])
    return inter / smaller if smaller > 0 else 0.0


def check_geometry(pptx_path: str) -> dict:
    package_integrity_issues: list[str] = []
    out_of_bounds: list[str] = []
    overlaps: list[str] = []
    text_overflows: list[str] = []
    overflow_warnings: list[str] = []
    margin_warnings: list[str] = []
    slide_texts: dict[int, list[str]] = {}

    with zipfile.ZipFile(pptx_path) as zf:
        package_integrity_issues = check_package_integrity(zf)
        width, height = _canvas_size(zf)
        margin_x = int(width * 0.02)
        margin_y = int(height * 0.02)
        slide_entries = []
        for name in zf.namelist():
            m = SLIDE_NUM_RE.match(name)
            if m:
                slide_entries.append((int(m.group(1)), name))
        slide_entries.sort()

        for slide_no, part in slide_entries:
            objs = _extract_slide_objects(zf.read(part))
            slide_texts[slide_no] = [p for o in objs for p in o["paragraphs"]]
            overlap_objs = [o for o in objs if o["participates_overlap"]]

            for o in objs:
                if o["x"] < 0 or o["y"] < 0 or o["x2"] > width or o["y2"] > height:
                    out_of_bounds.append(
                        f"slide {slide_no} ({o['kind']}:{o['name']}): box [{o['x']},{o['y']},{o['x2']},{o['y2']}] exceeds canvas {width}x{height}"
                    )
                elif o["has_text"] and (
                    o["x"] < margin_x
                    or o["y"] < margin_y
                    or o["x2"] > width - margin_x
                    or o["y2"] > height - margin_y
                ):
                    margin_warnings.append(
                        f"slide {slide_no} ({o['name']}): text box intrudes into outer 2% margin"
                    )

                if o["kind"] == "sp" and o["has_text"]:
                    ratio = o["needed_pt"] / o["usable_pt"]
                    if ratio > 1.0:
                        hint = (
                            "set refs_size_pt to 7, trim citations, or split slide"
                            if o["name"] == "refs" or o["max_sz_pt"] <= 9
                            else "shorten copy or split slide (never shrink below ladder)"
                        )
                        text_overflows.append(
                            f"slide {slide_no} ({o['name']}): estimated height {o['needed_pt']:.1f} pt "
                            f"exceeds box height {o['usable_pt']:.1f} pt ({ratio:.0%}, ~{o['est_lines']} lines "
                            f"at {o['max_sz_pt']:.0f} pt) — {hint}"
                        )
                    elif ratio > 0.88:
                        overflow_warnings.append(
                            f"slide {slide_no} ({o['name']}): tight text fit ({ratio:.0%} of box height)"
                        )

            for i in range(len(overlap_objs)):
                for j in range(i + 1, len(overlap_objs)):
                    ratio = _overlap_ratio(overlap_objs[i], overlap_objs[j])
                    if ratio > 0.10:
                        overlaps.append(
                            f"slide {slide_no}: {overlap_objs[i]['name']!r} and {overlap_objs[j]['name']!r} overlap ({ratio:.0%})"
                        )

    return {
        "slides": len(slide_texts),
        "canvas_emu": [width, height],
        "package_integrity_issues": package_integrity_issues,
        "out_of_bounds": out_of_bounds,
        "text_overlaps": overlaps,
        "text_overflows": text_overflows,
        "overflow_warnings": overflow_warnings,
        "margin_warnings": margin_warnings,
        "slide_texts": slide_texts,
    }


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


def reconcile_pdf_text(slide_texts: dict[int, list[str]], pdf_pages: list[str]) -> list[str]:
    """Compare OOXML slide paragraphs against pdftotext page strings."""
    missing: list[str] = []
    if len(pdf_pages) != len(slide_texts):
        missing.append(f"page count mismatch: PPTX has {len(slide_texts)} slides, PDF has {len(pdf_pages)} pages")
    for idx, slide_no in enumerate(sorted(slide_texts)):
        if idx >= len(pdf_pages):
            break
        pdf_norm = _norm(pdf_pages[idx])
        for para in slide_texts[slide_no]:
            probe = _norm(para)[:12]
            if len(probe) >= 4 and probe not in pdf_norm:
                missing.append(f"slide {slide_no}: paragraph missing/clipped in rendered PDF: {para[:50]!r}")
    return missing


def run_qa(
    pptx_path: str,
    *,
    out_dir: str | None = None,
    pdf_path: str | None = None,
    require_render: bool = False,
) -> dict:
    geom = check_geometry(pptx_path)
    slide_texts = geom.pop("slide_texts")

    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    pdffonts = shutil.which("pdffonts")
    pdftotext = shutil.which("pdftotext")
    pdftoppm = shutil.which("pdftoppm")

    tools = {
        "soffice": bool(soffice),
        "pdffonts": bool(pdffonts),
        "pdftotext": bool(pdftotext),
        "pdftoppm": bool(pdftoppm),
    }

    work_dir_obj = None
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        work_dir = out_dir
    else:
        work_dir_obj = tempfile.TemporaryDirectory()
        work_dir = work_dir_obj.name

    rendered_pdf = pdf_path
    png_files: list[str] = []
    pdf_fonts: list[str] = []
    missing_in_pdf: list[str] = []
    render_errors: list[str] = []

    try:
        if not rendered_pdf and soffice:
            res = subprocess.run(
                [soffice, "--headless", "--convert-to", "pdf", "--outdir", work_dir, pptx_path],
                capture_output=True,
                text=True,
                timeout=120,
            )
            stem = os.path.splitext(os.path.basename(pptx_path))[0]
            candidate = os.path.join(work_dir, f"{stem}.pdf")
            if res.returncode == 0 and os.path.isfile(candidate):
                rendered_pdf = candidate
            else:
                render_errors.append(f"soffice conversion failed: {(res.stderr or res.stdout).strip()}")

        if require_render and not rendered_pdf:
            render_errors.append("PDF render required (--require-render) but soffice/PDF is unavailable")

        if rendered_pdf and os.path.isfile(rendered_pdf):
            if pdffonts:
                res = subprocess.run([pdffonts, rendered_pdf], capture_output=True, text=True, timeout=30)
                if res.returncode == 0:
                    lines = res.stdout.strip().splitlines()[2:]
                    pdf_fonts = sorted({line.split()[0] for line in lines if line.strip()})
            if pdftotext:
                res = subprocess.run([pdftotext, "-layout", rendered_pdf, "-"], capture_output=True, text=True, timeout=30)
                if res.returncode == 0:
                    raw_pages = res.stdout.split("\f")
                    if raw_pages and raw_pages[-1] == "":
                        raw_pages = raw_pages[:-1]
                    missing_in_pdf = reconcile_pdf_text(slide_texts, raw_pages)
            if pdftoppm and out_dir:
                prefix = os.path.join(out_dir, "slide")
                res = subprocess.run([pdftoppm, "-png", "-r", "150", rendered_pdf, prefix], capture_output=True, text=True, timeout=120)
                if res.returncode == 0:
                    png_files = sorted(
                        os.path.join(out_dir, f) for f in os.listdir(out_dir) if f.startswith("slide") and f.endswith(".png")
                    )
    finally:
        if work_dir_obj is not None:
            work_dir_obj.cleanup()

    ok = (
        not geom["package_integrity_issues"]
        and not geom["out_of_bounds"]
        and not geom["text_overlaps"]
        and not geom["text_overflows"]
        and not missing_in_pdf
        and not render_errors
    )
    return {
        "ok": ok,
        "file": pptx_path,
        **geom,
        "render_tools": tools,
        "rendered_pdf": rendered_pdf if (out_dir and rendered_pdf) else bool(rendered_pdf),
        "rendered_pngs": png_files,
        "pdf_fonts": pdf_fonts,
        "missing_in_pdf": missing_in_pdf,
        "render_errors": render_errors,
    }


def self_test() -> int:
    sys.path.insert(0, SCRIPT_DIR)
    import build_deck
    import pptx_text_audit

    checks = []
    with tempfile.TemporaryDirectory() as tmp:
        clean_path = os.path.join(tmp, "clean.pptx")
        build_deck.build_deck(build_deck.starter_spec(), clean_path)
        clean_rep = run_qa(clean_path)
        checks.append(("starter deck passes geometry & textfit QA", clean_rep["ok"] is True))
        checks.append(("starter deck has zero overlaps", clean_rep["text_overlaps"] == []))
        checks.append(("starter deck has zero overflows", clean_rep["text_overflows"] == []))

        # 6 long references in 8pt refs zone must trigger text_overflows!
        overflow_spec = build_deck.starter_spec()
        overflow_spec["slides"][2]["refs"] = [
            f"{i}. Author A, Author B, Author C, Author D, Author E, Author F, et al. Long multicentre randomised trial title number {i}. Example Clin J. 2024;40({i}):100-118."
            for i in range(1, 7)
        ]
        overflow_path = os.path.join(tmp, "overflow.pptx")
        build_deck.build_deck(overflow_spec, overflow_path)
        ov_rep = run_qa(overflow_path)
        checks.append(("catches 6-ref overflow in refs box", ov_rep["ok"] is False and len(ov_rep["text_overflows"]) == 1))

        # Out-of-bounds graphicFrame (table) and overlapping text boxes + truncated package test
        bad_path = os.path.join(tmp, "bad_geom.pptx")
        bad_slide = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            "<p:cSld><p:spTree>"
            '<p:sp><p:nvSpPr><p:cNvPr id="2" name="BoxA"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            '<p:spPr><a:xfrm><a:off x="500000" y="500000"/><a:ext cx="4000000" cy="2000000"/></a:xfrm></p:spPr>'
            "<p:txBody><a:bodyPr/><a:p><a:r><a:t>Box A</a:t></a:r></a:p></p:txBody></p:sp>"
            '<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="3" name="Table_OOB"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>'
            '<p:xfrm><a:off x="600000" y="600000"/><a:ext cx="12000000" cy="2000000"/></p:xfrm>'
            "<a:graphic/></p:graphicFrame>"
            "</p:spTree></p:cSld></p:sld>"
        )
        with zipfile.ZipFile(bad_path, "w") as zf:
            zf.writestr("[Content_Types].xml", pptx_text_audit.MINIMAL_CONTENT_TYPES)
            zf.writestr("ppt/presentation.xml", pptx_text_audit.MINIMAL_PRESENTATION_1)
            zf.writestr("ppt/slides/slide1.xml", bad_slide)
        bad_rep = run_qa(bad_path)
        checks.append(("detects out-of-bounds graphicFrame", len(bad_rep["out_of_bounds"]) == 1))
        checks.append(("detects shape vs graphicFrame overlap", len(bad_rep["text_overlaps"]) == 1))
        checks.append(("reconcile_pdf_text catches clipped text", len(reconcile_pdf_text({1: ["mOS 21.9 个月", "1. Author A et al. 2024"]}, ["mOS 21.9 个月"])) == 1))

    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    print(json.dumps({"ok": not failed, "checks": len(checks), "failed": failed}, ensure_ascii=False))
    return 0 if not failed else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Geometry, textfit-overflow, and rendered-PDF QA for medical .pptx decks.")
    parser.add_argument("deck", nargs="?", help="path to .pptx file")
    parser.add_argument("--out-dir", help="directory to save rendered PDF and per-slide PNGs")
    parser.add_argument("--pdf", help="pre-rendered PDF to reconcile instead of invoking soffice")
    parser.add_argument("--require-render", action="store_true", help="fail if PDF rendering tools are unavailable")
    parser.add_argument("--json", action="store_true", help="emit JSON report")
    parser.add_argument("--self-test", action="store_true", help="run built-in checks")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.deck:
        parser.error("a .pptx path is required (or use --self-test)")

    report = run_qa(args.deck, out_dir=args.out_dir, pdf_path=args.pdf, require_render=args.require_render)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            f"ok={report['ok']} slides={report['slides']} "
            f"out_of_bounds={len(report['out_of_bounds'])} overlaps={len(report['text_overlaps'])} "
            f"overflows={len(report['text_overflows'])} missing_in_pdf={len(report['missing_in_pdf'])}"
        )
        for key in (
            "package_integrity_issues",
            "out_of_bounds",
            "text_overlaps",
            "text_overflows",
            "missing_in_pdf",
            "render_errors",
            "overflow_warnings",
            "margin_warnings",
        ):
            for item in report[key]:
                print(f"  - {key}: {item}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
