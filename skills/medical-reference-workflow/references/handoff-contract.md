# Literature workflow handoff contract

Use this whenever two or more stages share a manifest, or when assembling a slide-literature package. Preserve an existing manifest's columns and row order; add mapping columns or a sidecar table rather than rewriting a legacy sheet just to fit this contract.

## Identity

- **Work ID:** one cited publication or one distinct version. Reuse it across metadata, EndNote, online acquisition, mutual aid, and PDF checks.
- **Occurrence ID:** one appearance on one slide, linked to a work ID; keep slide number, `reference_index`, exact displayed citation, and marker/location. Several occurrences may share a work ID.
- **Claim ID:** one checkable slide assertion, linked to its slide/occurrence and the cited work. A compound assertion may yield several claim IDs.

Never merge a conference abstract, full paper, supplement, or updated guideline merely because authors or topic match. When identity is uncertain, keep a provisional link and the competing candidates.

For a pre-existing row-per-citation CSV, its row number can be the occurrence ID; add or map a stable work ID, including for duplicates, without discarding original columns. If the user asks for a new schema, a work table plus an occurrence table is cleaner than repeating work metadata on every slide row.

## Stage fields

Keep the five status fields separate: `metadata_status`, `endnote_status`, `online_status`, `pdf_status`, `claim_verdict` — no single "complete" flag stands for all five. Keep printed DOI/title in raw fields; write verified DOI/title only after the metadata stage. For an archived PDF record source kind, stable landing URL, version, file path, page count, and SHA-256. Source attempts may live in a separate log keyed by work ID.

Extend the manifest with these stage fields; preserve original wording, corrections, source attempts, file provenance, version, and unresolved states. "Missing PDF", "has PDF", and "claim supported" are three different states — never turn a missing PDF into a verified citation, or a verified citation into a supported claim.

## Status values

This table is the single source of allowed values. Skills reference it instead of redefining their own. Machine values are English snake_case; `尚未确认` is only the human-facing label for any `pending` / unresolved value.

| Field | Stage (skill) | Allowed values |
|---|---|---|
| `inventory_status` | `pptx-citation-inventory` | `extracted`, `pending` (truncated, ambiguous, or unknown order), `no_reference_on_slide` |
| `metadata_status` | `bibliographic-metadata-resolver` | `verified`, `probable_needs_review`, `ambiguous`, `not_indexed`, `source_error` |
| `endnote_status` | `endnote-pdf-retrieval` | `copied_verified`, `already_present_verified`, `record_no_pdf`, `no_record`, `ambiguous_or_mismatched` |
| `online_status` | `literature-source-archive` | `verified_pdf`, `existing_verified`, `not_found`, `metadata_ambiguous`, `wrong_or_incomplete_pdf`, `unresolved_after_authorized_sources`, `user_handled` |
| `ablesci_status` | `ablesci-literature-assist` | `dry_run`, `posted`, `blocked_by_existing_request`, `downloaded_verified`, `accepted`, `left_pending`, `rejected_after_authorization`, `needs_review` |
| `claim_verdict` | `pdf-claim-highlighter`, `selective-literature-highlight` | `supported`, `partially_supported`, `contradicted`, `not_found`, `source_mismatch` (definitions in [evidence-review.md](evidence-review.md)) |
| `coverage_state` | highlight acceptance | `marked`, `reused`, `no_support`, `source_missing`, `not_marked` (definitions in [evidence-review.md](evidence-review.md)) |

`user_handled` covers Chinese-language literature, conference items, and website-only citations that stay with the user by default; continue the relevant stage when the user supplies them or asks.

## PDF naming for a slide-literature package

When assembling a slide-literature package, name every PDF `Px-x，author-year-title.pdf`. A work cited on several slides lists every location: `Px-x，Px-x，Px-x，author-year-title.pdf`. The separator after each location is the full-width comma `，`.

- After `P`, the first number is the slide number (PPTX order, from 1); the number after the hyphen is the work's position in that slide's reference list. It is neither a PDF page number nor a global reference number.
- Keep `slide` and `reference_index` during extraction. Reuse a printed number; number an unnumbered list from 1 in visible order; when order is unclear check visually, and if it is still unclear mark it `pending` — never guess. After de-duplication keep every `(slide, reference_index)` pair of the work, sorted by slide then index, dropping only exact duplicates.
- `author-year-title` uses the verified first-author surname, publication year, and title; replace only characters the file system forbids. If metadata is missing, record `pending` in the manifest rather than inventing it.
- Example: a work at slide 3 item 2, slide 8 item 1, and slide 12 item 4 is named `P3-2，P8-1，P12-4，Smith-2024-Example article title.pdf`.
- Originals and highlighted copies use the same file name. Never add `highlight` / `highlighted` to a file name; keep the two sets in separate folders, never overwrite an original, and record each version's path and annotation state in the manifest.
- A prescribing-information slide without a printed reference list uses `reference_index=null` and `P<slide>，<organization or product>-<year>-<title>.pdf`, with the mapping marked unnumbered. A suggested additional source gets no invented slide location.
- If a name exceeds the target file-system limit, keep every location prefix plus author and year, shorten the title, and append the stable work ID; keep the full title and the reason in the metadata and check for collisions. If the prefix alone is too long, use a work-ID file name and keep the full mapping — never silently drop a location.
- Before delivery, check every file-name prefix against all locations, metadata, and actual paths in the manifest. When a citation is added, update the prefix and the manifest path together.

## Incremental revisions and the current entry point

Reuse work/occurrence/claim/evidence IDs. Record a baseline as output paths plus hashes; when a delivered file has changed, compare before writing and never overwrite the user's edits. New material updates only the affected propositions, mappings, metadata, sources, indexes, coverage states, and counts; replacements and reuse are not double-counted. Maintain one current delivery entry that lists version, baseline, changes, and `merged` or `supplement_pending_merge`. A focused supplement must not pose as the merged full package; when it cannot be merged, state the delta and pending merges and keep the previous version.

## Completion checks

Reconcile counts separately: slide occurrences, distinct works, verified metadata, PDFs by source, unresolved works, claims by verdict, and highlighted copies. Every incomplete item needs a reason and a next route. Holding a PDF is not claim support; a highlight is evidence only when the claim ledger ties it to the exact passage and its qualifiers.

A first delivery covers every authorized item, with explicit exceptions; file or highlight counts never stand in for claim coverage. Incremental revisions record the baseline, merge state, and current entry point as described above; escalate title/DOI conflicts, edition mismatches, and inaccessible full text as explicit pending decisions. A stage that was not executed is never reported as complete.

Claim-review and highlight completion follows the per-proposition coverage and the two acceptance passes in [evidence-review.md](evidence-review.md); naming, verified metadata, or an acquired PDF do not substitute for an evidence judgment.
