# -*- coding: utf-8 -*-
"""
SuperMini nRF52840 + CircuitPython 10.0.3
Sensors: SHT45 (温湿度) + BMP280 (气压)
BLE: Adafruit BLE Library + Nordic UART Service (小程序兼容)
协议: JSON 格式 {"t":温度,"h":湿度,"p":气压,"v":电压,"ts":时间戳}
"""

import board
import busio
import digitalio
import analogio
import time
import struct
import json
import microcontroller

# ------------------- 可調參數 -------------------
SEND_INTERVAL_MS = 500      # 数据采集间隔
LED_FLASH_MS     = 30       # LED 闪烁时长
DEVICE_NAME      = "THB"
ADC_REF_VOLTAGE  = 0.6      # ADC 参考电压
SEA_LEVEL_PRESSURE = 1013.25
NVM_MAGIC = 0xA5            # NVM 校验位
# -----------------------------------------------


# ---------- I2C ----------
i2c = busio.I2C(board.SCL, board.SDA, frequency=100000)

print("\n>>> I2C 扫描...")
while not i2c.try_lock():
    pass
devices = i2c.scan()
i2c.unlock()
print(f"发现设备: {[hex(d) for d in devices]}")

# ---------- 传感器初始化 ----------
try:
    import adafruit_sht4x
    sht = adafruit_sht4x.SHT4x(i2c)
    # SHT45 精度选项: low/medium/high/heated (需要确认库版本支持)
    # sht.mode = adafruit_sht4x.Mode.HIGH  # 注释掉，用默认模式
    SHT_OK = True
    print("✓ SHT45 初始化成功")
except Exception as e:
    SHT_OK = False
    print(f"✗ SHT45: {e}")

try:
    import adafruit_bmp280
    bmp = adafruit_bmp280.Adafruit_BMP280_I2C(i2c, address=0x77)
    _ = bmp.temperature
    BMP_OK = True
    print("✓ BMP280 @0x77 初始化成功")
except:
    try:
        bmp = adafruit_bmp280.Adafruit_BMP280_I2C(i2c, address=0x76)
        bmp.sea_level_pressure = SEA_LEVEL_PRESSURE
        _ = bmp.temperature
        BMP_OK = True
        print("✓ BMP280 @0x76 初始化成功")
    except Exception as e:
        BMP_OK = False
        print(f"✗ BMP280: {e}")

# ---------- 初始化 LED & ADC ----------
try:
    led = digitalio.DigitalInOut(board.LED)
except AttributeError:
    led = digitalio.DigitalInOut(board.D13)
led.direction = digitalio.Direction.OUTPUT
led.value = False

adc = analogio.AnalogIn(board.AIN0)
ADC_MAX = 16383  # 14-bit
samples = []
FILTER = 16

# -------- 独立滤波参数 --------
FILTER_SIZE_TEMP = 16   # 温度滤波点数
FILTER_SIZE_HUMI = 64   # 湿度滤波点数
FILTER_SIZE_PRES = 16   # 气压滤波点数
# -------------------------------

# 传感器数据平滑队列
temp_history = []
humi_history = []
pres_history = []

def get_average(history, new_val, filter_size):
    history.append(new_val)
    if len(history) > filter_size:
        history.pop(0)
    return sum(history) / len(history) if history else 0

# ---------- BLE 初始化 (使用 adafruit_ble) ----------
try:
    import adafruit_ble
    from adafruit_ble.advertising.standard import ProvideServicesAdvertisement
    from adafruit_ble.services.nordic import UARTService
    
    ble = adafruit_ble.BLERadio()
    ble.name = DEVICE_NAME
    
    uart = UARTService()
    advertisement = ProvideServicesAdvertisement(uart)
    # 使用 short_name 确保设备名能被发现
    advertisement.short_name = DEVICE_NAME
    
    BLE_OK = True
    print(f"✓ BLE 已启动: {DEVICE_NAME} (advertising...)")
    
except Exception as e:
    BLE_OK = False
    print(f"✗ BLE 失败: {e}")

# 校准偏移值加载
cal = {'t': 0.0, 'h': 0.0, 'p': 0.0}

try:
    if microcontroller.nvm[0] == NVM_MAGIC:
        cal_data = struct.unpack('<fff', microcontroller.nvm[1:13])
        cal['t'], cal['h'], cal['p'] = cal_data
        print(f"✓ 已从 NVM 加载保存的校准值: T:{cal['t']:+.2f} H:{cal['h']:+.2f} P:{cal['p']:+.2f}")
    else:
        print("ℹ NVM 无历史校准数据")
