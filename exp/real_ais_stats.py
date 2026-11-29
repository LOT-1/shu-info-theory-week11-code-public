# -*- coding: utf-8 -*-
"""
真实 AIS 静态数据的统计标定
数据：The Piraeus AIS Dataset（University of Piraeus, Zenodo 6323416, CC BY-NC-SA 4.0）
文件：ais_static/unipi_ais_static.csv，6230 条船舶静态记录，字段 vessel_id / country / shiptype

输出：exp/ais_stats.json 与 figures/fig0_ais_types.png
"""

import csv
import json
import os
import collections
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = ["SimHei"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["savefig.dpi"] = 300

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "..", "data", "ais_static", "ais_static",
                   "unipi_ais_static.csv")
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)

GROUPS = [
    ("货船", lambda k: 70 <= k <= 79, "#4c78a8"),
    ("油船", lambda k: 80 <= k <= 89, "#f58518"),
    ("客船", lambda k: 60 <= k <= 69, "#54a24b"),
    ("渔船", lambda k: k == 30, "#b279a2"),
    ("拖船/作业船", lambda k: k in (31, 32, 52), "#9d755d"),
    ("游艇/帆船", lambda k: k in (36, 37), "#72b7b2"),
]


def main():
    with open(CSV, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    codes = collections.Counter()
    for r in rows:
        t = (r["shiptype"] or "").strip()
        codes["empty" if t == "" else int(float(t))] += 1

    tot = len(rows)
    counts = {}
    for name, test, _ in GROUPS:
        counts[name] = sum(v for k, v in codes.items()
                           if isinstance(k, int) and test(k))
    unknown = codes[0] + codes["empty"]
    other = tot - unknown - sum(counts.values())

    stats = {
        "source": "Piraeus AIS Dataset (Zenodo 6323416), ais_static.csv",
        "records": tot,
        "unknown_type": unknown,
        "unknown_ratio": unknown / tot,
        "type0": codes[0],
        "empty_field": codes["empty"],
        "groups": {k: v for k, v in counts.items()},
        "share": {k: v / tot for k, v in counts.items()},
        "other": other,
        "commercial": sum(counts[k] for k in
                          ["货船", "油船", "客船", "渔船", "拖船/作业船"]),
        "recreational": counts["游艇/帆船"],
    }
    typed = tot - unknown
    stats["share_typed"] = {k: v / typed for k, v in counts.items()}
    stats["recreational_share_typed"] = counts["游艇/帆船"] / typed
    stats["commercial_share_typed"] = stats["commercial"] / typed

    with open(os.path.join(HERE, "ais_stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    # 图：真实船型构成（商船 / 休闲艇 / 其他 三族着色，数值统一右对齐）
    labels = [g[0] for g in GROUPS] + ["其他", "类型未知"]
    vals = [counts[g[0]] / tot * 100 for g in GROUPS] + [other / tot * 100,
                                                         unknown / tot * 100]
    fam = ["#4c78a8"] * 5 + ["#72b7b2"] + ["#9e9e9e"] * 2
    fig, ax = plt.subplots(figsize=(6.2, 3.0))
    bars = ax.barh(labels, vals, color=fam, height=0.62)
    lab_x = max(vals) * 1.13
    for b, v in zip(bars, vals):
        ax.text(lab_x, b.get_y() + b.get_height() / 2, f"{v:.1f}%",
                va="center", ha="left", fontsize=8.5)
    for yy in (4.5, 5.5):
        ax.axhline(yy, ls=":", lw=0.9, color="0.55")
    ax.set_xlabel("占全部静态记录的比例 / %")
    ax.set_xlim(0, max(vals) * 1.30)
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=0.2, lw=0.6)
    ax.set_title(f"Piraeus AIS 静态库的真实船型构成（N={tot}）", fontsize=9.8)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig0_ais_types.png"))
    plt.close(fig)

    print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v)
                      for k, v in stats.items() if not isinstance(v, dict)},
                     ensure_ascii=False, indent=2))
    print("groups:", stats["groups"])
    print("typed:", typed, "recreational share:",
          round(stats["recreational_share_typed"], 4))


if __name__ == "__main__":
    main()
