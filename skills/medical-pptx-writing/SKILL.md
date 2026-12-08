---
name: medical-pptx-writing
description: "策划、撰写、设计并生成循证医学 PPTX 幻灯片（医学教育、疾病科普、产品培训、临床试验解读、机制、指南与安全性管理）：结论标题、因果故事线、论断可追溯、原生矢量可编辑. / Plan, write, design and produce evidence-based, editable vector-first medical PowerPoint decks (medical/disease education, product training, trial readout, mechanism, guidelines, safety) with causal storyline and traceable claims."
whenToUse: "用户要求新建、改写、重构或美化循证医学 PPTX（学术汇报、产品培训、临床研究解读、机制、指南解读），或按本库版式规范修复幻灯片时使用。 / Use when planning, authoring, redesigning, or repairing an editable, evidence-based medical PowerPoint (.pptx) deck."
---

# Medical PPTX Writing / 循证医学 PPTX 撰写与制作

## 中文摘要

以受控的循证流程（简报 → 论断台账 → 因果故事线 → 页面蓝图 → 医学文案 → `build_deck.py` 构建可编辑 PPTX → `pptx_text_audit.py` 与 `pptx_render_qa.py` 双重质检）制作医学幻灯片。版式细则、客户模板三级优先级、三段式备注配方、原图署名与病例去标识以 `references/house-rules.md` 为唯一真源；禁用对冲词与设计标签替代表见 `references/evidence-and-claims.md`；术语与统计格式见 `references/terminology.md`。

## English

Create medical presentations as a controlled authoring workflow (**conclusion-driven, evidence-closed-loop, page-focused, brand-restrained medical persuasion**):

`Brief -> evidence & claim ledger -> causal storyline -> slide blueprint -> medical copy -> build_deck.py / editable PPTX -> audit & render QA -> delivery`

### Reference & Script Dispatch

Load only the reference needed for the current step; never rely on memory when a script can enforce the rule:

| Step / Need | Authoritative Reference / Script |
|---|---|
| Layout rules, template precedence, speaker notes, figure credits | [references/house-rules.md](references/house-rules.md) |
| Starter `.pptx` or JSON-blueprint `.pptx` generation | `python3 scripts/build_deck.py --starter starter.pptx` or `--spec blueprint.json --output deck.pptx` (`assets/layouts.json`, `assets/blueprint.schema.json`) |
| 13 page skeletons, MBB action titles, numeric triads | [references/page-kit.md](references/page-kit.md) |
| Evidence hierarchy, claim ledger, banned wording & design-label substitutions | [references/evidence-and-claims.md](references/evidence-and-claims.md) |
| Causal chapter chain, narrative modes & blueprint schema | [references/storyline-and-blueprint.md](references/storyline-and-blueprint.md), [references/authoring-style-dna.md](references/authoring-style-dna.md) |
| Drug/INN naming, abbreviations, unit spacing, *P* / CI notation | [references/terminology.md](references/terminology.md) |
| Native charts, mechanism vectors, `python-pptx` / OOXML patterns | [references/visual-and-editable-production.md](references/visual-and-editable-production.md) |
| House-rules linter (lang, whole-pt sizes, `noGrp`, CI, superscripts, banned copy, refs) | `python3 scripts/pptx_text_audit.py deck.pptx --json` |
| Geometry bounds, textfit overflow, PDF font fallback & clipped-text QA | `python3 scripts/pptx_render_qa.py deck.pptx --out-dir qa_render --require-render --json` ([references/delivery-and-qa.md](references/delivery-and-qa.md)) |

When Codex `presentations` / `pdf` companion skills are installed, follow them alongside these scripts; on other runtimes use `scripts/build_deck.py` (or `python-pptx`), LibreOffice `soffice --headless --convert-to pdf`, and `scripts/pptx_render_qa.py`.

### House-Rules Summary (full spec in [references/house-rules.md](references/house-rules.md))

