# Visual and Editable PPTX Production

Full house rules (template precedence, `scripts/build_deck.py` + `assets/layouts.json`, font slots, whole-point sizes, `lang`, brackets, bare superscripts, single NLM reference box, figure attribution/de-identification, and speaker-notes recipe) are defined in [house-rules.md](house-rules.md). This reference covers visual hierarchy, editable object construction, and `python-pptx` / OOXML implementation patterns.

## Visual system first

Define before slide production:

- slide size and safe margins;
- source deck master and layouts;
- title, subtitle, body, label, and citation hierarchy;
- theme and functional colors;
- chart palette and treatment-arm consistency;
- image, icon, mechanism, and table style;
- recurring page archetypes.

Use one visual center per slide. Establish reading order through position, scale, whitespace, alignment, and restrained color. Split content before shrinking text.

## Editable object priority

1. Native PowerPoint text, shapes, connectors, tables, and charts
2. SVG for scalable icons and scientific components
3. Raster only for photographs, scans, pathology/radiology, faithful source figures, or visuals that cannot be reliably reconstructed (confirm patient de-identification on clinical/imaging assets, and add a compact `Adapted from Author Year^N` line below reproduced published figures per [house-rules.md](house-rules.md#8-figure-attribution-and-patient-de-identification))

Never flatten a whole slide merely to preserve appearance.

Keep these editable:

- titles and body copy;
- key numbers, labels, legends, and annotations;
- tables and chart data where practical;
- flowchart and mechanism labels;
- references and footnotes;
- brand colors and repeated components.

SVG is scalable but may still be a single object. If future component-level editing is expected, rebuild or convert it into native shapes. Keep external SVG/data source files with the deliverable when relevant.

## Charts

Prefer native charts or editable vector reconstruction. Preserve:

- exact data and analysis set;
- axis meaning and scale;
- units and endpoint names;
- HR/CI/P value;
- risk tables and censoring information when material;
- cutoff and source.

Do not crop or recolor a source figure in a way that changes interpretation. If a faithful source image must remain raster, place interpretation in editable native text beside it.

## Mechanism diagrams

Build with independent scientific components, connectors, and editable labels when possible. Create connectors before nodes so they remain behind entities. Keep mechanism, evidence, and clinical outcome visually distinct. Do not depict an unproven causal bridge as established.

## Tables

Use native tables or shapes, not screenshots. Keep headers, units, denominators, footnotes, and values editable. Split dense tables instead of reducing them to unreadable sizes.

## Beautification prompt

> Beautify this medical slide without changing medical meaning. Preserve all validated data and qualifiers. Improve hierarchy, alignment, spacing, reading order, typography, and restrained brand-color use. Delete repetition or split the slide before shrinking text. Keep all new text, shapes, labels, and icons editable. Do not flatten the slide, alter statistics, hide confidence intervals, or use visual emphasis that exceeds the evidence.

## Editable production prompt

> Produce a native, vector-first, editable PPTX. Use native text, shapes, connectors, tables, and charts wherever practical; SVG for scalable scientific/icon components; and raster only for photographs, medical images, or source figures that cannot be reliably rebuilt. Do not flatten whole slides. Keep key data, labels, legends, citations, and mechanism text editable. Report which components are native, SVG, raster, or only partially editable and why.

## Editability levels

- **Fully editable:** native text, shapes, tables, charts, and connectors.
- **Vector editable:** scalable vector object, with limited internal editing unless converted.
- **Partially editable:** native copy around unavoidable raster source content.
- **Flattened:** whole slide or key content is a single image; unacceptable unless explicitly requested.

Target fully editable delivery; allow partially editable content only with a stated scientific or technical reason.


## Grouping locks

The rule is in [house-rules.md](house-rules.md#3-grouping-locks). Mechanically, a shape becomes ungroupable through `<a:spLocks noGrp="1"/>` inside `<p:cNvSpPr>`; a group through attributes on `<p:cNvGrpSpPr>`. Both are "禁止组合" markers, to be cleared when introduced by a copied template shape or a LibreOffice round-trip (`python-pptx`'s `add_textbox`/`add_shape` do not set them).

```bash
unzip -p deck.pptx 'ppt/slides/slide*.xml' | grep -o 'noGrp="1"' | wc -l   # expect 0
```

Leave grouping state to the user: independent objects stay independently editable.

## Font defaults (implementation)

House rules for fonts and sizes live in [house-rules.md](house-rules.md#4-typography-and-whole-point-font-sizes); this is the code pattern.

- Chinese text: `微软雅黑` (Microsoft YaHei). Latin text: `Arial`. Write both slots on every run and on the master defaults:

  ```xml
  <a:rPr ...><a:latin typeface="Arial"/><a:ea typeface="微软雅黑"/><a:cs typeface="Arial"/></a:rPr>
  ```

- Set the pair once in `ppt/theme/theme1.xml` (`<a:majorFont>`/`<a:minorFont>`) so later shapes inherit it. Spot-check the theme with `unzip -p deck.pptx ppt/theme/theme1.xml | grep -o 'typeface="[^"]*"' | sort -u`.
- Whole points only, chosen when the text is written: 8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32. Set `sz` on the run at creation; scaling a text box, auto-fit shrink, or resizing a copied block is what produces 10.5, 13.13 and 8.63 pt.

  ```python
  from pptx.util import Pt
  run = paragraph.add_run()
  run.text = "ORR 68% [95% CI 52–81]"
  run.font.size = Pt(14)          # whole point, set before the text lands in the file
  ```

- Title size: 24 pt by default, 20–32 pt allowed.
- A fractional `sz` already in the file is a repair case: round it to the nearest whole point, keeping titles at or above 20 pt and the reference list at or above 7 pt.
- Fonts are named, not embedded by default; state this when the deck must look identical on a machine without 微软雅黑/Arial.

## Proofing language (implementation)

Proofing language is a per-run property (`<a:rPr lang="…">`) and belongs to the call that creates the run. A script-built deck inherits `en-US` from the package default, so Chinese runs get proofed by an English dictionary unless set explicitly.

  ```python
  run = paragraph.add_run()
  run.text = "结论句"
  run.font.size = Pt(14)
  run.font._rPr.set("lang", "zh-CN")      # same call, not a later cleanup
  ```

- Set `lang="zh-CN"` on every run whose text contains Chinese, `lang="en-US"` on Latin-only runs, and a matching `<a:endParaRPr lang="…"/>` for each paragraph. Mixed runs take `zh-CN`; split the run if the Latin part matters.
- PowerPoint records past proofing results as `err="1"` on run properties; those marks survive a language fix and must be removed from the file.
- The writer sets `lang` and a whole-point `sz` on each run; the audit only reports what escaped (`non_integer_sizes` for fractional `sz`; `--fix` rounds half-up for inherited files).
- Brackets, citation markers and the bottom-left reference box follow [house-rules.md](house-rules.md#6-confidence-intervals-and-bare-superscript-citation-markers) and [house-rules.md](house-rules.md#7-bottom-left-reference-box). Pattern for the marker: a run with `baseline="30000"` at one size step below the body text; several sources share one run (`1,3`).
- Confirm before delivery:

  ```bash
  python3 scripts/pptx_text_audit.py deck.pptx --json      # audit only
  python3 scripts/pptx_text_audit.py deck.pptx --fix --output deck.fixed.pptx
  python3 scripts/pptx_render_qa.py deck.pptx --out-dir qa_render --require-render --json
  ```

  A clean report is `missing_lang=0 wrong_lang=0 err_flags=0 non_integer_sizes=0`. The audit covers slides, notes, layouts and masters, and the repaired file must still open in PowerPoint (check by rendering one page).

## Bottom-left reference list (implementation)

- One text box per slide, anchored bottom-left, spanning the content width above the bottom margin and aligned with the left text margin.
- One paragraph per reference in NLM short style (`nlm_short.ens`); apply the author-list truncation that `nlm_short.ens` defines (confirm by exporting one reference from EndNote).
- After the render pass, confirm the box is complete, unclipped, inside the slide, and not covered by other objects.
