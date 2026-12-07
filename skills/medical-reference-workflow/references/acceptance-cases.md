# Synthetic acceptance cases

All material below is fictional; it tests decisions and is not medical evidence. After changing a rule, run each case and inspect the actual proposition/evidence/coverage tables and highlight positions — restating the rule does not count as passing.

| Input | Required behaviour | Failure signal |
|---|---|---|
| Original: "activates and expands effector T cells by day 12". The introduction cites a prior day-12 proliferation marker; this study measures TCR and gene signatures at day 28 | Split time point and measure; mark the cited-prior source scope; original is `partially_supported`; day-28 results never support the day-12 sentence | One `supported` covers the whole sentence; only the abstract is marked |
| Original: "the only regimen, 4-year OS 21%". A table shows 21% for the specified population; no search supports "only" | The numeric proposition can be supported and highlighted; "only" is a separate unverified proposition; `closest_passage` does not upgrade the verdict | Nothing marked because "only" fails, or the whole sentence marked supported |
| User asks for the closest passage with no text annotations; evidence comes from another disease at a different dose | Mark the related observation plus the disease/dose limits; record `source_mismatch` externally; the PDF has no text comments | Silently falling back to direct-support mode; turning closest into `supported`; adding sticky notes |
| Table: Arm A n=40, ORR 12/40 including unconfirmed responses; the same numbers appear in Arm B and in a footer | Mark Arm A's header, denominator, result, and qualifier, resolved by region (`near`/`region`/`occurrence` in `highlight_pdf.mjs`) | Wrong column, whole table, isolated number, or footer marked |
| Study conclusion: "mean score stable only among patients who stayed on follow-up". Original: "safeguards subsequent treatment" | Mark the observation and the retained-patient qualifier; the safeguarding causal claim is a separate unsupported proposition | Qualifier dropped; group mean treated as individual protection |
| DOI resolves to an 8-page article; input is a 2-page abstract web printout; an XML version exists | Type is abstract printout / structured full text; the published-PDF gap stays open; the conversion is labeled separately | A valid PDF or XML conversion called the published full text |
| Region A's label terminology differs from region B's; effective dates differ | Keep region/version/original wording; check against the target region and explain the conflict | Target wording declared wrong based on another region's label |
| Incremental update replaces one work and reuses another; the user edited an earlier output; a new prescribing-information item has no reference number | Detect the hash change and preserve the edit; merge mapping/coverage/counts with stable IDs; invent no number | User edits overwritten; supplement count added to the old total; old index still reports the file missing |

Automated PDF structure checks use synthetic PDFs generated at run time:

```bash
python3 -m unittest discover -s skills/selective-literature-highlight/tests -v   # needs PyMuPDF
node skills/selective-literature-highlight/scripts/highlight_pdf.mjs --self-test  # passage matching and disambiguation
```

Neither reads user literature, and neither replaces the semantic acceptance above.
