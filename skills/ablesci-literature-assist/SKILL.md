---
name: ablesci-literature-assist
description: "在科研通（AbleSci）逐篇提交英文文献求助、下载已上传的 PDF 并核验采纳，支持无头浏览器与批量脚本。仅限英文文献，中文及其他非英文文献不适用。"
whenToUse: "常规渠道仍缺英文文献 PDF，且用户要求在科研通（AbleSci）发帖求助、下载已上传文件或验收采纳时使用；中文及非英文文献不适用。"
---

# 科研通（AbleSci）文献求助

仅处理英文文献的科研通（AbleSci）逐篇求助、已上传 PDF 下载与校验。优先使用 `scripts/ablesci_batch.mjs`：首次 `--login` 在可见窗口交互登录并写入持久化 profile，之后默认 `--headless`；发布需 `--publish`，采纳需 `--accept`。下载后核验 PDF 身份、页数与完整性，并把结果写回清单（`ablesci_status` 状态值见[交接契约](../medical-reference-workflow/references/handoff-contract.md)的「状态值」表）。

## 核心规则

- 仅限英文文献。若目标文章的标题、期刊元数据或预期全文为中文或其他非英文语言，停止并改用其他流程。
- 批量、无人值守或重复性工作优先走脚本（`scripts/ablesci_batch.mjs`）；一次性交互使用浏览器或 UI 控制工具。当前标签页已在 `ablesci.com` 时直接从当前页开始。
- 优先复用浏览器中已有的登录会话；下文的钥匙串查询仅作兜底。
- 验证码、滑块、OTP 或任何仅凭已存凭据无法完成的登录验证，请用户本人处理。
- 本流程不使用 Sci-Hub 或其他绕过付费墙的站点。
- 未经用户明确授权为该文件消耗积分，不使用科研通 `高速通道`；优先普通 `线路1/线路2/线路3`，脚本不会自行启用 `高速通道`。

## 凭据处理

密码、cookie、令牌或带令牌的下载链接，一律不得写入 `SKILL.md`、项目文件、日志、清单或聊天回复。

需要登录时，先尝试 macOS 钥匙串中服务名为 `codex-ablesci` 的密码：

```bash
security find-generic-password -s codex-ablesci -a "<account-email>" -w
```

钥匙串中没有该项时，请用户在浏览器中登录，或把凭据存入钥匙串；只有在用户更愿意直接粘贴时才请其在对话中提供。

建议的钥匙串字段：

- 服务：`codex-ablesci`
- 账户：科研通登录邮箱
- 密码：科研通登录密码
- 备注：`AbleSci login for Codex browser automation`

## 输入准备

发帖前先确定缺失 PDF 的来源清单：

- 已有 CSV/Markdown 清单时优先沿用，尤其是 DOI、标题、期刊、PMID、原因等列。
- 发帖前确认每条目标都是英文文献（见「核心规则」）。
- 逐个 DOI 处理，因为科研通同一时间可能只允许一条在办求助。
- 保留一份简短运行日志：DOI、科研通详情页链接、文件名、保存路径、PDF 校验结果、是否已采纳。

## 登录与导航

1. 打开 `https://www.ablesci.com/assist/create`。
2. 若被跳转到登录页，使用当前浏览器会话或钥匙串凭据，只填写科研通必需的登录字段。
3. 出现验证挑战时暂停，请用户完成。
4. 登录后回到 `https://www.ablesci.com/assist/create`。

## 无头与批量模式（脚本）

`scripts/ablesci_batch.mjs` 用 Playwright 驱动持久化 profile 的 Chromium，因此提交、下载、采纳都可在无人值守下运行，只有首次登录需要人工交互。

每台机器安装一次：

```bash
cd <skill-dir>            # 含本 SKILL.md 的目录
npm install               # 安装 playwright
npx playwright install chromium
```

每个账户初始化一次会话。`--login` 总是打开可见窗口并保持，最多等待 300 秒（`--login-wait <seconds>`）直到 create 页面不再跳转登录；在该窗口内完成登录（含验证码/OTP/滑块），并在命令打印 `"loggedIn": true` 之前不要关闭窗口。窗口关闭时 cookie 会写入持久化 profile，后续运行即可复用：

```bash
node scripts/ablesci_batch.mjs --login
```

profile 保存在 `~/.cache/mycodex-skills/ablesci-profile`；之后可加 `--headless`（默认即为无头）。凭据也可来自环境变量 `ABLESCI_EMAIL` / `ABLESCI_PASSWORD`，或通过 `--email <account-email>` 读取钥匙串服务 `codex-ablesci`。

常用运行方式：

```bash
# 1. 查看当前表单/登录状态与真实选择器（未登录也可用）
node scripts/ablesci_batch.mjs --inspect --json

# 2. 每次运行提交一个 DOI，默认先试跑（只填表，不发布）
node scripts/ablesci_batch.mjs --doi 10.1056/NEJMoa2034577
#    仅在用户授权后才发布
node scripts/ablesci_batch.mjs --doi 10.1056/NEJMoa2034577 --publish

# 3. 下载该账号全部已上传文件、校验，并可选批量采纳
node scripts/ablesci_batch.mjs --download --out <project>/literature_pdfs/AbleSci
node scripts/ablesci_batch.mjs --download --accept --out <project>/literature_pdfs/AbleSci

# 4. 离线自检脚本逻辑（不联网、不开浏览器）
node scripts/ablesci_batch.mjs --self-test
```

