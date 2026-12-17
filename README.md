# 多 Agent Skills 仓库

本仓库只维护一份规范源 `skills/`，并为 Google Antigravity、Codex CLI、DeepSeek Harness、Cline、Cursor、Gemini CLI、pi 等 agent 分别生成结果。每个 agent 的生成结果放在**独立的可见文件夹** `agents/<agent>/` 下，并提交入仓库。**只改 `skills/`，生成结果绝不手改。**

## 政策

只归档有意创建或定制过的个人 skill。

不归档：

- `.system` skills
- 插件缓存目录
- 运行时生成的状态
- 凭据、令牌、浏览器 profile 或服务账号文件
- 体积很大的生成产物，除非是有意保留的模板或示例

## 目录结构

```text
skills/                        # 规范源（中文单语）
  ablesci-literature-assist/
  bibliographic-metadata-resolver/
  endnote-pdf-retrieval/
  excel-forest-plot/
  literature-source-archive/
  medical-pptx-writing/
  medical-reference-workflow/
  pdf-claim-highlighter/
  pptx-citation-inventory/
  reference-format/
  selective-literature-highlight/
agents/                        # 各 agent 的渲染结果，一 agent 一目录（已提交）
  antigravity/skills/
  cline/skills/
  codex/skills/
  cursor/rules/
  dsh/skills/
  gemini/skills/
  pi/skills/  pi/prompts/
config/targets.json            # 目标路径与安装路径定义
scripts/
  sync_from_codex_skills.sh    # 从 ~/.codex/skills 拉取新 skill
  sync-skills.sh               # 渲染；目标为 dsh/all 时校验并重建索引
  sync_skills.py               # 渲染驱动脚本
  validate_dsh_skills.py       # DSH 契约检查器
  generate_skill_index.py      # 生成 SKILL-INDEX.md
  lib/skill_ir.py              # 解析为平台中立的 SkillIR 记录
  adapters/                    # 每个目标一个模块 + registry.py + target.py 公共函数
tests/
  test_dsh_adapter.py
  test_medical_pptx.py
  test_skill_scripts.py
  test_target_adapters.py
SKILL-INDEX.md                 # 自动生成的导航索引（已提交）
skills-to-archive.txt
```

每个 skill 都是一份中文单语文档：`description` 与 `whenToUse` 为中文，正文为完整的中文流程。`medical-reference-workflow` 在引文提取后先核实 DOI 与题录，再查指定的本地 EndNote 库，之后才联网。联网获取按 开放获取 → 用户已授权机构访问 → 已授权 Sci-Hub 兜底 的顺序，由 `skills/literature-source-archive/scripts/scihub_fetch.mjs` 驱动。科研通（AbleSci）是按需、单独授权的阶段且仅限英文文献；`skills/ablesci-literature-assist/scripts/ablesci_batch.mjs` 在一次性交互登录之后无头运行，未经 `--publish` / `--accept` 绝不发布或采纳。

幻灯片制作在 `medical-pptx-writing` 中，包含可编辑交付的版式规则：生成对象无组合锁；左下角一个 NLM 简式参考文献框，不写 DOI 与访问措辞。多阶段流程共用交接契约，区分作品、幻灯片引文与单条论断，不要求重建用户已有的表格。

## 多 Agent 渲染

目标定义在 `config/targets.json`。渲染驱动读取该文件，把每个规范 `SkillIR` 记录分发给对应 adapter，并写入该 agent 的 `agents/<agent>/` 目录。

```bash
./scripts/sync-skills.sh --target dsh
./scripts/sync-skills.sh --target antigravity
./scripts/sync-skills.sh --target antigravity --install   # 安装到 ~/.gemini/config/skills
./scripts/sync-skills.sh --target codex
python3 scripts/sync_skills.py --target all
python3 scripts/sync_skills.py --target cursor --output /tmp/mycodex-cursor
```

已配置的目标：Antigravity（`agents/antigravity/skills`，全局 `~/.gemini/config/skills`）、DSH（`agents/dsh/skills`）、Codex（`agents/codex/skills`）、Cline（`agents/cline/skills`）、Cursor（`agents/cursor/rules`）、Gemini CLI（`agents/gemini/skills`）、pi（`agents/pi/skills` + `agents/pi/prompts`）。新增一个 agent 只需在 `config/targets.json` 加输出契约、在 `scripts/adapters/` 写一个 adapter 并注册、补渲染测试；规范 skill 正文保持不变。

## 从本地 Codex Skills 同步

在 `skills-to-archive.txt` 中加入 skill 目录名，每行一个，然后运行：

```bash
./scripts/sync_from_codex_skills.sh
```

脚本把列出的 skill 从 `${CODEX_HOME:-$HOME/.codex}/skills` 复制到 `skills/`。

