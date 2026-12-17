# 文献流程交接契约

两个及以上阶段共用清单，或组装幻灯片文献包时，使用本契约。保留原有清单的列与行序；按本契约增加映射列或旁表，而不是为套用契约重写旧表格。

## 身份

- **作品 ID（Work ID）：** 一篇被引用的出版物或一个独立版本。在题录、EndNote、联网获取、互助与 PDF 核对之间复用同一 ID。
- **出现位置 ID（Occurrence ID）：** 某一页上的一次出现，关联到作品 ID；保留幻灯片页码、`reference_index`、页面显示的引文原文与标记/位置。多个出现位置可共享同一作品 ID。
- **论断 ID（Claim ID）：** 一条可核验的幻灯片陈述，关联到其幻灯片/出现位置与被引作品。复合陈述可拆出多个论断 ID。

仅因作者或主题相同，绝不合并会议摘要、全文、补充材料或更新版指南。身份不确定时保留暂定链接与竞争候选。

对于既有的「一行一条引文」CSV，其行号即可作为出现位置 ID；在不丢弃原列的前提下新增或映射稳定作品 ID（重复条目也要有）。用户要求新结构时，「作品表 + 出现位置表」比在每行幻灯片上重复作品元数据更清晰。

## 阶段字段

五个状态字段分开保留：`metadata_status`、`endnote_status`、`online_status`、`pdf_status`、`claim_verdict`——不用一个「完成」标记代表全部。印出的 DOI/标题保留在原始字段；只有题录阶段完成后才写入已核实的 DOI/标题。归档的 PDF 记录来源类型、稳定落地页、版本、文件路径、页数与 SHA-256。来源尝试可单独放在按作品 ID 索引的日志中。

用这些阶段字段扩展清单；保留原始措辞、修正、来源尝试、文件来历、版本与未解决状态。「没有 PDF」「有 PDF」「论断有支持」是三种不同状态——绝不把缺 PDF 变成已核实引文，也不把已核实引文变成有支持的论断。

## 状态值

本表是允许取值的唯一来源，各 skill 引用它而不另行定义。机器可读值用英文 snake_case；`尚未确认` 只是面向人的标签，对应任何 `pending` / 未解决取值。

| 字段 | 阶段（skill） | 允许取值 |
|---|---|---|
| `inventory_status` | `pptx-citation-inventory` | `extracted`、`pending`（截断、含糊或顺序不明）、`no_reference_on_slide` |
| `metadata_status` | `bibliographic-metadata-resolver` | `verified`、`probable_needs_review`、`ambiguous`、`not_indexed`、`source_error` |
| `endnote_status` | `endnote-pdf-retrieval` | `copied_verified`、`already_present_verified`、`record_no_pdf`、`no_record`、`ambiguous_or_mismatched` |
| `online_status` | `literature-source-archive` | `verified_pdf`、`existing_verified`、`not_found`、`metadata_ambiguous`、`wrong_or_incomplete_pdf`、`unresolved_after_authorized_sources`、`user_handled` |
| `ablesci_status` | `ablesci-literature-assist` | `dry_run`、`posted`、`blocked_by_existing_request`、`downloaded_verified`、`accepted`、`left_pending`、`rejected_after_authorization`、`needs_review` |
| `claim_verdict` | `pdf-claim-highlighter`、`selective-literature-highlight` | `supported`、`partially_supported`、`contradicted`、`not_found`、`source_mismatch`（定义见 [evidence-review.md](evidence-review.md)） |
| `coverage_state` | 高亮验收 | `marked`、`reused`、`no_support`、`source_missing`、`not_marked`（定义见 [evidence-review.md](evidence-review.md)） |

`user_handled` 用于默认留给用户自行处理的中文文献、会议条目与纯网址引用；用户补充这些条目或提出要求时，继续执行相关阶段。

## 阶段接口

每个阶段只读写下表列出的列。字段的完整取值以「状态值」表为准；本表说明谁能开始、写什么、满足什么条件才交给下一阶段。各 skill 正文不重复列字段清单。