- **Template precedence (3 tiers):** (1) Medical accuracy, slide-canvas banned wording, zero `noGrp` locks, per-run `lang`, whole-point sizes (`>= 7 pt`), and patient de-identification **always apply**. (2) A user-supplied client/congress VI template overrides master grid, palette, logos, fixed footer zones, and locked VI fonts (`--allow-template-fonts`, deviations listed at delivery). (3) Everywhere else, the defaults below govern.
- **No grouping locks:** never emit `noGrp="1"` (`noGrp` / 禁止组合) or lock flags; do not group or ungroup objects unprompted.
- **Typography:** `微软雅黑` (Microsoft YaHei) for East Asian (`<a:ea/>`) and `Arial` for Latin/CS (`<a:latin/>`, `<a:cs/>`) in `theme1.xml` and on runs — never leave inherited Calibri/等线 or add a third typeface.
- **Font size is decided when the text is written, in whole points:** choose from `7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32` pt; never use auto-fit shrink or scale boxes. **Title size:** `24 pt` default inside a `20–32 pt` band (floor `20 pt`).
- **Proofing language on every run at creation:** set `lang="zh-CN"` on CJK runs and `lang="en-US"` on Latin runs (across slides, notes, layouts, masters, charts, diagrams, and fields), add matching `<a:endParaRPr>`, and clear stale `err="1"`. Confirm `missing_lang=0 wrong_lang=0 err_flags=0 non_integer_sizes=0` via `pptx_text_audit.py`.
- **Confidence intervals take English square brackets:** `68% [95% CI 52–81]`, `HR 0.62 [95% CI 0.48–0.80]`; brackets wrap the interval only and appear nowhere else in slide copy.
- **Citation markers are bare superscript numerals** placed **before** sentence-ending punctuation (`中位 OS 达到 21.9 个月^1,3。`, `baseline="30000"`, one size step down); never `[1]` or `(1)` or after `。`/`.`.
- **Bottom-left reference box:** one single editable text box per slide at `8 pt` default (`7 pt` floor) in standard NLM short style matching EndNote's `nlm_short.ens` — **no DOI, URL, access date, or filler** (`在线查看`, `查看原文`, `Available from:`).
- **No defensive hedging, no disclaimers, no extrapolation on slides:** enforce the banned-wording list and design-label substitution table in [references/evidence-and-claims.md](references/evidence-and-claims.md#forbidden-slide-wording). Put boundaries in 3-part speaker notes (`【口播要点】` / `【证据边界与局限】` / `【原始出处定位】`) or backup slides.
- **Clinical images & published figures:** confirm patient de-identification on clinical/imaging assets; add one `8–9 pt` `Adapted from Author Year^N` credit beneath reproduced published figures.

## Page recipes

Pick the page type from [references/page-kit.md](references/page-kit.md) and zone coordinates from `assets/layouts.json` (`3–15.5%` title, `16.5–75%` evidence/callout, `77–85%` clinical meaning, `86–95%` reference box, `5%` safe margin; one visual centre per page).

**Title rules.** Every evidence-page title is a complete sentence stating the conclusion (subject + verb + result + key number), in active voice, at most two lines (`15 words` in English, `20 characters` in Chinese). Cover, section-divider (question), and mechanism titles follow the length and voice rules without forcing a number. Reading the titles alone in sequence must reproduce the whole argument. When a title does not fit, split the slide; never shrink the font, compress leading, or truncate the claim.

## Workflow

1. **Define the brief:** disease, indication/line/geography, audience, objective, length, data cutoff, label version, compliance boundary, and any supplied template/source package.
2. **Frame medical questions:** map the clinical questions the audience must resolve and the evidence type each requires.
3. **Build evidence map & claim ledger:** prioritize labels -> pivotal trials/supplements -> follow-up -> guidelines -> reviews -> RWE ([references/evidence-and-claims.md](references/evidence-and-claims.md)); mark unverified fields `尚未确认`.
4. **Design causal storyline:** `clinical problem -> limitation of current care -> rationale -> clinical validation -> clinical meaning -> safe application` ([references/storyline-and-blueprint.md](references/storyline-and-blueprint.md)).
5. **Create slide blueprint:** one job per slide; write and stress-test all titles consecutively before layout; mirror directory and summary without adding new evidence in the summary.
6. **Write medical copy & 3-part speaker notes:** conclusion -> number triad -> clinical meaning; express evidence tier via design labels (`探索性分析中`, `事后分析显示`), following [references/terminology.md](references/terminology.md).
7. **Set visual system:** lock palette, treatment-arm colors, hierarchy, and master/layout mapping before building slides.
8. **Build editable vector-first PPTX:** start from `scripts/build_deck.py` (`--starter` or `--spec`, which supports text, native editable `table`s, and aspect-fit `image`s with `Adapted from` credits); when adding complex native charts via `python-pptx`, run `pptx_text_audit.py --fix --in-place` afterward to stamp chart `lang` and ladder sizes ([references/visual-and-editable-production.md](references/visual-and-editable-production.md)).
9. **Audit text & house rules:** run `python3 scripts/pptx_text_audit.py deck.pptx --json` and resolve every error before rendering.
10. **Render & verify visually:** run `python3 scripts/pptx_render_qa.py deck.pptx --out-dir qa_render --require-render --json` and inspect every rendered slide at full size ([references/delivery-and-qa.md](references/delivery-and-qa.md)).

## Stage gates & Deliverables

Do not pass a gate with an unresolved defect: **(1) Evidence gate** (every claim sourced) -> **(2) Storyline gate** (causal chain & handoffs intact) -> **(3) Blueprint gate** (titles alone tell the story) -> **(4) Medical & terminology gate** (copy matches evidence strength; zero banned phrases) -> **(5) Editability & linter gate** (`pptx_text_audit.py` reports `ok=true`) -> **(6) Visual & render gate** (`pptx_render_qa.py --require-render` reports `ok=true` and full-size slide inspection passes).

Deliver as scoped: editable `.pptx`, rendered `.pdf`, source manifest, claim ledger, storyline/blueprint, data cutoff/version note, template-deviation note (if any), and list of any intentionally rasterized assets.
