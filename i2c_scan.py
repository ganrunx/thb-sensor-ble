# I2C 扫描工具 - 用来检查总线上的设备地址
import board
import busio

i2c = busio.I2C(board.SCL, board.SDA)

print("正在扫描 I2C 总线...")
while not i2c.try_lock():
    pass

try:
    devices = i2c.scan()
    print(f"发现 {len(devices)} 个设备:")
    for addr in devices:
        print(f"  地址: 0x{addr:02X} ({addr})")
        if addr == 0x38:
            print("    → 可能是 AHT20")
        elif addr in [0x76, 0x77]:
            print("    → 可能是 BMP280/BME280")
        elif addr == 0x50:
            print("    → 可能是 EEPROM")
finally:
    i2c.unlock()

print("\n常见地址参考:")
print("  0x38 = AHT20/AHT10")
print("  0x76 = BMP280 (SDO=GND) / BME280")
print("  0x77 = BMP280 (SDO=VCC)")
