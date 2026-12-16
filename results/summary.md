# Tong hop so lieu thuc nghiem

Mo hinh ly thuyet: R_phy = 65.0 Mbps, 2 chang qua AP, khong A-MPDU. UDP 1472 B -> 15.76 Mbps; TCP 1460 B -> 12.42 Mbps; neu chi 1 chang: UDP 31.53 Mbps.

## E1 - Throughput theo kich thuoc goi (Mbps, TB +- CI95)
| size | TCP | UDP | UDP (giới hạn) |
|---|---|---|---|
| 100 | 0.33 ± 0.11 | 1.16 ± 0.04 | 1.05 ± 0.32 |
| 250 | 0.76 ± 0.26 | 2.77 ± 0.19 | 2.23 ± 0.84 |
| 500 | 1.43 ± 0.23 | 4.16 ± 1.59 | 3.55 ± 0.44 |
| 750 | 1.56 ± 0.49 | 5.67 ± 1.22 | 3.53 ± 1.04 |
| 1000 | 1.73 ± 0.18 | 7.68 ± 1.14 | 3.88 ± 0.33 |
| 1250 | 2.05 ± 0.49 | 6.70 ± 7.94 | 3.97 ± 0.03 |
| 1472 | 1.61 ± 0.83 | 6.21 ± 0.14 | 3.56 ± 1.31 |

### Hieu suat eta = do / ly thuyet (E1)
| size | TCP | UDP |
|---|---|---|
| 100 | 0.25 | 0.60 |
| 250 | 0.24 | 0.61 |
| 500 | 0.25 | 0.53 |
| 750 | 0.20 | 0.54 |
| 1000 | 0.18 | 0.60 |
| 1250 | 0.18 | 0.46 |
| 1472 | 0.13 | 0.39 |

## E1 - Mat goi UDP (%)
| size | che do | thieu tai Server sau khi gui thanh cong | gui bi tu choi tai Client |
|---|---|---|---|
| 100 | UDP | 60.56 | 16.55 |
| 250 | UDP | 55.85 | 20.97 |
| 500 | UDP | 49.09 | 38.07 |
| 750 | UDP | 37.91 | 46.26 |
| 1000 | UDP | 28.43 | 46.21 |
| 1250 | UDP | 37.17 | 49.00 |
| 1472 | UDP | 29.46 | 50.52 |
| 100 | UDP (giới hạn) | 60.31 | 25.49 |
| 250 | UDP (giới hạn) | 39.94 | 7.12 |
| 500 | UDP (giới hạn) | 10.67 | 0.76 |
| 750 | UDP (giới hạn) | 11.77 | 0.06 |
| 1000 | UDP (giới hạn) | 3.36 | 0.03 |
| 1250 | UDP (giới hạn) | 0.63 | 0.05 |
| 1472 | UDP (giới hạn) | 8.58 | 2.08 |

