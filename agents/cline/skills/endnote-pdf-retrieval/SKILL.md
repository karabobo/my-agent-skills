---
name: endnote-pdf-retrieval
description: "在用户指定的本地 EndNote 库中只读检索引文，并把匹配的 PDF 附件复制到文献目录；不改原库，不联网检索。"
whenToUse: "用户指定了本地 EndNote 库（.enl/.Data），要求只读检索并复制已挂接 PDF 附件时使用；无本地库或本地未命中后的联网下载改用 literature-source-archive。"
---

# EndNote 本地检索

以用户指定的库与引文清单为准；名称相似的 `.enl` 不视为同一个库。

1. 定位确切的 `.enl` 文件及其配对 `.Data` 目录，确认两者存在，并记录 EndNote 是否在运行、云同步是否开启。有 EndNote 导出/检索接口时优先使用；若直接查库文件，只做只读查询，并先探明真实表结构。
2. 先按归一化 DOI 匹配，再按标题加作者/年份/期刊匹配。记录歧义、重复记录与缺失附件。有记录但没有 PDF 不算取到 PDF。
3. 把每个附件路径解析到配对的 `.Data` 目录内。对照目标作品检查 PDF 首页与元数据：标题、DOI、年份、正文/补充材料/附录，以及可得时的页数。扫描版 PDF 标记为需人工目视确认。
4. 仅把已校验的文件复制到指定目标，不覆盖已有文件。计算源文件与目标文件的 SHA-256 并要求一致；目标已存在时先比对身份与哈希再视为完成。
5. 按[交接契约的阶段接口](../medical-reference-workflow/references/handoff-contract.md#阶段接口)更新引文清单，并保留原有列与幻灯片映射；状态值见[交接契约](../medical-reference-workflow/references/handoff-contract.md#状态值)。
6. 库中没有附件时，把该条目交给 `literature-source-archive`（开放获取、PMC/Europe PMC、知识库、用户已授权机构访问，最后是已授权的 Sci-Hub 兜底）。该阶段后仍未解决的，以 `unresolved_after_authorized_sources` 结束，并记录已尝试的来源与原因。

报告确切未解决的引文。`.enl`/`.Data` 对永远不写入、不重整。

单跑本阶段时只写上述最小输出列；多阶段联跑时按[交接契约的阶段接口](../medical-reference-workflow/references/handoff-contract.md#阶段接口)补齐其余列。
