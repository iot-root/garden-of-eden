# coding=utf-8
import os
import sys
import time

import smbus
from ina219 import INA219, DeviceRangeError

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))
import config

SHUNT_OHMS = 0.08
INA219_ADDRESS = config.INA219_ADDRESS


def is_ina219_present(address):
    try:
        bus = smbus.SMBus(1)  # Use SMBus(0) for older versions of Raspberry Pi
        bus.read_byte_data(address, 0)  # Try to read a byte from the specified address
        return True  # If no exception is raised, the device is present
    except Exception:
        return False


def fetch_ina219_data():
    data = {}
    if is_ina219_present(INA219_ADDRESS):  # Check if the INA219 is present
        try:
            # busnum=1 is passed explicitly: the underlying Adafruit_GPIO
            # library tries to auto-detect the Pi's I2C bus by parsing the
            # "Hardware" line of /proc/cpuinfo, but 64-bit Raspberry Pi OS /
            # Debian kernels no longer expose that line, so auto-detect
            # raises "Could not determine default I2C bus for platform."
            # even though the INA219 is present and reachable on bus 1.
            ina = INA219(SHUNT_OHMS, address=INA219_ADDRESS, busnum=1)
            ina.configure()
            time.sleep(1)
            data = {
                "BusVoltage": round(ina.voltage(), 2),
                "BusCurrent": None,
                "Power": None,
                "ShuntVoltage": round(ina.shunt_voltage(), 2),
            }
            data["BusCurrent"] = round(ina.current(), 2)
            data["Power"] = round(ina.power(), 2)
        except DeviceRangeError as e:
            data["error"] = str(e)
    else:
        data["error"] = f"INA219 not found at address {hex(INA219_ADDRESS)}"

    return data


if __name__ == "__main__":
    """
    If the module is executed as a standalone script, it will return the temperature in a telegraf friendly format.
    """
    try:
        sensor_data = fetch_ina219_data()
        print("INA219 Sensor Data:")
        for key, value in sensor_data.items():
            print(f"{key}, value={value}")
    except Exception as e:
        print(f"Error: {e}")
    except KeyboardInterrupt:
        print("Script interrupted.")