## E2 - Theo vi tri
|                                |   rssi |   thr |   loss |
|:-------------------------------|-------:|------:|-------:|
| ('P0', 'TCP', 500)             | -57    |  1.51 |   0    |
| ('P0', 'TCP', 1472)            | -56    |  1.36 |   0    |
| ('P0', 'UDP', 500)             | -54.67 |  3.58 |  47.57 |
| ('P0', 'UDP', 1472)            | -54    |  4.94 |  25.76 |
| ('P0', 'UDP (giới hạn)', 500)  | -55.33 |  3.17 |  18.12 |
| ('P0', 'UDP (giới hạn)', 1472) | -55    |  3.61 |   7.69 |
| ('P1', 'TCP', 500)             | -57.67 |  1.38 |   0    |
| ('P1', 'TCP', 1472)            | -59.67 |  0.98 |   0    |
| ('P1', 'UDP', 500)             | -60.33 |  2.57 |  39.17 |
| ('P1', 'UDP', 1472)            | -61.67 |  2.85 |   7.98 |
| ('P1', 'UDP (giới hạn)', 500)  | -59.33 |  2.44 |  14.17 |
| ('P1', 'UDP (giới hạn)', 1472) | -59.67 |  2.92 |   6.92 |
| ('P2', 'TCP', 500)             | -55.33 |  1.19 |   0    |
| ('P2', 'TCP', 1472)            | -56    |  1.4  |   0    |
| ('P2', 'UDP', 500)             | -56.67 |  2.94 |  42.08 |
| ('P2', 'UDP', 1472)            | -58.67 |  3.85 |  14.22 |
| ('P2', 'UDP (giới hạn)', 500)  | -54.67 |  3.29 |  11.75 |
| ('P2', 'UDP (giới hạn)', 1472) | -54.33 |  3.31 |   6.02 |
| ('P3', 'TCP', 500)             | -69.33 |  0.66 |   0    |
| ('P3', 'TCP', 1472)            | -70    |  0.51 |   0    |
| ('P3', 'UDP', 500)             | -69.33 |  0.9  |   0.99 |
| ('P3', 'UDP', 1472)            | -67.33 |  0.74 |   0    |
| ('P3', 'UDP (giới hạn)', 500)  | -65    |  0.8  |   2.28 |
| ('P3', 'UDP (giới hạn)', 1472) | -67.33 |  1.14 |   0    |
| ('P4', 'TCP', 500)             | -68    |  0.45 |   0    |
| ('P4', 'TCP', 1472)            | -67    |  0.46 |   0    |
| ('P4', 'UDP', 1472)            | -78    |  0.15 |   0    |
| ('P4', 'UDP (giới hạn)', 500)  | -66    |  0.78 |   1.32 |
| ('P4', 'UDP (giới hạn)', 1472) | -58    |  2.02 |   0    |
| ('P5', 'TCP', 500)             | -79    |  0.07 |   0    |
| ('P5', 'TCP', 1472)            | -72.67 |  0.03 |   0    |
| ('P5', 'UDP', 500)             | -70    |  0.12 |   7.12 |
| ('P5', 'UDP (giới hạn)', 500)  | -73    |  0.07 |  18.88 |
| ('P5', 'UDP (giới hạn)', 1472) | -72    |  0.04 |   0    |
| ('P6', 'TCP', 500)             | -60.33 |  0.8  |   0    |
| ('P6', 'TCP', 1472)            | -61.33 |  1.1  |   0    |
| ('P6', 'UDP', 500)             | -59.67 |  2.22 |  19.03 |
| ('P6', 'UDP', 1472)            | -60.33 |  1.77 |   0    |
| ('P6', 'UDP (giới hạn)', 500)  | -60.33 |  1.55 |   2.63 |
| ('P6', 'UDP (giới hạn)', 1472) | -60.67 |  2.17 |   0    |

## E4 - Do tre trung binh (ms)
| size | UDP | TCP | R-UDP |
|---|---|---|---|
| 32 | 10.30 | 13.90 | 10.34 |
| 100 | 11.36 | 15.97 | 10.83 |
| 500 | 11.64 | 14.34 | 14.33 |
| 1000 | 11.67 | 18.69 | 11.81 |
| 1472 | 13.68 | 21.60 | 15.99 |

## E5 - Ảnh hưởng của modem-sleep lên độ trễ (ms)
| giao thuc | sleep | TB | p95 |
|---|---|---|---|
| TCP | 0 | 14.07 | 24.01 |
| TCP | 1 | 149.94 | 233.62 |
| UDP | 0 | 11.55 | 21.08 |
| UDP | 1 | 171.41 | 233.42 |

## E6 - TCP ghi 2 lần: NoDelay so với Nagle (ms)
| giao thuc | size | TB | p95 |
|---|---|---|---|
| TCP2 | 100 | 16.18 | 25.75 |
| TCP2 | 500 | 16.63 | 26.12 |
| TCPNAGLE | 100 | 173.68 | 224.65 |
| TCPNAGLE | 500 | 174.60 | 226.62 |

## E4 - Phan vi do tre, goi 100 byte (ms)
| giao thuc | p50 | p95 | p99 | jitter TB | mat (%) |
|---|---|---|---|---|---|
| UDP | 9.52 | 22.31 | 58.24 | 5.80 | 0.17 |
| TCP | 13.52 | 30.32 | 44.16 | 7.31 | 0.00 |
| R-UDP | 9.78 | 18.19 | 32.21 | 4.68 | 0.00 |

## Bang de xuat (dien so lieu that cua nhom vao cot "Bang chung")
| Loai ung dung IoT | Yeu cau chinh | Giao thuc de xuat | Bang chung can trich |
|---|---|---|---|
| Cam bien gui dinh ky (nhiet do, do am) | Goi nho, chiu mat vai goi, tiet kiem pin | UDP | do tre TB/p95 thap nhat (fig4, fig5) |
| Lenh dieu khien (bat/tat relay, robot) | Phai toi, tre thap va on dinh | R-UDP (hoac TCP + NoDelay) | p95 khi song yeu (fig8), Nagle (fig7) |
| Cap nhat firmware OTA, tai file, log | Dung 100%, khoi luong lon | TCP | throughput on dinh, khong mat (fig1, fig2) |
| Stream am thanh / camera thoi gian thuc | Bang thong lon, chap nhan mat it | UDP gioi han toc do | throughput cao, mat goi thap khi khong bao hoa (fig2) |
| Thiet bi chay pin | Do tre cho phep lon | Bat modem-sleep, UDP/R-UDP | E5: doi lai do tre tang (fig6) |
