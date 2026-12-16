#!/usr/bin/env python3
"""
analyze.py - Phan tich du lieu va ve do thi cho bao cao.
  Mang A (Nguyen Ba Quan):  fig1 throughput-size, fig2 mat goi, fig3 RSSI-throughput,
                            fig9 TX power, mo hinh ly thuyet 802.11 (ham theory_*)
  Mang B (Tran Anh Minh):   fig4 do tre TB, fig5 CDF, fig6 modem-sleep, fig7 Nagle,
                            fig8 R-UDP theo RSSI, bang de xuat

Cai dat:  pip install pandas numpy matplotlib scipy
Chay:     python analyze.py --data data --out figs [--rphy 65]
Ket qua:  figs/*.png (300 dpi, dua thang vao bao cao) + figs/summary.md (bang so lieu)
"""
import argparse
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

# Mau co dinh theo GIAO THUC (khong doi giua cac hinh)
COL = {"TCP": "#257de0", "UDP": "#f47230", "RUDP": "#00b894",
       "UDP (giới hạn)": "#00b894", "TCP2": "#257de0", "TCPNAGLE": "#f47230"}
LBL = {"TCP": "TCP", "UDP": "UDP", "RUDP": "R-UDP"}
THEORY = "#666666"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6,
                     "axes.edgecolor": "#999999", "legend.frameon": False,
                     "figure.dpi": 110, "savefig.dpi": 300, "lines.linewidth": 2})

# =============================================================================
#  MO HINH LY THUYET 802.11n (2.4 GHz, HT20, 1 luong, khong ghep khung A-MPDU)
#  Tham khao: IEEE 802.11-2020; Bianchi (2000); Jun, Peddabachagari, Sichitiu (2003)
# =============================================================================
SLOT, SIFS = 9.0, 10.0                 # us (short slot, 2.4 GHz OFDM)
DIFS = SIFS + 2 * SLOT                 # 28 us
CW_MIN = 15
BACKOFF = CW_MIN / 2 * SLOT            # 67.5 us trung binh
T_PRE_HT = 36.0                        # L-STF+L-LTF+L-SIG+HT-SIG+HT-STF+HT-LTF (us)
T_PRE_LEG = 20.0                       # preamble OFDM legacy (us)
SIG_EXT = 6.0                          # signal extension 2.4 GHz (us)
MAC_OVH = 26 + 8 + 4                   # MAC QoS header + LLC/SNAP + FCS (byte)
IP_H, UDP_H, TCP_H = 20, 8, 20
ACK_RATE = 24.0                        # Mbps, toc do co ban cho khung ACK

# Do nhay thu ESP32 theo MCS (HT20, GI 800 ns).
# ESP32 Datasheet (Espressif), Table "Wi-Fi Radio Characteristics" chi cho 2 diem:
#   HT20 MCS0 = -93 dBm, HT20 MCS7 = -73 dBm (dien hinh).
# MCS1..MCS6: NOI SUY theo do chenh giua cac MCS trong bang do nhay toi thieu
# cua chuan 802.11n (-82/-79/-77/-74/-70/-66/-65/-64 dBm), co dan cho khop 2 dau mut.
# -> ghi ro trong bao cao: "MCS1-6 la gia tri noi suy".
MCS_TABLE = [  # (nguong RSSI dBm, toc do PHY Mbps, ten)
    (-73, 65.0, "MCS7"), (-75, 58.5, "MCS6"), (-77, 52.0, "MCS5"), (-81, 39.0, "MCS4"),
    (-85, 26.0, "MCS3"), (-88, 19.5, "MCS2"), (-90, 13.0, "MCS1"), (-93, 6.5, "MCS0")]


def t_ppdu_ht(nbytes, rphy):
    """Thoi gian phat 1 khung du lieu HT (us)."""
    ndbps = rphy * 4.0                               # bit / ky hieu OFDM 4 us
    nsym = math.ceil((16 + 8 * nbytes + 6) / ndbps)  # SERVICE + PSDU + tail
    return T_PRE_HT + 4.0 * nsym + SIG_EXT


