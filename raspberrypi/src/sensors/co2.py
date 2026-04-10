from threading import Event, Lock, Thread
from sensors.SCD4X import (
    SCD4X,
    SCD4X_START_PERIODIC_MEASURE,
    SCD4X_STOP_PERIODIC_MEASURE,
)


class CO2AmbientSensor:
    def __init__(self, port=1, addr=0x62):
        self.sensor = SCD4X(addr, bus=port)
        self.lock = Lock()
        self.inactive = Event()
        self.update_loop: None | Thread = None
        self._value = None

        if not self.sensor.begin:
            return Exception("Initialisation failed")

        self.stop()

    def ok(self):
        try:
            with self.lock:
                if self.inactive.is_set():
                    self.sensor._get_serial_number
                else:
                    self.sensor.get_data_ready_status
            return True
        except OSError:
            return False

    def start(self):
        with self.lock:
            self.sensor.enable_period_measure(SCD4X_START_PERIODIC_MEASURE)

        self.inactive.clear()
        self.update_loop = Thread(target=self._value_update_loop, daemon=True)
        self.update_loop.start()

    def stop(self):
        self.inactive.set()
        if self.update_loop:
            self.update_loop.join()
            self.update_loop = None

        with self.lock:
            self.sensor.enable_period_measure(SCD4X_STOP_PERIODIC_MEASURE)

    def set_altitude(self, alt):
        if not self.ok():
            return

        active = not self.inactive.is_set()
        if active:
            self.stop()

        with self.lock:
            self.sensor.set_sensor_altitude(alt)

        if active:
            self.start()

    def set_temperature_offset(self, offset):
        if not self.ok():
            return

        active = not self.inactive.is_set()
        if active:
            self.stop()

        with self.lock:
            self.sensor.set_temp_comp(offset)

        if active:
            self.start()

    def _read(self):
        with self.lock:
            return self.sensor.read_measurement

    def _value_update_loop(self):
        while not self.inactive.wait(1):
            if not self.ok():
                self._value = None
                continue

            with self.lock:
                ready = self.sensor.get_data_ready_status

            if ready:
                self._value = self._read()

    def value(self):
        return self._value
