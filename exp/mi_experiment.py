# -*- coding: utf-8 -*-
"""
用互信息比较雷达、视觉和 AIS 三路证据。

模型是设定的：类别 Y 分 4 类，风险标签 Z 由 Y 按概率给出；
雷达和视觉是连续量，按固定门限切成 4 档。各量先按模型算解析值，
再用抽样看小样本下的估计偏差。

运行：python mi_experiment.py
输出：figures/*.png、results.json
"""

import json
import os
import numpy as np
from scipy.stats import multivariate_normal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({
    "font.sans-serif": ["SimHei"],
    "axes.unicode_minus": False,
    "savefig.dpi": 300,
    "font.size": 9,
    "axes.titlesize": 9.5,
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 7.5,
})

SEED = 20261126
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- 真实数据标定
# 来源：Piraeus AIS Dataset（Zenodo 6323416）静态库，6230 条记录。
# 有类型字段的 6121 条中：商船（货/油/客/渔/拖）63.4%，游艇帆船 32.5%。
# 类型字段缺失（码 0 或空）109 条，占 1.75%。
# 因此"船舶"不是单一群体，下面按该比例把它拆成两成分混合。
W_COMM, W_SMALL = 0.634, 0.366

# ---------------------------------------------------------------- 模型参数
CLASSES = ["船舶", "浮标", "漂浮物", "杂波"]
PRIOR = np.array([0.42, 0.24, 0.22, 0.12])
K = len(CLASSES)

# 每类由若干成分组成：(权重, 雷达均值, 雷达固有起伏, 视觉均值, 视觉固有起伏)
COMPONENTS = [
    [(W_COMM, 11.0, 3.0, 2.40, 0.45),      # 商船
     (W_SMALL, 3.5, 2.4, 0.95, 0.38)],     # 小艇
    [(1.0, 1.0, 2.0, 0.85, 0.40)],         # 浮标
    [(1.0, -6.0, 2.2, -0.60, 0.45)],       # 漂浮物
    [(1.0, -14.0, 2.8, -2.00, 0.35)],      # 杂波
]
RCS_EDGES = np.array([-np.inf, -10.0, -4.0, 3.0, np.inf])
VIS_EDGES = np.array([-np.inf, -1.4, -0.05, 1.4, np.inf])

# AIS 报文证据：0 一致 / 1 有报文但与类别不符 / 2 无报文
AIS_COMM = np.array([0.90, 0.08, 0.02])   # 商船
AIS_SMALL = np.array([0.80, 0.10, 0.10])  # 小艇（Class B 静态报文常不发）
AIS_ROWS = [
    (W_COMM * AIS_COMM + W_SMALL * AIS_SMALL).tolist(),   # 船舶（两成分混合）
    [0.10, 0.45, 0.45],      # 浮标
    [0.01, 0.09, 0.90],      # 漂浮物
    [0.01, 0.03, 0.96],      # 杂波
]
AIS_P = np.array(AIS_ROWS)

RISK_P = np.array([                       # 低 / 中 / 高
    [0.10, 0.25, 0.65],
    [0.85, 0.13, 0.02],
    [0.10, 0.45, 0.45],
    [0.95, 0.05, 0.00],
])

SEA = [2, 5]
SEA_NOISE = {2: {"radar": 1.2, "vision": 0.35},
             5: {"radar": 4.2, "vision": 1.60}}
COMMON = {"radar_loading": 2.40, "vision_loading": 0.50}


# ---------------------------------------------------------------- 信息量
def H(p):
    p = np.asarray(p, float).ravel()
    p = p[p > 0]
    return float(-np.sum(p * np.log2(p)))


def mi(jxy):
    return H(jxy.sum(1)) + H(jxy.sum(0)) - H(jxy)


def finite(edges, mu, sd):
    e = np.array(edges, float)
    e[0] = mu - 9 * sd
    e[-1] = mu + 9 * sd
    return e


def bivar_table(mu, sd, load, ex, ey):
    cov = np.array([[sd[0] ** 2, load[0] * load[1]],
                    [load[0] * load[1], sd[1] ** 2]])
    ex_f = finite(ex, mu[0], np.sqrt(cov[0, 0]))
    ey_f = finite(ey, mu[1], np.sqrt(cov[1, 1]))
    pts = np.array([[x, y] for x in ex_f for y in ey_f])
    F = multivariate_normal(mean=mu, cov=cov).cdf(pts).reshape(5, 5)
    tab = F[1:, 1:] - F[:-1, 1:] - F[1:, :-1] + F[:-1, :-1]
    tab = np.clip(tab, 1e-14, None)
    return tab / tab.sum()