| 阶段（skill） | 读取 | 写入 | 完成闸门 → 交接 |
|---|---|---|---|
| 幻灯片引文清点（`pptx-citation-inventory`） | PPT/PPTX 全部页面及渲染结果 | `id`、`slide`、`reference_index`、`raw_citation`、`type`、`raw_doi`、`raw_url`、`duplicate_candidate`、`inventory_status`、`notes` | 每页渲染比对完成并报告行数、`pending` 数与无引文页 → 题录核实 |
| DOI 与题录核实（`bibliographic-metadata-resolver`） | `raw_doi`、`raw_url`、`raw_citation`、`slide`、`reference_index` | `doi`、`pmid`、`pmcid`、`title_norm`、`citation_full`、`source_url`、`metadata_status` | 每篇作品 `verified` 或有据可查的未解决理由（`metadata_status` 非 `verified`）→ 本地 EndNote |
| 本地 EndNote 检索（`endnote-pdf-retrieval`） | `doi`、`title_norm`、`slide` | `endnote_status`、`endnote_library`、`endnote_record`、`attachment_source`、`archived_file`、`version`、`sha256` | 指定库只读检索完成、已复制文件哈希一致；无附件或无记录 → 联网来源获取 |
| 联网来源获取（`literature-source-archive`） | 未解决的引文条目 | `online_status`、`source`、`source_url`、`access_route`、`file`、`version`、`pages`、`sha256`、`notes` | 依次尝试开放获取 → 已授权机构访问 → 已授权 Sci-Hub 兜底；`unresolved_after_authorized_sources` → 科研通或用户 |
| 按需英文互助（`ablesci-literature-assist`） | 英文 `doi` | `ablesci_status`、已保存文件路径与 `sha256` | 一次一个 DOI；元数据与下载文件校验通过，且经用户授权后才采纳 → 返回清单 |
| 按需整套幻灯片论断审计（`pdf-claim-highlighter`） | 幻灯片实际文本、已校验 PDF、`work_id`/`slide` | `claim_id`、`proposition_id`、`evidence_id`、`claim_verdict`、`coverage_state` | 每条范围内命题都有判定值与原句定位 → 高亮（若有） |
| 按需文献精选高亮（`selective-literature-highlight`） | 已判定的命题、`work_id`、页码/摘录、`claim_verdict` | 高亮副本路径、标注数量、`coverage_state` | 语义与位置两道验收均通过 → 交付 |

上游为自产幻灯片时，可用 `medical-pptx-writing` 的创作期拟写台账（Authoring Claim Plan）初始化 `work_id`、`slide` 与 `reference_index`，无需从渲染结果反扒；该台账不是核对结果，`claim_verdict` 仍必须由论断审计阶段填写。

`claim_verdict` 与 `coverage_state` 的含义、高亮模式与验收规则见 [evidence-review.md](evidence-review.md)。

## 幻灯片文献包的 PDF 命名

组装幻灯片文献包时，每个 PDF 命名为 `Px-x，author-year-title.pdf`。被多页引用的作品列出全部位置：`Px-x，Px-x，Px-x，author-year-title.pdf`。每个位置后的分隔符是全角逗号 `，`。

- `P` 后第一个数字是幻灯片页码（按 PPTX 顺序，从 1 起）；连字符后的数字是该作品在该页参考文献表中的位置。它既不是 PDF 页码，也不是全局参考文献编号。
- 提取时保留 `slide` 与 `reference_index`。有印出编号就沿用；无编号列表按可见顺序从 1 编号；顺序不明先目视核对，仍不明就标 `pending`——绝不猜测。去重后保留该作品的每个 `(slide, reference_index)` 对，先按页码再按序号排序，只去掉完全重复者。
- `author-year-title` 用已核实的首作者姓、发表年份与标题；只替换文件系统不允许的字符。元数据缺失时在清单中记 `pending`，不臆造。
- 示例：一篇作品出现在第 3 页第 2 条、第 8 页第 1 条、第 12 页第 4 条，命名为 `P3-2，P8-1，P12-4，Smith-2024-Example article title.pdf`。
- 原件与高亮副本使用相同文件名。绝不把 `highlight` / `highlighted` 加进文件名；两类文件分目录存放，绝不覆盖原件，并在清单中记录每个版本的路径与标注状态。
- 没有印出参考文献表的说明书页使用 `reference_index=null` 与 `P<slide>，<organization or product>-<year>-<title>.pdf`，映射标为无编号。建议补充的来源不获得臆造的幻灯片位置。
- 文件名超过目标文件系统限制时，保留全部位置前缀加作者与年份，缩短标题，并附加稳定作品 ID；在元数据中保留完整标题与原因，并检查重名。前缀本身过长时改用作品 ID 文件名并保留完整映射——绝不悄悄丢掉位置。
- 交付前把每个文件名前缀与清单中的全部位置、元数据及实际路径核对一遍。新增引文时，同时更新前缀与清单路径。

## 增量修订与当前入口

复用作品/出现位置/论断/证据 ID。基线记录为输出路径加哈希；交付文件发生变化时先比对再写入，绝不覆盖用户的编辑。新材料只更新受影响的命题、映射、元数据、来源、索引、覆盖状态与计数；替换与复用不重复计数。维护一个当前交付入口，列出版本、基线、变更，以及 `merged` 或 `supplement_pending_merge`。聚焦补充不得冒充已合并的完整包；无法合并时说明增量与待合并项，并保留上一版本。

## 完成检查

分别对账：幻灯片出现位置数、独立作品数、已核实题录数、按来源分的 PDF 数、未解决作品数、按判定值分的论断数、高亮副本数。每个未完成项都需理由与下一步去向。持有 PDF 不等于论断有支持；只有论断台账把高亮关联到确切段落及其限定语时，高亮才算证据。

首次交付覆盖每个已授权条目，例外须明确列出；文件数或高亮数绝不替代论断覆盖。增量修订按上文记录基线、合并状态与当前入口；标题/DOI 冲突、版次不符与无法获取的全文作为明确的待决事项上报。未执行的阶段绝不报为完成。

论断复核与高亮的完成，按 [evidence-review.md](evidence-review.md) 中的逐命题覆盖与两道验收判定；命名、已核实题录或已获取 PDF 都不能替代证据判定。
