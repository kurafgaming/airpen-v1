#include <Wire.h>
#include <BLE.h>

// Pin definitions (ESP32-C3 SuperMini)
const int BTN_PIN = 4;
const int IR_LED  = 5;
const int SDA_PIN = 8;
const int SCL_PIN = 9;

// MPU-6050 I2C address
const uint8_t MPU_ADDR = 0x68;

// BLE UUIDs (Nordic UART style)
#define SERVICE_UUID        "6E400001-B5A3-F393-E0A9-E50E24DCCA9E"
#define CHARACTERISTIC_UUID "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"

BLECharacteristic txChar;
bool deviceConnected = false;

void initMPU() {
  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x6B); // PWR_MGMT_1 register
  Wire.write(0);    // Wake up MPU-6050
  Wire.endTransmission(true);
}

void readMPU(int16_t &ax, int16_t &ay, int16_t &az, int16_t &gx, int16_t &gy, int16_t &gz) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x3B);
  Wire.endTransmission(false);
  Wire.requestFrom(MPU_ADDR, (uint8_t)14, (uint8_t)true);

  ax = (Wire.read() << 8) | Wire.read();
  ay = (Wire.read() << 8) | Wire.read();
  az = (Wire.read() << 8) | Wire.read();
  Wire.read(); Wire.read(); // Skip temperature
  gx = (Wire.read() << 8) | Wire.read();
  gy = (Wire.read() << 8) | Wire.read();
  gz = (Wire.read() << 8) | Wire.read();
}

void setup() {
  Serial.begin(115200);
  pinMode(BTN_PIN, INPUT_PULLUP);
  pinMode(IR_LED, OUTPUT);
  digitalWrite(IR_LED, HIGH); // Keep IR LED on for hover tracking

  initMPU();

  BTStatus status = BLE.begin("AirPen-v1");
  if (!status) {
    Serial.printf("BLE init failed: %s\n", status.toString());
    return;
  }

  BLEServer server = BLE.createServer();
  server.onConnect([](BLEServer srv, const BLEConnInfo &conn) {
    deviceConnected = true;
    Serial.printf("Connected: %s\n", conn.getAddress().toString().c_str());
  });
  server.onDisconnect([](BLEServer srv, const BLEConnInfo &conn, uint8_t reason) {
    deviceConnected = false;
    Serial.printf("Disconnected (reason 0x%02X)\n", reason);
    BLE.getAdvertising().start();
  });

  BLEService svc = server.createService(SERVICE_UUID);
  txChar = svc.createCharacteristic(
    CHARACTERISTIC_UUID,
    BLEProperty::Read | BLEProperty::Notify,
    BLEPermission::ReadOpen
  );

  server.start();

  BLEAdvertising adv = BLE.getAdvertising();
  adv.addServiceUUID(SERVICE_UUID);
  adv.start();

  Serial.println("AirPen v1 BLE ready");
}

void loop() {
  bool drawing = (digitalRead(BTN_PIN) == LOW);

  int16_t ax, ay, az, gx, gy, gz;
  readMPU(ax, ay, az, gx, gy, gz);

  String payload;
  if (abs(gx) > 25000 || abs(gy) > 25000) {
    payload = "CLEAR";
  } else {
    int brush = constrain(map(ax, -16000, 16000, 2, 12), 2, 12);
    payload = String(drawing ? 1 : 0) + "," + String(brush);
  }

  Serial.println(payload);
  if (deviceConnected && txChar) {
    txChar.setValue(payload.c_str());
    txChar.notify();
  }

  delay(payload == "CLEAR" ? 300 : 30);
}
