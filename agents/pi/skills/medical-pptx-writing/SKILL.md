---
name: medical-pptx-writing
description: "策划、撰写、设计并生成循证医学 PPTX 幻灯片（医学教育、疾病科普、产品培训、临床试验解读、机制、指南与安全性管理）：结论标题、因果故事线、论断可追溯、原生矢量可编辑。"
whenToUse: "用户要求新建、改写、重构或美化循证医学 PPTX（学术汇报、产品培训、临床研究解读、机制、指南解读），或按本库版式规范修复幻灯片时使用。"
---

# 循证医学 PPTX 撰写与制作

以受控的循证流程制作医学幻灯片（**结论驱动、证据闭环、页面聚焦、品牌克制**）：

`简报 -> 证据图谱与创作期拟写台账 -> 因果故事线 -> 页面蓝图 -> 医学文案 -> build_deck.py / 可编辑 PPTX -> 文本审计与渲染质检 -> 交付`

## 参考与脚本调度

只加载当前步骤需要的参考文件；脚本能强制执行的规则，不靠记忆：

| 步骤 / 需求 | 权威参考 / 脚本 |
|---|---|
| 版式规则、模板优先级、演讲者备注、原图署名 | [references/house-rules.md](references/house-rules.md) |
| 起始 `.pptx` 或 JSON 蓝图生成 `.pptx` | `python3 scripts/build_deck.py --starter starter.pptx` 或 `--spec blueprint.json --output deck.pptx`（`assets/layouts.json`、`assets/blueprint.schema.json`） |
| 13 种页面骨架、MBB 行动标题、数字三件套 | [references/page-kit.md](references/page-kit.md) |
| 证据等级、创作期拟写台账、禁用措辞与设计标签替代表 | [references/evidence-and-claims.md](references/evidence-and-claims.md) |
| 因果章节链、叙事模式与蓝图 schema | [references/storyline-and-blueprint.md](references/storyline-and-blueprint.md)、[references/authoring-style-dna.md](references/authoring-style-dna.md) |
| 药物/INN 命名、缩写、单位空格、*P* / CI 写法 | [references/terminology.md](references/terminology.md) |
| 原生图表、机制矢量、`python-pptx` / OOXML 模式 | [references/visual-and-editable-production.md](references/visual-and-editable-production.md) |
| 版式规则检查（语言、整数字号、`noGrp`、CI、上标、禁用文案、参考文献） | `python3 scripts/pptx_text_audit.py deck.pptx --json` |
| 几何边界、文本溢出、PDF 字体回退与截断质检 | `python3 scripts/pptx_render_qa.py deck.pptx --out-dir qa_render --require-render --json`（[references/delivery-and-qa.md](references/delivery-and-qa.md)） |

安装了 Codex 的 `presentations` / `pdf` 伴随 skill 时，与这些脚本一并遵循；其他运行环境使用 `scripts/build_deck.py`（或 `python-pptx`）、LibreOffice `soffice --headless --convert-to pdf` 以及 `scripts/pptx_render_qa.py`。

## 版式规则速查（规范：[references/house-rules.md](references/house-rules.md)；由 `pptx_text_audit.py` 强制）

