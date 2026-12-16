---
name: excel-forest-plot
description: "根据 HR、OR、RR 等点估计与 95% CI 生成可编辑的 Excel 森林图工作簿（.xlsx），或给出带自定义误差线与参考线的分步制图说明。"
whenToUse: "用户提供 HR、OR、RR 等点估计与置信区间数据，要求制作 Excel 森林图（.xlsx 工作簿）或给出 Excel 森林图分步作图步骤时使用。"
---

# Excel 森林图制作

## 概述

帮用户把点估计与置信区间做成 Excel 森林图。默认使用纵向 Excel 图表，因为用原生分类轴加自定义纵向误差线最易维护。

## 工作流程

1. 每个比较提取一行：
   - `label`
   - `estimate`（HR、OR 或 RR 等）
   - `lower` 置信下限
   - `upper` 置信上限

2. 绘图前校验数值：
   - 要求 `lower <= estimate <= upper`。
   - 使用对数坐标轴时要求所有值为正。
   - 用户提供了原始标签就保留，否则用 `Group 1`、`Group 2` 等。

3. 添加 Excel 辅助列：
   - `Minus error = Estimate - Lower CI`
   - `Plus error = Upper CI - Estimate`
   - `Reference = 1`

4. 需要 `.xlsx` 成品时运行 `scripts/create_forest_plot_workbook.py`。

5. 只需操作说明时，给出整理好的数据表，以及添加自定义误差线和参考线的简明 Excel 步骤。

## 环境与脚本用法

`scripts/create_forest_plot_workbook.py` 需要 Python 3 与 `xlsxwriter`（`python3 -m pip install xlsxwriter`）。

用户需要文件、模板或可重复产出时使用随附脚本：

```bash
cd <excel-forest-plot-skill-directory>
python3 scripts/create_forest_plot_workbook.py \
  --output forest_plot.xlsx \
  --data "Group 1,0.80,0.66,0.97;Group 2,0.76,0.64,0.91"
```

也支持 CSV 输入：

```bash
cd <excel-forest-plot-skill-directory>
python3 scripts/create_forest_plot_workbook.py \
  --input-csv input.csv \
  --output forest_plot.xlsx
```

接受的 CSV 列名：

- 标签：`label`、`group`、`name` 或 `study`
- 点估计：`estimate`、`hr`、`or`、`rr` 或 `value`
- 置信下限：`lower`、`low`、`lcl` 或 `ci_low`
- 置信上限：`upper`、`high`、`ucl` 或 `ci_high`

## 手工 Excel 步骤

讲解如何在 Excel 中作图时按此结构说明：

1. 录入列：`Group`、`Estimate`、`Lower CI`、`Upper CI`、`Minus error`、`Plus error`、`Reference`。
2. `Minus error` 用 `=Estimate - Lower CI`。
3. `Plus error` 用 `=Upper CI - Estimate`。
4. 插入带数据标记的折线图，`Group` 为分类、`Estimate` 为数值。
5. 删除折线本身，只留数据标记。
6. 添加纵向误差线，选自定义值：正误差填 `Plus error`，负误差填 `Minus error`。
7. 将 `Reference` 添加为第二个系列，改为虚线并去掉数据标记。
8. 设置数值轴：
   - HR、OR 或 RR 且所有值为正时使用对数刻度。
   - 设置合理的最小值与最大值，覆盖所有 CI 与 `1`。
   - 加上清晰的轴标题，如 `Hazard ratio (log scale)`。

## 输出标准

- 在对话中作答时给出可直接录入 Excel 的完整表格。
- 说明 Excel 没有原生森林图类型，实际做法是折线图或散点图加自定义误差线。
- 比值类指标参考线保持为 `1`，除非用户指定其他无效值。
- HR/OR/RR 的置信区间不用柱状图表示。
- 若有 CI 跨越 `1` 要指出；缺乏分组定义时，不过度解读临床含义。
