# THB Sensor BLE

基于 SuperMini nRF52840 的温湿度气压传感器，带 BLE 蓝牙数据传输。

## 硬件

- **主控**: SuperMini nRF52840 (nRF52840 芯片)
- **固件**: CircuitPython 10.0.3
- **传感器**: 
  - SHT45 (温湿度，I2C 地址 0x44)
  - BMP280 (气压，I2C 地址 0x76/0x77)

## 功能

- ✅ 温湿度数据采集 (SHT45)
- ✅ 气压数据采集 (BMP280)
- ✅ ADC 电池电压监测
- ✅ BLE Nordic UART Service (小程序兼容)
- ✅ 数据滑动平均滤波
- ✅ NVM 校准数据存储

## BLE 数据格式

```json
{
  "t": 25.32,      // 温度 (°C)
  "h": 65.45,      // 湿度 (%)
  "p": 1013.25,    // 气压 (hPa)
  "v": 3.73,       // 电压 (V)
  "ts": 1234567890 // 时间戳 (ms)
}
```

## 文件说明

| 文件 | 说明 |
|------|------|
| `code.py` | 主程序 |
| `i2c_scan.py` | I2C 设备扫描工具 |

## 依赖库

- `adafruit_sht4x.mpy`
- `adafruit_bmp280.mpy`
- `adafruit_ble`
- `adafruit_bus_device`

## 引脚定义

- SCL: `board.SCL`
- SDA: `board.SDA`
- LED: `board.LED` (或 `board.D13`)
- ADC: `board.AIN0` (电池电压)

## 校准

支持通过 BLE 接收校准偏移值，格式为 17 字节二进制数据：
- Byte 0: 校准类型 (0=全部)
- Bytes 1-4: 温度偏移 (float)
- Bytes 5-8: 湿度偏移 (float)
- Bytes 9-12: 预留
- Bytes 13-16: 气压偏移 (float)
