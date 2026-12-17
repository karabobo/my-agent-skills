# SKILL-INDEX.md

由 `scripts/generate_skill_index.py` 自动生成，请勿手改。

共 11 个 skill。规范源在 `skills/`；各 agent 的渲染结果由 `scripts/sync-skills.sh` 生成到 `agents/<agent>/` 下。

## Agent 目录

| 目标 | 目录 |
| --- | --- |
| Google Antigravity | `agents/antigravity/` |
| Cline | `agents/cline/` |
| Codex CLI | `agents/codex/` |
| Cursor | `agents/cursor/` |
| DeepSeek Harness | `agents/dsh/` |
| Gemini CLI | `agents/gemini/` |
| pi agent | `agents/pi/` |

## 技能清单

| 技能 | 说明 |
| --- | --- |
| `ablesci-literature-assist` | 在科研通（AbleSci）逐篇提交英文文献求助、下载已上传的 PDF 并核验采纳，支持无头浏览器与批量脚本。仅限英文文献，中文及其他非英文文献不适用。 |
| `bibliographic-metadata-resolver` | 依据权威注册库与文献记录，从不完整引文核对 DOI、PMID 与完整题录；用于引文提取之后、EndNote 或本地 PDF 检索之前，不下载全文。 |
| `endnote-pdf-retrieval` | 在用户指定的本地 EndNote 库中只读检索引文，并把匹配的 PDF 附件复制到文献目录；不改原库，不联网检索。 |
| `excel-forest-plot` | 根据 HR、OR、RR 等点估计与 95% CI 生成可编辑的 Excel 森林图工作簿（.xlsx），或给出带自定义误差线与参考线的分步制图说明。 |
| `literature-source-archive` | 按开放获取、用户已授权机构访问、已授权 Sci-Hub 兜底的顺序联网查找、核验并归档文献 PDF；在本地 EndNote 检索之后执行，不处理 EndNote 原库与科研通求助。 |
| `medical-pptx-writing` | 策划、撰写、设计并生成循证医学 PPTX 幻灯片（医学教育、疾病科普、产品培训、临床试验解读、机制、指南与安全性管理）：结论标题、因果故事线、论断可追溯、原生矢量可编辑。 |
| `medical-reference-workflow` | 统筹医学 PPT 参考文献全流程：引文提取、DOI 题录核实、优先查本地 EndNote、联网获取 PDF、按需科研通求助及论断高亮，含幻灯片版式与参考文献约束。 |
| `pdf-claim-highlighter` | 将整套医学 PPT 的具体论断逐条对照原文 PDF，输出论断级核对台账；逐篇精选高亮交给 selective-literature-highlight。 |
| `pptx-citation-inventory` | 从 PPT/PPTX 逐页提取参考文献，尤其是页脚小字，生成可追溯到页码的原始引文清单；不负责 DOI 题录核实、下载 PDF 或验证论断。 |
| `reference-format` | 把已核实的题录字段按指定样式（默认 nlm_short，另有 GB/T 7714、AMA、Vancouver）格式化为参考文献字符串，并检查手工引文是否符合样式；不联网、不核实题录身份、不下载全文。 |
| `selective-literature-highlight` | 对医学论断所引文献制作关键、简洁、克制、可见的原生 PDF 精选高亮；适用于逐篇核对后的证据标记，不用于装饰性大片涂色或整套 PPT 论断审计。 |
