# 版式规则总表（唯一权威规范）

本文档是版式几何、字体排版、校对卫生、方括号、引用标记、参考文献框、原图署名、演讲者备注与模板优先级的权威规范。`SKILL.md` 与其他参考文件只摘要或链接到本文；`scripts/build_deck.py`、`scripts/pptx_text_audit.py` 与 `scripts/pptx_render_qa.py` 在代码中强制执行这些规则。

## 1. 用户提供模板时的优先级

用户或客户提供参考幻灯或 VI 模板时，按以下三级顺序执行：

1. **第一级——始终不可让步（适用于每份幻灯片）：**
   - 医学准确性、论断可追溯性，以及页面画布上的禁用措辞（[evidence-and-claims.md](evidence-and-claims.md#幻灯片禁用措辞)）。
   - 零组合锁（`noGrp="1"` 必须为 `0`）；绝不把可编辑幻灯片压平成图片。
   - 逐 run 的校对语言（`lang="zh-CN"` / `lang="en-US"`）、配套的 `<a:endParaRPr>`、清除 `err="1"`，以及整数磅字号（`>= 7 pt`）。
   - 临床照片、影像与病例材料的患者去标识。
2. **第二级——锁定的客户/大会 VI 模板优先：**
   - 母版网格、画幅比例、品牌配色、logo、固定的法律/页脚区域、锁定的 VI 字体族。
   - 用 `python3 scripts/pptx_text_audit.py deck.pptx --allow-template-fonts --json` 审计，并在交付说明中列出模板导致的偏离。
3. **第三级——本库默认值（未提供模板，或模板未规定之处）：**
   - 16:9 宽屏（`assets/layouts.json`）、`微软雅黑` + `Arial`、`24 pt` 结论标题（`20–32 pt` 区间）、`[95% CI …]` 英文方括号、句末标点前的纯数字上标、左下角一个 `8 pt` NLM 简式（`nlm_short.ens`）参考文献文本框且不含 DOI/网址。

## 2. 构建器优先

从 `scripts/build_deck.py`、`assets/layouts.json` 与 `assets/blueprint.schema.json` 起步，而不是直接沿用库的原始默认值：

```bash
# 生成合规的 4 页起始骨架（封面 / 章节页 / 证据页 / 总结页）
python3 scripts/build_deck.py --starter starter.pptx

# 或直接从 JSON 幻灯片蓝图构建（支持文本、原生表格与等比适配图片）
python3 scripts/build_deck.py --spec blueprint.json --output deck.pptx
```

最小 `blueprint.json` 示例（预先校验并原子写入；见 `assets/blueprint.schema.json`）：

```json
{
  "title": "Synthetic Trial Readout",
  "slides": [
    {
      "layout": "evidence",
      "title": "联合方案 A 将一线中位 PFS 延长至 12.0 个月",
      "evidence": {"table": {"headers": ["终点", "联合组 (n=150)", "对照组 (n=150)"], "rows": [["mPFS", "12.0 个月^1", "6.5 个月^1"]]}},
      "callout": ["HR 0.45 [95% CI 0.34–0.59]，P < 0.0001^1。"],
      "meaning": "对一线晚期患者而言，进展或死亡风险下降 55%^1。",
      "refs": ["1. Author A, et al. Phase 3 trial. Example Clin J. 2025;42(1):10-22."]
    }
  ]
}
```

**复杂原生图表 / 矢量图的混合流程：**
1. 用 `build_deck.py` 生成幻灯片（文本、原生表格、图片、参考文献框、三段式备注）。
2. 用 `python-pptx` 打开产出的 `.pptx`，插入原生 `Chart`（KM / 森林图 / 柱状图）或自定义矢量连接线。
3. 运行 `python3 scripts/pptx_text_audit.py deck.pptx --fix --in-place`，为 `python-pptx` 创建的每个图表 run 补上 `lang="zh-CN"`/`"en-US"`、`<a:endParaRPr>` 与整数阶梯字号。

共享的 16:9 分区预算（`assets/layouts.json`）：
- **标题区：** `3–15.5%`（默认 `24 pt` 加粗，`20–32 pt` 区间；绝不 `< 20 pt`；`<= 20` 个汉字或 `<= 15` 个英文词）。
- **证据与三件套标注区：** `16.5–75%`（`14 pt` 正文/标签、原生 `table`，或等比适配 `image` + `8 pt` 署名；一个视觉中心）。
- **临床含义区：** `77–85%`（`14 pt` 加粗的一句话临床转化）。
- **左下参考文献区：** `86–95%`（`8 pt` 单个文本框，下限 `7 pt`）。
- **安全边距：** 四边各 `5%`。

## 3. 组合锁

- 生成的文本框、矢量形状、连接线、图标或组合上，绝不输出 `<a:spLocks noGrp="1"/>` 或其他组合锁属性。
- 编辑时的组合状态交给用户：不主动组合或取消组合对象。
- `pptx_text_audit.py` 在 `no_grp_locks > 0` 时报错（`--fix` 会剥离继承模板中误带的 `noGrp="1"` 标记）。

## 4. 字体与整数磅字号

- **默认字体组合：** 东亚文本用 `微软雅黑`（`<a:ea typeface="微软雅黑"/>`），拉丁/CS 文本用 `Arial`（`<a:latin typeface="Arial"/>`、`<a:cs typeface="Arial"/>`），同时写入 `ppt/theme/theme1.xml`（`majorFont` + `minorFont`）与各 run。绝不留下意外继承的 `Calibri` 或 `等线`，也绝不引入第三种字体来强调。
- **只用整数阶梯字号：** `7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 24, 28, 32` pt，在创建 run 时选定（`sz` 能被 `100` 整除）。
- 绝不启用自动缩小文本（`<a:normAutofit/>`），也不靠缩放复制来的组合来塞下溢出文案——应精简文案或拆页。
- **下限：** 标题 `20 pt`（默认 `24 pt`，区间 `20–32 pt`），页面任意位置绝对下限 `7 pt`（参考文献框默认 `8 pt`）。

## 5. 逐 run 校对语言

- 在 run 创建时就为每个含汉字的 run 设 `lang="zh-CN"`，为纯拉丁/数字 run 设 `lang="en-US"`，覆盖幻灯片、备注、版式、母版、图表（`ppt/charts/chart*.xml`）、图示（`ppt/diagrams/data*.xml`）与 `<a:fld>` 字段。
- 每个段落配一个匹配的 `<a:endParaRPr lang="…"/>`，并清除任何继承来的 `err="1"` 属性。

## 6. 置信区间与纯数字上标引用标记

- **置信区间：** 一律用英文方括号夹住区间本身——`68% [95% CI 52–81]`、`HR 0.62 [95% CI 0.48–0.80]`。绝不用 `(95% CI …)` 或 `（95% CI …）`。幻灯片文案中别处不出现方括号。
- **引用标记：** 纯数字上标，放在句末标点**之前**——`中位 OS 达到 21.9 个月^1,3。`（`baseline="30000"`，比正文 run 低一档字号，`lang="en-US"`）。绝不用 `[1]`、`(1)`、`ref. 1`，也不放在 `。`/`.` 之后。`build_deck.py` 会自动把行内 `^1,3` 写法转成合规的上标 run。

## 7. 左下角参考文献框

- 每页恰好**一个**可编辑文本框，锚定左下（`86–95%` 高度），每条参考文献一段，默认 `8 pt`（只有 `8 pt` 确实溢出时才用 `7 pt`）。
- 采用 `nlm_short` 样式（即用户自制的 `nlm_short.ens`，GB/T 7714 的简化版）：`作者. 题名. 刊名, 年, 卷(期): 页码.`，作者超过 3 位列前 3 位后接 `, et al.`，题名后不加 `[J]`。字段格式化与校验调用 `reference-format` skill（规则见其 `references/styles.md`），不要在此复述标点细节。
- **参考文献框内禁止：** DOI（`10.xxxx/…` 或 `doi:`）、网址（`http://`、`https://`）、访问日期或填充语（`在线查看`、`查看原文`、`Available from:`、`accessed on`）。标识符保留在外部证据清单中。

## 8. 原图署名与患者去标识

- **患者去标识：** 临床照片、影像/病理图与病例时间线必须去除全部患者标识信息（姓名、住院号、出生日期、DICOM 烧录标签、可辨认的面部）。去标识确认记录在演讲者备注或来源清单中。
- **改编/转载的已发表图片：** 忠实复制或改编已发表图时，在图正下方放一条紧凑的 `8–9 pt` 来源署名（`Adapted from Smith et al., 2024^1` / `改编自 Smith et al., 2024^1`），并在左下参考文献框列出完整 NLM 简式引文。计划对外再分发时，在演讲者备注中注明授权要求。

## 9. 演讲者备注与备用页配方

面向观众的幻灯片绝不出现防御性免责声明或审稿人备注；每张证据页用以下三段式模板把边界写进结构化的演讲者备注：

1. `【口播要点】` —— 2–3 句口语，串起结论标题、核心统计量与临床提示。
2. `【证据边界与局限】` —— 分析集、随访成熟度、探索性/事后性质、样本量局限或说明书范围（备注中可以用平实的局限性措辞，绝不放在主幻灯片上）。
3. `【原始出处定位】` —— 确切来源文件、PDF/印刷页码、表/图编号与数据截止日期。

把预计的问答深挖、完整基线表与详细方法学说明放在总结页之后的**备用页 / Backup** 部分。

## 10. 自动审计与渲染质检命令

交付前运行两个脚本：

```bash
# 1. 文本卫生 + 版式规则检查（必须报告 ok=true）
python3 scripts/pptx_text_audit.py deck.pptx --json

# 2. 几何边界、文本溢出、PDF 字体回退与文本截断对账
python3 scripts/pptx_render_qa.py deck.pptx --out-dir qa_render --require-render --json
```
