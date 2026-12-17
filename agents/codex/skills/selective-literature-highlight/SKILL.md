---
name: selective-literature-highlight
description: "对医学论断所引文献制作关键、简洁、克制、可见的原生 PDF 精选高亮；适用于逐篇核对后的证据标记，不用于装饰性大片涂色或整套 PPT 论断审计。"
whenToUse: "已明确医学论断与对应原文 PDF，需在 PDF 副本上制作克制、可读、无遮挡的原生 Highlight 高亮标注并做同页消歧与结构验收时使用。"
---

# 文献精选核对高亮

针对已核实的医学论断，在原文 PDF 副本上制作关键、简洁、克制、可见的原生 Highlight 标注（原件保持不变，整套 PPT 逐条审计交给 `pdf-claim-highlighter`）。判定值、模式与验收规则以 `evidence-review.md` 为唯一来源。使用 `scripts/highlight_pdf.mjs` 生成高亮（同页重复文本必须用 `near`、`region` 或 `occurrence` 消歧），并用 `scripts/check_pdf_highlights.mjs` 做结构检查，最后逐页目视完成语义与位置两道验收。

输入：页面上实际显示的论断原文、引文/作品 ID、候选来源 PDF。输出：未改动的原件、另行保存的高亮副本（仅当生效的 `highlight_mode` 授权时创建），以及每条论断/命题一行的台账。整套逐页幻灯片审计用 `pdf-claim-highlighter`；本 skill 负责逐篇的 PDF 标注环节。

