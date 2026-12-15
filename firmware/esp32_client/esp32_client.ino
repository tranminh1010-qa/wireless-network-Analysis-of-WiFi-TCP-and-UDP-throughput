// ============================================================================
//  ESP32 CLIENT  -  Thiet bi phat / do dac
//  Du an: Phan tich throughput WiFi TCP va UDP tren ESP32
//  Nhom: Nguyen Ba Quan - Tran Anh Minh
//
//  Client nhan lenh tu PC qua Serial (115200), chay phep do, in ket qua dang CSV.
//  Moi lenh ket thuc bang dong "DONE" de script Python biet da xong.
//
//  LENH (go trong Serial Monitor hoac do serial_logger.py gui):
//   PING                              -> PONG
//   INFO                              -> INFO,ip,rssi,channel,txp_q,sleep
//   THR UDP <size> <dur_ms> [rate_kbps] -> do throughput UDP (rate 0 = bao hoa)
//   THR TCP <size> <dur_ms>           -> do throughput TCP (size = kich thuoc 1 lan write)
//   LAT UDP  <size> <count> [gap_ms]  -> do tre UDP (echo), mat goi neu qua LAT_TIMEOUT_MS
//   LAT RUDP <size> <count> [gap_ms]  -> do tre R-UDP (UDP + ACK + timeout + gui lai)
//   LAT TCP  <size> <count> [gap_ms]  -> do tre TCP, 1 lan write, NoDelay bat
//   LAT TCP2 <size> <count> [gap_ms]  -> TCP, 2 lan write (header+payload), NoDelay bat
//   LAT TCPNAGLE <size> <count> [gap_ms] -> TCP, 2 lan write, Nagle BAT (NoDelay tat)
//   SLEEP <0|1>                       -> tat/bat modem-sleep o CA HAI ESP32
//   TXP <q>                           -> cong suat phat client (q x 0.25 dBm; 78=19.5dBm)
//   RTXP <q>                          -> cong suat phat server
//   SERVER <ip>                       -> doi dia chi IP Server ngay (khong can nap lai), thu PING
//
//  DONG KET QUA:
//   RES,proto,size,dur_ms,rate_kbps,pkts_sent,send_fail,bytes_sent,pkts_recv,
//       bytes_recv,thr_kbps,loss_pct,src_fail_pct,rssi_c,rssi_s,txp_q,sleep
//   LS,proto,size,seq,rtt_us,tries          (tung mau do tre, rtt=-1 la mat)
//   LAT,proto,size,count,recv,loss_pct,mean_us,p50_us,p95_us,p99_us,jitter_us,
//       avg_tries,rssi_c,txp_q,sleep
// ============================================================================
#include <WiFi.h>
#include <WiFiUdp.h>
#include "config.h"
#include "esp_wifi.h"

// Khoang nghi giua 2 mau do tre = gap_ms + ngau nhien 0..LAT_JITTER_MS (ms).
// Khoang nghi co dinh (vd 10 ms) co the "khoa pha" voi chu ky beacon ~102 ms cua AP
// va cho do tre ao ~195 ms; ngau nhien hoa phu het chu ky beacon nen tranh duoc.
// Dat LAT_JITTER_MS = 0 trong config.h neu muon khoang nghi co dinh.
#ifndef LAT_JITTER_MS
#define LAT_JITTER_MS 110
#endif

IPAddress serverIP;
WiFiClient ctrl;
WiFiUDP udpData, udpLat;
static uint8_t txBuf[2048], rxBuf[2048];
static int32_t rttUs[MAX_LAT_SAMPLES];
static uint8_t triesArr[MAX_LAT_SAMPLES];
int txpQ = 78;
bool sleepOn = DEFAULT_SLEEP;

// Kieu du lieu phai khai bao TRUOC ham dau tien: Arduino IDE tu chen prototype
// ham len dau file, neu struct nam sau se bao loi "does not name a type".
struct SrvStats { uint32_t udpPkts, udpBytes, udpDur, tcpBytes, tcpDur; int rssi; bool ok; };

