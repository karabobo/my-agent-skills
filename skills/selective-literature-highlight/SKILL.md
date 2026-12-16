---
name: selective-literature-highlight
description: "对医学论断所引文献制作关键、简洁、克制、可见的原生 PDF 精选高亮；适用于逐篇核对后的证据标记，不用于装饰性大片涂色或整套 PPT 论断审计. / Produce restrained, readable native PDF highlights for exact passages supporting a cited medical claim; focused paper-by-paper marking, not decorative bulk colouring or full-deck audit."
whenToUse: "已明确医学论断与对应原文 PDF，需在 PDF 副本上制作克制、可读、无遮挡的原生 Highlight 高亮标注并做同页消歧与结构验收时使用。 / Use when placing and verifying restrained native PDF Highlight annotations for verified claim passages on a copy of a source PDF."
---

# Selective literature highlights / 文献精选核对高亮

## 中文摘要

针对已核实的医学论断，在原文 PDF 副本上制作关键、简洁、克制、可见的原生 Highlight 标注（原件保持不变，整套 PPT 逐条审计交给 `pdf-claim-highlighter`）。判定值、模式与验收规则以 `evidence-review.md` 为唯一来源。使用 `scripts/highlight_pdf.mjs` 生成高亮（同页重复文本必须用 `near`、`region` 或 `occurrence` 消歧），并用 `scripts/check_pdf_highlights.mjs` 做结构检查，最后逐页目视完成语义与位置两道验收。

## English

Input: the exact displayed claim, citation/work ID, and candidate source PDF. Output: an untouched original PDF, a separately saved highlighted copy (created only when authorized by the active `highlight_mode`), and one ledger row per claim/proposition. For a full slide-by-slide deck audit, use `pdf-claim-highlighter`; this skill owns the focused PDF annotation pass.

Read [../medical-reference-workflow/references/evidence-review.md](../medical-reference-workflow/references/evidence-review.md) first and honour the user-authorized `highlight_mode` (`direct_support` by default; `closest_passage` only with authorization) and `annotation_policy` (`color_only` when no text comments are wanted). For a slide-literature package, follow the PDF naming rule in [../medical-reference-workflow/references/handoff-contract.md](../medical-reference-workflow/references/handoff-contract.md#pdf-naming-for-a-slide-literature-package): keep originals and highlighted copies in separate folders with identical `Px-x，author-year-title.pdf` names and never add `highlight`/`highlighted` to filenames.

### Setup

Install the local Node dependencies (`pdf-lib` and `pdfjs-dist`) once in this skill's directory before running the PDF scripts:

```bash
cd <selective-literature-highlight-skill-dir>
npm install
node scripts/highlight_pdf.mjs --self-test
node scripts/check_pdf_highlights.mjs --self-test
```

### Workflow

1. **Verify first.** Match visible PDF title, first author, year, DOI, and article-versus-supplement/version to the citation. Locate the exact result sentence, definition, table cell, figure, or qualifying footnote that addresses the proposition. Record PDF page (1-based), printed page when different, and a short excerpt. If document identity or support is uncertain, record the reason and leave the PDF unhighlighted.
2. **Key.** Choose the shortest span that lets a reader verify the proposition: typically one result sentence or specific table cells plus any meaning-changing qualifier. Bare numbers without population, denominator, endpoint, or time point are incomplete.
3. **Concise and restrained.** Place a small number of short, editable native PDF `Highlight` annotations per claim. Avoid whole paragraphs, whole tables, opaque rectangles, and marking every occurrence of a number on a page. The original PDF stays untouched. For scanned pages without a text layer, confirm visible words before placing coordinate-based annotations.
4. **Visible.** Use a legible, low-opacity highlight (default `[1, 0.85, 0.2]` muted gold at `0.28` opacity) that does not obscure text or table rules; the checker enforces opacity 0.15–0.40, ≤10 highlights and ≤12% quad area per page.
5. **Check and visually accept.** Run the structural checker and then reopen/render every annotated page at reading size to complete both the semantic and position acceptance passes in [evidence-review.md](../medical-reference-workflow/references/evidence-review.md#two-acceptance-passes). Record `claim_id`, exact claim, work ID, source file/version and SHA-256, PDF/printed page, excerpt/location, `claim_verdict`, `coverage_state`, annotation count, highlighted-copy path, and caveats.

### Span-Selection Rules

- **Long compound sentences:** highlight only the cited endpoint, its corresponding statistic/interval, and any qualifier that changes the conclusion. Split into one or two short spans when needed and skip unrelated sibling endpoints in the same sentence.
- **Tables (3-box rule):** mark only the target value cell, the row label (with denominator), and the arm/column header when needed for context — not an entire row or table. Add a separate short highlight on a table footnote only when that footnote changes interpretation.
- **One merged pass per source PDF:** when one paper supports multiple slide claims, group requests by `work_id` and file version, share a single highlight ID for reused passages, deduplicate overlapping spans, and run `highlight_pdf.mjs` once from the untouched original with a single `SPEC.json`.

### Generating and Checking Highlights (scripts)

Write a JSON spec and run `scripts/highlight_pdf.mjs` (it rejects the same path for `SOURCE.pdf` and `OUTPUT.pdf`):

```bash
node scripts/highlight_pdf.mjs SOURCE.pdf OUTPUT.pdf SPEC.json
```

`SPEC.json` format:

```json
{
  "highlights": [
    {
      "id": "C1-P1",
      "page": 3,
      "text": "12/40 (30%)",
      "near": "Arm A",
      "color": [1, 0.85, 0.2],
      "opacity": 0.28
    }
  ]
}
```

Disambiguation rules (enforced by `highlight_pdf.mjs` — if `text` appears more than once on `page` without disambiguation, the script aborts and lists every candidate's bounding box and context instead of guessing the first hit):

- `region`: `[x1, y1, x2, y2]` in PDF points (origin bottom-left) — keeps only matches whose centre falls inside the box (e.g. to exclude footers or another column).
- `near`: anchor text on the same page (such as a row/column header like `"Arm A"` or `"Table 2"`) — picks the match closest to that anchor. Add `"near_occurrence": 1` (1-based) if the anchor text itself repeats on the page.
- `occurrence`: 1-based index among remaining matches in content stream order.
- `all`: `true` only when every remaining match on the page is intentionally meant to be marked (rare).

Matching normalizes compatibility ligatures and dash variants and supports retaining or omitting a line-end word hyphen. If an exact passage still fails to match, inspect the extracted text and use a shorter clause retaining the endpoint, statistics and qualifier. A request may cover up to 240 normalized non-whitespace characters and four lines. Distant text on the same row is marked with separate quads.

After generating `OUTPUT.pdf`, run the structural checker with `--expected-count` matching the ledger:

```bash
node scripts/check_pdf_highlights.mjs SOURCE.pdf OUTPUT.pdf --expected-count <N>
```

When PyMuPDF (`fitz`) is available in Python, `python3 scripts/check_pdf_highlights.py SOURCE.pdf OUTPUT.pdf --expected-count <N>` (optionally `--render`) can be run as an extra cross-check. Both checks enforce opacity from 0.15 to 0.40, at most 10 highlights and 12% total quad area per page, and at most 30% overlap relative to the smaller quad. The Node checker also compares the original Link/Widget annotations, decoded page content, media/crop boxes and rotation. Complete the semantic and visual checks after structural validation.
