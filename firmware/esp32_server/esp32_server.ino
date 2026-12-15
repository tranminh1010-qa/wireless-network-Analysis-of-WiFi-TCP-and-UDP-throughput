// ============================================================================
//  ESP32 SERVER  -  Thiet bi thu / phan xa (echo)
//  Du an: Phan tich throughput WiFi TCP va UDP tren ESP32
//  Nhom: Nguyen Ba Quan - Tran Anh Minh
//
//  Chuc nang (chay dong thoi, khong chan - non-blocking):
//   1. Kenh dieu khien TCP :5000  (lenh dang text, ket thuc bang '\n')
//        RESET <run_id>  -> xoa bo dem, tra "OK"
//        STATS           -> "STATS udp_pkts udp_bytes udp_dur_us tcp_bytes tcp_dur_us rssi"
//        SLEEP <0|1>     -> tat/bat modem-sleep, tra "OK"
//        TXP <q>         -> dat cong suat phat (don vi 0.25 dBm, vd 78 = 19.5 dBm)
//        PING            -> "PONG"
//   2. Bo nhan luong TCP :5001  (dem byte, ghi thoi diem byte dau/cuoi)
//   3. Bo nhan goi UDP   :5002  (dem goi co run_id hop le)
//   4. Echo UDP          :5003  (gui tra nguyen goi - dung cho UDP va R-UDP)
//   5. Echo TCP          :5004  (gom DU 1 thong diep theo truong len roi moi gui tra)
//   6. Moi 1 giay in dong MON ra Serial -> chup anh lam minh chung trong bao cao
//
//  Tuong thich Arduino-ESP32 core 2.x va 3.x
// ============================================================================
#include <WiFi.h>
#include <WiFiUdp.h>
#include "config.h"
#include "esp_wifi.h"

WiFiServer ctrlSrv(CTRL_PORT);
WiFiServer tcpSinkSrv(TCP_DATA_PORT);
WiFiServer tcpEchoSrv(TCP_ECHO_PORT);
WiFiClient ctrlCli, sinkCli, echoCli;
WiFiUDP udpSink, udpEcho;

static uint8_t rxBuf[2048];

// ---- Bo dem cho phep do --------------------------------------------------
uint32_t runId = 0;
uint32_t udpPkts = 0, udpBytes = 0, udpFirstUs = 0, udpLastUs = 0;
uint32_t tcpBytes = 0, tcpFirstUs = 0, tcpLastUs = 0;

// ---- Bo dem giam sat moi giay -------------------------------------------
uint32_t monUdpBytes = 0, monTcpBytes = 0, monT0 = 0;

// ---- Trang thai kenh dieu khien va TCP echo -----------------------------
String ctrlLine;
static uint8_t echoMsg[2048];
size_t echoLen = 0;
bool sleepOn = DEFAULT_SLEEP;

// Ep che do tiet kiem nang luong truc tiep bang esp_wifi_set_ps, va ap lai moi khi
// (tai) ket noi xong, de chac chan sleep=0 that su la WIFI_PS_NONE.
static void applyPs() { esp_wifi_set_ps(sleepOn ? WIFI_PS_MIN_MODEM : WIFI_PS_NONE); }
static void onGotIp(arduino_event_id_t) { applyPs(); }

void resetStats(uint32_t id) {
  runId = id;
  udpPkts = udpBytes = udpFirstUs = udpLastUs = 0;
  tcpBytes = tcpFirstUs = tcpLastUs = 0;
}

void ctrlReply(const String& s) {
  if (ctrlCli && ctrlCli.connected()) ctrlCli.print(s + "\n");
}

void processCmd(String cmd) {
  cmd.trim();
  if (cmd.startsWith("RESET")) {
    resetStats((uint32_t)strtoul(cmd.substring(6).c_str(), nullptr, 10));
    ctrlReply("OK");
  } else if (cmd == "STATS") {
    char out[128];
    uint32_t udpDur = (udpPkts > 1) ? (udpLastUs - udpFirstUs) : 0;
    uint32_t tcpDur = (tcpBytes > 0) ? (tcpLastUs - tcpFirstUs) : 0;
    snprintf(out, sizeof(out), "STATS %lu %lu %lu %lu %lu %d",
             (unsigned long)udpPkts, (unsigned long)udpBytes, (unsigned long)udpDur,
             (unsigned long)tcpBytes, (unsigned long)tcpDur, (int)WiFi.RSSI());
    ctrlReply(out);
  } else if (cmd.startsWith("SLEEP")) {
    sleepOn = cmd.substring(6).toInt() != 0;
    WiFi.setSleep(sleepOn);
    applyPs();
    Serial.printf("[CTRL] modem-sleep = %d\n", sleepOn);
    ctrlReply("OK");
  } else if (cmd == "PS") {
    wifi_ps_type_t m = WIFI_PS_NONE;
    esp_wifi_get_ps(&m);
    ctrlReply(String((int)m));
  } else if (cmd.startsWith("TXP")) {
    int q = cmd.substring(4).toInt();
    WiFi.setTxPower((wifi_power_t)q);
    Serial.printf("[CTRL] tx power = %.2f dBm\n", q / 4.0);
    ctrlReply("OK");
  } else if (cmd == "PING") {
    ctrlReply("PONG");
  } else {
    ctrlReply("ERR");
  }
}

