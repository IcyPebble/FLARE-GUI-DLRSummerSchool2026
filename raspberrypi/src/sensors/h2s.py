from gpiozero import MCP3008
from threading import Lock
from scipy.optimize import curve_fit
import numpy as np

DATA = [
    (0.6, 1),
    (0.5, 3),
    (0.44, 5),
    (0.325, 10),
    (0.225, 20),
    (0.175, 30),
    (0.11, 50),
]
X = [x for x, _ in DATA]
Y = [y for _, y in DATA]


def f(x, a, b, c):
    return a * np.exp(-b * x) + c


def fit():
    p, _ = curve_fit(f, X, Y)

    def to_ppm(ratio):
        if ratio > 0.6:
            return 0

        return min(50, f(ratio, *p))

    return to_ppm


class H2SSensor:
    def __init__(self, channel=0, voltage=3.3):
        self.adc = MCP3008(channel)
        self.v = voltage
        self.rl = 3000
        self.r0 = None
        self.lock = Lock()

        self.ratio_to_ppm = fit()
        self.calibrate()

    def ok(self):
        with self.lock:
            if round(self.adc.voltage, 2) == 0:
                return False
            return True

    def calibrate(self):
        self.r0 = self._read()

    def _read(self):
        with self.lock:
            voltage = self.adc.voltage

        return self.rl * (self.v - voltage) / voltage

    def value(self):
        if self.r0 is None:
            return None

        rs = self._read()
        ratio = rs / self.r0

        return self.ratio_to_ppm(ratio)