批量输入文件：每行一个 `DOI` 或 `DOI,title`，`#` 开头为注释；用 `--dois <file> --max <n>` 传入。

脚本行为：

- 发布受 `--publish` 控制，采纳受 `--accept` 控制；不会隐式发布或采纳任何内容。
- 一次一个 DOI。账号已有在办求助时，脚本报 `blocked_by_existing_request` 而不发布；需先 `--download`（获授权时加 `--accept`）再提交下一条。
- PDF 需同时具备 `%PDF-` 文件头、体积不少于 10 KB、末尾有 `%%EOF` 才算校验通过。脚本的页数是按字节估算的，页对象存放在压缩对象流中的 PDF 可能返回 `0`；采纳前用 `pdfinfo` 或渲染结果确认页数。
- 运行日志写入 `<out>/ablesci-run-<timestamp>.json`，记录 DOI、状态、大小、页数估算与 SHA-256（不记录带令牌的下载链接）。
- 选择器会在多个候选间匹配；科研通改版后先跑 `--inspect`，再更新 `SELECTORS` 表。
- 退出码 `0` = 全部校验通过，`2` = 需人工复核（未登录、选择器失效、PDF 无效），`1` = 脚本错误。

## 清理已有的上传求助

若 create 页面提示当前账号一次只能求助一篇，或显示 `点击这里查看` 之类的链接：

1. 点击该链接，或打开 `https://www.ablesci.com/my/assist-my?status=uploaded`。
2. 查看已上传的记录，记下标题/文件名。
3. 用户已授权批量采纳时，全选并点击 `批量采纳所选项`，再确认 `确定`；未获采纳授权则保持文件待处理，交由用户审核。
4. 核对结果提示，合格结果形如 `批量采纳处理完毕`、`成功：N 个`、`失败：0 个`。
5. 返回 `https://www.ablesci.com/assist/create`。

## 提交新的 DOI 求助

1. 在 `assist/create` 的 DOI 输入框填入 DOI。
2. 点击 `智能提取文献信息`。
3. 对照来源清单核对提取出的元数据：
   - DOI 在大小写/空白归一化后必须完全一致。
   - 标题应与目标文章一致。
   - 期刊/作者/日期应合理；网络首发日期可能不同于期次日期。
4. 信息正确且用户已授权发布时，点击 `信息正确，直接发布`。
5. 等待成功状态，然后点击 `查看求助详情` 或记录详情页链接。

元数据缺失或不符时不要盲目发布；科研通支持编辑且正确信息已知时改字段，否则询问用户。

## 下载已上传文件

在求助详情页：

1. 检测到上传后若弹出确认框或按钮，点击 `确定`。
2. 找到已上传文件链接，通常是带体积的 `.pdf` 文件名。
3. 点击 PDF 链接，打开 `https://www.ablesci.com/assist/download?...`。
4. 在下载页查看可用节点：
   - 优先当前普通源，通常标为 `当前源`。
   - 手动选择时，在 `线路1`、`线路2`、`线路3` 中选负载最低的普通线路。
5. 页面提示 `文件调取成功，已经通过 线路X 自动下载` 时，采用该普通线路的结果。
6. 浏览器自动下载在本地不可见时，用页面上的手动链接（形如 `这里（或鼠标右键"另存为..."）`）保存文件。

## 保存并校验 PDF

把 PDF 保存到用户指定的文件夹；未指定时使用明确的子目录，例如：

```text
<project>/literature_pdfs/AbleSci/
```

保存后：

1. 确认文件以 `%PDF-` 开头。
2. 确认文件大小与科研通显示的大小接近。
3. 有 `pdfinfo` 时运行之，要求 `Pages` 大于 0。
4. 有文本提取工具时，在首页检查目标 DOI/标题。
5. 用安全标识重命名或记录该文件，例如 DOI 短名、PMID 或科研通文件名。

校验不通过则不采纳该文件：换一个普通节点重试，或请用户决定拒收/重新求助。

## 采纳或保持待处理

- 用户明确要求完成/采纳时，仅在 PDF 校验通过后回到详情页点击 `采纳文件`。
- 科研通出现 `恭喜您，已经有人上传了文件，请在 48 小时内查看并审核` 之类提醒时，先点击 `确定` 再采纳。
- 在 `确认接受应助吗？` 对话框中，致谢语可选，但选 `感谢` 或写一句简短致谢可让确认流程更稳定，然后点击 `确定`。
- 确认采纳后，若可见状态仍未更新，刷新详情页。只有标题/状态显示 `已完结`、时间线显示 `求助已完成` 或文件区显示 `已采纳` 时，才算流程完成。
- 用户只要求下载时，保持求助待处理，并报告 PDF 已保存且校验通过。
- 上传的 PDF 错误、不完整、损坏或不是 PDF 时不要采纳；仅在用户授权后走科研通的拒收/反馈流程。

## 回报结果

只报告有用的结果：

- 已处理的 DOI/标题。
- 科研通详情页链接（如对用户有用）。
- 已保存 PDF 的路径（本地文件链接）。
- 校验结果：大小、页数，以及是否与请求的 DOI/标题相符。
- `高速通道` 是已避开，还是在用户明确授权后使用。
