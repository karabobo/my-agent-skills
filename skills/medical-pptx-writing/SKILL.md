---
name: medical-pptx-writing
description: "策划、撰写、设计并生成循证医学 PPTX 幻灯片（医学教育、疾病科普、产品培训、临床试验解读、机制、指南与安全性管理）：结论标题、因果故事线、论断可追溯、原生矢量可编辑. / Plan, write, design and produce evidence-based, editable vector-first medical PowerPoint decks (medical/disease education, product training, trial readout, mechanism, guidelines, safety) with causal storyline and traceable claims."
whenToUse: "用户要求新建、改写、重构或美化循证医学 PPTX（学术汇报、产品培训、临床研究解读、机制、指南解读），或按本库版式规范修复幻灯片时使用。 / Use when planning, authoring, redesigning, or repairing an editable, evidence-based medical PowerPoint (.pptx) deck."
---

# Medical PPTX Writing / 循证医学 PPTX 撰写与制作

## 中文摘要

以受控的循证创作流程（简报 → 证据与论断台账 → 因果故事线 → 页面蓝图 → 医学文案 → 原生可编辑 PPTX → 逐页渲染质检）制作医学幻灯片。强制遵守本仓库版式规范：无组合锁（`noGrp`）、微软雅黑 + Arial、整磅字号与逐 run 校对语言（`pptx_text_audit.py` 零告警）、24 pt 结论标题、英文方括号置信区间、句号前无括号上标角标、左下角单文本框 8 pt NLM short 参考文献（无 DOI/URL），以及 `references/evidence-and-claims.md` 中的禁用对冲措辞与设计词替代表。

## English

Create medical presentations as a controlled authoring workflow, not as one-shot slide generation.

This skill inherits the user's established style definition: **conclusion-driven, evidence-closed-loop, page-focused, and brand-restrained medical persuasion**. It is an authoring skill. Evidence verification is an internal control step supporting creation, not the audience-facing purpose of the deck.

The core sequence is:

`Brief -> evidence -> claim ledger -> causal storyline -> slide blueprint -> medical copy -> visual system -> editable PPTX -> render verification -> delivery`

## Required companion skills and fallbacks

- When running in Codex with installed `presentations` and `pdf` skills, read and follow them for PPTX generation and PDF visual verification.
- On other agent runtimes where those companion skills are absent, build native `.pptx` files with `python-pptx` (plus `lxml` for OOXML attributes such as `<a:ea>`, `lang`, and `baseline`), convert to PDF via LibreOffice (`soffice --headless --convert-to pdf deck.pptx`), and rasterize pages for full-size visual inspection (`pdftoppm -png -r 150 deck.pdf slide`).
- If the user supplies a reference deck or template, preserve its master, layouts, typography, palette, and recurring components unless the user requests a redesign.

## Non-negotiable principles

1. Start from the clinical problem, not from product selling points.
2. Make each section answer a question created by the previous section.
3. Map every non-trivial medical claim to a source before finalizing copy.
4. Match population, analysis set, denominator, endpoint, cutoff, and statistical definition—not only the headline number.
5. Say what the data support at the strength the data allow; keep direct evidence, exploratory findings, mechanism, and inference distinct. Carry that strength with the design label (`探索性分析中`, `事后分析显示`, `机制研究显示`, `真实世界研究中`), never with hedging words — see the substitution table in [references/evidence-and-claims.md](references/evidence-and-claims.md).
6. Use concise, presentation-ready Chinese or English.
7. Build a native, editable PPTX. Do not flatten whole slides into images.
8. Use visual emphasis only to clarify evidence, never to exaggerate it.
9. Verify the final PPTX by rendering every slide and inspecting the visible result.
10. Keep internal review language out of audience-facing titles, key messages, and result boxes.
11. Use brand language mainly on covers, chapter dividers, and closing pages; keep evidence pages medically auditable and restrained.

## Layout and reference-list constraints (house rules)

These rules override generic PowerPoint advice whenever this skill produces, rebuilds, or repairs a deck.

