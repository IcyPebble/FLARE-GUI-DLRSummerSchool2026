from gpiozero import Motor
from threading import Lock

DEFAULT_SPEED = 0.4


class Motors:
    def __init__(self, left, right, forward, down):
        self._left = Motor(*left)
        self._right = Motor(*right)
        self._forward = Motor(*forward)
        self._down = Motor(*down)
        self.active = ""
        self.lock = Lock()

    def stop(self, name):
        with self.lock:
            motor = getattr(self, f"_{name}")
            motor.stop()

    def stop_all(self):
        self._left.stop()
        self._right.stop()
        self._forward.stop()
        self._down.stop()

    def start(self, name, speed=DEFAULT_SPEED, direction=1):
        with self.lock:
            motor = getattr(self, f"_{name}")

            if direction >= 0:
                motor.forward(speed)
            else:
                motor.backward(speed)

    def __del__(self):
        self.stop_all()
