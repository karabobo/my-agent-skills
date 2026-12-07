# Evidence and Claim Control

## Source priority

1. Current label and regulatory documents
2. Original pivotal publication and supplement/appendix
3. Updated follow-up publication or conference abstract
4. Current authoritative guideline
5. Consensus statement
6. Systematic review or meta-analysis
7. Real-world evidence
8. Secondary interpretation

Do not treat an appendix as a separate trial. Keep different cutoffs and analysis sets distinct.

## Data extraction fields

For each study extract:

- citation and study name;
- phase and design;
- population, line, geography, and eligibility;
- randomized and analyzed sample sizes;
- treatment, dose, schedule, and duration;
- primary, secondary, and exploratory endpoints;
- result, unit, HR/OR/RR, 95% CI, and P value;
- analysis set, denominator, cutoff, and follow-up;
- safety definition and exposure window;
- exact source page, table, figure, or appendix location;
- limitations.

Use `尚未确认` instead of inference when a field cannot be verified.

## Claim ledger schema

| Field | Requirement |
|---|---|
| Slide/topic | Stable locator |
| Proposed claim | Exact audience-facing wording |
| Population/context | Indication, line, subgroup, geography |
| Endpoint/data | Full statistic and definition |
| Source | Exact paper, label, guideline, or appendix |
| Source location | Page/table/figure/section |

## Forbidden slide wording

This is the single authoritative list; `SKILL.md` and every other reference point here instead of copying it. It applies to titles, body copy, meaning lines, result boxes, and to examples inside templates and prompts. Speaker notes and backup slides may state limits plainly.

No defensive hedging or self-correcting wording on a slide.

- Defensive wording: 不能推出、不能证明、不能仅凭、只能证明、不能据以、不足以说明、不能简单说、不能解释、不能断言、不能认定、不能确定、不能确认、不能保证、不能承诺、不能断定、不能当作、不能当做、不能视为、不能直接、不能只看、无法说明、无法证明、不等于、不等同于、并非、并不是、而不是、不是…而是…、不代表、不构成、未必、尚不能、还不能、更准确地说.
- Disclaimers: 仅供参考、仅供内部使用、本材料不构成医疗建议、请咨询专业医师、尚需进一步验证、有待证实、初步结果显示、可能有效；for reference only, not medical advice, further validation is needed.
- Extrapolation: 所有患者、全人群、同类药物均可、class effect、真实世界同样有效、可推广至…

### State evidence strength with the design, not with hedging

Evidence strength still has to be accurate (an exploratory subgroup is not a primary endpoint). Put the strength into a neutral design or scope label at the start of the sentence, then state the result plainly.

| Evidence type | Write | Not |
|---|---|---|
| Exploratory / subgroup | `探索性亚组分析中，[亚组] 的 ORR 为 68% [95% CI 52–81]` | `初步结果显示…可能有效` |
| Post hoc | `事后分析显示，…` | `尚需进一步验证` |
| Interim / immature data | `中期分析（中位随访 12.4 个月）时，…` | `有待证实` |
| Mechanism / preclinical | `机制研究显示，[靶点] 阻断后 …` | `可能通过…，但不能证明…` |
| Real-world | `真实世界研究中，…` | `真实世界同样有效` |
| Single-arm | `单臂研究中，…` | `不能与对照直接比较` |
| Population boundary | name the population in the sentence: `在生物标志物阳性患者中，…` | `并非所有患者…` |
| Distinct endpoints | `ORR 与 OS 衡量不同临床终点` | `ORR 提升并不等于 OS 获益` |
| Mature vs immature endpoint | `中位 PFS 延长至 11.2 个月；OS 数据尚未成熟（中位随访 14.0 个月）` | `延长的是 PFS 而不是 OS` |

If the label alone would still mislead, move the limit to speaker notes or a backup slide; do not add a disclaimer to the slide.

## Evidence prompt

> Build an evidence map for the listed medical questions. Prefer labels, original trials, supplements, updated follow-up, and authoritative guidelines. For every result, record population, analysis set, denominator, endpoint definition, cutoff, follow-up, statistic, source location, and limitations. Mark missing fields as `尚未确认`.

## Claim verification prompt

> Evaluate whether this proposed slide claim is supported by the cited source. Check population, treatment line, analysis set, denominator, endpoint, cutoff, follow-up and statistic. Return the exact supporting location and a presentation-ready revision.