// Ep che do tiet kiem nang luong truc tiep bang esp_wifi_set_ps, va ap lai moi khi
// (tai) ket noi xong, de chac chan sleep=0 that su la WIFI_PS_NONE.
static void applyPs() { esp_wifi_set_ps(sleepOn ? WIFI_PS_MIN_MODEM : WIFI_PS_NONE); }
static void onGotIp(arduino_event_id_t) { applyPs(); }

// ----------------------------------------------------------------------------
//  Tien ich
// ----------------------------------------------------------------------------
String readLine(Stream& s, uint32_t timeoutMs) {
  String line;
  uint32_t t0 = millis();
  while (millis() - t0 < timeoutMs) {
    while (s.available()) {
      char c = (char)s.read();
      if (c == '\n') return line;
      if (c != '\r') line += c;
    }
    delay(1);
  }
  return "";
}

bool ctrlEnsure() {
  if (ctrl.connected()) return true;
  ctrl.stop();
  if (!ctrl.connect(serverIP, CTRL_PORT, 3000)) return false;
  ctrl.setNoDelay(true);
  return true;
}

String ctrlCmd(const String& cmd, uint32_t timeoutMs = 3000) {
  if (!ctrlEnsure()) return "";
  while (ctrl.available()) ctrl.read();      // bo du lieu cu
  ctrl.print(cmd + "\n");
  return readLine(ctrl, timeoutMs);
}

int avgRssi() {                              // trung binh 5 lan doc RSSI
  long s = 0;
  for (int i = 0; i < 5; i++) { s += WiFi.RSSI(); delay(10); }
  return (int)(s / 5);
}

SrvStats getStats() {
  SrvStats st = {0, 0, 0, 0, 0, 0, false};
  String r = ctrlCmd("STATS");
  unsigned long a, b, c, d, e; int f;
  if (sscanf(r.c_str(), "STATS %lu %lu %lu %lu %lu %d", &a, &b, &c, &d, &e, &f) == 6) {
    st = {(uint32_t)a, (uint32_t)b, (uint32_t)c, (uint32_t)d, (uint32_t)e, f, true};
  }
  return st;
}

void printRes(const char* proto, int size, uint32_t durMs, uint32_t rate,
              uint32_t pktsSent, uint32_t fail, uint32_t bytesSent,
              uint32_t pktsRecv, uint32_t bytesRecv, uint32_t rxDurUs,
              int rssiC, int rssiS) {
  // throughput tinh theo thoi gian nhan thuc te tai server (chinh xac hon)
  double durS = (rxDurUs > 100000) ? rxDurUs / 1e6 : durMs / 1000.0;
  double thrKbps = bytesRecv * 8.0 / 1000.0 / durS;
  double loss = 0, srcFail = 0;
  if (pktsSent > 0 && pktsRecv <= pktsSent) loss = 100.0 * (pktsSent - pktsRecv) / pktsSent;
  if (pktsSent + fail > 0) srcFail = 100.0 * fail / (pktsSent + fail);
  Serial.printf("RES,%s,%d,%lu,%lu,%lu,%lu,%lu,%lu,%lu,%.1f,%.3f,%.3f,%d,%d,%d,%d\n",
                proto, size, (unsigned long)durMs, (unsigned long)rate,
                (unsigned long)pktsSent, (unsigned long)fail, (unsigned long)bytesSent,
                (unsigned long)pktsRecv, (unsigned long)bytesRecv, thrKbps, loss, srcFail,
                rssiC, rssiS, txpQ, sleepOn);
}

// ----------------------------------------------------------------------------
//  E1-E3: THROUGHPUT UDP
// ----------------------------------------------------------------------------
void runThrUdp(int size, uint32_t durMs, uint32_t rateKbps) {
  size = constrain(size, 8, MAX_PKT);
  uint32_t id = esp_random() | 1;
  if (ctrlCmd("RESET " + String(id)) != "OK") { Serial.println("ERR,ctrl_reset"); return; }
  memset(txBuf, 0xA5, size);
  memcpy(txBuf, &id, 4);
  int rssiC = avgRssi();

  // rate > 0: gian cach giua 2 goi = size*8 bit / rate  (us = size*8000/rate_kbps)
  uint32_t intervalUs = rateKbps ? (uint32_t)((uint64_t)size * 8000ULL / rateKbps) : 0;
  uint32_t sent = 0, fail = 0, seq = 0;
  uint32_t t0 = millis(), next = micros();
  while (millis() - t0 < durMs) {
    if (intervalUs) {
      if ((int32_t)(micros() - next) < 0) continue;
      next += intervalUs;
    }
    memcpy(txBuf + 4, &seq, 4);
    seq++;
    udpData.beginPacket(serverIP, UDP_DATA_PORT);
    udpData.write(txBuf, size);
    if (udpData.endPacket()) sent++;
    else { fail++; delayMicroseconds(100); }   // bo dem lwIP day -> "mat tai nguon"
  }
  delay(500);                                  // cho goi cuoi toi noi
  SrvStats st = getStats();
  if (!st.ok) { Serial.println("ERR,ctrl_stats"); return; }
  printRes("UDP", size, durMs, rateKbps, sent, fail, sent * size,
           st.udpPkts, st.udpBytes, st.udpDur, rssiC, st.rssi);
}

