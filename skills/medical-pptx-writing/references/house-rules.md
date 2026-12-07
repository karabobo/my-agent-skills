# House Rules — Single Source of Truth

This document is the authoritative specification for layout geometry, typography, proofing hygiene, brackets, citation markers, reference boxes, figure attribution, speaker notes, and template precedence. `SKILL.md` and other references summarize or link here; `scripts/build_deck.py`, `scripts/pptx_text_audit.py`, and `scripts/pptx_render_qa.py` enforce these rules in code.

## 1. Precedence when the user supplies a template

Apply this three-tier order whenever a user or client supplies a reference deck or VI template:

1. **Tier 1 — Always non-negotiable (applies to every deck):**
   - Medical accuracy, claim traceability, and slide-canvas forbidden wording ([evidence-and-claims.md](evidence-and-claims.md#forbidden-slide-wording)).
   - Zero grouping locks (`noGrp="1"` must be `0`); never flatten editable slides into images.
   - Per-run proofing language (`lang="zh-CN"` / `lang="en-US"`), matching `<a:endParaRPr>`, cleared `err="1"`, and whole-point font sizes (`>= 7 pt`).
   - Patient de-identification on clinical photographs, scans, and case material.
2. **Tier 2 — Locked client / congress VI template wins:**
   - Master grid, aspect ratio, brand palette, logos, fixed legal/footer zones, and locked VI typeface families.
   - Audit with `python3 scripts/pptx_text_audit.py deck.pptx --allow-template-fonts --json` and document template-driven deviations in the delivery note.
3. **Tier 3 — House-rules defaults (when no template is supplied, or where the template is silent):**
   - 16:9 widescreen (`assets/layouts.json`), `微软雅黑` + `Arial`, `24 pt` conclusion titles (`20–32 pt` band), `[95% CI …]` square brackets, bare superscript markers before sentence-ending punctuation, and one bottom-left `8 pt` NLM short (`nlm_short.ens`) reference text box without DOI/URL.

## 2. Builder-first production

Start from `scripts/build_deck.py` and `assets/layouts.json` rather than raw library defaults:

```bash
# Materialize a compliant 4-slide starter skeleton (cover / divider / evidence / summary)
python3 scripts/build_deck.py --starter starter.pptx

# Or build directly from a JSON slide blueprint
python3 scripts/build_deck.py --spec blueprint.json --output deck.pptx
```

Shared 16:9 zone budget (`assets/layouts.json`):
- **Title zone:** `0–14%` (`24 pt` bold default, `20–32 pt` band; never `< 20 pt`).
- **Evidence & triad callout zone:** `16–75%` (`14 pt` body/labels, one visual centre).
- **Clinical meaning zone:** `77–85%` (`14 pt` bold one-sentence clinical translation).
- **Bottom-left reference zone:** `86–95%` (`8 pt` single text box, `7 pt` floor).
- **Safe margin:** `5%` on all four sides.

## 3. Grouping locks

- Never emit `<a:spLocks noGrp="1"/>` or group-lock attributes on generated text boxes, vector shapes, connectors, icons, or groups.
- Leave grouping state to the user at edit time: do not group or ungroup objects on your own initiative.
- `pptx_text_audit.py` fails when `no_grp_locks > 0` (and `--fix` strips accidental `noGrp="1"` flags from inherited templates).

## 4. Typography and whole-point font sizes

- **Default font pair:** `微软雅黑` (Microsoft YaHei) for East Asian text (`<a:ea typeface="微软雅黑"/>`) and `Arial` for Latin/CS text (`<a:latin typeface="Arial"/>`, `<a:cs typeface="Arial"/>`), written both in `ppt/theme/theme1.xml` (`majorFont` + `minorFont`) and on runs. Never leave `Calibri` or `等线` inherited by accident, and never introduce a third typeface for emphasis.
- **Whole-point ladder only:** `7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32` pt, chosen at run creation (`sz` divisible by `100`).
- Never enable auto-fit text shrink (`<a:normAutofit/>`) or scale a copied group to squeeze overflowing copy — shorten the copy or split the slide instead.
- **Floors:** `20 pt` for titles (`24 pt` default, `20–32 pt` band), `7 pt` absolute minimum anywhere on a slide (`8 pt` default for the reference box).

## 5. Per-run proofing language

- Set `lang="zh-CN"` on every run containing CJK characters and `lang="en-US"` on Latin/numeric-only runs at the moment the run is created, across slides, notes, layouts, masters, charts (`ppt/charts/chart*.xml`), diagrams (`ppt/diagrams/data*.xml`), and `<a:fld>` fields.
- Give every paragraph a matching `<a:endParaRPr lang="…"/>` and clear any inherited `err="1"` attribute.

## 6. Confidence intervals and bare superscript citation markers

- **Confidence intervals:** always English square brackets wrapping the interval only — `68% [95% CI 52–81]`, `HR 0.62 [95% CI 0.48–0.80]`. Never `(95% CI …)` or `（95% CI …）`. Square brackets appear nowhere else in slide copy.
- **Citation markers:** bare superscript numerals placed **before** sentence-ending punctuation — `中位 OS 达到 21.9 个月^1,3。` (`baseline="30000"`, one size step below the body run, `lang="en-US"`). Never `[1]`, `(1)`, `ref. 1`, or after `。` / `.`. `build_deck.py` converts inline `^1,3` notation into compliant superscript runs automatically.

## 7. Bottom-left reference box

- Exactly **one** editable text box per slide, anchored bottom-left (`86–95%` height), one paragraph per reference, `8 pt` default (`7 pt` only when `8 pt` genuinely overflows).
- Format in standard NLM short style (`nlm_short.ens`): authors (truncated per the style), title, journal abbreviation, year, `volume(issue):pages`.
- **Forbidden inside the reference box:** DOI (`10.xxxx/…` or `doi:`), URL (`http://`, `https://`), access date, or filler (`在线查看`, `查看原文`, `Available from:`, `accessed on`). Keep identifiers in the external evidence manifest.

## 8. Figure attribution and patient de-identification

- **Patient de-identification:** clinical photographs, radiology/pathology images, and case timelines must strip all patient identifiers (names, hospital IDs, dates of birth, DICOM burn-in tags, identifiable faces). Record de-identification confirmation in speaker notes or the source manifest.
- **Adapted/reused published figures:** when a published figure is faithfully reproduced or adapted, place one compact `8–9 pt` source credit immediately below the figure (`Adapted from Smith et al., 2024^1` / `改编自 Smith et al., 2024^1`), and list the full NLM short citation in the bottom-left reference box. Note permission requirements in speaker notes when external redistribution is planned.

## 9. Speaker notes and backup slides recipe

Audience-facing slides never carry defensive caveats or reviewer notes; put boundaries into structured speaker notes on every evidence slide using this three-part template:

1. `【口播要点】` — 2–3 spoken sentences connecting the conclusion title, the headline statistic, and the clinical implication.
2. `【证据边界与局限】` — analysis set, follow-up maturity, exploratory/post-hoc status, sample size limits, or label scope (plain limitation wording is permitted in notes, never on the main slide).
3. `【原始出处定位】` — exact source file, PDF/printed page, Table/Figure number, and data cutoff.

Place anticipated Q&A deep-dives, full baseline tables, and detailed methodology caveats in a trailing **Backup / 备用页** section after the summary slide.

## 10. Automated audit and render QA commands

Run both scripts before delivery:

```bash
# 1. Text hygiene + house-rules linter (must report ok=true)
python3 scripts/pptx_text_audit.py deck.pptx --json

# 2. Geometry bounds, text-box overlap, PDF font fallback & text-clipping reconciliation
python3 scripts/pptx_render_qa.py deck.pptx --out-dir qa_render --json
```