// ---- 1. Kenh dieu khien --------------------------------------------------
void handleCtrl() {
  WiFiClient n = ctrlSrv.available();
  if (n) { ctrlCli.stop(); ctrlCli = n; ctrlCli.setNoDelay(true); ctrlLine = ""; }
  while (ctrlCli && ctrlCli.available()) {
    char ch = (char)ctrlCli.read();
    if (ch == '\n') { processCmd(ctrlLine); ctrlLine = ""; }
    else if (ch != '\r' && ctrlLine.length() < 100) ctrlLine += ch;
  }
}

// ---- 2. Bo nhan luong TCP -----------------------------------------------
void handleTcpSink() {
  WiFiClient n = tcpSinkSrv.available();
  if (n) { sinkCli.stop(); sinkCli = n; }
  if (!sinkCli) return;
  int a;
  while ((a = sinkCli.available()) > 0) {
    int r = sinkCli.read(rxBuf, a < (int)sizeof(rxBuf) ? a : (int)sizeof(rxBuf));
    if (r <= 0) break;
    uint32_t now = micros();
    if (tcpBytes == 0) tcpFirstUs = now;
    tcpLastUs = now;
    tcpBytes += r;
    monTcpBytes += r;
  }
}

// ---- 3. Bo nhan goi UDP --------------------------------------------------
void handleUdpSink() {
  int len;
  while ((len = udpSink.parsePacket()) > 0) {
    int r = udpSink.read(rxBuf, sizeof(rxBuf));
    monUdpBytes += (r > 0 ? r : 0);
    if (r < 8) continue;
    uint32_t id; memcpy(&id, rxBuf, 4);
    if (id != runId) continue;            // bo goi cua lan do truoc
    uint32_t now = micros();
    if (udpPkts == 0) udpFirstUs = now;
    udpLastUs = now;
    udpPkts++;
    udpBytes += r;
  }
}

// ---- 4. Echo UDP ----------------------------------------------------------
void handleUdpEcho() {
  int len;
  while ((len = udpEcho.parsePacket()) > 0) {
    int r = udpEcho.read(rxBuf, sizeof(rxBuf));
    if (r <= 0) continue;
    udpEcho.beginPacket(udpEcho.remoteIP(), udpEcho.remotePort());
    udpEcho.write(rxBuf, r);
    udpEcho.endPacket();
  }
}

// ---- 5. Echo TCP (dong khung theo truong len trong header) ----------------
void handleTcpEcho() {
  WiFiClient n = tcpEchoSrv.available();
  if (n) { echoCli.stop(); echoCli = n; echoCli.setNoDelay(true); echoLen = 0; }
  if (!echoCli) return;
  int a;
  while ((a = echoCli.available()) > 0 && echoLen < sizeof(echoMsg)) {
    int room = sizeof(echoMsg) - echoLen;
    int r = echoCli.read(echoMsg + echoLen, a < room ? a : room);
    if (r <= 0) break;
    echoLen += r;
  }
  // Gui tra tung thong diep hoan chinh
  while (echoLen >= HDR_LEN) {
    uint16_t msgLen; memcpy(&msgLen, echoMsg + 8, 2);
    if (msgLen < HDR_LEN || msgLen > sizeof(echoMsg)) { echoLen = 0; break; } // hong khung
    if (echoLen < msgLen) break;          // chua du, cho them
    echoCli.write(echoMsg, msgLen);
    memmove(echoMsg, echoMsg + msgLen, echoLen - msgLen);
    echoLen -= msgLen;
  }
}

// ---- 6. Giam sat moi giay -----------------------------------------------
void monitor() {
  uint32_t now = millis();
  if (now - monT0 < 1000) return;
  float dt = (now - monT0) / 1000.0f;
  Serial.printf("MON t=%lus udp=%.0f kbps tcp=%.0f kbps rssi=%d dBm sleep=%d\n",
                (unsigned long)(now / 1000), monUdpBytes * 8 / 1000.0f / dt,
                monTcpBytes * 8 / 1000.0f / dt, (int)WiFi.RSSI(), sleepOn);
  monUdpBytes = monTcpBytes = 0;
  monT0 = now;
}

void setup() {
  Serial.begin(SERIAL_BAUD);
  delay(300);
  Serial.println("\n=== ESP32 SERVER - TCP/UDP throughput & latency ===");
  WiFi.mode(WIFI_STA);
  WiFi.onEvent(onGotIp, ARDUINO_EVENT_WIFI_STA_GOT_IP);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.print("Dang ket noi WiFi");
  while (WiFi.status() != WL_CONNECTED) { delay(300); Serial.print("."); }
  WiFi.setSleep(sleepOn);
  applyPs();
  WiFi.setAutoReconnect(true);
  Serial.printf("\nIP: %s  | RSSI: %d dBm | kenh: %d | MAC: %s\n",
                WiFi.localIP().toString().c_str(), (int)WiFi.RSSI(),
                (int)WiFi.channel(), WiFi.macAddress().c_str());
  Serial.println(">> Dien IP tren vao SERVER_IP_STR trong config.h cua CLIENT");

  ctrlSrv.begin();    ctrlSrv.setNoDelay(true);
  tcpSinkSrv.begin();
  tcpEchoSrv.begin(); tcpEchoSrv.setNoDelay(true);
  udpSink.begin(UDP_DATA_PORT);
  udpEcho.begin(UDP_ECHO_PORT);
  monT0 = millis();
}

void loop() {
  handleUdpEcho();     // uu tien echo de do tre chinh xac
  handleTcpEcho();
  handleUdpSink();
  handleTcpSink();
  handleCtrl();
  monitor();
}
