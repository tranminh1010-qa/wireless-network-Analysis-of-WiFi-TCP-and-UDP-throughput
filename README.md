# Phân tích throughput WiFi TCP và UDP trên ESP32

![Platform](https://img.shields.io/badge/ESP32-DevKit%20V1-blue)
![Arduino core](https://img.shields.io/badge/arduino--esp32-3.3.5-00979D)
![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB)
![License](https://img.shields.io/badge/license-MIT-green)

Đồ án cuối kì môn **Mạng không dây** – Chủ đề 4: đo và so sánh **throughput, tỉ lệ mất gói và độ trễ** của
TCP và UDP trên WiFi (802.11n, 2,4 GHz) bằng hai ESP32 (Server + Client) kết nối qua một router.

> **English summary.** A reproducible test bed built from two ESP32 boards and one WiFi router measures TCP/UDP
> throughput, packet loss and round-trip latency versus packet size, RSSI, TX power, modem-sleep and Nagle,
> and compares them with an 802.11 DCF model. A custom ACK-and-retransmit protocol (R-UDP) is included.
> All raw data, scripts, figures and the IEEE-style report are in this repository.

Nhóm: **Nguyễn Bá Quân** (24022905) · **Trần Anh Minh** (24022891)

## Kết quả chính

Dữ liệu thật thu ngày 15–16/12/2026 (232 phép đo throughput, 200 phép đo độ trễ, 40.600 mẫu RTT), P0: RSSI ≈ −50 dBm.

| Nội dung | Kết quả |
|---|---|
| Throughput UDP (gói 1000 B, gửi bão hòa) | 7,68 Mbps (≈ 60% lý thuyết 2 chặng); 46% lần gửi bị từ chối tại Client, thiếu 28% tại Server |
| UDP tải đặt 4 Mbps | ≥ 500 B: nhận 3,5–4,0 Mbps; thiếu tại Server 60% (100 B) → 0,6% (1250 B); ở 100 B Client chỉ gửi thực 2,64 Mbps |
| Throughput TCP (100 → 1472 B) | 0,33 → 1,6–2,0 Mbps (13–25% lý thuyết); không mất dữ liệu |
| RSSI ≤ −70 dBm | TCP ≈ 0,35 Mbps, UDP gần như sụp đổ; kênh điều khiển bắt đầu đứt dưới −75 dBm |
| RTT (gói 100 B, sóng tốt) | UDP ≈ 10 ms, R-UDP ≈ 10 ms, TCP ≈ 13 ms (trung bình) |
| Modem-sleep bật | RTT tăng ×11–15 (≈ 150–170 ms), throughput không đổi |
| Nagle bật (TCP, ghi 2 lần) | RTT 16 → 174 ms |
| Công suất phát 2 → 19,5 dBm (ở P0) | Không có ảnh hưởng đo được |

Bảng đầy đủ: [`results/summary.md`](results/summary.md). Biểu đồ: [`results/figures/`](results/figures).

<p align="center">
  <img src="results/figures/fig1_throughput_vs_size.png" width="48%">
  <img src="results/figures/fig3_rssi_vs_throughput.png" width="48%">
</p>
<p align="center">
  <img src="results/figures/fig6_modem_sleep.png" width="48%">
  <img src="results/figures/fig7_nagle.png" width="48%">
</p>

## Kiến trúc hệ thống

<p align="center"><img src="docs/images/system_model.png" width="85%"></p>

- **ESP32 Server** thu dữ liệu, đếm gói, echo lại; mở kênh điều khiển TCP :5000.
- **ESP32 Client** phát dữ liệu và đo; nhận lệnh từ laptop qua Serial (`THR`, `LAT`, `SLEEP`, `TXP`, `PS`, `SERVER`, `INFO`, `PING`).
- **Laptop** chạy `serial_logger.py` (kịch bản đo tự động, ghi CSV/log) và `analyze.py` (biểu đồ, mô hình lý thuyết).
- **R-UDP**: UDP có xác nhận và gửi lại (RTO 40 ms, tối đa 6 lần) – xem [`docs/images/rudp_flowchart.png`](docs/images/rudp_flowchart.png).

## Cấu trúc thư mục

```
firmware/
  esp32_server/            sketch Server (+ config.example.h)
  esp32_client/            sketch Client (+ config.example.h)
tools/
  serial_logger.py         chạy kịch bản đo E1–E7, ghi CSV + log
  analyze.py               biểu đồ + mô hình lý thuyết 802.11 + bảng số liệu
  make_demo_data.py        tạo DỮ LIỆU GIẢ để thử analyze.py (không dùng cho báo cáo)
data/raw/                  dữ liệu thật: thr.csv, lat_summary.csv, lat_samples.csv, logs/
results/                   figures/*.png và summary.md (sinh ra từ analyze.py)
docs/
  report/                  báo cáo theo mẫu IEEE (.docx, .pdf)
  METHODOLOGY.md           phương pháp đo, định nghĩa chỉ số, hạn chế
  CONTRIBUTIONS.md         phân công và tỉ lệ đóng góp
```

## Chạy lại

**1. Chỉ phân tích lại dữ liệu có sẵn (không cần phần cứng):**
```bash
pip install -r requirements.txt
python tools/analyze.py --data data/raw --out results/figures
```

**2. Đo lại bằng phần cứng:**
1. Arduino IDE ≥ 2.3, cài board *esp32 by Espressif* **3.3.5**.
2. Ở cả `firmware/esp32_server/` và `firmware/esp32_client/`: sao chép `config.example.h` → `config.h`, điền `WIFI_SSID`, `WIFI_PASS`.
3. Nạp **Server** trước, mở Serial Monitor 115200, ghi IP; điền vào `SERVER_IP_STR` rồi nạp **Client**. Serial phải hiện `Kenh dieu khien: OK` và `READY`.
4. **Đóng Serial Monitor** (cổng COM chỉ một chương trình mở được), rồi:
```bash
python tools/serial_logger.py --exp E1 --dry-run                    # xem kịch bản và thời gian
python tools/serial_logger.py --port COM7 --exp E1 --location P0 --reps 3 --out data/raw --server-ip <IP Server>
python tools/analyze.py --data data/raw --out results/figures
```
Nếu IP Server đổi sau khi khởi động lại (DHCP), dùng `--server-ip`.

## Thí nghiệm

| Mã | Nội dung | Biến thay đổi |
|---|---|---|
| E1 | Throughput + mất gói TCP/UDP | Kích thước gói 100–1472 B (UDP: bão hòa và 4 Mbps) |
| E2 | Throughput + độ trễ theo RSSI | 7 vị trí P0–P6 |
| E3 | Công suất phát | 19,5 → 2 dBm |
| E4 | Độ trễ UDP/TCP/R-UDP | Kích thước gói 32–1472 B |
| E5 | Modem-sleep | Bật/tắt |
| E6 | Thuật toán Nagle | Bật/tắt |
| E7 | R-UDP so với TCP/UDP | Sóng tốt (P0) và yếu (P3) |

Payload UDP lớn nhất không phân mảnh là 1472 B (1500 − 20 IP − 8 UDP), nên mốc "1500 byte" của đề được đo ở 1472 B.

## Lưu ý và hạn chế

- Router là của nhà trọ dùng chung, kênh 8 không điều chỉnh được; số liệu đặc trưng cho môi trường và thời điểm đo.
- Mỗi điểm lặp 3 lần nên khoảng tin cậy còn rộng; P4, P5 thiếu một số nhóm do kênh điều khiển đứt khi RSSI < −70 dBm.
- "Thiếu tại Server" gộp mọi điểm rơi gói sau khi rời ứng dụng (bộ đệm Client, AP, vô tuyến, Server), không đồng nghĩa mất trên kênh.
- R-UDP: không thiếu phản hồi đến P3 (≈ −67 dBm) nhưng vẫn thiếu 13,5% ở ≈ −76 dBm.
- Độ nhạy thu theo MCS trong mô hình chỉ có MCS0 và MCS7 từ datasheet; MCS1–6 là nội suy.
- Chưa đo năng lượng tiêu thụ. Chi tiết: [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

## Báo cáo

[`docs/report/Bao_cao_Nhom_Quan_Minh.pdf`](docs/report/Bao_cao_Nhom_Quan_Minh.pdf) (bản Word: cùng thư mục).

## Nhóm và đóng góp

Hai thành viên đóng góp ngang nhau (50% – 50%); chi tiết phân công trong [`docs/CONTRIBUTIONS.md`](docs/CONTRIBUTIONS.md).

## Giấy phép

[MIT](LICENSE)