def t_ack():
    nsym = math.ceil((16 + 8 * 14 + 6) / (ACK_RATE * 4))
    return T_PRE_LEG + 4.0 * nsym + SIG_EXT


def t_exchange(ip_payload_bytes, rphy):
    """1 lan trao doi DCF: DIFS + backoff + DATA + SIFS + ACK (us)."""
    return DIFS + BACKOFF + t_ppdu_ht(ip_payload_bytes + IP_H + MAC_OVH, rphy) + SIFS + t_ack()


def theory_udp_mbps(L, rphy=65.0, hops=2):
    """Neu rphy = 0 (mat ket noi) tra ve 0.
    Throughput UDP ly thuyet (Mbps). hops=2 vi goi di ESP32 -> AP -> ESP32
    tren CUNG mot kenh: moi goi chiem kenh 2 lan."""
    if rphy <= 0:
        return 0.0
    return 8 * L / (hops * t_exchange(L + UDP_H, rphy))


def theory_tcp_mbps(L, rphy=65.0, hops=2, ack_every=2):
    """Throughput TCP ly thuyet: moi 'ack_every' segment co 1 TCP ACK (delayed ACK),
    ACK cung phai di 2 chang."""
    L = min(L, 1460)
    t = hops * t_exchange(L + TCP_H, rphy) + hops * t_exchange(TCP_H, rphy) / ack_every
    return 8 * L / t


def rphy_from_rssi(rssi, margin_db=3):
    for thr, r, _ in MCS_TABLE:
        if rssi >= thr + margin_db:
            return r
    return MCS_TABLE[-1][1] if rssi >= MCS_TABLE[-1][0] else 0.0


# =============================================================================
#  Tien ich thong ke
# =============================================================================
def ci95(x):
    x = np.asarray(pd.Series(x).dropna(), float)
    if len(x) == 0:
        return np.nan, np.nan
    if len(x) == 1:
        return x[0], 0.0
    return x.mean(), stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / math.sqrt(len(x))


def proto_mode(r):
    if r["proto"] == "UDP":
        return "UDP" if r["rate_kbps"] == 0 else "UDP (giới hạn)"
    return r["proto"]


DEMO = False   # True khi thu muc data co file DEMO_DATA (du lieu gia de thu code)


def save(fig, out, name, made):
    if DEMO:
        fig.text(0.5, 0.5, "DỮ LIỆU GIẢ – CHỈ ĐỂ THỬ CODE", ha="center", va="center", fontsize=20,
                 color="#ec4647", alpha=0.25, rotation=20, transform=fig.transFigure)
    fig.tight_layout()
    fig.savefig(os.path.join(out, name), bbox_inches="tight")
    plt.close(fig)
    made.append(name)


def load(data):
    def rd(n):
        p = os.path.join(data, n)
        return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()
    thr, lat, ls = rd("thr.csv"), rd("lat_summary.csv"), rd("lat_samples.csv")
    if len(thr):
        thr["mode"] = thr.apply(proto_mode, axis=1)
        thr["thr_mbps"] = thr["thr_kbps"] / 1000
        thr["rssi_min"] = thr[["rssi_c", "rssi_s"]].min(axis=1)   # chang yeu hon = nut co chai
    return thr, lat, ls


