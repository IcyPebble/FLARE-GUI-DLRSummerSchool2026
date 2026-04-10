import smbus
import math
from threading import Lock


class Compass:
    def __init__(self, port=1, addr=0x1E, offset=6):
        self.address = addr
        self.config_a = 0x00
        self.config_b = 0x01
        self.config_mode = 0x02
        self.x_addr = 0x03
        self.z_addr = 0x05
        self.y_addr = 0x07

        self.offset = (offset / 180) * math.pi

        self.lock = Lock()
        self.bus = smbus.SMBus(port)
        self.setup()

    def adjust_offset(self, deg):
        self.offset += (deg / 180) * math.pi

    def ok(self):
        try:
            with self.lock:
                self.bus.read_byte_data(self.address, self.config_mode)
            return True
        except OSError:
            return False

    def setup(self):
        with self.lock:
            # Set to 8 samples @ 15Hz
            self.bus.write_byte_data(self.address, self.config_a, 0x70)
            # 1.3 gain LSb / Gauss 1090 (default)
            self.bus.write_byte_data(self.address, self.config_b, 0x20)
            # Continuous measurement mode
            self.bus.write_byte_data(self.address, self.config_mode, 0x00)

    def cleanup(self):
        with self.lock:
            # Idle mode
            self.bus.write_byte_data(self.address, self.config_mode, 0x02)
            self.bus.close()

    def _read(self):
        if not self.ok():
            return

        xzy = []
        with self.lock:
            for addr in [self.x_addr, self.z_addr, self.y_addr]:
                high = self.bus.read_byte_data(self.address, addr)
                low = self.bus.read_byte_data(self.address, addr + 1)

                value = (high << 8) | low
                if value & (1 << 16 - 1):
                    value = value - (1 << 16)
                if value == -4096:
                    value = None

                xzy.append(value)

        return xzy

    def value(self):
        xzy = self._read()

        if xzy is None or None in xzy:
            return

        x, _, y = xzy
        rad = math.atan2(y, x) + self.offset

        if rad < 0:
            rad += 2 * math.pi
        if rad > 2 * math.pi:
            rad -= 2 * math.pi

        deg = rad * (180.0 / math.pi)

        return deg
