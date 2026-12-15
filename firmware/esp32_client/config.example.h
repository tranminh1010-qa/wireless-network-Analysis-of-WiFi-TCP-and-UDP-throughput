// ============================================================================
//  config.h  -  Cau hinh DUNG CHUNG cho ca ESP32 Server va ESP32 Client
//  Sao chep thanh config.h (copy config.example.h -> config.h) o CA HAI thu muc
//  firmware/esp32_server/ va firmware/esp32_client/, roi dien SSID/mat khau that.
//  config.h da nam trong .gitignore de khong day mat khau WiFi len GitHub.
// ============================================================================
#pragma once

// ---- WiFi Access Point ----------------------------------------------------
#define WIFI_SSID      "TEN_WIFI_CUA_NHOM"
#define WIFI_PASS      "MAT_KHAU_WIFI"

// ---- Dia chi IP cua ESP32 Server ------------------------------------------
// B1: nap esp32_server truoc, mo Serial Monitor (115200) xem dong "IP: ..."
// B2: dien IP do vao day roi moi nap esp32_client.
#define SERVER_IP_STR  "192.168.1.50"

// ---- Cong (port) ---------------------------------------------------------
#define CTRL_PORT      5000   // TCP  - kenh dieu khien (RESET/STATS/SLEEP/TXP)
#define TCP_DATA_PORT  5001   // TCP  - nhan luong du lieu do throughput
#define UDP_DATA_PORT  5002   // UDP  - nhan goi do throughput
#define UDP_ECHO_PORT  5003   // UDP  - echo do do tre (UDP va R-UDP)
#define TCP_ECHO_PORT  5004   // TCP  - echo do do tre TCP
#define CLIENT_UDP_PORT 6003  // UDP  - cong cuc bo cua client de nhan echo

// ---- Thong so mac dinh ----------------------------------------------------
#define SERIAL_BAUD    115200
#define DEFAULT_SLEEP  false   // false = tat modem-sleep (do tre thap, on dinh)
#define MAX_PKT        1472    // payload UDP lon nhat khong phan manh (1500-20-8)
#define MAX_LAT_SAMPLES 1000   // so mau do tre toi da trong 1 lan chay

// ---- R-UDP (UDP tin cay do nhom tu thiet ke) -----------------------------
#define RUDP_RTO_MS    40      // thoi gian cho ACK truoc khi gui lai (ms)
#define RUDP_MAX_TRY   6       // so lan gui toi da (1 lan dau + 5 lan gui lai)
#define LAT_TIMEOUT_MS 1000    // UDP/TCP thuong: qua thoi gian nay coi la mat
#define LAT_JITTER_MS  110     // do tre: khoang nghi ngau nhien them 0..110 ms (xem esp32_client.ino)

// ---- Header chung cho goi du lieu (16 byte) -------------------------------
//  [0..3]  run_id  (UDP throughput) / magic (echo)
//  [4..7]  seq     so thu tu goi
//  [8..9]  len     tong do dai thong diep (byte) - dung cho TCP echo dong khung
//  [10..11] flags  du phong
//  [12..15] t_us   thoi diem gui (micros) - chi de tham khao
#define HDR_LEN        16
#define ECHO_MAGIC     0xEC40EC40UL
