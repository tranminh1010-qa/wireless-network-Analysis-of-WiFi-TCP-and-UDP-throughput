# Phương pháp đo

## Chỉ số

| Chỉ số | Định nghĩa |
|---|---|
| Throughput | Số byte Server nhận / thời gian nhận đo tại Server (10 s mỗi phép đo) |
| Thiếu tại Server sau khi gửi thành công (UDP) | 1 − (gói Server nhận / gói Client gửi thành công vào ngăn xếp); gộp mọi điểm rơi gói sau ứng dụng |
| Gửi bị từ chối tại Client | Số lần gửi bị từ chối (bộ đệm đầy) / tổng số lần thử gửi |
| Tốc độ Client gửi thực | Byte gửi thành công × 8 / thời gian đo (khác tải đặt khi gói nhỏ) |
| Thiếu phản hồi (độ trễ) | Yêu cầu không nhận được echo/ACK, đếm ở Client |
| RTT | Thời gian khứ hồi đo bằng `micros()` ở Client (độ trễ một chiều ≈ RTT/2) |
| η | Throughput đo / throughput lý thuyết (mô hình 802.11 DCF, 2 chặng, 65 Mbps) |

## Chế độ UDP

- **Bão hòa**: gửi nhanh nhất có thể (cho biết năng lực tối đa của thiết bị).
- **Tải đặt 4 Mbps**: tải mục tiêu; ở gói nhỏ Client không đạt được (100 B: gửi thực 2,64 Mbps).

## Độ trễ

Gói thăm dò cách nhau 20 ms + ngẫu nhiên 0–110 ms (`LAT_JITTER_MS`) để không đồng bộ pha với chu kỳ beacon của AP.
200 mẫu mỗi lần chạy (E6: 100; E7: 300). Báo cáo trung bình, p50, p95, p99.

## R-UDP

Mỗi gói được đánh số; Server echo lại làm ACK. Client chờ ACK tối đa 40 ms cho mỗi lần gửi; mỗi yêu cầu được gửi tối đa 6 lần (1 lần đầu + tối đa 5 lần gửi lại); hết 6 lần vẫn không có ACK thì coi là thiếu phản hồi.
RTT tính từ lần gửi đầu tiên đến khi nhận ACK đúng số thứ tự (gồm cả thời gian chờ và gửi lại).

## Ghi chú về gói 1472 B

Ở cấu hình 1472 B, Server ghi nhận 1460 B trên mỗi gói được đếm (mọi lượt UDP 1472 B). Throughput tính theo byte Server thực nhận nên thấp hơn khoảng 0,8% so với kích thước cấu hình; số gói và tỉ lệ thiếu không bị ảnh hưởng. Nguyên nhân có thể là giới hạn bộ đệm gửi của WiFiUDP trong arduino-esp32 (chưa kiểm chứng).

## Phân vị độ trễ

Phân vị (p50, p95, p99) được tính trên các yêu cầu có phản hồi của từng lượt đo, rồi lấy trung bình các lượt. Tổng: 40.600 lượt thăm dò = 40.286 có RTT hợp lệ + 314 thiếu phản hồi.

## Mô hình lý thuyết

`T_ex(L) = DIFS + (CWmin/2)·σ + T_PPDU(L) + SIFS + T_ACK`; `S_UDP = 8L / (h · T_ex)`, h = 2 chặng.
σ = 9 µs, SIFS = 10 µs, DIFS = 28 µs, CWmin = 15, MCS7 HT20 GI 800 ns, không A-MPDU.
Kết quả: UDP 1472 B = 15,76 Mbps; TCP 1460 B = 12,42 Mbps; 1 chặng UDP 1472 B = 31,53 Mbps.

## Quy trình đo

- Mỗi lần lặp, thứ tự các nhóm đo được xáo trộn ngẫu nhiên (`--seed`).
- Cả hai board được đặt `WIFI_PS_NONE` (tắt modem-sleep) trừ thí nghiệm E5; lệnh `PS` ghi lại chế độ thực của cả hai board.
- Khi mở cổng COM, DevKit có thể bị reset; `serial_logger.py` mở cổng với DTR/RTS tắt và chờ 8 s cho board khởi động.
- Router nhà trọ: kênh 8, không can thiệp cấu hình; đo từ tối 15/12 đến rạng sáng 16/12/2026.

## Hạn chế

Xem mục "Lưu ý và hạn chế" trong README.