# =============================================================================
#  MANG A - Nguyen Ba Quan
# =============================================================================
def fig_thr_size(thr, out, made, rphy, md):
    d = thr[thr["exp"] == "E1"]
    if d.empty:
        return
    fig, ax = plt.subplots(figsize=(6.4, 4))
    md.append("\n## E1 - Throughput theo kich thuoc goi (Mbps, TB +- CI95)\n")
    md.append("| size | " + " | ".join(sorted(d["mode"].unique())) + " |\n|---|" +
              "---|" * d["mode"].nunique() + "\n")
    table = {}
    for mode, g in d.groupby("mode"):
        s = g.groupby("size")["thr_mbps"].apply(ci95)
        x = s.index.values
        m = np.array([v[0] for v in s]); e = np.array([v[1] for v in s])
        ax.errorbar(x, m, yerr=e, marker="o", ms=6, capsize=3, color=COL[mode], label=mode)
        table[mode] = dict(zip(x, zip(m, e)))
    for size in sorted(d["size"].unique()):
        md.append(f"| {size} | " + " | ".join(
            f"{table[k][size][0]:.2f} ± {table[k][size][1]:.2f}" if size in table[k] else ""
            for k in sorted(table)) + " |\n")
    xs = np.linspace(100, 1472, 60)
    ax.plot(xs, [theory_udp_mbps(L, rphy) for L in xs], "--", color=THEORY, lw=1.5,
            label=f"Lý thuyết UDP, 2 chặng, {rphy:g} Mbps")
    ax.plot(xs, [theory_tcp_mbps(L, rphy) for L in xs], ":", color=THEORY, lw=1.5,
            label="Lý thuyết TCP, 2 chặng")
    ax.set_xlabel("Kích thước gói / lần ghi (byte)")
    ax.set_ylabel("Throughput (Mbps)")
    ax.set_title("Throughput TCP và UDP theo kích thước gói")
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=8)
    save(fig, out, "fig1_throughput_vs_size.png", made)

    # Hieu suat eta = do / ly thuyet
    md.append("\n### Hieu suat eta = do / ly thuyet (E1)\n| size | TCP | UDP |\n|---|---|---|\n")
    for size in sorted(d["size"].unique()):
        row = []
        for mode, f in [("TCP", theory_tcp_mbps), ("UDP", theory_udp_mbps)]:
            v = table.get(mode, {}).get(size)
            row.append(f"{v[0] / f(size, rphy):.2f}" if v else "")
        md.append(f"| {size} | {row[0]} | {row[1]} |\n")


def fig_loss_size(thr, out, made, md):
    d = thr[(thr["exp"] == "E1") & (thr["proto"] == "UDP")]
    if d.empty:
        return
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=False)
    md.append("\n## E1 - Mat goi UDP (%)\n| size | che do | thieu tai Server sau khi gui thanh cong | gui bi tu choi tai Client |\n|---|---|---|---|\n")
    for ax, (mode, title) in zip(axes, [("UDP", "UDP bão hòa (gửi nhanh nhất)"),
                                        ("UDP (giới hạn)", "UDP giới hạn tốc độ")]):
        g = d[d["mode"] == mode]
        if g.empty:
            ax.set_visible(False); continue
        sizes = sorted(g["size"].unique()); x = np.arange(len(sizes)); w = 0.38
        ch = [ci95(g[g["size"] == s]["loss_pct"]) for s in sizes]
        src = [ci95(g[g["size"] == s]["src_fail_pct"]) for s in sizes]
        clip = lambda cs: [[min(c[1], c[0]) for c in cs], [min(c[1], 100 - c[0]) for c in cs]]
        ax.bar(x - w / 2 - 0.01, [c[0] for c in ch], w, yerr=clip(ch), capsize=2,
               color="#257de0", label="Thiếu tại Server (sau khi Client gửi thành công)")
        ax.bar(x + w / 2 + 0.01, [c[0] for c in src], w, yerr=clip(src), capsize=2,
               color="#f47230", label="Gửi bị từ chối tại Client (bộ đệm đầy)")
        ax.set_xticks(x, sizes); ax.set_xlabel("Kích thước gói (byte)"); ax.set_title(title, fontsize=10)
        ax.set_ylabel("Tỉ lệ (%)"); ax.set_ylim(0, 100)
        for s, c, r in zip(sizes, ch, src):
            md.append(f"| {s} | {mode} | {c[0]:.2f} | {r[0]:.2f} |\n")
    h, lb = axes[0].get_legend_handles_labels()
    fig.legend(h, lb, loc="lower center", ncol=2, fontsize=8, frameon=False, bbox_to_anchor=(0.5, -0.06))
    save(fig, out, "fig2_loss_vs_size.png", made)


