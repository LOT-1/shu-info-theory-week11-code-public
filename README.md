# 第 11 周挑战 2：多源海上感知的信息价值度量

课程报告用到的代码、数据和结果图。

## 文件

```
exp/
  ais_stats.py          # 统计 AIS 静态库里的船型构成
  mi_experiment.py      # 算互信息、样本偏差和敏感性
  check_numbers.py      # 核对报告里引用的主要数字
  run_all.py            # 按顺序跑完上面三步
  results.json          # mi_experiment.py 的输出
  ais_stats.json        # ais_stats.py 的输出
  figures/              # 脚本输出的图
data/
  ais_static/ais_static/unipi_ais_static.csv
requirements.txt
LICENSE
```

`figures/fig2_mi_compact.png` 是报告里实际用的图；`fig2_mi.png` 是带数值标签的完整版，方便核对。

## 运行

需要 Python 3，安装依赖：

```
python -m pip install -r requirements.txt
```

在仓库根目录运行：

```
python exp/run_all.py
```

也可以分开跑：

```
python exp/ais_stats.py
python exp/mi_experiment.py
python exp/check_numbers.py
```

跑完会覆盖 `exp/results.json`、`exp/ais_stats.json` 和 `exp/figures/` 里由脚本生成的图。随机种子写在 `mi_experiment.py` 顶部，改种子会得到略有差别的抽样结果。

## 数据说明

数据是 Piraeus AIS 静态库（University of Piraeus，Zenodo 6323416，CC BY-NC-SA 4.0），覆盖希腊萨罗尼克湾。字段为 `vessel_id`、`country`、`shiptype`，这里只用 `shiptype`。

数据集自带的 README 写的是 3,743 条，但 CSV 实际有 6,230 行；报告按 CSV 实际行数统计，并在 5.1 节记下了这个差异。

数据许可跟随原数据集：CC BY-NC-SA 4.0。代码使用 MIT 许可，见 `LICENSE`。
