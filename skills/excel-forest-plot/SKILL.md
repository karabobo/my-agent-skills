---
name: excel-forest-plot
description: "根据 HR、OR、RR 等点估计与 95% CI 生成可编辑的 Excel 森林图（.xlsx）或分步制图说明，含自定义误差线与参考线. / Create Excel-ready forest plot workbooks (.xlsx) and step-by-step Excel instructions from HR, OR, RR and 95% CI data, with custom error bars and a reference line."
whenToUse: "用户提供 HR、OR、RR 等点估计与置信区间数据，要求制作 Excel 森林图（.xlsx 工作簿）或给出 Excel 森林图分步作图步骤时使用。 / Use when building an Excel (.xlsx) forest plot workbook or step-by-step Excel error-bar chart instructions from point estimates and CIs."
---

# Excel Forest Plot / Excel 森林图制作

## 中文摘要

将点估计（HR、OR、RR 等）与置信区间转化为可维护的原生 Excel 森林图工作簿（`.xlsx`）或分步手工操作说明。默认采用分类轴 + 自定义误差线 + `Reference = 1` 参考线，脚本 `scripts/create_forest_plot_workbook.py` 依赖 `xlsxwriter`。

## English

### Overview

Help the user turn point estimates and confidence intervals into an Excel forest plot. Default to a vertical Excel chart because it is easiest to maintain with native Excel category axes and custom vertical error bars.

### Workflow

1. Extract one row per comparison:
   - `label`
   - `estimate` such as HR, OR, or RR
   - `lower` confidence limit
   - `upper` confidence limit

2. Validate the values before plotting:
   - Require `lower <= estimate <= upper`.
   - Require positive values if using a log-scale axis.
   - Preserve the user's original labels when provided; otherwise use `Group 1`, `Group 2`, etc.

3. Add Excel helper columns:
   - `Minus error = Estimate - Lower CI`
   - `Plus error = Upper CI - Estimate`
   - `Reference = 1`

4. For an `.xlsx` deliverable, run `scripts/create_forest_plot_workbook.py`.

5. For instructions-only answers, give the user the completed data table plus concise Excel steps for adding custom error bars and the reference line.

### Setup & Script Usage

`scripts/create_forest_plot_workbook.py` requires Python 3 and `xlsxwriter` (`python3 -m pip install xlsxwriter`).

Use the bundled script when the user wants a file, template, or repeatable output:

```bash
cd <excel-forest-plot-skill-directory>
python3 scripts/create_forest_plot_workbook.py \
  --output forest_plot.xlsx \
  --data "Group 1,0.80,0.66,0.97;Group 2,0.76,0.64,0.91"
```

CSV input is also supported:

```bash
cd <excel-forest-plot-skill-directory>
python3 scripts/create_forest_plot_workbook.py \
  --input-csv input.csv \
  --output forest_plot.xlsx
```

Accepted CSV column names:

- Label: `label`, `group`, `name`, or `study`
- Estimate: `estimate`, `hr`, `or`, `rr`, or `value`
- Lower CI: `lower`, `low`, `lcl`, or `ci_low`
- Upper CI: `upper`, `high`, `ucl`, or `ci_high`

### Manual Excel Steps

Use this structure when explaining how to create the chart in Excel:

1. Enter columns: `Group`, `Estimate`, `Lower CI`, `Upper CI`, `Minus error`, `Plus error`, `Reference`.
2. Calculate `Minus error` as `=Estimate - Lower CI`.
3. Calculate `Plus error` as `=Upper CI - Estimate`.
4. Insert a line chart with markers using `Group` as categories and `Estimate` as values.
5. Remove the estimate line so only markers remain.
6. Add vertical error bars, choose custom values, set positive values to `Plus error`, and negative values to `Minus error`.
7. Add `Reference` as a second series, format it as a dashed line, and remove its markers.
8. Format the value axis:
   - Use log scale for HR, OR, or RR when all values are positive.
   - Set a sensible minimum and maximum that include every CI and `1`.
   - Add a clear axis title such as `Hazard ratio (log scale)`.

### Output Standards

- Show the exact Excel-ready table when answering in chat.
- State that Excel does not have a native forest plot chart type; the practical method is a line or scatter chart plus custom error bars.
- Keep the reference line at `1` for ratio measures unless the user specifies another null value.
- Do not use bars for HR/OR/RR confidence intervals.
- Mention when a CI crosses `1`; otherwise avoid over-interpreting clinical meaning without group definitions.
