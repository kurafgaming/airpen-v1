---

### 2. `hardware/BOM.md`

```markdown
# Bill of Materials & Wiring (`airpen-v1`)

## Parts List

| Component | Spec / Model | Qty | Purpose |
| :--- | :--- | :---: | :--- |
| Microcontroller | ESP32-C3 SuperMini | 1 | BLE telemetry & GPIO control |
| 6-Axis IMU | GY-521 (MPU-6050) | 1 | Tilt brush size & shake-to-clear |
| IR Emitter | TSAL620 940nm 5mm IR LED | 1 | Optical tracking beacon |
| Resistor | 100Ω 1/4W | 1 | Limits IR LED current (~18mA @ 3.3V) |
| Trigger Switch | 6×6mm Tactile Push Button | 1 | Thumb draw/click trigger |
| Battery | 3.7V 300mAh LiPo | 1 | Ring power |
| Charger | TP4056 Type-C Module | 1 | USB-C charging & protection |
| Camera | Havit HN25G 720p USB Webcam | 1 | Optical IR tracking |
| Prototyping | Breadboard + Jumper Wires | 1 | Bench testing before ring assembly |

## ESP32-C3 SuperMini Pinout

| Signal | ESP32-C3 Pin | Connected To |
| :--- | :--- | :--- |
| `3.3V` | `3V3` | MPU-6050 `VCC` |
| `GND` | `GND` | MPU-6050 `GND`, Button (side 2), IR LED `-` (short leg) |
| `SDA` | `GPIO 8` | MPU-6050 `SDA` |
| `SCL` | `GPIO 9` | MPU-6050 `SCL` |
| `BTN` | `GPIO 4` | Tactile Button (side 1, uses internal pull-up) |
| `IR_LED` | `GPIO 5` | `100Ω` resistor → IR LED `+` (long leg) |

## Power Wiring
- `LiPo (+)` → `TP4056 B+`, `LiPo (-)` → `TP4056 B-`
- `TP4056 OUT+` → `ESP32-C3 5V` (or `VIN`), `TP4056 OUT-` → `ESP32-C3 GND`
- **Important:** Disconnect the battery switch/lead before plugging USB-C directly into the ESP32-C3 for flashing.