except Exception as e:
    print(f"✗ NVM 加载失败: {e}")

# 启动信息
print("\n" + "="*45)
print(f"传感器数据流 | SHT:{'OK' if SHT_OK else 'FAIL'} | BMP:{'OK' if BMP_OK else 'FAIL'} | BLE:{'OK' if BLE_OK else 'FAIL'}")
print("="*45)
print("格式: voltage,temp,humidity,pressure")
print("BLE发送: JSON 格式数据\n")


# ==================================================
# 主循环
# ==================================================
while True:
    # --- BLE 连接管理 ---
    if BLE_OK and not ble.connected:
        if not ble.advertising:
            print("开始 BLE 广播...")
            ble.start_advertising(advertisement)
        while not ble.connected:
            led.value = True
            time.sleep(0.1)
            led.value = False
            time.sleep(0.9)
        print("✓ 蓝牙已连接！")
        ble.stop_advertising()
    
    # --- ADC 采集 & 滤波 ---
    samples.append(adc.value & ADC_MAX)
    if len(samples) > FILTER:
        samples.pop(0)
    voltage = (sum(samples) / len(samples) / ADC_MAX) * ADC_REF_VOLTAGE
    
    # --- 传感器数据采集 ---
    raw_sht_temp = 0.0
    raw_humidity = 0.0
    raw_bmp_temp = 0.0  
    raw_pressure = 0.0
    altitude = 0.0
    
    if SHT_OK:
        try:
            raw_sht_temp, raw_humidity = sht.measurements
        except Exception as e:
            pass
            
    if BMP_OK:
        try:
            raw_bmp_temp = bmp.temperature
            raw_pressure = bmp.pressure
            altitude = bmp.altitude
        except Exception as e:
            pass
    
    # 温度融合 (原始值)
    raw_temp = (raw_sht_temp + raw_bmp_temp) / 2.0 if (raw_sht_temp and raw_bmp_temp) else (raw_sht_temp or raw_bmp_temp)
    
    # --- 滑动平均滤波后再应用校准偏移 ---
    temp = get_average(temp_history, raw_temp, FILTER_SIZE_TEMP) + cal['t']
    humidity = get_average(humi_history, raw_humidity, FILTER_SIZE_HUMI) + cal['h']
    pressure = get_average(pres_history, raw_pressure, FILTER_SIZE_PRES) + cal['p']

    # --- 串口输出 (CSV 格式) ---
    print(f"{voltage:.3f},{temp:.2f},{ humidity:.2f},{pressure:.2f},{altitude:.1f}")
    
    # --- BLE 数据发送 ---
    if BLE_OK and ble.connected:
        try:
            # 检查是否有校准数据接收
            data = uart.read(17)
            if data and len(data) >= 17:
                try:
                    cal_type = data[0]
                    if cal_type == 0:  # 全部校准
                        cal['t'] = struct.unpack('<f', data[1:5])[0]
                        cal['h'] = struct.unpack('<f', data[5:9])[0]
                        cal['p'] = struct.unpack('<f', data[13:17])[0]
                        print(f"[校准] T:{cal['t']:+.2f} H:{cal['h']:+.2f} P:{cal['p']:+.2f}")
                        # 持久化到 NVM
                        try:
                            microcontroller.nvm[0] = NVM_MAGIC
                            microcontroller.nvm[1:13] = struct.pack('<fff', cal['t'], cal['h'], cal['p'])
                            print("✓ 校准值已保存到 NVM")
                        except Exception as nvm_err:
                            print(f"✗ NVM 写入失败: {nvm_err}")
                except Exception as e:
                    pass
            
            # 发送传感器数据 (JSON 格式给小程序)
            payload = {
                "t": round(temp, 2),      # 滤波后的温度
                "h": round(humidity, 2),  # 滤波后的湿度
                "p": round(pressure, 2),  # 滤波后的气压
                "v": round(voltage, 3),   # 电压
                "ts": int(time.monotonic() * 1000)  # 时间戳
            }
            json_line = json.dumps(payload) + "\n"
            uart.write(json_line.encode('utf-8'))
            
        except Exception as e:
            print(f"[BLE Error] {e}")
    
    # --- LED 闪烁 ---
    if LED_FLASH_MS:
        led.value = True
        time.sleep(LED_FLASH_MS / 1000.0)
        led.value = False
    
    time.sleep(SEND_INTERVAL_MS / 1000.0)