def fig_thr_rssi(thr, out, made, md):
    d = thr[thr["exp"] == "E2"]
    if d.empty:
        return
    fig, ax = plt.subplots(figsize=(6.4, 4))
    for mode in ["TCP", "UDP"]:
        g = d[(d["mode"] == mode) & (d["size"] == d["size"].max())]
        if g.empty:
            continue
        ax.scatter(g["rssi_min"], g["thr_mbps"], s=28, alpha=0.45, color=COL[mode], edgecolor="white", lw=0.5)
        m = g.groupby("location").agg(r=("rssi_min", "mean"), t=("thr_mbps", "mean")).sort_values("r")
        ax.plot(m["r"], m["t"], marker="o", ms=7, color=COL[mode], label=f"{mode} (TB mỗi vị trí)")
    rs = np.arange(-92, -30, 0.5)
    ax.plot(rs, [theory_udp_mbps(1472, rphy_from_rssi(r)) for r in rs], "--", color=THEORY, lw=1.3,
            label="Lý thuyết UDP (MCS theo RSSI)")
    ax.set_xlabel("RSSI chặng yếu hơn (dBm)"); ax.set_ylabel("Throughput (Mbps)")
    ax.set_title("Quan hệ RSSI – throughput (gói 1472 byte)"); ax.set_ylim(bottom=0)
    ax.legend(fontsize=8)
    save(fig, out, "fig3_rssi_vs_throughput.png", made)
    md.append("\n## E2 - Theo vi tri\n")
    t = d.groupby(["location", "mode", "size"]).agg(rssi=("rssi_min", "mean"), thr=("thr_mbps", "mean"),
                                                   loss=("loss_pct", "mean")).round(2)
    md.append(t.to_markdown() + "\n")


def fig_txp(thr, out, made):
    d = thr[thr["exp"] == "E3"]
    if d.empty:
        return
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for mode in ["TCP", "UDP", "UDP (giới hạn)"]:
        g = d[d["mode"] == mode]
        if g.empty:
            continue
        s = g.groupby("txp_q")["thr_mbps"].apply(ci95)
        ax.errorbar(s.index / 4, [v[0] for v in s], yerr=[v[1] for v in s], marker="o", capsize=3,
                    color=COL[mode], label=mode)
    ax.set_xlabel("Công suất phát của client (dBm)"); ax.set_ylabel("Throughput (Mbps)")
    ax.set_title("Ảnh hưởng của công suất phát"); ax.set_ylim(bottom=0); ax.legend(fontsize=8)
    save(fig, out, "fig9_txpower.png", made)


# =============================================================================
#  MANG B - Tran Anh Minh
# =============================================================================
def fig_lat_size(lat, out, made, md):
    d = lat[(lat["exp"] == "E4") & lat["proto"].isin(["UDP", "TCP", "RUDP"])]
    if d.empty:
        return
    sizes = sorted(d["size"].unique()); protos = [p for p in ["UDP", "TCP", "RUDP"] if p in d["proto"].values]
    x = np.arange(len(sizes)); w = 0.8 / len(protos)
    fig, ax = plt.subplots(figsize=(6.4, 4))
    md.append("\n## E4 - Do tre trung binh (ms)\n| size | " + " | ".join(LBL[p] for p in protos) +
              " |\n|---|" + "---|" * len(protos) + "\n")
    tab = {}
    for i, p in enumerate(protos):
        v = [ci95(d[(d["proto"] == p) & (d["size"] == s)]["mean_us"] / 1000) for s in sizes]
        tab[p] = v
        ax.bar(x + (i - (len(protos) - 1) / 2) * w, [a[0] for a in v], w * 0.94, yerr=[a[1] for a in v],
               capsize=2, color=COL[p], label=LBL[p])
    for j, s in enumerate(sizes):
        md.append(f"| {s} | " + " | ".join(f"{tab[p][j][0]:.2f}" for p in protos) + " |\n")
    ax.set_xticks(x, sizes); ax.set_xlabel("Kích thước gói (byte)"); ax.set_ylabel("RTT trung bình (ms)")
    ax.set_title("Độ trễ khứ hồi trung bình theo giao thức"); ax.legend(fontsize=8)
    save(fig, out, "fig4_latency_mean.png", made)