**两种入口：** 用户直接请求单篇文献的高亮时，执行下面全部五步（含身份核实与判定）。由 `pdf-claim-highlighter` 委派、已传入 `work_id`、页码/摘录与 `claim_verdict` 时，仅跳过第 1 步的文献身份核验与判定；从第 2 步（结合下方[片段选取规则](#片段选取规则)）继续执行至第 5 步验收，同一篇文献不重审第二遍。

先读 [../medical-reference-workflow/references/evidence-review.md](../medical-reference-workflow/references/evidence-review.md)，并遵守用户授权的 `highlight_mode`（默认 `direct_support`；`closest_passage` 仅在授权时使用）与 `annotation_policy`（不需要文字批注时为 `color_only`）。组装幻灯片文献包时遵循 [交接契约](../medical-reference-workflow/references/handoff-contract.md#幻灯片文献包的-pdf-命名) 中的 PDF 命名规则：原件与高亮副本分目录保存，文件名同为 `Px-x，author-year-title.pdf`，绝不把 `highlight`/`highlighted` 加进文件名。

## 环境准备

运行 PDF 脚本前，先在本 skill 目录安装一次本地 Node 依赖（`pdf-lib` 与 `pdfjs-dist`）：

```bash
cd <selective-literature-highlight-skill-dir>
npm install
node scripts/highlight_pdf.mjs --self-test
node scripts/check_pdf_highlights.mjs --self-test
```

## 工作流程

1. **先核实。**（仅独立入口执行；由 `pdf-claim-highlighter` 委派时已有判定，直接进入第 2 步。）将可见的 PDF 标题、第一作者、年份、DOI 以及正文/补充材料/版本与引文匹配。找到回应命题的确切结果句、定义、表格单元格、图或限定性脚注。记录 PDF 页码（从 1 起）、印刷页码（如有不同）与简短摘录。文档身份或支持关系不确定时，记录原因并保持 PDF 不加高亮。
2. **精简。** 选能让读者验证命题的最短片段：通常是一句结果句，或特定表格单元格加任何改变含义的限定语（细则见[片段选取规则](#片段选取规则)）。缺少人群、分母、终点或时间点的孤立数字不完整。
3. **克制。** 每条论断只放少量短小、可编辑的原生 PDF `Highlight` 标注。避免整段、整表、不透明矩形，以及把页面上每个相同数字都标上。原始 PDF 保持不变。没有文本层的扫描页，先确认可见文字再放置基于坐标的标注。
4. **可见。** 使用清晰、低不透明度的颜色（默认 `[1, 0.85, 0.2]` 柔金，0.28 不透明度），不遮挡文字或表格线；检查器强制不透明度 0.15–0.40、每页至多 10 处高亮、四边形面积至多 12%。
5. **检查并目视验收。** 运行结构检查器，再以阅读尺寸重新打开/渲染每个标注页，完成 [evidence-review.md](../medical-reference-workflow/references/evidence-review.md#两道验收) 中的语义与位置两道验收。记录 `claim_id`、论断原文、作品 ID、来源文件/版本与 SHA-256、PDF/印刷页码、摘录/定位、`claim_verdict`、`coverage_state`、标注数量、高亮副本路径与注意事项。

## 片段选取规则

- **长复合句：** 只高亮被引用的终点、对应的统计量/区间，以及任何改变结论的限定语。必要时拆成一到两个短片段，跳过同句中不相关的并列终点。
- **表格（三点规则）：** 只标目标数值单元格、行标签（含分母），以及上下文需要时的组别/列标题——不标整行或整表。只有表格脚注改变解读时，才在其上单独加一处短高亮。
- **每篇来源 PDF 合并一次处理：** 一篇论文支撑多条幻灯片论断时，按 `work_id` 与文件版本归组，复用的段落共用一个高亮 ID，重叠片段去重，并从未改动的原件出发用一份 `SPEC.json` 运行一次 `highlight_pdf.mjs`。

## 生成与检查高亮（脚本）

写一份 JSON spec 后运行 `scripts/highlight_pdf.mjs`（`SOURCE.pdf` 与 `OUTPUT.pdf` 为同一路径时会被拒绝）：

```bash
node scripts/highlight_pdf.mjs SOURCE.pdf OUTPUT.pdf SPEC.json
```

`SPEC.json` 格式：

```json
{
  "highlights": [
    {
      "id": "C1-P1",
      "page": 3,
      "text": "12/40 (30%)",
      "near": "Arm A",
      "color": [1, 0.85, 0.2],
      "opacity": 0.28
    }
  ]
}
```

消歧规则（由 `highlight_pdf.mjs` 强制执行——若 `text` 在 `page` 上出现多次且未消歧，脚本中止并列出每个候选的边界框与上下文，而不是猜测第一个命中）：

- `region`：`[x1, y1, x2, y2]`，单位 PDF 点（原点在左下）——只保留中心落在框内的匹配（例如排除页脚或另一栏）。
- `near`：同页的锚定文本（如行列标题 `"Arm A"` 或 `"Table 2"`）——选取离该锚点最近的匹配。锚定文本本身在页上重复时加 `"near_occurrence": 1`（从 1 起）。
- `occurrence`：在剩余匹配中按内容流顺序的序号，从 1 起。
- `all`：仅当页上所有剩余匹配都要标出时才设为 `true`（少见）。

匹配会归一化兼容连字与不同破折号，并支持保留或省略行末词连字符。若确切片段仍匹配失败，检查提取文本，改用保留终点、统计量与限定语的更短从句。一次请求最多覆盖 240 个归一化非空白字符、四行。同行相距较远的文本用独立的四边形标注。

生成 `OUTPUT.pdf` 后，用与台账一致的 `--expected-count` 运行结构检查器：

```bash
node scripts/check_pdf_highlights.mjs SOURCE.pdf OUTPUT.pdf --expected-count <N>
```

Python 环境有 PyMuPDF（`fitz`）时，可额外运行 `python3 scripts/check_pdf_highlights.py SOURCE.pdf OUTPUT.pdf --expected-count <N>`（可选 `--render`）做交叉校验。两种检查都强制不透明度 0.15–0.40、每页至多 10 处高亮且四边形总面积至多 12%、相对较小四边形的重叠至多 30%。Node 检查器还会比对原始 Link/Widget 标注、解码后的页面内容、媒体/裁剪框与旋转。结构校验通过后再完成语义与目视检查。
