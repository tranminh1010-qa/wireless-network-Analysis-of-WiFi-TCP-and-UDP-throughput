#!/usr/bin/env python3
"""make_demo_data.py - Tao DU LIEU GIA de thu analyze.py truoc khi co phan cung.
KHONG dung so lieu nay trong bao cao. Moi do thi ve tu du lieu nay se co dau "DU LIEU GIA".
Chay: python make_demo_data.py --out demo_data && python analyze.py --data demo_data --out demo_figs
"""
import argparse, csv, os, random
import numpy as np
from serial_logger import RES_COLS, LAT_COLS, LS_COLS, META

ap = argparse.ArgumentParser(); ap.add_argument("--out", default="demo_data"); a = ap.parse_args()
os.makedirs(a.out, exist_ok=True); open(os.path.join(a.out, "DEMO_DATA"), "w").write("synthetic\n")
rng = np.random.default_rng(1)
thr = csv.writer(open(os.path.join(a.out, "thr.csv"), "w", newline="")); thr.writerow(META + RES_COLS)
lat = csv.writer(open(os.path.join(a.out, "lat_summary.csv"), "w", newline="")); lat.writerow(META + LAT_COLS)
ls = csv.writer(open(os.path.join(a.out, "lat_samples.csv"), "w", newline="")); ls.writerow(META[:4] + LS_COLS)

def res(exp, loc, rep, proto, size, rate, rssi, txp=78, sleep=0):
    q = max(0.05, min(1, (rssi + 92) / 40))
    if proto == "TCP":
        t = 7.5 * size / (size + 180) * q * rng.normal(1, 0.05); loss = 0; src = 0
    elif rate == 0:
        t = 12 * size / (size + 120) * q * rng.normal(1, 0.05); loss = abs(rng.normal(2 / q, 0.5)); src = abs(rng.normal(25, 5))
    else:
        t = min(rate / 1000, 12 * q) * rng.normal(0.99, 0.01); loss = abs(rng.normal(0.3 / q + size / 5000, 0.1)); src = 0
    kb = t * 1000; br = int(kb * 10000 / 8); ps = int(br / size / (1 - loss / 100)) if proto == "UDP" else 0
    thr.writerow(["2026-12-10T20:00:00", exp, loc, rep, "", proto, size, 10000, rate, ps, 0, ps * size, int(ps * (1 - loss / 100)),
                  br, round(kb, 1), round(loss if proto == "UDP" else 0, 3), round(src, 3), rssi, rssi - 3, txp, sleep])

def latrow(exp, loc, rep, proto, size, rssi, n=200, txp=78, sleep=0):
    q = max(0.05, min(1, (rssi + 92) / 40)); base = 3 + size / 600 + (100 if sleep else 0) * rng.random(n)
    pl = 0.01 / q
    r = base * {"UDP": 1, "TCP": 1.3, "RUDP": 1.05, "TCP2": 1.4, "TCPNAGLE": 1.4}[proto] + rng.exponential(1.5 / q, n)
    if proto == "TCPNAGLE": r += 200 * (rng.random(n) < 0.9)
    lost = rng.random(n) < pl
    tries = np.ones(n, int)
    if proto == "TCP": r[lost] += 200 + rng.exponential(100, lost.sum()); lost[:] = False
    if proto == "RUDP": r[lost] += 40; tries[lost] = 2; lost[:] = False
    rt = np.where(lost, -1, (r * 1000).astype(int))
    for i in range(n): ls.writerow(["", exp, loc, rep, proto, size, i, rt[i], tries[i]])
    ok = rt[rt >= 0] / 1.0
    lat.writerow(["", exp, loc, rep, "", proto, size, n, len(ok), round(100 * lost.mean(), 2), int(ok.mean()),
                  int(np.percentile(ok, 50)), int(np.percentile(ok, 95)), int(np.percentile(ok, 99)),
                  int(np.abs(np.diff(ok)).mean()), round(tries.mean(), 2), rssi, txp, sleep])

for rep in range(1, 6):
    for s in [100, 250, 500, 750, 1000, 1250, 1472]:
        res("E1", "P0_1m", rep, "TCP", s, 0, -45); res("E1", "P0_1m", rep, "UDP", s, 0, -45); res("E1", "P0_1m", rep, "UDP", s, 4000, -45)
    for loc, rssi in [("P0_1m", -42), ("P1_3m", -55), ("P2_6m", -63), ("P3_tuong1", -70), ("P4_10m_tuong1", -76), ("P5_tuong2", -82), ("P6_xa", -87)]:
        for s in [500, 1472]:
            for pr, ra in [("TCP", 0), ("UDP", 0), ("UDP", 4000)]: res("E2", loc, rep, pr, s, ra, rssi + int(rng.integers(-2, 3)))
        for pr in ["UDP", "TCP", "RUDP"]: latrow("E2", loc, rep, pr, 100, rssi)
    for s in [32, 100, 500, 1000, 1472]:
        for pr in ["UDP", "TCP", "RUDP"]: latrow("E4", "P0_1m", rep, pr, s, -45)
    for sl in [0, 1]:
        for pr in ["UDP", "TCP"]: latrow("E5", "P0_1m", rep, pr, 100, -45, sleep=sl)
    for s in [100, 500]:
        for pr in ["TCP2", "TCPNAGLE"]: latrow("E6", "P0_1m", rep, pr, s, -45, n=100)
print("Da tao du lieu gia trong", a.out)
