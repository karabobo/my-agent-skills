---
name: bibliographic-metadata-resolver
description: "依据权威注册库与文献记录，从不完整引文核对 DOI、PMID 与完整题录；用于引文提取之后、EndNote 或本地 PDF 检索之前，不下载全文。"
whenToUse: "已有不完整或待核实的引文清单，需查证规范 DOI、PMID、完整题录或药品说明书版本日期时使用；不负责下载全文 PDF。"
---

# 题录核实

输入是带有稳定 ID、原始措辞未被改动的引文清单；输出是每篇作品的已核实身份，或明确的未解决状态。

1. 先解析来源中已印出的 DOI，经 DOI/Crossref 或出版商解析；没有 DOI 时按标题或题录字符串检索 Crossref，并按作者、期刊、年份、卷、期、页码或文章号检索 PubMed。Europe PMC 可补充 PMID、PMCID 与旁证记录。OpenAlex 可用于识别候选作品或获取位置，但不足以单独确认 DOI。
2. 将候选题名、第一作者、期刊、发表日期、卷期、页码或文章号及文献类型与原引文逐项比对。标识符或细节冲突时多查几条命中，不只看第一条结果。区分网络首发年份与正式期次年份、会议摘要与全文；缺失字段一律不靠推断补齐。
3. 只有解析出的记录确属同一作品时才接受 DOI。记录规范 DOI、可得的 PMID/PMCID、归一化标题与完整引文、出版商/注册库链接、日期/版本说明，以及据以确认匹配的字段。存在歧义时保留每个候选及其排除理由。
4. 更新清单时不丢失幻灯片出现位置或原始措辞；本阶段写入的列与 `metadata_status` 取值见[交接契约的阶段接口](../medical-reference-workflow/references/handoff-contract.md#阶段接口)与[状态值](../medical-reference-workflow/references/handoff-contract.md#状态值)；区分来源报告的事实与推断的修正，元数据冲突要明确标记，而不是覆盖 PPT 原引文。
5. 药品说明书还须记录目标国家/地区、产品、核准与修订日期；已过期的推广材料日期不能替代版本日期。不同市场的标签术语冲突时，保留各自原术语及其来源，不要判定某一地区的措辞错误。

每篇范围内的作品都有已核实身份或书面的未解决理由时结束。本阶段只确认题录身份；EndNote 附件匹配、联网获取 PDF 与论断核验属于各自独立的阶段。

单跑本阶段时只写上述最小输出列；多阶段联跑时按[交接契约的阶段接口](../medical-reference-workflow/references/handoff-contract.md#阶段接口)补齐其余列。