// ----------------------------------------------------------------------------
//  E1-E3: THROUGHPUT TCP
// ----------------------------------------------------------------------------
void runThrTcp(int size, uint32_t durMs) {
  size = constrain(size, 8, MAX_PKT);
  uint32_t id = esp_random() | 1;
  if (ctrlCmd("RESET " + String(id)) != "OK") { Serial.println("ERR,ctrl_reset"); return; }
  memset(txBuf, 0xA5, size);
  int rssiC = avgRssi();

  WiFiClient c;
  if (!c.connect(serverIP, TCP_DATA_PORT, 3000)) { Serial.println("ERR,tcp_connect"); return; }
  c.setNoDelay(true);
  uint32_t writes = 0, sentB = 0;
  uint32_t t0 = millis();
  while (millis() - t0 < durMs) {
    size_t n = c.write(txBuf, size);
    if (n > 0) { sentB += n; writes++; }
    else { delay(1); if (!c.connected()) break; }
  }
  c.stop();
  delay(500);
  SrvStats st = getStats();
  if (!st.ok) { Serial.println("ERR,ctrl_stats"); return; }
  // TCP tin cay: khong co mat goi o tang ung dung -> pkts_sent = pkts_recv = 0
  printRes("TCP", size, durMs, 0, 0, 0, sentB, 0, st.tcpBytes, st.tcpDur, rssiC, st.rssi);
}

// ----------------------------------------------------------------------------
//  E4-E7: DO TRE
// ----------------------------------------------------------------------------
void fillEchoHeader(uint32_t seq, uint16_t len) {
  uint32_t magic = ECHO_MAGIC;
  memcpy(txBuf, &magic, 4);
  memcpy(txBuf + 4, &seq, 4);
  memcpy(txBuf + 8, &len, 2);
  uint32_t ts = micros();
  memcpy(txBuf + 12, &ts, 4);
}

// UDP thuong (maxTry = 1) va R-UDP (maxTry = RUDP_MAX_TRY, cho ACK RUDP_RTO_MS)
void latUdp(bool rudp, int size, int count, int gapMs) {
  int maxTry = rudp ? RUDP_MAX_TRY : 1;
  uint32_t tmo = rudp ? RUDP_RTO_MS : LAT_TIMEOUT_MS;
  while (udpLat.parsePacket() > 0) udpLat.read(rxBuf, sizeof(rxBuf));   // xa goi cu
  memset(txBuf, 0x5A, size);

  for (int i = 0; i < count; i++) {
    uint32_t tStart = micros();
    int32_t got = -1;
    int t;
    for (t = 1; t <= maxTry && got < 0; t++) {
      fillEchoHeader(i, size);
      udpLat.beginPacket(serverIP, UDP_ECHO_PORT);
      udpLat.write(txBuf, size);
      udpLat.endPacket();
      uint32_t w0 = millis();
      while (millis() - w0 < tmo) {
        if (udpLat.parsePacket() > 0) {
          int r = udpLat.read(rxBuf, sizeof(rxBuf));
          uint32_t m, s;
          memcpy(&m, rxBuf, 4); memcpy(&s, rxBuf + 4, 4);
          // chi chap nhan ACK dung so thu tu (bo ban sao tre cua lan gui truoc)
          if (r >= 8 && m == ECHO_MAGIC && s == (uint32_t)i) { got = (int32_t)(micros() - tStart); break; }
        }
      }
    }
    rttUs[i] = got;
    triesArr[i] = (uint8_t)(t - 1);
    delay(gapMs + (LAT_JITTER_MS > 0 ? (int)(esp_random() % (LAT_JITTER_MS + 1)) : 0));
  }
}

