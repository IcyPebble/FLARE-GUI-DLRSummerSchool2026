import rpyc
from threading import Thread
from concurrent.futures import ThreadPoolExecutor
from sensors.ultrasonic import UltrasonicSensor
from sensors.thermal_camera import ThermalCamera
from sensors.gnss import GNSSSensor
from sensors.compass import Compass
from sensors.co2 import CO2AmbientSensor
from sensors.h2s import H2SSensor
from motors import DEFAULT_SPEED, Motors


class IOService(rpyc.Service):
    server = None

    def __init__(self):
        super().__init__()

        self.camera = None
        self.gnss = None
        self.compass = None
        # self.ultrasonic = None
        self.co2_sensor = None
        self.h2s_sensor = None
        self.motors = None
        self.executer = ThreadPoolExecutor()

    def on_connect(self, conn):
        pass

    def on_disconnect(self, conn):
        pass

    def _promise(self, fn, *args, **kwargs):
        return self.executer.submit(fn, *args, **kwargs)

    def _ping(self):
        return "pong"

    def ping(self):
        return self._promise(self._ping)

    def setup(self):
        try:
            self.camera = ThermalCamera("/dev/video0")
        except:
            self.camera = False

        try:
            self.gnss = GNSSSensor("/dev/ttyS0")
        except:
            self.gnss = False

        try:
            self.compass = Compass(1, 0x1E)
        except:
            self.compass = False

        # try:
        #     self.ultrasonic = UltrasonicSensor(19, 20, 0.108)
        # except:
        #     self.ultrasonic = False

        try:
            self.co2_sensor = CO2AmbientSensor(1, 0x62)
            self.co2_sensor.set_temperature_offset(4)
            self.co2_sensor.start()
        except:
            self.co2_sensor = False

        try:
            self.h2s_sensor = H2SSensor(0, 3.3)
        except:
            self.h2s_sensor = False

        try:
            self.motors = Motors((), (), (), ())
        except:
            self.motors = False

        return self.state

    def state_of(self, device):
        if device is None:
            return None

        if hasattr(device, "ok") and not device.ok():
            return False

        return bool(device)

    @property
    def state(self):
        return {
            "camera": self.state_of(self.camera),
            "gnss": self.state_of(self.gnss),
            "compass": self.state_of(self.compass),
            # "ultrasonic": self.state_of(self.ultrasonic),
            "CO2_sensor": self.state_of(self.co2_sensor),
            "H2S_sensor": self.state_of(self.h2s_sensor),
            "motors": self.state_of(self.motors),
        }

    def read_camera(self):
        if self.state_of(self.camera):
            return self._promise(self.camera.value)

    def close_camera(self):
        if self.state_of(self.camera):
            self.camera.close()

    def read_gnss(self):
        if self.state_of(self.gnss):
            return self._promise(self.gnss.value)

    def read_compass(self):
        if self.state_of(self.compass):
            return self._promise(self.compass.value)

    def adjust_compass(self, offset):
        if self.compass:
            self.compass.adjust_offset(offset)

    def close_compass(self):
        if self.state_of(self.compass):
            self.compass.cleanup()

    # def read_ultrasonic(self):
    #     if self.state_of(self.ultrasonic):
    #         return self._promise(self.ultrasonic.value)

    # def close_ultrasonic(self):
    #     if self.state_of(self.ultrasonic):
    #         self.ultrasonic.close()

    def read_co2(self):
        if self.co2_sensor:
            return self.co2_sensor.value()

    def stop_co2(self):
        if self.state_of(self.co2_sensor):
            self.co2_sensor.stop()

    def read_h2s(self):
        if self.state_of(self.h2s_sensor):
            return self._promise(self.h2s_sensor.value)

    def stop_motor(self, name):
        if self.state_of(self.motors):
            self.motors.stop(name)

    def start_motor(self, name, speed=DEFAULT_SPEED, direction=1):
        if self.state_of(self.motors):
            self.motors.start(name, speed, direction)

    def stop_server(self):
        if self.server is not None:
            Thread(target=self.server.close).start()

    def cleanup(self):
        self.executer.shutdown()
        self.close_camera()
        self.close_compass()
        # self.close_ultrasonic()
        self.stop_co2()
        if self.state_of(self.motors):
            self.motors.stop_all()
