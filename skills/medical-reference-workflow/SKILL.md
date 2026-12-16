---
name: medical-reference-workflow
description: "统筹医学 PPT 参考文献全流程：引文提取、DOI 题录核实、优先查本地 EndNote、联网获取 PDF、按需科研通求助及论断高亮，含幻灯片版式与参考文献约束。"
whenToUse: "用户要求串联执行医学 PPT 文献两个及以上阶段（如提取引文并找齐 PDF、打包文献并核对高亮）时使用；单一阶段直接调用对应子 skill。"
---

# 医学参考文献组合流程

统筹 PPT 引文提取 → 题录核实 → 本地 EndNote → 联网获取 → 按需科研通 → 按需论断核对与高亮。只执行用户要求的阶段。多阶段共用清单时先读交接契约（含状态值总表与 PDF 命名）；涉及论断核对或高亮时先读证据验收规则。幻灯片版式规则以 `medical-pptx-writing` 为唯一来源。中文文献、会议与网址引用默认由用户自行处理。

用户要求整条链或多个阶段时使用本流程；只为实际请求的阶段调用组件 skill。要求收集 PDF 本身并不授权论断级复核、发帖求助或采纳上传文件。

## 开始之前

- 两个及以上阶段交换清单，或要组装幻灯片文献包（含 PDF 命名）时，编辑前先读[交接契约](references/handoff-contract.md)。它区分作品、幻灯片出现位置与论断，并定义每个阶段允许的状态值。
- 论断复核或高亮在范围内时，读[证据验收规则](references/evidence-review.md)，并把 `highlight_mode`、复核范围与 `annotation_policy` 原样传给子阶段。
- 先核对指定路径与可用的解释器；环境故障简短报告，绝不报成「文献未找到」。

## 幻灯片版式

本流程产出或修复的幻灯片，其版式、字体排版、引用标记与参考文献框规则只以 `medical-pptx-writing` 为准；整份幻灯片的制作交给该 skill。

## 阶段

| 阶段 | Skill | 交接条件 |
| --- | --- | --- |
| 幻灯片引文清点 | `pptx-citation-inventory` | 每页渲染结果均检查；保留原始引文、`reference_index` 与重复出现位置 |
| DOI 与题录核实 | `bibliographic-metadata-resolver` | 每篇作品都有已核实身份或有据可查的未解决理由 |
| 本地 EndNote 检索 | `endnote-pdf-retrieval` | 指定库只读检索完成；复制的文件经哈希校验 |
| 联网来源获取 | `literature-source-archive` | 未解决作品依次尝试开放获取、用户已授权机构访问、已授权 Sci-Hub 兜底；每次尝试与校验通过的 PDF 都注明来源与版本 |
| 按需英文互助 | `ablesci-literature-assist` | 一次一个 DOI；元数据与下载文件校验通过后才可采纳 |
| 按需整套幻灯片论断审计 | `pdf-claim-highlighter` | 每条范围内论断都有判定值与原句定位 |
| 按需文献精选高亮 | `selective-literature-highlight` | 仅在授权模式下标记授权范围；语义与位置两道验收均通过 |

## 阶段顺序

按上表顺序执行：除用户另有选择，先检索指定本地 EndNote 库再查在线来源；在线获取内部先开放获取，再用户已授权机构访问，最后是已授权的 Sci-Hub 兜底（`../literature-source-archive/scripts/scihub_fetch.mjs`）。清单的结构——阶段字段、状态值、`user_handled` 默认、增量修订、数量对账、冲突升级——定义在[交接契约](references/handoff-contract.md)中；清单按该契约维护，不在此重复。

## 汇报

- 报告各阶段数量、交付物链接、缺失项与局限。未执行的阶段绝不报为完成。
