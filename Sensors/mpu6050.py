import machine

class MPU6050:
    def __init__(self, i2c, addr=0x68):
        self.i2c = i2c
        self.addr = addr
        # Wake up
        self.i2c.writeto(self.addr, bytearray([0x6B, 0]))

    def read_raw(self):
        data = self.i2c.readfrom_mem(self.addr, 0x3B, 14)
        return data

    def to_int(self, h, l):
        value = (h << 8) | l
        if value > 32767:
            value -= 65536
        return value

    def get_values(self):
        d = self.read_raw()

        vals = {}
        vals["AcX"] = self.to_int(d[0], d[1])
        vals["AcY"] = self.to_int(d[2], d[3])
        vals["AcZ"] = self.to_int(d[4], d[5])

        vals["Tmp"] = self.to_int(d[6], d[7]) / 340 + 36.53

        vals["GyX"] = self.to_int(d[8], d[9])
        vals["GyY"] = self.to_int(d[10], d[11])
        vals["GyZ"] = self.to_int(d[12], d[13])

        return vals
