---
name: pptx-citation-inventory
description: "从 PPT/PPTX 逐页提取参考文献，尤其是页脚小字，生成可追溯到页码的原始引文清单；不负责 DOI 题录核实、下载 PDF 或验证论断。"
whenToUse: "用户提供 PPT/PPTX 文件，要求清点每页脚注参考文献、导出原始引文表或核对页码与页内序号时使用；已有引文清单查 DOI 改用 bibliographic-metadata-resolver。"
---

# PPT 引文提取

逐页提取 PPT 上实际可见的参考文献（尤其页脚小字），保留原始写法、页码、页内序号 `reference_index` 和角标对应关系，输出可审计的 CSV。提取文字后渲染全部页面逐页比对；截断或含糊的引文标为尚未确认，不补全。只交付原始引文，DOI 核实交给 `bibliographic-metadata-resolver`。

产出可审计的清单，而不只是一份参考文献表。

1. 清点每一页；仅当用户要求时才纳入演讲者备注。先从 PPTX 对象与表格中提取文本，再渲染每页并检查可见的脚注/引文区域。纯图片与已扁平化的参考文献需目视读取；OCR 可辅助定位文本，但须目视确认。没有可见引文的页也要记录。
2. 按页面所示原样保留每条引文，附幻灯片页码、页内 `reference_index`、位置提示，以及可见的上标/编号与脚注对应关系。`reference_index` 规则见 [交接契约](../medical-reference-workflow/references/handoff-contract.md#幻灯片文献包的-pdf-命名)：印出的编号保留，无编号列表按可见顺序从 1 编号，顺序不明以及截断或含糊的引文标 `pending` 而不修补；没有参考文献表的说明书页或后来补充的来源，记为无编号/建议引用，不臆造序号。
3. 判断表面文献类型为何种文档，并把页面上印出的 DOI、PMID 或 URL 作为原始字段记录。题录修正与标识符确认留给 `bibliographic-metadata-resolver`。
4. 对疑似重复的参考文献分组，但保留每一处幻灯片出现位置。标记疑似版本差异，由题录阶段判断是否同一作品。
5. 在用户指定位置写出 UTF-8 编码的 CSV 或电子表格，按[交接契约的阶段接口](../medical-reference-workflow/references/handoff-contract.md#阶段接口)写入本阶段各列；新增列而不是丢弃清单原有字段。

提取结果与每一页渲染图比对完成后才结束，并报告行数、暂定分组数、`pending` 条目数量与无引文页数量。本 skill 只交付原始引文；DOI 核实与论断核验属于后续阶段。

组装幻灯片文献包时，遵循 [交接契约](../medical-reference-workflow/references/handoff-contract.md#幻灯片文献包的-pdf-命名) 中的 PDF 命名规则。

单跑本阶段时只写上述最小输出列；多阶段联跑时按[交接契约的阶段接口](../medical-reference-workflow/references/handoff-contract.md#阶段接口)补齐其余列。
