# 脚本用法（create_forest_plot_workbook.py）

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
