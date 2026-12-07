---
name: medical-reference-workflow
description: "统筹医学 PPT 参考文献全流程：引文提取、DOI 题录核实、优先查本地 EndNote、联网获取 PDF、按需科研通求助及论断高亮，含幻灯片版式与参考文献约束. / Coordinate a medical slide literature request across PPTX citations, DOI metadata, local EndNote, online PDFs, optional AbleSci and claim-level highlighting."
whenToUse: "用户要求串联执行医学 PPT 文献两个及以上阶段（如提取引文并找齐 PDF、打包文献并核对高亮）时使用；单一阶段直接调用对应子 skill。 / Use when orchestrating two or more stages of a medical slide literature request end-to-end; invoke the specific stage skill for single-step tasks."
---

# Medical reference workflow / 医学参考文献组合流程

## 中文摘要

统筹 PPT 引文提取 → 题录核实 → 本地 EndNote → 联网获取 → 按需科研通 → 按需论断核对与高亮。只执行用户要求的阶段；“收集 PDF”不等于授权论断核对、发布求助或采纳文件。多阶段共用清单时先读交接契约（含状态值总表与 PDF 命名）；涉及论断核对或高亮时先读证据验收规则。幻灯片版式规则以 `medical-pptx-writing` 为唯一来源。中文文献、会议与网址引用默认由用户自行处理。

## English

Use this when the user asks for the whole chain or for several stages. Invoke component skills only for the stages actually requested; a request to collect PDFs does not itself authorize claim-level review, posting a mutual-aid request, or accepting a submitted file.

### Before starting

- When two or more stages exchange a manifest, or when assembling a slide-literature package (including PDF naming), read [references/handoff-contract.md](references/handoff-contract.md) before editing. It separates works, slide occurrences, and claims, defines the allowed status values for every stage, and does not require rebuilding the user's existing spreadsheet.
- When claim review or highlighting is in scope, read [references/evidence-review.md](references/evidence-review.md) and pass `highlight_mode`, the review scope, and `annotation_policy` to the sub-stages without resetting the user's choice.
- Verify the named paths and an already-working interpreter first. Diagnose environment failures briefly and report them; never record an environment failure as "literature not found".

### Slide layout

When this workflow produces or repairs slides, `medical-pptx-writing` is the only source of layout, typography, citation-marker, and reference-box rules — read and follow its house rules rather than any summary here. For full deck authoring, hand the deck to that skill.

### Stages

| Stage | Skill | Handoff condition |
| --- | --- | --- |
| Slide citation inventory | `pptx-citation-inventory` | Every rendered slide checked; raw citations, `reference_index`, and repeat occurrences retained |
| DOI and metadata resolution | `bibliographic-metadata-resolver` | Every work has a verified identity or a documented unresolved reason |
| Local EndNote lookup | `endnote-pdf-retrieval` | Named library searched read-only; copied files hash-verified |
| Online source acquisition | `literature-source-archive` | Unresolved works tried open access, then user-authorized institutional access, then the authorized Sci-Hub fallback; each attempt and verified PDF attributed with source and version |
| English mutual aid, when requested | `ablesci-literature-assist` | One DOI at a time; metadata and downloaded file verified before any acceptance |
| Full slide claim audit, when requested | `pdf-claim-highlighter` | Every in-scope claim has a verdict and source location |
| Focused literature highlights, when requested | `selective-literature-highlight` | Only authorized spans marked in the authorized mode; semantic and position acceptance both passed |

Search the specified local EndNote library before online sources unless the user chooses otherwise. Inside online acquisition, try open access and user-authorized institutional access before the authorized Sci-Hub fallback (`../literature-source-archive/scripts/scihub_fetch.mjs`). Extend the manifest with stage fields; preserve original wording, corrections, source attempts, file provenance, version, and unresolved states. "Missing PDF", "has PDF", and "claim supported" are three different states — never turn a missing PDF into a verified citation, or a verified citation into a supported claim.

### Scope and reporting

- Keep Chinese-language publications, conference items, and website citations visible as `user_handled` by default; continue the relevant stage when the user supplies them or asks.
- A first delivery covers every authorized item, with explicit exceptions; file or highlight counts never stand in for claim coverage. Incremental revisions record the baseline, merge state, and current entry point as the handoff contract describes.
- Escalate title/DOI conflicts, edition mismatches, and inaccessible full text as explicit pending decisions.
- Report per-stage counts, links to deliverables, missing items, and limitations. A stage that was not executed is never reported as complete.