// mode: 0 = TCP (1 write, NoDelay) | 1 = TCP2 (2 write, NoDelay) | 2 = TCPNAGLE (2 write, Nagle)
bool latTcp(int mode, int size, int count, int gapMs) {
  WiFiClient c;
  if (!c.connect(serverIP, TCP_ECHO_PORT, 3000)) return false;
  c.setNoDelay(mode != 2);
  memset(txBuf, 0x5A, size);
  for (int i = 0; i < count; i++) {
    fillEchoHeader(i, size);
    uint32_t tStart = micros();
    if (mode == 0) c.write(txBuf, size);
    else { c.write(txBuf, HDR_LEN); c.write(txBuf + HDR_LEN, size - HDR_LEN); }
    int got = 0;
    uint32_t w0 = millis();
    while (got < size && millis() - w0 < LAT_TIMEOUT_MS) {
      int a = c.available();
      if (a > 0) { int r = c.read(rxBuf + got, a < size - got ? a : size - got); if (r > 0) got += r; }
    }
    rttUs[i] = (got == size) ? (int32_t)(micros() - tStart) : -1;
    triesArr[i] = 1;
    if (got != size) {                        // mat dong bo -> ket noi lai
      c.stop();
      if (!c.connect(serverIP, TCP_ECHO_PORT, 3000)) return false;
      c.setNoDelay(mode != 2);
    }
    delay(gapMs + (LAT_JITTER_MS > 0 ? (int)(esp_random() % (LAT_JITTER_MS + 1)) : 0));
  }
  c.stop();
  return true;
}

int cmpInt(const void* a, const void* b) {
  int32_t x = *(const int32_t*)a, y = *(const int32_t*)b;
  return (x > y) - (x < y);
}

void runLat(const String& proto, int size, int count, int gapMs) {
  count = constrain(count, 1, MAX_LAT_SAMPLES);
  size = constrain(size, 32, MAX_PKT);
  int rssiC = avgRssi();
  bool ok = true;
  if (proto == "UDP") latUdp(false, size, count, gapMs);
  else if (proto == "RUDP") latUdp(true, size, count, gapMs);
  else if (proto == "TCP") ok = latTcp(0, size, count, gapMs);
  else if (proto == "TCP2") ok = latTcp(1, size, count, gapMs);
  else if (proto == "TCPNAGLE") ok = latTcp(2, size, count, gapMs);
  else { Serial.println("ERR,unknown_proto"); return; }
  if (!ok) { Serial.println("ERR,tcp_connect"); return; }

  // In tung mau (de ve CDF) + tinh thong ke tom tat
  static int32_t sorted[MAX_LAT_SAMPLES];
  int n = 0; double sum = 0, jit = 0, triesSum = 0; int jn = 0; int32_t prev = -1;
  for (int i = 0; i < count; i++) {
    Serial.printf("LS,%s,%d,%d,%ld,%d\n", proto.c_str(), size, i, (long)rttUs[i], triesArr[i]);
    triesSum += triesArr[i];
    if (rttUs[i] >= 0) {
      sorted[n++] = rttUs[i];
      sum += rttUs[i];
      if (prev >= 0) { jit += abs(rttUs[i] - prev); jn++; }
      prev = rttUs[i];
    }
  }
  qsort(sorted, n, sizeof(int32_t), cmpInt);
  auto pct = [&](double p) -> long { return n ? (long)sorted[min(n - 1, (int)(p * n))] : -1; };
  Serial.printf("LAT,%s,%d,%d,%d,%.2f,%.0f,%ld,%ld,%ld,%.0f,%.2f,%d,%d,%d\n",
                proto.c_str(), size, count, n, 100.0 * (count - n) / count,
                n ? sum / n : -1.0, pct(0.50), pct(0.95), pct(0.99),
                jn ? jit / jn : 0.0, triesSum / count, rssiC, txpQ, sleepOn);
}