- **Never add grouping locks.** Do not set `noGrp`（禁止组合）or "do not select"/lock flags on generated text boxes, vector shapes, connectors, icons, or groups. Every generated object must stay groupable and freely editable. Do not group or ungroup objects on your own initiative — grouping is the user's decision at edit time.
- **Typography defaults: 微软雅黑 (Microsoft YaHei) for Chinese, Arial for Latin text.** Emit both slots on every run (`<a:latin typeface="Arial"/>` and `<a:ea typeface="微软雅黑"/>`, with `<a:cs typeface="Arial"/>`), and set the same pair in the slide master/theme defaults so new objects inherit it. Do not leave the inherited theme font (usually Calibri/等线) in place, and do not mix in a third family for emphasis — use weight, size, or color instead.
- **Font size is decided when the text is written, in whole points.** Pick from 8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32 and set `sz` once, on the run, before the text enters the deck. Never scale a text box, enable auto-fit shrink, or resize a copied block to make text fit — that is exactly what produces 10.5, 13.13 and 8.63 pt. If the copy does not fit at a whole size, shorten the copy or split the slide. Floor: 20 pt for titles, 7 pt for the reference list.
- **Proofing language is set on every run as that run is written.** The moment a run is created — including runs a library inserts with its own defaults, or that are copied from a template — set `<a:rPr lang="zh-CN"/>` for Chinese and `lang="en-US"` for Latin text, and give the paragraph a matching `<a:endParaRPr lang="…"/>`. A deck that inherits en-US proofs Chinese with an English dictionary and shows red underlines even though nothing is wrong. Clear any `err="1"` flag carried over from earlier edits. `python3 scripts/pptx_text_audit.py deck.pptx --json` only confirms what was authored — `missing_lang=0 wrong_lang=0 err_flags=0 non_integer_sizes=0` — and its `--fix` is a fallback for inherited files, not the production method. Never solve this by turning off the reader's spell-check.
- **Confidence intervals take English square brackets.** Write `68% [95% CI 52–81]` or `HR 0.62 [95% CI 0.48–0.80]`; never `（95% CI …）`, `(95% CI …)` or a CI left dangling without brackets. Brackets wrap the interval only — a P value, a denominator or a unit stays outside them. Brackets appear nowhere else in slide copy. The reference box is not slide copy, but the NLM web elements that would bring brackets (`[Internet]`, `[cited …]`) are already excluded by the no-URL/no-access-date rule below.
- **Citation markers are bare superscript numerals placed before the sentence-ending punctuation.** In the copy sheet write `中位 OS 达到 21.9 个月^1。` — the caret marks a superscript run — and in the PPTX set that run to `baseline="30000"` at one size step below the body text. Never `[1]`, `(1)` or any bracketed form, and never after the full stop. Several sources are one superscript run of comma-separated digits (`^1,3`).
- **Title size: 24 pt by default, 20–32 pt allowed.** Stay inside that band; treat a title that will not fit at 20 pt as a signal to shorten it or split the slide, not to shrink it further. Body copy, meaning lines and the reference box scale below the title and never above 32 pt.
- **The bottom-left reference list is one single text box per slide, set at 8 pt by default.** Never split it into several text boxes, one shape per reference, or an image. Set it in standard NLM short style as defined by EndNote's bundled `nlm_short.ens`: authors, title, journal, year, volume(issue), pages or article number. Drop to 7 pt only when the reference list genuinely will not fit at 8 pt, never below 7 pt.
- **No DOI, URL, access date, or descriptive filler in that text box** — no `在线查看`, `查看原文`, `Available from:`, "accessed on", or similar. Identifiers belong in the evidence manifest, not the visible footnote.
- Keep the reference text box editable, and after rendering verify that it is complete, inside the slide, unclipped, and not overlapping other content.
- **No defensive hedging, no disclaimers, no extrapolation on slides.** The single authoritative banned-wording list, and the design-label substitutions to use instead, live in [references/evidence-and-claims.md#forbidden-slide-wording](references/evidence-and-claims.md#forbidden-slide-wording). Read it before writing copy and scan every slide against it before delivery. Examples in templates and prompts must obey it too.

## Page recipes

Pick the page type first, then fill it in. Every page type answers one question and its title is that answer. Full skeletons, title patterns and copy examples are in [references/page-kit.md](references/page-kit.md).

**Title rules.** Every evidence-page title is a complete sentence that states the conclusion, not a section label: subject, verb, result, with the key number in the title. Keep every title to two lines at most — 15 words in English, 20 characters in Chinese — written in active voice. Cover, section-divider (a question), and mechanism titles follow the length and voice rules but need no number. Read the titles alone, in order: they must reproduce the argument without the slides. When a title does not fit, split the slide; never shrink the font, compress the leading, or cut the sentence.

| Page type | The one job | Skeleton |
|---|---|---|
| Cover | State the single claim of the talk | Title of 18 characters or fewer + subtitle + brand corner |
| Section divider | Pose the question this chapter answers | Number + one-line question |
| Disease burden | Show the size of the clinical problem | One chart + at most three numbers + meaning line |
| Unmet need | Show why current care falls short | Current option, its limit, the patient consequence |
| Mechanism | Explain why the approach could work | Pathway diagram, five nodes or fewer, one landing line |
| Study design | Show what the trial can answer | Population, arms, primary endpoint |
| Efficacy | Deliver the core evidence | Main chart + HR/ORR/mOS numbers + meaning line |
| Subgroup | Show who benefits | Forest plot + one interaction note |
| Safety | Show what the risk looks like and how it is managed | AE spectrum + management path |
| Guideline position | Place the option in the treatment pathway | Recommendation level + line of therapy |
| Comparison | Position against existing choices | Head-to-head data only |
| Clinical use | Answer how the option is used in practice | Population, dosing and monitoring, situations to avoid |
| Summary | Three takeaways | Three conclusions + one outlook, no new evidence |

Shared skeleton: title zone 0-12%, evidence 12-76%, meaning line 76-86%, reference box 86-94%, 5% safe margin. One visual centre per page; split a page rather than shrinking its main figure.

## Workflow

### 1. Define the brief

Confirm or infer safely:

- disease, therapy, indication, treatment line, and geography;
- audience and use case;
- communication objective and desired audience takeaway;
- scope, approximate length, data cutoff, label version, and compliance boundary;
- available references, source package, brand deck, and template.

Do not begin slide writing until the communication job and medical boundary are clear.

### 2. Build the medical question framework

Organize the domain into the questions the audience must understand. Typical modules include disease burden, diagnosis/staging, treatment pathway, unmet need, mechanism, pivotal evidence, long-term follow-up, subgroups, safety, clinical application, guidelines, and competitive context.

For each module record:

- the clinical question;
- why it matters to this audience;
- the evidence type needed;
- the decision or understanding it should enable.

### 3. Build the evidence map and claim ledger

Prefer label/regulatory documents, original trials and supplements, updated analyses, guidelines, consensus statements, systematic reviews, then RWE.

Create a claim ledger with at least:

`slide/topic | proposed claim | population/context | endpoint/data | source location`

Read [references/evidence-and-claims.md](references/evidence-and-claims.md) when sourcing, extracting, or validating medical claims.

### 4. Design the causal storyline

Write the deck's one-sentence causal chain before planning slides:

`clinical problem -> limitation of current practice -> therapeutic rationale -> clinical validation -> clinical meaning -> safe application`

Avoid parallel lists of benefits. Every chapter must contain:

1. **Clinical problem** — What remains unresolved?
2. **Medical answer** — Why might this approach address it?
3. **Clinical validation** — What evidence answers the question?
4. **Clinical meaning** — What changes for practice or understanding?
5. **Handoff question** — What must the next chapter answer?

Read [references/storyline-and-blueprint.md](references/storyline-and-blueprint.md) when creating or repairing narrative structure.

Choose each slide's page type from [references/page-kit.md](references/page-kit.md) before designing it.

Select the dominant narrative mode before building chapters:

- **Guideline education:** guideline change -> why it changed -> treatment framework -> multidimensional evidence -> mechanism -> summary.
- **Value anchor:** establish the decisive clinical value -> expose the limitation of surrogate or prior strategies -> introduce the turning point -> validate across the disease course -> branded close.
- **Clinical evidence chain:** unmet need -> approval/guideline position -> rationale/mechanism -> pivotal evidence -> relevant population data -> safety -> application -> summary.

Read [references/authoring-style-dna.md](references/authoring-style-dna.md) for the established page grammar, title patterns, and brand/evidence balance.

### 5. Create the slide blueprint

Before designing, define each slide's job:

`slide purpose | question/conclusion title | key claim | evidence/visual | interpretation | clinical meaning | source | transition`

Rules:

- one primary communication task per slide;
- title, chart, interpretation, and takeaway must make the same claim;
- split overloaded slides instead of shrinking body text;
- remove slides that do not advance the narrative;
- use conclusion titles only when the evidence supports that strength.
- make the directory and final summary mirror each other; the summary must not introduce new evidence.
- write all slide titles first and read them consecutively; they should independently reproduce the argument.

### 6. Write presentation-ready medical copy

Use compact, natural, professional language. Preserve population, setting, and endpoint.

Write the conclusion, then the number, then the meaning. Avoid unsupported superlatives, unmatched cross-trial comparisons, and exploratory subgroups presented as preferred populations. A design or analysis-set word stays only where it changes how the number reads.

Default content-page anatomy:

1. one audience-facing conclusion title;
2. one or two evidence modules;
3. exact key statistics and direct labels;
4. one sentence translating data into clinical meaning;
5. compact source, abbreviation, cutoff, or indispensable qualification.

Do not expose the claim ledger, evidence-status labels, wording downgrades, or reviewer comments on the main canvas. Store detailed boundaries in speaker notes, backup slides, or the internal source package unless omission would materially mislead.

### 7. Establish the visual system

Define slide size, safe margins, master/layout use, typography, theme colors, chart colors, title hierarchy, source treatment, image style, and recurring page types before beautifying individual slides.

Use hierarchy, alignment, whitespace, scale, and restrained color before decoration. Give each slide one visual center and a clear reading path.

### 8. Produce an editable, vector-first PPTX

Default object priority:

1. native PowerPoint text, shapes, connectors, tables, and charts;
2. SVG for scalable icons or scientific components;
3. raster only for photographs, radiology/pathology images, faithful source figures, or visuals that cannot be reliably reconstructed.

Keep titles, body copy, labels, data, legends, key numbers, citations, mechanism labels, and flowchart text editable. SVG scalability does not automatically mean component-level editability; convert or rebuild when future internal editing is expected.

Two text properties belong to the run that inserts the text, not to a cleanup pass: the proofing language (`lang`) and a whole-point size (`sz`). Set both in the same call that creates the run, and set the paragraph-end language at the same time; a later audit cannot recover intent the writer never recorded.

Read [references/visual-and-editable-production.md](references/visual-and-editable-production.md) before layout, beautification, chart rebuilding, mechanism diagrams, or PPTX implementation.

### 9. Review medical meaning and visual integrity

Run separate passes for:

- evidence and medical accuracy;
- language, terminology, units, and consistency;
- promotional/compliance boundary;
- hierarchy, readability, and visual truthfulness;
- editability and master/layout consistency.

A visual pass never changes a denominator, endpoint, scale, confidence interval, or statistical interpretation.

### 10. Render and verify

Render every final slide. Inspect slides individually at full size, not only as a montage.

Verify:

- no clipping, overlap, overflow, broken glyphs, or unexpected wrapping;
- charts, labels, axes, legends, risk tables, and footnotes are correct and readable;
- images are sharp and not distorted;
- repeated elements are consistent;
- key objects remain editable;
- every run carries its own proofing language and a whole-point font size (`python3 scripts/pptx_text_audit.py deck.pptx --json` is clean);
- the visible PDF matches the intended PPTX.

Read [references/delivery-and-qa.md](references/delivery-and-qa.md) before final delivery.

## Stage gates

Do not advance past a gate when a critical item is unresolved.

1. **Evidence gate:** every key claim has a source.
2. **Storyline gate:** every section has a causal role and handoff.
3. **Blueprint gate:** every slide has one job and a defined source/visual.
4. **Medical gate:** copy does not exceed the evidence.
5. **Editability gate:** key content is not flattened.
6. **Visual gate:** latest render has no material defect or misleading emphasis, the bottom-left reference list is one intact text box in NLM short style, generated objects carry no grouping locks, and every run was authored with its own proofing language and a whole-point font size.

## Deliverables

Depending on scope, deliver:

- final editable PPTX;
- final PDF;
- source package or source manifest;
- evidence map and claim ledger;
- slide blueprint or storyline map;
- review/change log;
- data cutoff and version identifier.

Report any intentionally rasterized components and any remaining evidence or editability limitations.

## Reusable prompt sequence

Use these prompts in order when the user asks for end-to-end authoring:

1. **Brief:** define audience, occasion, duration, medical objective, desired audience change, evidence boundary, template, brand, and data cutoff.
2. **Evidence map:** extract population, intervention, comparator, endpoint, result, analysis set, cutoff, and source location.
3. **Storyline:** choose a dominant narrative mode and build a causal chapter chain with explicit handoffs.
4. **Blueprint:** assign each slide one purpose, one conclusion title, evidence, clinical meaning, transition, and source.
5. **Copy:** write concise audience-facing medical copy without internal review language.
6. **Visual/editable production:** apply a coherent visual system and build native/vector-first PowerPoint objects.
7. **Render QA:** inspect every rendered slide at full size and correct both visible and structural defects.
