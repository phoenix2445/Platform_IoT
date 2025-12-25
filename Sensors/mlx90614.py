from machine import I2C
import time
import struct

class MLX90614:
    def __init__(self, i2c, address=0x5A):
        self.i2c = i2c
        self.address = address

    def _read_word(self, reg):
        # MLX90614 register = 16-bit (2 bytes)
        data = self.i2c.readfrom_mem(self.address, reg, 2)
        value = struct.unpack("<H", data)[0]   # little endian
        return value

    def read_ambient_temp(self):
        raw = self._read_word(0x06)
        return raw * 0.02 - 273.15

    def read_object_temp(self):
        raw = self._read_word(0x07)
        return raw * 0.02 - 273.15