def channels(sea, comps=None, edges=None):
    comps = COMPONENTS if comps is None else comps
    ex, ey = (RCS_EDGES, VIS_EDGES) if edges is None else edges
    P_rv = np.zeros((K, 4, 4))
    for y, cs in enumerate(comps):
        for w, mur, sdr, muv, sdv in cs:
            var_r = sdr ** 2 + SEA_NOISE[sea]["radar"] ** 2 + COMMON["radar_loading"] ** 2
            var_v = sdv ** 2 + SEA_NOISE[sea]["vision"] ** 2 + COMMON["vision_loading"] ** 2
            P_rv[y] += w * bivar_table(
                np.array([mur, muv]),
                np.array([np.sqrt(var_r), np.sqrt(var_v)]),
                np.array([COMMON["radar_loading"], COMMON["vision_loading"]]),
                ex, ey)
        P_rv[y] /= P_rv[y].sum()
    return P_rv, P_rv.sum(2), P_rv.sum(1)


def mix_prior(table, prior):
    """按类别先验求和，把类别维消掉。"""
    out = np.zeros(table.shape[1:], dtype=float)
    for y in range(len(prior)):
        out += prior[y] * table[y]
    return out


def table(sea, comps=None, ais=None, edges=None):
    ais = AIS_P if ais is None else ais
    P_rv, P_r, P_v = channels(sea, comps, edges)
    t = {"sea": sea, "H_Y": H(PRIOR), "H_Z": H(PRIOR @ RISK_P)}

    t["I_RY"] = mi((P_r * PRIOR[:, None]).T)
    t["I_VY"] = mi((P_v * PRIOR[:, None]).T)
    t["I_AY"] = mi((ais * PRIOR[:, None]).T)

    t["I_YZ"] = mi((PRIOR[:, None] * RISK_P).T)

    # 把类别先验乘进去，得到两路/三路和风险标签的联合分布
    J_rz = np.zeros((4, 3))
    J_vz = np.zeros((4, 3))
    J_az = np.zeros((3, 3))
    J_rvz = np.zeros((16, 3))
    J_rvaz = np.zeros((48, 3))
    J_ar = np.zeros((3, 4, 4))
    J_av = np.zeros((3, 4, 4))
    for y in range(K):
        J_rz += P_r[y][:, None] * PRIOR[y] * RISK_P[y][None, :]
        J_vz += P_v[y][:, None] * PRIOR[y] * RISK_P[y][None, :]
        J_az += ais[y][:, None] * PRIOR[y] * RISK_P[y][None, :]
        J_rvz += P_rv[y].reshape(16, 1) * PRIOR[y] * RISK_P[y][None, :]
        block = P_rv[y][:, :, None] * ais[y][None, None, :]
        part = block.reshape(16, 3)
        J_rvaz += (part[:, :, None] * PRIOR[y]
                   * RISK_P[y][None, None, :]).reshape(48, 3)
        J_ar[:, :, y] += ais[y][:, None] * P_r[y][None, :] * PRIOR[y]
        J_av[:, :, y] += ais[y][:, None] * P_v[y][None, :] * PRIOR[y]

    t["I_RZ"] = mi(J_rz)
    t["I_VZ"] = mi(J_vz)
    t["I_AZ"] = mi(J_az)

    t["I_RV_Y"] = mi((P_rv * PRIOR[:, None, None]).reshape(K, 16).T)
    t["I_RV_Z"] = mi(J_rvz)
    t["I_RVA_Y"] = mi((P_rv[:, :, :, None] * ais[:, None, None, :]
                       * PRIOR[:, None, None, None]).reshape(K, 48).T)
    t["I_RVA_Z"] = mi(J_rvaz)

    # 增量信息（在某几路已知的条件下，这一路还能补多少）
    t["I_VY_given_R"] = t["I_RV_Y"] - t["I_RY"]
    t["I_RY_given_V"] = t["I_RV_Y"] - t["I_VY"]
    t["I_AY_given_RV"] = t["I_RVA_Y"] - t["I_RV_Y"]
    t["I_A_gain"] = t["I_RVA_Y"] - max(t["I_RY"], t["I_VY"], t["I_RV_Y"])

    # 只含雷达/AIS 或视觉/AIS 的联合信息，用于确定开机顺序
    t["I_AR_Y"] = mi(J_ar.reshape(12, 4).T)
    t["I_AV_Y"] = mi(J_av.reshape(12, 4).T)
    t["I_AY_given_R"] = t["I_AR_Y"] - t["I_RY"]
    t["I_RY_given_A"] = t["I_AR_Y"] - t["I_AY"]
    t["I_AY_given_V"] = t["I_AV_Y"] - t["I_VY"]
    t["I_VY_given_A"] = t["I_AV_Y"] - t["I_AY"]
    t["I_VY_given_RA"] = t["I_RVA_Y"] - t["I_AR_Y"]

    # 冗余与协同
    t["I_RV"] = mi(mix_prior(P_rv, PRIOR))
    t["I_RV_givenY"] = float(sum(PRIOR[y] * mi(P_rv[y]) for y in range(K)))
    t["inter"] = t["I_RV"] - t["I_RV_givenY"]      # 交互项，正值说明两路有重复
    t["sum_single"] = t["I_RY"] + t["I_VY"] + t["I_AY"]
    t["redund_total"] = t["sum_single"] - t["I_RVA_Y"]

    t["H_R"] = H(P_r.T @ PRIOR)
    t["H_V"] = H(P_v.T @ PRIOR)
    t["H_A"] = H(ais.T @ PRIOR)
    joint3 = mix_prior(P_rv[:, :, :, None] * ais[:, None, None, :], PRIOR).reshape(48)
    t["H_RVA"] = H(joint3)
    t["H_Y_given_RVA"] = t["H_Y"] - t["I_RVA_Y"]
    t["H_Y_given_RV"] = t["H_Y"] - t["I_RV_Y"]
    return t