def fig_cdf(ls, out, made, md, size=100):
    d = ls[(ls["exp"] == "E4") & (ls["size"] == size)]
    if d.empty:
        return
    fig, ax = plt.subplots(figsize=(6.4, 4))
    md.append(f"\n## E4 - Phan vi do tre, goi {size} byte (ms)\n| giao thuc | p50 | p95 | p99 | jitter TB | mat (%) |\n|---|---|---|---|---|---|\n")
    for p in ["UDP", "TCP", "RUDP"]:
        g = d[d["proto"] == p]
        if g.empty:
            continue
        r = np.sort(g[g["rtt_us"] >= 0]["rtt_us"].values / 1000)
        ax.plot(r, np.arange(1, len(r) + 1) / len(r), color=COL[p], label=LBL[p])
        jit = np.abs(np.diff(r[np.argsort(g[g["rtt_us"] >= 0]["seq"].values)])).mean() if len(r) > 1 else 0
        md.append(f"| {LBL[p]} | {np.percentile(r, 50):.2f} | {np.percentile(r, 95):.2f} | "
                  f"{np.percentile(r, 99):.2f} | {jit:.2f} | {100 * (g['rtt_us'] < 0).mean():.2f} |\n")
    ax.set_xscale("log"); ax.set_xlabel("RTT (ms, thang log)"); ax.set_ylabel("Xác suất tích lũy")
    ax.set_title(f"Phân phối độ trễ (CDF), gói {size} byte"); ax.legend(fontsize=8)
    save(fig, out, "fig5_latency_cdf.png", made)


def fig_pair(lat, out, made, md, exp, col, labels, fname, title):
    d = lat[lat["exp"] == exp]
    if d.empty:
        return
    groups = d.groupby(["proto", col])
    keys = sorted(groups.groups.keys())
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    md.append(f"\n## {exp} - {title} (ms)\n| giao thuc | {col} | TB | p95 |\n|---|---|---|---|\n")
    for ax, met, name in zip(axes, ["mean_us", "p95_us"], ["Trung bình", "p95"]):
        vals = [ci95(groups.get_group(k)[met] / 1000) for k in keys]
        ax.bar(range(len(keys)), [v[0] for v in vals], 0.6, yerr=[v[1] for v in vals], capsize=3,
               color=[COL.get(k[0], "#257de0") for k in keys],
               hatch=["" if k[1] in (0, "0") else "//" for k in keys] if col == "sleep" else None,
               edgecolor="white")
        ax.set_xticks(range(len(keys)), [labels(k) for k in keys], fontsize=8)
        ax.set_ylabel(f"RTT {name} (ms)"); ax.set_title(name, fontsize=10)
        if met == "mean_us":
            for k, v, v95 in zip(keys, vals, [ci95(groups.get_group(k)["p95_us"] / 1000) for k in keys]):
                md.append(f"| {k[0]} | {k[1]} | {v[0]:.2f} | {v95[0]:.2f} |\n")
    fig.suptitle(title, fontsize=11)
    save(fig, out, fname, made)


def fig_rudp_rssi(lat, out, made):
    d = lat[lat["exp"].isin(["E2", "E3", "E7"]) & lat["proto"].isin(["UDP", "TCP", "RUDP"])]
    if d.empty or d["rssi_c"].nunique() < 2:
        return
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    for p in ["UDP", "TCP", "RUDP"]:
        g = d[d["proto"] == p].sort_values("rssi_c")
        if g.empty:
            continue
        m = g.groupby(["exp", "location", "txp_q"]).agg(r=("rssi_c", "mean"), p95=("p95_us", "mean"),
                                                      loss=("loss_pct", "mean")).sort_values("r")
        axes[0].plot(m["r"], m["p95"] / 1000, marker="o", color=COL[p], label=LBL[p])
        axes[1].plot(m["r"], 100 - m["loss"], marker="o", color=COL[p], label=LBL[p])
    axes[0].set_ylabel("RTT p95 (ms)"); axes[0].set_yscale("log")
    axes[1].set_ylabel("Yêu cầu nhận được phản hồi (%)")
    for ax in axes:
        ax.set_xlabel("RSSI client (dBm)")
    axes[0].legend(fontsize=8)
    fig.suptitle("R-UDP so với TCP và UDP khi sóng yếu dần", fontsize=11)
    save(fig, out, "fig8_rudp_vs_rssi.png", made)


