# -*- coding: utf-8 -*-
"""论文数值自检：把正文与表格里的数按四舍五入回算一遍。

运行：python check_paper_numbers.py
"""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))
A = json.load(open(os.path.join(HERE, "ais_stats.json"), encoding="utf-8"))

bad = []


def chk(tag, got, want, tol=0.0006):
    ok = abs(got - want) <= tol
    print(("  ok   " if ok else "  FAIL ") + f"{tag:34s} 算 {got:8.4f}  写 {want:8.4f}")
    if not ok:
        bad.append(tag)


def pct(tag, num, den, want, tol=0.35):
    got = num / den * 100
    ok = abs(got - want) <= tol
    print(("  ok   " if ok else "  FAIL ") + f"{tag:34s} 算 {got:7.2f}% 写 {want:7.2f}%")
    if not ok:
        bad.append(tag)


print("== 2.1 真实船型构成 ==")
chk("记录数", A["records"], 6230, tol=0.5)
chk("商船条数", A["commercial"], 3883, tol=0.5)
pct("商船占比", A["commercial"], A["records"], 62.3)
pct("游艇帆船占比", A["recreational"], A["records"], 31.9)
pct("游艇加其他占比", A["recreational"] + A["other"], A["records"], 35.9)
pct("类型缺失占比", A["unknown_type"], A["records"], 1.7)
typed = A["records"] - A["unknown_type"]
chk("已标类型条数", typed, 6121, tol=0.5)
pct("商船占已标类型", A["commercial"], typed, 63.4)
pct("小艇加其他占已标类型", A["recreational"] + A["other"], typed, 36.6)

print("== 模型参数（2.2 节）==")
P = R["params"]
for i, w in enumerate([0.42, 0.24, 0.22, 0.12]):
    chk(f"先验 {i+1}", P["PRIOR"][i], w)
chk("共因 雷达 dB", P["COMMON"]["radar_loading"], 2.4)
chk("共因 视觉", P["COMMON"]["vision_loading"], 0.50)
for sea in ("2", "5"):
    chk(f"海况 {sea} 雷达噪声", P["SEA_NOISE"][sea]["radar"], 1.2 if sea == "2" else 4.2)
    chk(f"海况 {sea} 视觉噪声", P["SEA_NOISE"][sea]["vision"], 0.35 if sea == "2" else 1.60)

print("== 表 1：AIS 输出与风险标签 ==")
wc, ws = R["params"]["COMPONENTS"][0][0][0], R["params"]["COMPONENTS"][0][1][0]
chk("船舶·一致", wc * 0.90 + ws * 0.80, 0.863)
chk("船舶·不符", wc * 0.08 + ws * 0.10, 0.087)
chk("船舶·无报文", wc * 0.02 + ws * 0.10, 0.049)

print("== 海况 2：表 2 与正文 ==")
m2 = R["mi"]["2"]
for k, w in [("H_Y", 1.867), ("I_RY", 0.896), ("I_VY", 0.774), ("I_AY", 0.712),
             ("I_RV_Y", 1.010), ("I_RVA_Y", 1.277), ("I_RZ", 0.135), ("I_VZ", 0.103),
             ("I_AZ", 0.142), ("I_RV_Z", 0.169), ("I_RVA_Z", 0.262), ("I_YZ", 0.534),
             ("I_AY_given_RV", 0.267), ("I_AY_given_R", 0.293), ("I_VY_given_R", 0.114),
             ("I_VY_given_RA", 0.088), ("I_RY_given_V", 0.236),
             ("I_RV", 0.786), ("I_RV_givenY", 0.127), ("sum_single", 2.382),
             ("redund_total", 1.105), ("H_Y_given_RV", 0.857), ("H_Y_given_RVA", 0.591)]:
    chk(k, m2[k], w)
chk("两路相关中由类别带来的部分", m2["inter"], 0.660)

print("== 海况 5：表 3 ==")
m5 = R["mi"]["5"]
for k, w in [("I_RY", 0.620), ("I_VY", 0.285), ("I_AY", 0.712), ("I_RV_Y", 0.691),
             ("I_RVA_Y", 1.057), ("I_AY_given_RV", 0.366), ("I_RY_given_A", 0.298),
             ("I_VY_given_A", 0.127), ("I_VY_given_RA", 0.047),
             ("H_Y_given_RVA", 0.811), ("I_RVA_Z", 0.184)]:
    chk(k, m5[k], w)