# ---------------------------------------------------------------- 敏感性
def sweep_edges(sea):
    """门限整体平移，看各量变动多少"""
    out = {"radar": [], "vision": []}
    for dr in (-2.0, -1.0, 0.0, 1.0, 2.0):
        ex = RCS_EDGES.copy(); ex[1:-1] += dr
        t = table(sea, edges=(ex, VIS_EDGES))
        out["radar"].append(dict(d=dr, I_RY=t["I_RY"], I_RV_Y=t["I_RV_Y"],
                                 I_VY=t["I_VY"], I_A_gain=t["I_AY_given_RV"]))
    for dv in (-0.4, -0.2, 0.0, 0.2, 0.4):
        ey = VIS_EDGES.copy(); ey[1:-1] += dv
        t = table(sea, edges=(RCS_EDGES, ey))
        out["vision"].append(dict(d=dv, I_RY=t["I_RY"], I_RV_Y=t["I_RV_Y"],
                                  I_VY=t["I_VY"], I_A_gain=t["I_AY_given_RV"]))
    return out


def sweep_ais(sea):
    """小艇无报文比例上调，AIS 的单独信息与增量各降多少"""
    out = []
    for p in (0.10, 0.20, 0.30):
        small = np.array([0.90 - p, 0.10, p])
        rows = np.array([(W_COMM * np.array([0.90, 0.08, 0.02]) + W_SMALL * small).tolist(),
                         [0.10, 0.45, 0.45], [0.01, 0.09, 0.90], [0.01, 0.03, 0.96]])
        t = table(sea, ais=rows)
        out.append(dict(p=p, I_AY=t["I_AY"], I_A_gain=t["I_AY_given_RV"],
                        I_RVA_Y=t["I_RVA_Y"]))
    return out


