---
name: pdf-claim-highlighter
description: "将整套医学 PPT 的具体论断逐条对照原文 PDF，输出论断级核对台账；逐篇精选高亮交给 selective-literature-highlight。"
whenToUse: "用户要求把整套或指定页医学 PPT 的具体医学论断逐条对照原文 PDF 做证据核查、出核对台账时使用；单篇文献的克制高亮标注交给 selective-literature-highlight。"
---

# 原文核对与论断审计

将医学 PPT 页面上的具体论断拆分为可核验的最小子命题，逐一对照已核实身份的原文 PDF，输出论断级核对台账（原句与子命题分别判定，不以改写句代替原句）。证据判定枚举、高亮模式（`direct_support` / `closest_passage`）、批注策略（`color_only`）与两道验收均以 `evidence-review.md` 为唯一来源；需要制作高亮 PDF 副本时委托给 `selective-literature-highlight`。

输入是页面上实际显示的论断原文（含限定语）、被引作品及其已校验的 PDF。核对来源前，先比对渲染后的幻灯片与其引用标记。

开始前先读 [../medical-reference-workflow/references/evidence-review.md](../medical-reference-workflow/references/evidence-review.md)。它是 `claim_verdict` 取值、`highlight_mode`、`annotation_policy`、`coverage_state` 以及语义/位置两道验收的唯一来源。原句与每个子命题（`proposition_id`）分别判定；建议改写不替代已核实的原句。

1. 把复合论断拆成可核验单元：人群、干预/对照、终点、分母、时间点、统计量、置信区间/P 值、亚组、安全分级/定义等。保留所有会改变结论的限定语。
2. 定位主要支撑段落、表格、图、补充材料页或方法学定义。PDF 页码与印刷页码不同时两者都记，并记下表/图/章节与简短原文摘录。考虑影响解释的上下文与脚注；有全文或补充材料时，只看摘要不够。
3. 为每个单元从 [evidence-review.md](../medical-reference-workflow/references/evidence-review.md#判定值) 取 `claim_verdict`。研究整体存在局限，不否定其中可核验的观察——把有直接支持的部分与超出原文的临床外推区分开。
4. 用户要求高亮文献包时，把 PDF 标注委托给 `selective-literature-highlight`，`highlight_mode` 与 `annotation_policy` 原样传下去。无支持或含糊的论断只在台账中记录，不加误导性的高亮。
5. 重新打开保存的高亮副本，执行 [evidence-review.md](../medical-reference-workflow/references/evidence-review.md#两道验收) 的两道验收（含图与脚注）。维护论断台账：`claim_id`、`proposition_id`、幻灯片、论断原文、作品/出现位置 ID、来源文件/版本、页码/定位、摘录、`claim_verdict`、`coverage_state`、说明、高亮文件路径。合并结果时保留引文清单原有列。

每条范围内命题都以明确的判定值与 `coverage_state` 结束；未标记的条目须给出共用规则中的书面理由。
