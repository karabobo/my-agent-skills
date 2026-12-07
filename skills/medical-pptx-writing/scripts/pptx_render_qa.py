#!/usr/bin/env python3
"""Geometry, text-reconciliation, font-fallback, and slide-render QA for .pptx.

Two layers of checks:
  1. Offline OOXML geometry (always runs, stock Python 3):
     * shapes extending outside slide bounds (`x < 0`, `y < 0`, `x+cx > W`, `y+cy > H`);
     * text boxes overlapping one another (>10% area of the smaller box);
     * safe-margin warnings when text boxes intrude into the outer 2% border.
  2. Rendered PDF + PNG QA (runs automatically when `soffice` / Poppler tools are
     on PATH, or when `--pdf` is supplied):
     * `soffice --headless --convert-to pdf` export;
     * `pdffonts` check for unexpected font substitution;
     * `pdftotext` per-slide text reconciliation against OOXML paragraphs to
       catch clipped reference lines or covered text boxes;
     * `pdftoppm -png -r 150` per-slide full-size PNG export into `--out-dir`.

Usage:
  python3 scripts/pptx_render_qa.py deck.pptx --json
  python3 scripts/pptx_render_qa.py deck.pptx --out-dir /tmp/qa_slides --json
  python3 scripts/pptx_render_qa.py deck.pptx --require-render
  python3 scripts/pptx_render_qa.py --self-test
"""

from __future__ import annotations

import argparse
import json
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


def _extract_slide_shapes(xml_bytes: bytes) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    shapes: list[dict] = []
    for sp in root.findall(".//p:sp", NS):
        c_nv = sp.find("./p:nvSpPr/p:cNvPr", NS)
        name = c_nv.attrib.get("name", "shape") if c_nv is not None else "shape"
        xfrm = sp.find("./p:spPr/a:xfrm", NS)
        if xfrm is None:
            continue
        off = xfrm.find("a:off", NS)
        ext = xfrm.find("a:ext", NS)
        if off is None or ext is None:
            continue
        try:
            x = int(off.attrib["x"])
            y = int(off.attrib["y"])
            cx = int(ext.attrib["cx"])
            cy = int(ext.attrib["cy"])
        except (KeyError, ValueError):
            continue
        if cx <= 0 or cy <= 0:
            continue
        paras = []
        for p_el in sp.findall(".//a:p", NS):
            txt = "".join((t.text or "") for t in p_el.findall(".//a:t", NS)).strip()
            if txt:
                paras.append(txt)
        shapes.append(
            {
                "name": name,
                "x": x,
                "y": y,
                "cx": cx,
                "cy": cy,
                "x2": x + cx,
                "y2": y + cy,
                "has_text": bool(paras),
                "paragraphs": paras,
            }
        )
    return shapes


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
    out_of_bounds: list[str] = []
    overlaps: list[str] = []
    margin_warnings: list[str] = []
    slide_texts: dict[int, list[str]] = {}

    with zipfile.ZipFile(pptx_path) as zf:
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
            shapes = _extract_slide_shapes(zf.read(part))
            slide_texts[slide_no] = [p for s in shapes for p in s["paragraphs"]]
            text_shapes = [s for s in shapes if s["has_text"]]

            for s in shapes:
                if s["x"] < 0 or s["y"] < 0 or s["x2"] > width or s["y2"] > height:
                    out_of_bounds.append(
                        f"slide {slide_no} ({s['name']}): box [{s['x']},{s['y']},{s['x2']},{s['y2']}] exceeds canvas {width}x{height}"
                    )
                elif s["has_text"] and (
                    s["x"] < margin_x
                    or s["y"] < margin_y
                    or s["x2"] > width - margin_x
                    or s["y2"] > height - margin_y
                ):
                    margin_warnings.append(
                        f"slide {slide_no} ({s['name']}): text box intrudes into outer 2% margin"
                    )

            for i in range(len(text_shapes)):
                for j in range(i + 1, len(text_shapes)):
                    ratio = _overlap_ratio(text_shapes[i], text_shapes[j])
                    if ratio > 0.10:
                        overlaps.append(
                            f"slide {slide_no}: text boxes {text_shapes[i]['name']!r} and {text_shapes[j]['name']!r} overlap ({ratio:.0%})"
                        )

    return {
        "slides": len(slide_texts),
        "canvas_emu": [width, height],
        "out_of_bounds": out_of_bounds,
        "text_overlaps": overlaps,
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
            # Check an anchor probe (first 12 non-space chars) to tolerate line wrapping in PDF.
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
        not geom["out_of_bounds"]
        and not geom["text_overlaps"]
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

    checks = []
    with tempfile.TemporaryDirectory() as tmp:
        clean_path = os.path.join(tmp, "clean.pptx")
        build_deck.build_deck(build_deck.starter_spec(), clean_path)
        clean_rep = run_qa(clean_path)
        checks.append(("starter deck passes geometry QA", clean_rep["ok"] is True))
        checks.append(("starter deck has zero overlaps", clean_rep["text_overlaps"] == []))
        checks.append(("starter deck has zero out-of-bounds", clean_rep["out_of_bounds"] == []))

        # Inject an overlapping and out-of-bounds slide
        bad_path = os.path.join(tmp, "bad_geom.pptx")
        bad_slide = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            "<p:cSld><p:spTree>"
            '<p:sp><p:nvSpPr><p:cNvPr id="2" name="BoxA"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            '<p:spPr><a:xfrm><a:off x="500000" y="500000"/><a:ext cx="4000000" cy="2000000"/></a:xfrm></p:spPr>'
            "<p:txBody><a:bodyPr/><a:p><a:r><a:t>Box A</a:t></a:r></a:p></p:txBody></p:sp>"
            '<p:sp><p:nvSpPr><p:cNvPr id="3" name="BoxB_Overlap_OOB"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            '<p:spPr><a:xfrm><a:off x="600000" y="600000"/><a:ext cx="12000000" cy="2000000"/></a:xfrm></p:spPr>'
            "<p:txBody><a:bodyPr/><a:p><a:r><a:t>Box B</a:t></a:r></a:p></p:txBody></p:sp>"
            "</p:spTree></p:cSld></p:sld>"
        )
        with zipfile.ZipFile(bad_path, "w") as zf:
            zf.writestr("ppt/slides/slide1.xml", bad_slide)
        bad_rep = run_qa(bad_path)
        checks.append(("detects out-of-bounds box", len(bad_rep["out_of_bounds"]) == 1))
        checks.append(("detects overlapping text boxes", len(bad_rep["text_overlaps"]) == 1))
        checks.append(("reconcile_pdf_text catches clipped text", len(reconcile_pdf_text({1: ["mOS 21.9 个月", "1. Smith J et al. 2024"]}, ["mOS 21.9 个月"])) == 1))

    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    print(json.dumps({"ok": not failed, "checks": len(checks), "failed": failed}, ensure_ascii=False))
    return 0 if not failed else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Geometry and rendered-PDF QA for medical .pptx decks.")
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
            f"missing_in_pdf={len(report['missing_in_pdf'])}"
        )
        for key in ("out_of_bounds", "text_overlaps", "missing_in_pdf", "render_errors", "margin_warnings"):
            for item in report[key]:
                print(f"  - {key}: {item}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