# ---------------------------------------------------------------- 采样
def sample(sea, n, rng):
    y = rng.choice(K, size=n, p=PRIOR)
    mur = np.zeros(n); sdr = np.zeros(n)
    muv = np.zeros(n); sdv = np.zeros(n)
    for c in range(K):
        m = y == c
        comps = COMPONENTS[c]
        w = np.array([x[0] for x in comps])
        w = w / w.sum()
        pick = rng.choice(len(comps), size=int(m.sum()), p=w)
        mur[m] = np.array([x[1] for x in comps])[pick]
        sdr[m] = np.array([x[2] for x in comps])[pick]
        muv[m] = np.array([x[3] for x in comps])[pick]
        sdv[m] = np.array([x[4] for x in comps])[pick]
    vr = sdr ** 2 + SEA_NOISE[sea]["radar"] ** 2 + COMMON["radar_loading"] ** 2
    vv = sdv ** 2 + SEA_NOISE[sea]["vision"] ** 2 + COMMON["vision_loading"] ** 2
    u = rng.normal(0, 1, n)
    r = mur + COMMON["radar_loading"] * u + rng.normal(0, 1, n) * np.sqrt(
        np.maximum(vr - COMMON["radar_loading"] ** 2, 1e-6))
    v = muv + COMMON["vision_loading"] * u + rng.normal(0, 1, n) * np.sqrt(
        np.maximum(vv - COMMON["vision_loading"] ** 2, 1e-6))
    # 离散证据按类条件分布抽样
    cdf_a = np.cumsum(AIS_P, axis=1)[y]
    a = np.minimum((rng.random(n)[:, None] > cdf_a).sum(1), 2)
    cdf_z = np.cumsum(RISK_P, axis=1)[y]
    z = np.minimum((rng.random(n)[:, None] > cdf_z).sum(1), 2)
    return y, r, v, a, z


def quant(x, edges):
    return np.digitize(x, edges[1:-1])


