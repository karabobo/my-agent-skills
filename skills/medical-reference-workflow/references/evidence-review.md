# Claim review and highlight acceptance

This is the single source for claim verdicts, highlight modes, annotation policy, and acceptance. `pdf-claim-highlighter` and `selective-literature-highlight` reference it instead of restating it. Use it only for authorized claim review or highlighting; it does not expand a plain download request. Existing spreadsheets can gain columns or a sidecar table; no rebuild is required.

## Smallest evidence unit

Keep `claim_id` and `original_statement`. Split a compound sentence into `proposition_id`s linked to the parent claim, each with its own `verdict`. Keep `suggested_edit` in a separate column; a rewritten proposition never replaces the original sentence when judging `supported`. A parent sentence is `supported` only when every necessary component is supported; one valid number does not endorse extra assertions such as "only" or "therefore improves".

Give every evidence span a stable `evidence_id` linked to the proposition, work/occurrence, file version and hash, PDF page and printed page, result/table/figure location, and a short excerpt. Check each of: population, intervention/comparator, measure, time point, endpoint, denominator/unit; write `not_applicable` where irrelevant and `pending` where unverified. Keep distinct measures distinct — cell counts, proliferation markers, TCR clonality, and gene-expression signatures are not interchangeable.

Record `source_scope`: this study's result, introduction citing others, review summary, or methods definition. When the full text or supplement is available, quantitative or mechanistic conclusions require reading the matching methods, results/figures, and qualifying footnotes; the abstract only locates them, and abstract-only sources are labeled abstract-level evidence. A prior study cited in the introduction is traced to the original or marked "original not read". A study's limitations do not void every observation in it: keep the smallest verifiable proposition and isolate what cannot be generalized.

## Verdicts

| Verdict | Meaning |
|---|---|
| `supported` | every necessary component is directly supported by the cited work |
| `partially_supported` | some components supported, at least one unsupported or unverified |
| `contradicted` | the source states the opposite or a materially different value |
| `not_found` | no supporting passage located after reading the relevant sections |
| `source_mismatch` | the evidence comes from a different population, disease, dose, version, or work than the claim implies |

A related abstract or secondary commentary is not automatically support for a cited quantitative claim. Distinguish author manuscript, supplement, and final article. Clinical interpretation beyond the source is labeled separately from what the source states.

## Highlight modes and annotation policy

- `highlight_mode=direct_support` (default): highlight the smallest supported proposition; the parent compound sentence may remain `partially_supported`. Without direct support, record the reason; never pad the count.
- `highlight_mode=closest_passage`: only when the user authorizes it (e.g. asks for "the closest passage"). May mark related observations, counter-evidence, methods, or scope limits; record `evidence_role=direct|closest|counter|context` and `support_limit`. Do not mark spans whose relation is unclear. The mode never changes the verdict of the original sentence.
- `annotation_policy=color_only`: when the user asks for no text annotations, the copy may contain only Highlight annotations with empty content/title/subject — no Popup, sticky note, or other comment type. Discrepancies go into the external ledger; the original stays unmodified. Existing links/forms are handled separately from comment annotations; never rewrite page content while cleaning annotations.

Pass `highlight_mode` and `annotation_policy` down to every sub-stage unchanged; never reset the user's choice. Without authorization, create no highlighted copy for anything other than `supported`.

When one evidence span serves several propositions, share one evidence/highlight ID and do not mark it twice; each proposition keeps its own verdict. A supplementary source that the original deck does not cite is labeled "suggested citation"; never invent a slide reference number or edit the deck.

## Two acceptance passes

1. **Semantic pass:** start from each original sentence and find its span. Does it support the marked proposition? Is a time point, population, table header, denominator, confidence interval, or meaning-changing qualifier missing? Unsupported items still need a conclusion. Include narration, on-screen text, causal arrows in diagrams, and footnotes; exclude notes the user did not request.
2. **Position pass:** reopen the output and inspect every annotated page at normal reading size, box by box. Check two-column layouts, sentences across lines or pages, superscripts, tight poster leading, and tables with particular care. Restrict each mark to the intended region — never mark every identical word or number on the page. A well-placed box is not a semantic pass.

For highlight-only output run `selective-literature-highlight/scripts/check_pdf_highlights.mjs` (or `check_pdf_highlights.py` in the same folder when `fitz` imports) with `--expected-count` matching the ledger. Both checkers cover annotation structure, bounds, density, opacity, page geometry, and content streams. Node also checks retained links and widgets. Python compares extracted text, and its `--render` option adds a pixel comparison with annotations hidden; differences must be reviewed, never ignored, and never taken alone as proof that page content changed.

## Coverage

Every in-scope proposition ends in one `coverage_state`: `marked` (linked highlight), `reused` (linked existing highlight), `no_support` (explained), `source_missing` (gap and next step), or `not_marked` (evidence exists but no highlight needed, explained). Any unchecked item is reported as incomplete; "file acquired" never counts as "evidence loop closed". Rehearsal cases are in [acceptance-cases.md](acceptance-cases.md).
