#!/usr/bin/env python3
"""
serial_logger.py - Chay kich ban do TU DONG tren ESP32 Client va ghi CSV.
Phu trach: Tran Anh Minh (dung chung cho ca nhom)

Cai dat:   pip install pyserial
Vi du:
  python serial_logger.py --port COM5 --exp E1 --location P0_1m --reps 5
  python serial_logger.py --port /dev/ttyUSB0 --exp E2 --location P3_tuong1
  python serial_logger.py --exp E4 --dry-run          # xem truoc kich ban + thoi gian

Ket qua (thu muc --out, mac dinh ./data):
  thr.csv          moi dong RES (throughput, mat goi)
  lat_summary.csv  moi dong LAT (do tre tom tat)
  lat_samples.csv  moi dong LS  (tung mau do tre -> ve CDF)
  logs/*.log       toan bo dong Serial (minh chung "chup anh terminal")

Thu tu cac phep do trong moi lan lap duoc XAO NGAU NHIEN de tranh sai lech
do nhieu song thay doi theo thoi gian (vd luc 20h moi nguoi dung WiFi nhieu hon).
"""
import argparse
import csv
import datetime as dt
import os
import random
import sys
import time

SIZES_THR = [100, 250, 500, 750, 1000, 1250, 1472]
SIZES_LAT = [32, 100, 500, 1000, 1472]
DUR_MS = 10000          # 10 s moi phep do throughput
PACED_KBPS = 4000       # UDP gioi han toc do (kiem tra mat goi tren kenh)
TXP_LEVELS = [78, 68, 52, 34, 20, 8]   # 19.5 / 17 / 13 / 8.5 / 5 / 2 dBm

RES_COLS = ["proto", "size", "dur_ms", "rate_kbps", "pkts_sent", "send_fail",
            "bytes_sent", "pkts_recv", "bytes_recv", "thr_kbps", "loss_pct",
            "src_fail_pct", "rssi_c", "rssi_s", "txp_q", "sleep"]
LAT_COLS = ["proto", "size", "count", "recv", "loss_pct", "mean_us", "p50_us",
            "p95_us", "p99_us", "jitter_us", "avg_tries", "rssi_c", "txp_q", "sleep"]
LS_COLS = ["proto", "size", "seq", "rtt_us", "tries"]
META = ["timestamp", "exp", "location", "rep", "note"]


def build_plan(exp, rate):
    """Tra ve danh sach (nhom_lenh). Moi nhom la list lenh chay lien nhau,
    cac nhom duoc xao thu tu trong moi lan lap."""
    g = []
    if exp == "E1":       # throughput theo kich thuoc goi (Quan)
        for s in SIZES_THR:
            g.append([f"THR TCP {s} {DUR_MS}"])
            g.append([f"THR UDP {s} {DUR_MS} 0"])
            g.append([f"THR UDP {s} {DUR_MS} {rate}"])
    elif exp == "E2":     # RSSI theo vi tri (Quan) + do tre o cung vi tri (Minh, E7)
        for s in [500, 1472]:
            g.append([f"THR TCP {s} {DUR_MS}"])
            g.append([f"THR UDP {s} {DUR_MS} 0"])
            g.append([f"THR UDP {s} {DUR_MS} {rate}"])
        for p in ["UDP", "TCP", "RUDP"]:
            g.append([f"LAT {p} 100 200 20"])
    elif exp == "E3":     # quet cong suat phat (Quan + Minh)
        for q in TXP_LEVELS:
            g.append([f"TXP {q}", f"THR TCP 1472 {DUR_MS}", f"THR UDP 1472 {DUR_MS} 0",
                      f"THR UDP 1472 {DUR_MS} {rate}",
                      "LAT UDP 100 200 20", "LAT TCP 100 200 20", "LAT RUDP 100 200 20",
                      "TXP 78"])
    elif exp == "E4":     # do tre theo kich thuoc (Minh)
        for s in SIZES_LAT:
            for p in ["UDP", "TCP", "RUDP"]:
                g.append([f"LAT {p} {s} 200 20"])
    elif exp == "E5":     # modem-sleep (Minh) - 2 nhom, moi nhom tu dat trang thai
        for sl in [1, 0]:
            g.append([f"SLEEP {sl}", "LAT UDP 100 200 20", "LAT TCP 100 200 20",
                      f"THR TCP 1472 {DUR_MS}", f"THR UDP 1472 {DUR_MS} 0", "SLEEP 0"])
    elif exp == "E6":     # Nagle (Minh)
        for s in [100, 500]:
            g.append([f"LAT TCP2 {s} 100 20"])
            g.append([f"LAT TCPNAGLE {s} 100 20"])
    elif exp == "E7":     # R-UDP vs TCP vs UDP (Minh) - chay o vi tri song tot va yeu
        for p in ["UDP", "TCP", "RUDP"]:
            g.append([f"LAT {p} 100 300 20"])
    else:
        sys.exit(f"Khong co thi nghiem {exp}")
    return g


def estimate_s(cmd):
    p = cmd.split()
    if p[0] == "THR":
        return int(p[3]) / 1000 + 2
    if p[0] == "LAT":
        return int(p[3]) * (int(p[4]) + 15) / 1000 + 1
    return 1.5


def timeout_s(cmd):
    p = cmd.split()
    if p[0] == "THR":
        return int(p[3]) / 1000 + 20
    if p[0] == "LAT":                 # moi mau mat ton toi da ~1 s
        return int(p[3]) * (int(p[4]) / 1000 + 1.1) + 20
    return 15