# ---------------------------------------------------------------- 主流程
def main():
    rng = np.random.default_rng(SEED)
    res = {"mi": {}, "params": dict(
        COMPONENTS=COMPONENTS, AIS=AIS_P.tolist(), RISK=RISK_P.tolist(),
        SEA_NOISE={str(k): v for k, v in SEA_NOISE.items()},
        COMMON=COMMON, PRIOR=PRIOR.tolist())}

    res["mi"] = {s: table(s) for s in SEA}

    # 消融：把"船舶"当成单一商船群体（实验室常见做法），其余参数不变
    comps_m = [[(1.0, 11.0, 3.0, 2.40, 0.45)],
               COMPONENTS[1], COMPONENTS[2], COMPONENTS[3]]
    ais_m = np.array([AIS_COMM.tolist(), AIS_ROWS[1], AIS_ROWS[2], AIS_ROWS[3]])
    res["ablation"] = {s: table(s, comps_m, ais_m) for s in SEA}

    # 估计偏差：插入式估计 vs 解析真值。单独用一个随机流，结果不受其他实验影响
    rng_b = np.random.default_rng(SEED + 7)
    bias = []
    for n in (200, 500, 1000, 2000, 5000, 10000, 20000):
        reps = 600 if n <= 2000 else (300 if n <= 5000 else (120 if n <= 10000 else 50))
        e1, e2, e3 = [], [], []
        for _ in range(reps):
            y, r, v, a, _ = sample(2, n, rng_b)
            qr, qv = quant(r, RCS_EDGES), quant(v, VIS_EDGES)
            J1 = np.zeros((4, K)); np.add.at(J1, (qr, y), 1)
            j1 = J1 / n + 1e-12; j1 /= j1.sum()
            est1 = mi(j1.T)
            e1.append(est1)
            J2 = np.zeros((4, 4, K)); np.add.at(J2, (qr, qv, y), 1)
            j2 = J2 / n + 1e-12; j2 /= j2.sum()
            e2.append(mi(j2.reshape(-1, K)))
            J3 = np.zeros((4, 4, 3, K)); np.add.at(J3, (qr, qv, a, y), 1)
            j3 = J3 / n + 1e-12; j3 /= j3.sum()
            e3.append(mi(j3.reshape(-1, K)))
        bias.append(dict(n=n, est_R=float(np.mean(e1)),
                         est_RV=float(np.mean(e2)), est_RVA=float(np.mean(e3)),
                         true_R=res["mi"][2]["I_RY"],
                         true_RV=res["mi"][2]["I_RV_Y"],
                         true_RVA=res["mi"][2]["I_RVA_Y"],
                         bias_R=float(np.mean(e1) - res["mi"][2]["I_RY"]),
                         bias_RV=float(np.mean(e2) - res["mi"][2]["I_RV_Y"]),
                         bias_RVA=float(np.mean(e3) - res["mi"][2]["I_RVA_Y"])))
    res["bias"] = bias

    # 抽样对照：独立随机流取 1e6 个样本，插入式估计与解析值比一比
    rng_c = np.random.default_rng(SEED + 11)
    yc, rc, vc, ac, _ = sample(2, 1000000, rng_c)
    qrc, qvc = quant(rc, RCS_EDGES), quant(vc, VIS_EDGES)
    J2 = np.zeros((4, 4, K)); np.add.at(J2, (qrc, qvc, yc), 1)
    j2 = J2 / len(yc) + 1e-12; j2 /= j2.sum()
    est_rv = mi(j2.reshape(-1, K))
    J3 = np.zeros((4, 4, 3, K)); np.add.at(J3, (qrc, qvc, ac, yc), 1)
    j3 = J3 / len(yc) + 1e-12; j3 /= j3.sum()
    est_rva = mi(j3.reshape(-1, K))
    res["mc"] = dict(n=int(len(yc)),
                     est_RV=float(est_rv), true_RV=res["mi"][2]["I_RV_Y"],
                     est_RVA=float(est_rva), true_RVA=res["mi"][2]["I_RVA_Y"],
                     max_abs_diff=float(max(abs(est_rv - res["mi"][2]["I_RV_Y"]),
                                            abs(est_rva - res["mi"][2]["I_RVA_Y"]))))

    res["sweep"] = {s: sweep_edges(s) for s in SEA}
    res["ais_miss"] = {s: sweep_ais(s) for s in SEA}

    with open(os.path.join(HERE, "results.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)

    draw_mi(res)
    draw_redundancy(res)
    draw_bias(bias)

    for s in SEA:
        print(f"== 海况{s} ==")
        for k, val in res["mi"][s].items():
            if isinstance(val, dict):
                print(f"  {k}: " + ", ".join(f"{a}={b:.3f}" for a, b in val.items()))
            elif isinstance(val, (int, float)):
                print(f"  {k:20s} {val:8.4f}")
    print("== 消融（船舶只按商船建模）==")
    for s in SEA:
        a, b = res["ablation"][s], res["mi"][s]
        print(f"  海况{s}: I(R;Y) {a['I_RY']:.3f} vs {b['I_RY']:.3f}; "
              f"I(V;Y) {a['I_VY']:.3f} vs {b['I_VY']:.3f}; "
              f"I(A;Y) {a['I_AY']:.3f} vs {b['I_AY']:.3f}; "
              f"I(RVA;Y) {a['I_RVA_Y']:.3f} vs {b['I_RVA_Y']:.3f}; "
              f"I(A|RV) {a['I_AY_given_RV']:.3f} vs {b['I_AY_given_RV']:.3f}")
    print("== 偏差 ==")
    for r in bias:
        print(f"  n={r['n']:6d} b_R={r['bias_R']:+.4f} b_RV={r['bias_RV']:+.4f} "
              f"b_RVA={r['bias_RVA']:+.4f}")


# ---------------------------------------------------------------- 作图
def draw_mi(res):
    t2, t5 = res["mi"][2], res["mi"][5]
    fig, ax = plt.subplots(figsize=(4.6, 2.55))
    keys = [("I_RY", "雷达"), ("I_VY", "视觉"), ("I_AY", "AIS"),
            ("I_RV_Y", "雷达\n+视觉"), ("I_RVA_Y", "三路\n融合")]
    x = np.arange(len(keys)); w = 0.36
    style = [(t2, "#3f3f3f", "海况2", None), (t5, "#d9d9d9", "海况5", "////")]
    for j, (t, c, lab, h) in enumerate(style):
        v = [t[k] for k, _ in keys]
        ax.bar(x + (j - 0.5) * w, v, w, color=c, label=lab, hatch=h,
               edgecolor="black", linewidth=0.6)
        for xi, vi in zip(x + (j - 0.5) * w, v):
            ax.text(xi, vi + 0.035, f"{vi:.2f}", ha="center", fontsize=7.2,
                    color="black")
    ax.axhline(t2["H_Y"], ls=":", lw=1.0, color="0.3")
    ax.text(-0.55, t2["H_Y"] + 0.05, f"H(Y)={t2['H_Y']:.2f}", fontsize=7.5, color="0.25")
    ax.set_xticks(x); ax.set_xticklabels([n for _, n in keys], fontsize=8)
    ax.set_xlim(-0.62, len(keys) - 0.38)
    ax.set_ylabel("互信息 / bit"); ax.set_ylim(0, t2["H_Y"] + 0.28)
    ax.legend(frameon=True, framealpha=0.95, edgecolor="0.85", loc="upper right")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig2_mi.png"))
    plt.close(fig)


def draw_redundancy(res):
    t2, t5 = res["mi"][2], res["mi"][5]
    fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.9))
    ax = axes[0]
    lab = ["I(R;V)", "I(R;V|Y)", "I(R;V;Y)"]
    a = [t2["I_RV"], t2["I_RV_givenY"], t2["inter"]]
    b = [t5["I_RV"], t5["I_RV_givenY"], t5["inter"]]
    x = np.arange(3)
    ax.bar(x - 0.18, a, 0.34, color="#4c78a8", label="海况2")
    ax.bar(x + 0.18, b, 0.34, color="#f58518", label="海况5")
    for xi, vi in zip(x - 0.18, a):
        ax.text(xi, vi + 0.02, f"{vi:.2f}", ha="center", va="bottom" if vi >= 0 else "top",
                fontsize=7.5)
    for xi, vi in zip(x + 0.18, b):
        ax.text(xi, vi - 0.02 if vi < 0 else vi + 0.02, f"{vi:.2f}", ha="center",
                va="bottom" if vi >= 0 else "top", fontsize=7.5)
    ax.axhline(0, color="0.3", lw=0.8)
    ax.set_ylim(min(0.0, min(a + b)) - 0.02, max(a + b) * 1.18)
    ax.set_xticks(x); ax.set_xticklabels(lab, fontsize=9)
    ax.set_ylabel("bit"); ax.set_title("(a) 两连续通道的冗余构成", fontsize=9.5)
    ax.legend(frameon=False, fontsize=8); ax.grid(axis="y", alpha=0.2, lw=0.6)

    ax = axes[1]
    lab = ["三者之和", "融合互信息", "冗余总量"]
    a = [t2["sum_single"], t2["I_RVA_Y"], t2["redund_total"]]
    b = [t5["sum_single"], t5["I_RVA_Y"], t5["redund_total"]]
    x = np.arange(3)
    ax.bar(x - 0.18, a, 0.34, color="#4c78a8", label="海况2")
    ax.bar(x + 0.18, b, 0.34, color="#f58518", label="海况5")
    for xi, vi in zip(x - 0.18, a):
        ax.text(xi, vi + 0.03, f"{vi:.2f}", ha="center", fontsize=7.5)
    for xi, vi in zip(x + 0.18, b):
        ax.text(xi, vi + 0.03, f"{vi:.2f}", ha="center", fontsize=7.5)
    ax.set_xticks(x); ax.set_xticklabels(lab, fontsize=8.6)
    ax.set_ylabel("bit"); ax.set_title("(b) 单源信息之和与融合信息", fontsize=9.5)
    ax.legend(frameon=False, fontsize=8); ax.grid(axis="y", alpha=0.2, lw=0.6)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig3_redundancy.png"))
    plt.close(fig)


def draw_bias(bias):
    fig, ax = plt.subplots(figsize=(4.6, 2.9))
    n = np.array([r["n"] for r in bias])
    ax.plot(n, [r["bias_R"] for r in bias], "o-", ms=4.5, lw=1.3,
            label="I(R;Y)")
    ax.plot(n, [r["bias_RV"] for r in bias], "s-", ms=4.5, lw=1.3,
            label="I(R,V;Y)")
    ax.plot(n, [r["bias_RVA"] for r in bias], "^-", ms=4.5, lw=1.3,
            label="I(R,V,A;Y)")
    ax.set_xscale("log")
    ax.axhline(0, color="0.3", lw=0.8)
    ax.set_xlabel("样本量 N"); ax.set_ylabel("估计偏差 / bit")
    ax.legend(frameon=False, loc="upper right", fontsize=7.0)
    ax.grid(alpha=0.25, lw=0.6)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig4_bias.png"))
    plt.close(fig)


if __name__ == "__main__":
    main()