def recommendation(md):
    md.append("""
## Bang de xuat (dien so lieu that cua nhom vao cot "Bang chung")
| Loai ung dung IoT | Yeu cau chinh | Giao thuc de xuat | Bang chung can trich |
|---|---|---|---|
| Cam bien gui dinh ky (nhiet do, do am) | Goi nho, chiu mat vai goi, tiet kiem pin | UDP | do tre TB/p95 thap nhat (fig4, fig5) |
| Lenh dieu khien (bat/tat relay, robot) | Phai toi, tre thap va on dinh | R-UDP (hoac TCP + NoDelay) | p95 khi song yeu (fig8), Nagle (fig7) |
| Cap nhat firmware OTA, tai file, log | Dung 100%, khoi luong lon | TCP | throughput on dinh, khong mat (fig1, fig2) |
| Stream am thanh / camera thoi gian thuc | Bang thong lon, chap nhan mat it | UDP gioi han toc do | throughput cao, mat goi thap khi khong bao hoa (fig2) |
| Thiet bi chay pin | Do tre cho phep lon | Bat modem-sleep, UDP/R-UDP | E5: doi lai do tre tang (fig6) |
""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="figs")
    ap.add_argument("--rphy", type=float, default=65.0, help="toc do PHY gia dinh cho duong ly thuyet (Mbps)")
    a = ap.parse_args()
    global DEMO
    DEMO = os.path.exists(os.path.join(a.data, "DEMO_DATA"))
    os.makedirs(a.out, exist_ok=True)
    thr, lat, ls = load(a.data)
    made, md = [], ["# Tong hop so lieu thuc nghiem\n"]
    md.append(f"\nMo hinh ly thuyet: R_phy = {a.rphy} Mbps, 2 chang qua AP, khong A-MPDU. "
              f"UDP 1472 B -> {theory_udp_mbps(1472, a.rphy):.2f} Mbps; "
              f"TCP 1460 B -> {theory_tcp_mbps(1460, a.rphy):.2f} Mbps; "
              f"neu chi 1 chang: UDP {theory_udp_mbps(1472, a.rphy, hops=1):.2f} Mbps.\n")
    if len(thr):
        fig_thr_size(thr, a.out, made, a.rphy, md)
        fig_loss_size(thr, a.out, made, md)
        fig_thr_rssi(thr, a.out, made, md)
        fig_txp(thr, a.out, made)
    if len(lat):
        fig_lat_size(lat, a.out, made, md)
        fig_pair(lat, a.out, made, md, "E5", "sleep",
                 lambda k: f"{LBL.get(k[0], k[0])}\nsleep {'BẬT' if k[1] else 'TẮT'}",
                 "fig6_modem_sleep.png", "Ảnh hưởng của modem-sleep lên độ trễ")
        fig_pair(lat, a.out, made, md, "E6", "size",
                 lambda k: f"{'NoDelay' if k[0] == 'TCP2' else 'Nagle'}\n{k[1]} B",
                 "fig7_nagle.png", "TCP ghi 2 lần: NoDelay so với Nagle")
        fig_rudp_rssi(lat, a.out, made)
    if len(ls):
        fig_cdf(ls, a.out, made, md)
    recommendation(md)
    with open(os.path.join(a.out, "summary.md"), "w", encoding="utf-8") as f:
        f.writelines(md)
    print("Da tao:", ", ".join(made) or "(khong co do thi - kiem tra thu muc data)")
    print("Bang so lieu:", os.path.join(a.out, "summary.md"))


if __name__ == "__main__":
    main()
