# 第 11 周挑战 2：多源海上感知的信息价值度量

课程报告对应的代码与数据。仓库只放脚本、数据、结果与图，不含报告正文和个人信息。

## 目录

```
exp/
  real_ais_stats.py        # 真实 AIS 船型统计，输出 ais_stats.json 与 fig0
  sea_mi_exp.py            # 互信息、偏差、抽样对照、敏感性，输出 results.json 与 fig2–fig4
  check_paper_numbers.py   # 把报告里的数逐项回算，打印 ok / FAIL
  run_all.py               # 按顺序跑完上面三步
  results.json             # 模型结果
  ais_stats.json           # 真实船型统计
  figures/                 # 输出图
data/
  ais_static/ais_static/   # Piraeus AIS 静态库 CSV
requirements.txt
LICENSE
```

## 运行

需要 Python 3，安装依赖：

```
python -m pip install -r requirements.txt
```

在仓库根目录一键运行：

```
python exp/run_all.py
```

也可以分步：

```
python exp/real_ais_stats.py
python exp/sea_mi_exp.py
python exp/check_paper_numbers.py
```

本机（Windows 11，Python 3.13）实测约 17 秒；`check_paper_numbers.py` 最后输出“失败项：无”。随机种子固定在 `sea_mi_exp.py` 的 `SEED`，连跑两次结果一致。

## 数据来源

Piraeus AIS 静态库（University of Piraeus，Zenodo 记录 6323416，CC BY-NC-SA 4.0），覆盖希腊萨罗尼克湾。CSV 共 6,230 行，字段为 `vessel_id`、`country`、`shiptype`；本仓库只用 `shiptype` 做船型构成统计。

数据许可跟随原数据集：CC BY-NC-SA 4.0。代码使用 MIT 许可，见 `LICENSE`。