// ----------------------------------------------------------------------------
//  Xu ly lenh tu Serial
// ----------------------------------------------------------------------------
void handleCmd(String line) {
  char a[16] = {0}, b[16] = {0};
  long p1 = 0, p2 = 0, p3 = 0;
  int k = sscanf(line.c_str(), "%15s %15s %ld %ld %ld", a, b, &p1, &p2, &p3);
  String cmd(a), arg(b);

  if (cmd == "PING") Serial.println("PONG");
  else if (cmd == "INFO") {
    Serial.printf("INFO,%s,%d,%d,%d,%d\n", WiFi.localIP().toString().c_str(),
                  avgRssi(), (int)WiFi.channel(), txpQ, sleepOn);
  }
  else if (cmd == "THR" && k >= 4) {
    if (arg == "UDP") runThrUdp(p1, p2, k >= 5 ? p3 : 0);
    else if (arg == "TCP") runThrTcp(p1, p2);
    else Serial.println("ERR,proto");
  }
  else if (cmd == "LAT" && k >= 4) runLat(arg, p1, p2, k >= 5 ? p3 : 20);
  else if (cmd == "SLEEP" && k >= 2) {
    sleepOn = atoi(b) != 0;
    WiFi.setSleep(sleepOn);
    applyPs();
    String r = ctrlCmd("SLEEP " + String(sleepOn ? 1 : 0));
    Serial.printf("OK,sleep=%d,server=%s\n", sleepOn, r.c_str());
    delay(1000);                               // cho trang thai on dinh
  }
  else if (cmd == "TXP" && k >= 2) {
    txpQ = atoi(b);
    WiFi.setTxPower((wifi_power_t)txpQ);
    Serial.printf("OK,txp_q=%d (%.2f dBm)\n", txpQ, txpQ / 4.0);
    delay(1000);
  }
  else if (cmd == "RTXP" && k >= 2) {
    String r = ctrlCmd("TXP " + String(atoi(b)));
    Serial.printf("OK,server_txp=%s\n", r.c_str());
  }
  else if (cmd == "PS") {                          // che do tiet kiem nang luong THAT cua 2 mach
    wifi_ps_type_t m = WIFI_PS_NONE;
    esp_wifi_get_ps(&m);                           // 0 = NONE, 1 = MIN_MODEM, 2 = MAX_MODEM
    String r = ctrlCmd("PS");
    Serial.printf("PS,client=%d,server=%s,flag=%d\n", (int)m, r.c_str(), sleepOn);
  }
  else if (cmd == "SERVER" && k >= 2) {          // doi IP Server khong can nap lai
    IPAddress ip;
    if (ip.fromString(arg)) {
      serverIP = ip;
      ctrl.stop();
      String pong = ctrlCmd("PING");
      Serial.printf("OK,server=%s,ctrl=%s\n", serverIP.toString().c_str(),
                    pong == "PONG" ? "OK" : "FAIL");
    } else Serial.println("ERR,ip");
  }
  else Serial.println("ERR,bad_command");
  Serial.println("DONE");
}

void setup() {
  Serial.begin(SERIAL_BAUD);
  delay(300);
  Serial.println("\n=== ESP32 CLIENT - TCP/UDP throughput & latency ===");
  serverIP.fromString(SERVER_IP_STR);
  WiFi.mode(WIFI_STA);
  WiFi.onEvent(onGotIp, ARDUINO_EVENT_WIFI_STA_GOT_IP);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) { delay(300); Serial.print("."); }
  WiFi.setSleep(sleepOn);
  applyPs();
  WiFi.setAutoReconnect(true);
  WiFi.setTxPower((wifi_power_t)txpQ);
  udpData.begin(6002);
  udpLat.begin(CLIENT_UDP_PORT);
  Serial.printf("\nIP: %s | RSSI: %d dBm | kenh: %d | server: %s\n",
                WiFi.localIP().toString().c_str(), (int)WiFi.RSSI(),
                (int)WiFi.channel(), SERVER_IP_STR);
  String pong = ctrlCmd("PING");
  Serial.printf("Kenh dieu khien: %s\n", pong == "PONG" ? "OK" : "KHONG KET NOI DUOC SERVER!");
  Serial.println("READY");
}

void loop() {
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.length()) handleCmd(line);
  }
}
