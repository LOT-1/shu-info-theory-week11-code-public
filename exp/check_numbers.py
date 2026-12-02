# -*- coding: utf-8 -*-
"""核对报告里引用的主要数字。

运行：python check_numbers.py
"""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))
A = json.load(open(os.path.join(HERE, "ais_stats.json"), encoding="utf-8"))

bad = []


def check(name, got, want, tol=0.001):
    ok = abs(got - want) <= tol
    print(("  ok   " if ok else "  FAIL ") + f"{name:26s} {got:8.4f} / {want:8.4f}")
    if not ok:
        bad.append(name)


print("== AIS 静态库 ==")
check("CSV 行数", A["records"], 6230, tol=0.5)
check("商船条数", A["commercial"], 3883, tol=0.5)
check("游艇帆船条数", A["recreational"], 1988, tol=0.5)
check("其他船型条数", A["other"], 250, tol=0.5)
check("类型缺失条数", A["unknown_type"], 109, tol=0.5)
check("已标类型条数", A["records"] - A["unknown_type"], 6121, tol=0.5)

print("== 海况 2 ==")
m2 = R["mi"]["2"]
for name, key, want in [
    ("H(Y)", "H_Y", 1.867),
    ("I(R;Y)", "I_RY", 0.896),
    ("I(V;Y)", "I_VY", 0.774),
    ("I(A;Y)", "I_AY", 0.712),
    ("I(RV;Y)", "I_RV_Y", 1.010),
    ("I(RVA;Y)", "I_RVA_Y", 1.277),
    ("I(A;Y|RV)", "I_AY_given_RV", 0.267),
    ("I(RVA;Z)", "I_RVA_Z", 0.262),
]:
    check(name, m2[key], want)

check("重复占比", m2["redund_total"] / m2["sum_single"] * 100, 46.4, tol=0.35)

print("== 海况 5 ==")
m5 = R["mi"]["5"]
for name, key, want in [
    ("I(R;Y)", "I_RY", 0.620),
    ("I(V;Y)", "I_VY", 0.285),
    ("I(A;Y)", "I_AY", 0.712),
    ("I(RVA;Y)", "I_RVA_Y", 1.057),
]:
    check(name, m5[key], want)

print("== 排序 ==")
ok2 = m2["I_RY"] > m2["I_VY"] > m2["I_AY"]
ok5 = m5["I_AY"] > m5["I_RY"] > m5["I_VY"]
print(("  ok   " if ok2 else "  FAIL ") + "海况 2：雷达 > 视觉 > AIS")
print(("  ok   " if ok5 else "  FAIL ") + "海况 5：AIS > 雷达 > 视觉")
if not ok2:
    bad.append("海况 2 排序")
if not ok5:
    bad.append("海况 5 排序")

print()
print("失败项：" + ("无" if not bad else "、".join(bad)))
