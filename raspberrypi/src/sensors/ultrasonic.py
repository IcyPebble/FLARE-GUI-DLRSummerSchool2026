from statistics import median
from gpiozero import GPIODevice
from threading import Event, Lock
from time import sleep


class UltrasonicSensor:
    def __init__(
        self, echo, trigger, distance, *, sample_wait=0.06, samples=5, pin_factory=None
    ):
        self._echo = GPIODevice(echo, pin_factory=pin_factory)
        self._trigger = GPIODevice(trigger, pin_factory=pin_factory)
        self.distance = distance
        self.sample_wait = sample_wait
        self.samples = samples
        self.lock = Lock()

        self._echo.pin.function = "input"
        if self._echo.pin.pull != "down":
            self._echo.pin.pull = "down"
        self._echo.pin.edges = "both"
        self._echo.pin.bounce = None
        self._echo.pin.when_changed = self._echo_changed

        self._trigger.pin.function = "output"
        self._trigger.pin.state = False

        self._echo_event = Event()
        self._echo_rise = None
        self._echo_fall = None

    def ok(self):
        return self._echo is not None and self._read() is not None

    def close(self):
        self._echo.close()
        self._trigger.close()

    def _echo_changed(self, ticks, level):
        if level:
            self._echo_rise = ticks
        else:
            self._echo_fall = ticks
            self._echo_event.set()

    def _read(self):
        with self.lock:
            if self._echo.pin.state:
                if not self._echo_event.wait(0.05):
                    return None

            self._echo_event.clear()
            self._echo_fall = None
            self._echo_rise = None

            self._trigger.pin.state = True
            sleep(0.00001)
            self._trigger.pin.state = False

            if self._echo_event.wait(0.1):
                if self._echo_fall is not None and self._echo_rise is not None:
                    time = self._echo.pin_factory.ticks_diff(
                        self._echo_fall, self._echo_rise
                    )

                    return time / 2.0

    def value(self):
        collected = []
        for _ in range(self.samples):
            sleep(self.sample_wait)
            time = self._read()
            if time is not None:
                collected.append(self.distance / time)

        return median(collected) if len(collected) else None