- **模板优先级（三级）：**(1) 医学准确性、幻灯片禁用措辞、零 `noGrp` 锁、逐 run 的 `lang`、整数字号（`>= 7 pt`）、患者去标识始终适用；(2) 客户/大会 VI 模板覆盖网格、配色、logo、页脚与 VI 字体（`--allow-template-fonts`，偏离项在交付时列出）；(3) 否则以下默认值生效。
- **禁止组合锁：** 不输出任何 `noGrp="1"`（`noGrp` / 禁止组合），组合状态交给用户自己决定。
- **字体：** `theme1.xml` 与各 run 上使用 `微软雅黑`（东亚）+ `Arial`（拉丁/CS），不引入第三种字体。
- **字号在写文字时就确定**，只用整数字号阶梯（完整阶梯见 [references/house-rules.md](references/house-rules.md#4-字体与整数磅字号)）。标题：默认 `24 pt`，范围 `20–32 pt`，下限 `20 pt`。
- **创建 run 时即设校对语言：** 中文用 `lang="zh-CN"`，拉丁字符用 `lang="en-US"`，与 `<a:endParaRPr>` 一致，清除残留的 `err="1"`。目标：`missing_lang=0 wrong_lang=0 err_flags=0 non_integer_sizes=0`。
- **置信区间用英文方括号夹住区间本身：** `68% [95% CI 52–81]`、`HR 0.62 [95% CI 0.48–0.80]`；方括号只包区间。
- **引用标记为纯数字上标**，放在句末标点**之前**（`中位 OS 达到 21.9 个月^1,3。`，`baseline="30000"`，字号比正文低一档），不用 `[1]`/`(1)`。
- **左下角参考文献框：** 每页一个可编辑文本框，默认 `8 pt`（下限 `7 pt`），`nlm_short` 样式（`nlm_short.ens`，字符串用 `reference-format` skill 生成），不写 DOI、网址、访问日期或填充语（`在线查看`、`查看原文`、`Available from:`）。
- **幻灯片上不对冲、不写免责声明、不外推：** 禁用措辞清单与设计标签替代表见 [references/evidence-and-claims.md](references/evidence-and-claims.md#幻灯片禁用措辞)；边界写进三段式演讲者备注（`【口播要点】` / `【证据边界与局限】` / `【原始出处定位】`）或备用页。
- **临床图像与已发表图片：** 确认患者去标识；转载图下方加一条 `8–9 pt` 的 `Adapted from Author Year^N` 署名。

## 页面配方

页型从 [references/page-kit.md](references/page-kit.md) 选取，分区坐标取自 `assets/layouts.json`（标题 `3–15.5%`、证据/标注 `16.5–75%`、临床含义 `77–85%`、参考文献框 `86–95%`、安全边距 `5%`；每页一个视觉中心）。

**标题规则。** 每个证据页的标题都是陈述结论的完整句子（主语 + 动词 + 结果 + 关键数字），主动语态，最多两行（英文 `15 words`，中文 `20 characters`）。封面、章节页（问句）与机制页的标题遵守长度与语态规则，但不强制带数字。按顺序只读标题，必须能复述整个论证。标题放不下就拆页，永不缩小字号、压缩行距或截断论断。

## 工作流程

1. **确定简报：** 疾病、适应症/线数/地区、受众、目标、篇幅、数据截止、标签版本、合规边界，以及提供的模板/来源包。
2. **梳理医学问题：** 列出受众必须解决的临床问题，以及每个问题需要的证据类型。
3. **建立证据图谱与创作期拟写台账：** 优先级为 说明书 -> 关键试验/补充材料 -> 随访更新 -> 指南 -> 综述 -> 真实世界证据（[references/evidence-and-claims.md](references/evidence-and-claims.md)）；未核实字段标 `尚未确认`。
4. **设计因果故事线：** `临床问题 -> 现有治疗的局限 -> 机制依据 -> 临床验证 -> 临床意义 -> 安全应用`（[references/storyline-and-blueprint.md](references/storyline-and-blueprint.md)）。
5. **创建页面蓝图：** 一页一个任务；排版前先连续写出并压力测试全部标题；目录与总结相互呼应，总结页不引入新证据。
6. **撰写医学文案与三段式演讲者备注：** 结论 -> 数字三件套 -> 临床含义；用设计标签（`探索性分析中`、`事后分析显示`）表达证据等级，遵循 [references/terminology.md](references/terminology.md)。
7. **设定视觉系统：** 建页前先锁定配色、治疗组颜色、层级与母版/版式映射。
8. **构建原生矢量优先的可编辑 PPTX：** 以 `scripts/build_deck.py` 起步（`--starter` 或 `--spec`，支持文本、原生可编辑 `table`，以及带 `Adapted from` 署名的等比适配 `image`）；用 `python-pptx` 追加复杂原生图表后，运行 `pptx_text_audit.py --fix --in-place` 为图表 run 补上 `lang` 与阶梯字号（[references/visual-and-editable-production.md](references/visual-and-editable-production.md)）。
9. **审计文本与版式规则：** 运行 `python3 scripts/pptx_text_audit.py deck.pptx --json`，渲染前解决全部错误。
10. **渲染并目视验证：** 运行 `python3 scripts/pptx_render_qa.py deck.pptx --out-dir qa_render --require-render --json`，并逐页以原始尺寸检查渲染结果（[references/delivery-and-qa.md](references/delivery-and-qa.md)）。

## 阶段闸门与交付物

存在未解决缺陷时不得过闸：**(1) 证据闸门**（每条论断都有出处）-> **(2) 故事线闸门**（因果链与章节衔接完整）-> **(3) 蓝图闸门**（只读标题就能讲完故事）-> **(4) 医学与术语闸门**（文案与证据强度相符；零禁用措辞）-> **(5) 可编辑性与检查器闸门**（`pptx_text_audit.py` 报告 `ok=true`）-> **(6) 视觉与渲染闸门**（`pptx_render_qa.py --require-render` 报告 `ok=true`，且全尺寸逐页检查通过）。

按约定范围交付：可编辑 `.pptx`、渲染 `.pdf`、来源清单、创作期拟写台账、故事线/蓝图、数据截止/版本说明、模板偏离说明（如有），以及有意栅格化的素材清单。