class Writer:
    def __init__(self, out):
        os.makedirs(os.path.join(out, "logs"), exist_ok=True)
        self.files = {}
        for name, cols in [("thr", RES_COLS), ("lat_summary", LAT_COLS), ("lat_samples", LS_COLS)]:
            path = os.path.join(out, f"{name}.csv")
            new = not os.path.exists(path)
            f = open(path, "a", newline="", encoding="utf-8")
            w = csv.writer(f)
            if new:
                w.writerow((META if name != "lat_samples" else META[:4]) + cols)
            self.files[name] = (f, w)

    def row(self, name, meta, fields):
        f, w = self.files[name]
        w.writerow((meta if name != "lat_samples" else meta[:4]) + fields)
        f.flush()

    def close(self):
        for f, _ in self.files.values():
            f.close()


def run_cmd(ser, cmd, log, writer, meta):
    ser.reset_input_buffer()
    ser.write((cmd + "\n").encode())
    t_end = time.time() + timeout_s(cmd)
    while time.time() < t_end:
        raw = ser.readline()
        if not raw:
            continue
        line = raw.decode(errors="replace").strip()
        stamp = dt.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        log.write(f"[{stamp}] {line}\n")
        if line.startswith("RES,"):
            writer.row("thr", meta, line.split(",")[1:])
            print("   ", line)
        elif line.startswith("LAT,"):
            writer.row("lat_summary", meta, line.split(",")[1:])
            print("   ", line)
        elif line.startswith("LS,"):
            writer.row("lat_samples", meta, line.split(",")[1:])
        elif line.startswith(("ERR", "OK")):
            print("   ", line)
        elif line == "DONE":
            return True
    print(f"   !! Het thoi gian cho lenh: {cmd}")
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="cong Serial cua ESP32 CLIENT (COM5, /dev/ttyUSB0)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--exp", required=True, help="E1..E7")
    ap.add_argument("--location", default="P0", help="nhan vi tri do, vd P0_1m, P4_2tuong")
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--rate", type=int, default=PACED_KBPS, help="kbps cho UDP gioi han toc do")
    ap.add_argument("--note", default="", help="ghi chu tu do (vd 'cua dong', 'gio cao diem')")
    ap.add_argument("--out", default="data")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--server-ip", default="", help="IP Server hien tai; gui lenh SERVER <ip> cho client "
                    "(mo cong Serial lam ESP32 reset nen IP trong config.h co the da cu)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    rng = random.Random(a.seed)
    groups = build_plan(a.exp, a.rate)
    total = sum(estimate_s(c) for g in groups for c in g) * a.reps
    print(f"Thi nghiem {a.exp} @ {a.location}: {len(groups)} nhom x {a.reps} lan lap"
          f" ~ {total / 60:.1f} phut")
    if a.dry_run:
        for g in groups:
            print("  ", " ; ".join(g))
        return
    if not a.port:
        sys.exit("Can --port")

    import serial  # pip install pyserial
    # Mo cong KHONG keo DTR/RTS (tranh giu chan EN/GPIO0 cua DevKit -> board khong chay)
    ser = serial.Serial()
    ser.port, ser.baudrate, ser.timeout = a.port, a.baud, 0.5
    ser.dtr = False
    ser.rts = False
    ser.open()
    print("Dang cho Client khoi dong (khoang 8 giay)...")
    time.sleep(8.0)                       # board co the reset khi mo cong: doi boot + ket noi WiFi
    ser.reset_input_buffer()
    writer = Writer(a.out)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    log = open(os.path.join(a.out, "logs", f"{a.exp}_{a.location}_{stamp}.log"), "w", encoding="utf-8")

    # Bat tay: doi client bao READY / tra loi PING
    ok = False
    for _ in range(30):
        ser.write(b"PING\n")
        t0 = time.time()
        while time.time() - t0 < 1.0:
            line = ser.readline().decode(errors="replace").strip()
            if line:
                log.write(line + "\n")
            if line == "PONG":
                ok = True
                break
        if ok:
            break
    if not ok:
        sys.exit("Client khong tra loi PING - kiem tra cong COM / da nap firmware chua")
    if a.server_ip:
        run_cmd(ser, f"SERVER {a.server_ip}", log, writer, [])
    run_cmd(ser, "INFO", log, writer, [])
    run_cmd(ser, "PS", log, writer, [])     # ghi lai che do tiet kiem nang luong that cua 2 mach

    t_start = time.time()
    try:
        for rep in range(1, a.reps + 1):
            order = groups[:]
            rng.shuffle(order)
            print(f"--- Lan lap {rep}/{a.reps} ---")
            for g in order:
                for cmd in g:
                    meta = [dt.datetime.now().isoformat(timespec="seconds"), a.exp,
                            a.location, rep, a.note]
                    print(f" > {cmd}")
                    run_cmd(ser, cmd, log, writer, meta)
    except KeyboardInterrupt:
        print("\nDung giua chung - du lieu da ghi van duoc giu lai.")
        run_cmd(ser, "TXP 78", log, writer, [])
        run_cmd(ser, "SLEEP 0", log, writer, [])
    finally:
        writer.close()
        log.close()
        ser.close()
    print(f"Xong sau {(time.time() - t_start) / 60:.1f} phut. Du lieu o thu muc '{a.out}'.")


if __name__ == "__main__":
    main()