## 为 DeepSeek Harness 渲染

DSH 在 `<root>/<name>/SKILL.md`（目录束）或 `<root>/<name>.md`（平铺）发现 skill。嵌套的 `**/SKILL.md` **不会**被发现。其 frontmatter 契约与 Codex 有四处关键差异：

| 关注点 | Codex | DeepSeek Harness | 适配器做法 |
| --- | --- | --- | --- |
| frontmatter 键 | 接受 `disableModelInvocation`、`modelInvocable`、`userInvocable` | **拒绝**（直接抛错） | 丢弃，改为 kebab-case 的 `disable-model-invocation` / `user-invocable` |
| description 长度 | 无限制 | 目录在 500 个归一化字符处截断 | 重新平衡，保住范围限定句 |
| 触发提示 | 不使用 `whenToUse` | 在目录中渲染 `whenToUse` | 原样带入 |
| Codex 专属文件 | 使用 `agents/openai.yaml` | 忽略 | 不复制 |

description 是真正的坑。若负向范围句会被 DSH 的 500 字符截断切掉，就会丢失「何时不要用这个 skill」的句子，因此适配器优先裁掉正向部分，完整保留负向部分。切分依据英文标记 `do not use`、`don't use`、`not for`、`not use`；中文标记不参与切分，直接走截断兜底。当前中文语料的 `description` 最长 90 字符、`whenToUse` 最长 105 字符，都远低于上限，因此这条路径只在未来 skill 变长时才会触发。

### 用法

```bash
./scripts/sync-skills.sh              # 渲染 agents/dsh/skills，校验并重建索引
./scripts/sync-skills.sh --install    # 同时安装到 ~/.dsh/skills
./scripts/sync-skills.sh --check      # 只解析规范 skill，不做渲染
```

DSH 解析重复 skill 的安装根顺序（排名越靠前越优先）：

| 排名 | 根目录 | 范围 |
| --- | --- | --- |
| 100 | `<project>/.dsh/skills` | 当前项目 |
| 200 | `<project>/.agents/skills` | 当前项目（agents 约定） |
| 300 | `Config.customSkillDirs` | 自定义目录 |
| 400 | `~/.dsh/skills` | 当前用户 |
| 500 | `~/.agents/skills` | 当前用户（agents 约定） |
| 600 | bundled | DSH 自带 |

`--install` 写入 `~/.dsh/skills`（排名 400），除非用 `--install-root` 覆盖。要只作用于单个项目，就把 `--install-root` 指向 `<project>/.dsh/skills`（排名 100）——它优先于用户级副本。

### 校验

`scripts/validate_dsh_skills.py` 编码了 DSH 的加载规则，任何会让 skill 静默失效的问题都会报错：

| 规则 | 检查 |
| --- | --- |
| R1 | 没有嵌套的 `SKILL.md`（DSH 不会发现） |
| R2 | `name` 匹配 `^[a-z0-9]+(?:-[a-z0-9]+)*$` 且与目录名一致 |
| R3 | `name` 与 `description` 存在 |
| R4 | `description` ≤ 500 个归一化字符 |
| R5 | 无旧版 frontmatter 键 |
| R6 | 调用策略字段为布尔值 |
| R7 | 正文中的相对路径在 skill 目录内可解析 |
| R8 | 无残留的 `agents/openai.yaml`（警告） |

### 测试

```bash
python3 -m unittest discover -s tests -v
```

需在仓库根目录运行——`unittest discover` 不接受相对起始目录。需要 Python 3.9+（无第三方依赖）。

### 架构

整体是 **解析 → IR → 渲染** 三段式。

- `scripts/lib/skill_ir.py` 把每个 `SKILL.md` 解析为 `SkillIR` 记录——一个平台中立的 dataclass。frontmatter 解析是最小的扁平 YAML 读取器，仓库无需额外依赖。
- `scripts/adapters/` 每个目标一个渲染器：`dsh.py`（DeepSeek Harness 规则）、`codex.py`、`cursor.py`、`antigravity.py`、`cline.py`、`gemini.py`、`pi.py`，`target.py` 为公共辅助函数，`registry.py` 按名称选择 adapter。每个目标只适配一次，后续同步重新生成，而不是反复改 skill 正文。
- 显式选择目标：`./scripts/sync-skills.sh --target dsh` 或 `./scripts/sync-skills.sh --target codex --output agents/codex/skills`。新增一个 agent 只需加一个 adapter 模块并注册；规范 skill 与解析器保持不变。

## 隐私

本仓库是公开的。不要把客户名称、本地路径、凭据或未发表的工作成果放进来。包含工作专属流程或内部模板的 skill 请放到单独的私有仓库。
