---
name: reference-format
description: "把已核实的题录字段按指定样式（默认 nlm_short，另有 GB/T 7714、AMA、Vancouver）格式化为参考文献字符串，并检查手工引文是否符合样式；不联网、不核实题录身份、不下载全文。"
whenToUse: "已有作者、题名、刊名、年份、卷期页等题录字段，需要生成或校验参考文献字符串时使用；未指定样式时先问用户选哪一种。"
---

# 参考文献格式化

输入是一行题录字段（作者、题名、刊名、年、卷期页，可选 DOI），输出是符合指定样式的参考文献字符串。只做确定性格式化，不联网、不查库、不核实文献身份。

这是全库唯一的参考文献格式规则来源。幻灯片左下参考文献框（`medical-pptx-writing`）、文献包清单、汇报与投稿文稿都引用本 skill，不各自复述标点规则。

## 触发后先确定样式

样式有四种，规则与示例见 [references/styles.md](references/styles.md)，`scripts/format_citation.py` 在代码中实现同一套规则：

- `nlm_short`（**默认**）：用户自制的 `nlm_short.ens` 样式，GB/T 7714 的简化版。作者超过 3 位列前 3 位后加 `, et al.`，题名后不加 `[J]`，`刊名, 年, 卷(期): 页码.`。
- `gbt7714`：作者超过 3 位列前 3 位（中文作者接 `等`，西文作者接 `, et al.`），题名后加 `[J]`，`刊名, 年, 卷(期): 页码.`。
- `ama`：作者超过 6 位时列前 3 位后加 `, et al.`，`刊名. 年;卷(期):页码.`，有 DOI 时在句末追加 ` doi:…`。
- `vancouver`：作者超过 6 位列前 6 位后加 `, et al.`，`刊名. 年;卷(期):页码.`，不写 DOI。

**未指定样式时先问用户，不要默认直接输出：**

1. 用户或上游已明确样式（说「GB/T 7714」「AMA」、记录里带 `citation_style`、或流程已选定 `nlm_short`）→ 直接用，不再问。
2. 否则用运行环境的选择工具向用户提问（有 `AskUserQuestion` 一类工具就用它；没有就用一句话在回复里列出四个选项请用户选）。一次只问这一个问题：**「参考文献用哪种格式？」** 选项按 `nlm_short（默认）`、`gbt7714`、`ama`、`vancouver` 排列，`nlm_short` 排在第一位并标注「默认」。
3. 用户选定后把样式写回结果或清单的 `citation_style` 字段，同一任务后续批次直接复用，不重复询问。

## 两种用法

1. **题录 → 参考文献字符串**：调用 `scripts/format_citation.py`，或按 [references/styles.md](references/styles.md) 手工拼装。
2. **已有字符串 → 校验**：用脚本的 `--check` 模式检查手工引文是否符合所选样式，输出违例清单。

## 字段与缺失值

- 必需字段：`title`、`year`。任一缺失时拒绝格式化，记录返回 `error`，不输出 `reference_string`。
- 可选字段：`authors`、`journal`、`volume`、`issue`、`pages`、`doi`。缺失时不臆造、不用占位符，省略对应段落并在结果的 `missing` 列表里报告。
- 可选 `index`：给出时在引文前加 `N. ` 编号。
- `doi` 只在 `ama` 中输出；幻灯片参考文献框禁止 DOI，`nlm_short` 忽略该字段。

## 运行脚本

```bash
python3 scripts/format_citation.py --style nlm_short --input records.json --output refs.json
python3 scripts/format_citation.py --style ama --check "Smith AB, Jones CD. Title. J Med. 2024;10(2):1-9."
python3 scripts/format_citation.py --self-test
```

`records.json` 是 JSON 数组，每条记录含上述字段；`authors` 为 `["Last AB", "Last CD"]` 形式的字符串数组。输出为每条记录附加 `reference_string` 与 `missing` 的 JSON 数组。`--check` 返回 `{"ok": bool, "violations": [...]}`；`--style` 接受 `nlm_short`（默认，别名 `nlm`）、`gbt7714`、`ama`、`vancouver`。