print("== 比率 ==")
pct("覆盖率 雷达", m2["I_RY"], m2["H_Y"], 48.0)
pct("覆盖率 视觉", m2["I_VY"], m2["H_Y"], 41.4)
pct("覆盖率 AIS", m2["I_AY"], m2["H_Y"], 38.1)
pct("重复占比", m2["redund_total"], m2["sum_single"], 46.4)
pct("AIS 增量占自身", m2["I_AY_given_RV"], m2["I_AY"], 37.5)
pct("两路相对最好单路", m2["I_RV_Y"] - m2["I_RY"], m2["I_RY"], 12.7)
pct("AIS 增量相对两路", m2["I_AY_given_RV"], m2["I_RV_Y"], 26.4)
pct("视觉海况下降", m2["I_VY"] - m5["I_VY"], m2["I_VY"], 63.2)
pct("雷达海况下降", m2["I_RY"] - m5["I_RY"], m2["I_RY"], 30.8)
pct("两路海况下降", m2["I_RV_Y"] - m5["I_RV_Y"], m2["I_RV_Y"], 31.6)
pct("三路海况下降", m2["I_RVA_Y"] - m5["I_RVA_Y"], m2["I_RVA_Y"], 17.2)
pct("剩余熵随海况上升", m5["H_Y_given_RVA"] - m2["H_Y_given_RVA"], m2["H_Y_given_RVA"], 37.2)
pct("三路对风险下降", m2["I_RVA_Z"] - m5["I_RVA_Z"], m2["I_RVA_Z"], 29.6)
pct("增量随海况上升", m5["I_AY_given_RV"] - m2["I_AY_given_RV"], m2["I_AY_given_RV"], 37.1)
pct("雷达传风险衰减", m2["I_RY"] - m2["I_RZ"], m2["I_RY"], 84.9)
pct("小艇占全部目标", 0.42 * 0.366, 1.0, 15.4)
pct("N=200 三路相对误差", R["bias"][0]["bias_RVA"], m2["I_RVA_Y"], 9.2, tol=0.15)

print("== 消融（第 4 节）==")
ab2 = R["ablation"]["2"]
pct("雷达单峰偏高 20.2", ab2["I_RY"] - m2["I_RY"], m2["I_RY"], 20.2)
pct("视觉单峰偏高 26.9", ab2["I_VY"] - m2["I_VY"], m2["I_VY"], 26.9)
pct("AIS 增量被压低 38.1", m2["I_AY_given_RV"] - ab2["I_AY_given_RV"], m2["I_AY_given_RV"], 38.1)

print("== 偏差（正文数字）==")
for i, want in [(0, [0.017, 0.059, 0.117]), (2, [0.006, 0.017, 0.037]),
                (4, [0.000, 0.004, 0.011]), (6, [-0.001, -0.000, 0.002])]:
    row = R["bias"][i]
    chk(f"N={row['n']:>5} R", row["bias_R"], want[0])
    chk(f"N={row['n']:>5} RV", row["bias_RV"], want[1])
    chk(f"N={row['n']:>5} RVA", row["bias_RVA"], want[2])
chk("名义 9/(2Nln2) N=200", R["bias"][0]["theory_R"], 0.0325)
chk("单路实测 N=200", R["bias"][0]["bias_R"], 0.017)

print("== 敏感性 ==")
sw = R["sweep"]["2"]
chk("雷达门限 -2 dB", sw["radar"][0]["I_RY"], 0.846)
chk("雷达门限 +2 dB", sw["radar"][4]["I_RY"], 0.911)
am = R["ais_miss"]["2"]
chk("小艇无报文 30% 时 I(A;Y)", am[2]["I_AY"], 0.601)
chk("小艇无报文 30% 时增量", am[2]["I_A_gain"], 0.221)
pct("I(A;Y) 降幅 15.5", m2["I_AY"] - am[2]["I_AY"], m2["I_AY"], 15.5)
pct("增量降幅 17.0", m2["I_AY_given_RV"] - am[2]["I_A_gain"], m2["I_AY_given_RV"], 17.0)

print("== 正文里的减法 ==")
chk("I(RV)-I(R)", m2["I_RV_Y"] - m2["I_RY"], 0.114)
chk("I(RVA)-I(RV)", m2["I_RVA_Y"] - m2["I_RV_Y"], 0.267)
chk("I(RV)-I(RV|Y)", m2["I_RV"] - m2["I_RV_givenY"], 0.660)
chk("AIS 已含于两路", m2["I_AY"] - m2["I_AY_given_RV"], 0.445)
chk("冗余分解合计", (m2["I_RV"] - m2["I_RV_givenY"]) + (m2["I_AY"] - m2["I_AY_given_RV"]), 1.105)
chk("H(Y) 离 log4 上界的距离", 2.0 - m2["H_Y"], 0.133)

print("== 抽样核对 ==")
mc = R["mc"]
ok_mc = mc["max_abs_diff"] < 0.001
print(("  ok   " if ok_mc else "  FAIL ") +
      f"1e6 样本与解析值最大差 {mc['max_abs_diff']:.4f} < 0.001")
if not ok_mc:
    bad.append("抽样核对")

print("== 排序 ==")


def order(tag, vals):
    ok = all(vals[i] > vals[i + 1] for i in range(len(vals) - 1))
    print(("  ok   " if ok else "  FAIL ") + tag)
    if not ok:
        bad.append(tag)


order("海况 2：雷达 > 视觉 > AIS", [m2["I_RY"], m2["I_VY"], m2["I_AY"]])
order("海况 5：AIS > 雷达 > 视觉", [m5["I_AY"], m5["I_RY"], m5["I_VY"]])

print("== 门限平移幅度（正文称 6% 以内）==")
mx = max(abs(e[k] - m2[k]) / m2[k]
         for t in ("radar", "vision") for e in sw[t]
         for k in ("I_RY", "I_VY", "I_RV_Y", "I_A_gain"))
print("  ok   " if mx < 0.06 else "  FAIL ", end="")
print("最大相对变化 %.2f%%" % (mx * 100))
if mx >= 0.06:
    bad.append("门限平移幅度")

print()
print("失败项：" + ("无" if not bad else "、".join(bad)))
