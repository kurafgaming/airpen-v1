#include <Wire.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>

// Pin definitions (ESP32-C3 SuperMini)
const int BTN_PIN = 4;
const int IR_LED  = 5;
const int SDA_PIN = 8;
const int SCL_PIN = 9;

// MPU-6050 I2C address & registers
const uint8_t MPU_ADDR = 0x68;

// BLE UUIDs
#define SERVICE_UUID        "6E400001-B5A3-F393-E0A9-E50E24DCCA9E"
#define CHARACTERISTIC_UUID "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"

BLECharacteristic* pCharacteristic = nullptr;
bool deviceConnected = false;

class ServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer* pServer) override { deviceConnected = true; }
  void onDisconnect(BLEServer* pServer) override {
    deviceConnected = false;
    pServer->startAdvertising();
  }
};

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

  BLEDevice::init("AirPen-v1");
  BLEServer* pServer = BLEDevice::createServer();
  pServer->setCallbacks(new ServerCallbacks());

  BLEService* pService = pServer->createService(SERVICE_UUID);
  pCharacteristic = pService->createCharacteristic(
    CHARACTERISTIC_UUID,
    BLECharacteristic::PROPERTY_NOTIFY
  );
  pCharacteristic->addDescriptor(new BLE2902());
  pService->start();
  pServer->getAdvertising()->start();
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
  if (deviceConnected && pCharacteristic != nullptr) {
    pCharacteristic->setValue(payload.c_str());
    pCharacteristic->notify();
  }

  delay(payload == "CLEAR" ? 300 : 30);
}
