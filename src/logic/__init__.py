from concurrent.futures import ThreadPoolExecutor

from PySide6.QtGui import QImage
import numpy as np
from ..utils import as_qpixmap, await_promise
from .maps import mapview, mark, colorize_mapview, reproject_mapview
from ..ui.app import App
from ..ui.custom_widgets import ImageLabel
from .setup import Setup
from collections import defaultdict
from threading import Lock
from PySide6.QtWidgets import QCheckBox, QLabel, QPushButton
from . import thermal_camera, gas
from skimage import draw
from .data import DataManager


class Logic(Setup):
    def __init__(self, app: App, service, executer: ThreadPoolExecutor):
        super().__init__()
        self.app = app
        self.service = service
        self.executer = executer
        self.intervals = []
        self.data = DataManager(app)
        self.cache = defaultdict(lambda: None)
        self.locks = defaultdict(Lock)

    def setup(self):
        super().setup()
        self.data.setup()
        self.setup_motors()

    def init(self):
        self.toggle_temp_img()
        self.update_position()
        self.update_orientation()
        self.update_state()
        self.update_gas_img()

    def cleanup(self):
        for interval in self.intervals:
            interval()

    @Setup.interval(5)
    def update_state(self):
        state = self.service.state

        text = " ".join([f"{dev}: {'●' if state[dev] else '○'}" for dev in state])

        label = self.app(QLabel, "state")
        with self.locks["state"]:
            label.setText(text)

    def read_gnss(self):
        res, _ = await_promise(self.service.read_gnss())
        if res is not None:
            self.cache["lon"] = res["lon"]
            self.cache["lat"] = res["lat"]
            self.cache["alt"] = res["alt"]
            return not (
                None in [self.cache["lon"], self.cache["lat"], self.cache["alt"]]
            )

        return False

    @Setup.interval(2)
    def update_position(self):
        if self.read_gnss():
            self.update_map()
            self.update_coordinates()
            self.update_temp_map()

    def update_coordinates(self):
        lat, lon, alt = self.cache["lat"], self.cache["lon"], self.cache["alt"]
        if None in [lat, lon]:
            return

        text = f'{abs(round(lat, 4))} {("N" if lat > 0 else "S")} '
        text += f'{abs(round(lon, 4))} {("E" if lon > 0 else "W")}, '

        if alt is not None:
            text += f"{round(alt, 4)}m"

        label = self.app(QLabel, "coordinates")
        with self.locks["coordinates"]:
            label.setText(text)

    def get_mapview(self, size, draw_mark=True):
        lat, lon = self.cache["lat"], self.cache["lon"]
        if None in [lat, lon]:
            return

        view = mapview((lon, lat), size)
        if draw_mark:
            mark((lon, lat), view)

        return view

    def update_map(self):
        if (view := self.get_mapview(100)) is None:
            return
        mapimg = view.img.astype(np.uint8)

        img = self.app(ImageLabel, "map")
        with self.locks["map"]:
            img.setPixmap(as_qpixmap(mapimg))

    def read_compass(self):
        res, _ = await_promise(self.service.read_compass())
        if res is not None:
            self.cache["orientation"] = res
            return True

        return False

    @Setup.interval(0.5)
    def update_orientation(self):
        compass = self.app(ImageLabel, "compass")
        if self.read_compass():
            ori = self.cache["orientation"]
            theta = np.deg2rad(ori)

            size = 81
            r = size // 2
            dy = -np.cos(theta)
            dx = np.sin(theta)
            ey = int(r + r * dy)
            ex = int(r + r * dx)

            img = np.full((size, size), 255, dtype=np.uint8)
            img[draw.line(r, r, ey, ex)] = 0
            img[draw.circle_perimeter(r, r, r)] = 0

            with self.locks["compass"]:
                compass.setPixmap(
                    as_qpixmap(img, channels=1, format=QImage.Format.Format_Grayscale8)
                )
        else:
            with self.locks["compass"]:
                compass.clear()

    @Setup.signal(QPushButton, "compass_adjust_inc", "clicked")
    def inc_orientation(self):
        self.service.adjust_compass(10)
        self.update_orientation()

    @Setup.signal(QPushButton, "compass_adjust_dec", "clicked")
    def dec_orientation(self):
        self.service.adjust_compass(-10)
        self.update_orientation()

    def read_camera(self):
        res, _ = await_promise(self.service.read_camera(), timeout=2)
        if res is not None:
            self.cache["camera"] = res
            return True
        return False

    @Setup.interval(1)
    def update_temp_camera(self):
        if self.cache["show_temp_map"]:
            return

        img = self.app(ImageLabel, "temp_img")
        if not self.read_camera():
            img.clear()
            return

        temp, _ = self.cache["camera"]
        temp_img = thermal_camera.plot_temperature(temp - 273.15)

        if self.cache["show_temp_map"]:
            return

        with self.locks["temp_img"]:
            img.setPixmap(
                as_qpixmap(temp_img, channels=4, format=QImage.Format.Format_RGBA8888)
            )

    def update_temp_map(self):
        if not self.cache["show_temp_map"]:
            return

        img = self.app(ImageLabel, "temp_img")
        zoom = self.cache["zoom"] or 0
        if (mapview := self.get_mapview(100 * 1.5**zoom)) is None:
            img.clear()
            return
        mapimg = mapview.img.astype(np.uint8)

        temperature = self.data.temperature.merged()
        if temperature is not None:
            temp = colorize_mapview(temperature)
            tempimg = reproject_mapview(temp, mapview).img
            mapimg = (
                (tempimg.astype(float) / 255) * 0.7 + (mapimg.astype(float) / 255) * 0.3
            ) * 255
            mapimg = np.clip(mapimg, 0, 255).astype(np.uint8)

        if not self.cache["show_temp_map"]:
            return

        with self.locks["temp_img"]:
            img.setPixmap(as_qpixmap(mapimg))

    @Setup.signal(QPushButton, "temp_map_zoom_in", "clicked")
    def zoom_in(self):
        with self.locks["zoom"]:
            zoom = self.cache["zoom"] or 0
            self.cache["zoom"] = max(zoom - 1, -4)

        self.update_temp_map()

    @Setup.signal(QPushButton, "temp_map_zoom_out", "clicked")
    def zoom_out(self):
        with self.locks["zoom"]:
            zoom = self.cache["zoom"] or 0
            self.cache["zoom"] = min(zoom + 1, 4)

        self.update_temp_map()

    @Setup.signal(QCheckBox, "temp_map_toggle", "stateChanged")
    def toggle_temp_img(self, state=None):
        if state is None:
            state = self.app(QCheckBox, "temp_map_toggle").isChecked()

        self.cache["show_temp_map"] = bool(state)
        if self.cache["show_temp_map"]:
            self.update_temp_map()
        else:
            self.update_temp_camera()

    @Setup.signal(QPushButton, "temp_measure", "clicked")
    def measure_temp(self):
        tasks = [self.read_camera, self.read_gnss, self.read_compass]
        tasks = [self.executer.submit(task) for task in tasks]
        tasks = [await_promise(task)[0] for task in tasks]

        if not all(tasks):
            self.app.show_msg("Temperature measurement failed: Missing devices")
            return

        temp, _ = self.cache["camera"]
        lat, lon, alt = self.cache["lat"], self.cache["lon"], self.cache["alt"]
        orientation = self.cache["orientation"]

        view = thermal_camera.to_mapview(temp, (lon, lat), alt, orientation)
        self.data.temperature.append(view)

        self.app.show_msg("Temperature measurement completed successfully")
        self.update_temp_map()

    def read_co2_ambient(self):
        res = self.service.read_co2()
        if res is not None:
            self.cache["CO2"] = res[0]
            self.cache["temperature"] = res[1] + 273.15
            self.cache["humidity"] = res[2]
            return True
        return False

    def read_h2s(self):
        res, _ = await_promise(self.service.read_h2s())
        if res is not None:
            self.cache["H2S"] = res
            return True
        return False

    # def read_ultrasonic(self):
    #     res, _ = await_promise(self.service.read_ultrasonic())
    #     if res is not None:
    #         self.cache["speed_of_sound"] = res
    #         return True

    #     return False

    def get_gas_concentrations(self):
        tasks = [self.read_co2_ambient, self.read_h2s, self.read_ultrasonic]
        tasks = [self.executer.submit(task) for task in tasks]
        [await_promise(task) for task in tasks]

        c = {
            "H2S": self.cache["H2S"],
            "CO2": self.cache["CO2"],
            "H2O": gas.rH_to_ppm(
                self.cache["humidity"], self.cache["temperature"], self.cache["alt"]
            ),
        }

        # if None not in (c["H2O"], c["CO2"], c["H2S"], self.cache["speed_of_sound"]):
        #     self.cache["SO2"] = gas.calculate_SO2(
        #         self.cache["speed_of_sound"],
        #         self.cache["temperature"],
        #         c["H2O"],
        #         c["CO2"],
        #         c["H2S"],
        #     )

        # c["SO2"] = self.cache["SO2"]

        return c

    @Setup.interval(2)
    def update_gas_img(self):
        c = self.get_gas_concentrations()

        plot = gas.plot_concentrations(c)

        img = self.app(ImageLabel, "gas_img")
        with self.locks["gas_img"]:
            img.setPixmap(
                as_qpixmap(plot, channels=4, format=QImage.Format.Format_RGBA8888)
            )

    @Setup.signal(QPushButton, "gas_measure", "clicked")
    def measure_gas(self):
        if not self.read_gnss():
            self.app.show_msg("Gas measurement failed: Missing devices")
            return

        c = self.get_gas_concentrations()
        none_to_nan = lambda x: x if x is not None else np.nan
        c = {k: none_to_nan(v) for k, v in c.items()}

        self.data.gas.append(
            self.cache["lon"],
            self.cache["lat"],
            self.cache["alt"],
            c["H2O"],
            c["CO2"],
            c["H2S"],
            # c["SO2"],
        )

        if np.nan in c.values():
            self.app.show_msg("Gas measurement completed, but missing some values")
        else:
            self.app.show_msg("Gas measurement completed successfully")

    def start_motor(self, name):
        direction = -1 if name in ["up", "backward"] else 1
        name = (
            {"up": "down", "backward": "forward"}[name]
            if name in ["up", "backward"]
            else name
        )
        self.service.start_motor(name, direction=direction)

    def stop_motor(self, name):
        name = (
            {"up": "down", "backward": "forward"}[name]
            if name in ["up", "backward"]
            else name
        )
        self.service.stop_motor(name)

    def setup_motors(self):
        def toggle_motor(name):
            def _toggle(start):
                if start:
                    self.start_motor(name)
                else:
                    self.stop_motor(name)

            return _toggle

        self.app(QPushButton, "move_left").toggled.connect(toggle_motor("left"))
        self.app(QPushButton, "move_right").toggled.connect(toggle_motor("right"))

        def toggle_motor_exclusive(name, linked_btn):
            def _toggle(start):
                if start:
                    self.app(QPushButton, linked_btn).setChecked(False)
                    self.start_motor(name)
                else:
                    self.stop_motor(name)

            return _toggle

        self.app(QPushButton, "move_down").clicked.connect(
            toggle_motor_exclusive("down", "move_up")
        )
        self.app(QPushButton, "move_up").clicked.connect(
            toggle_motor_exclusive("up", "move_down")
        )
        self.app(QPushButton, "move_forward").clicked.connect(
            toggle_motor_exclusive("forward", "move_backward")
        )
        self.app(QPushButton, "move_backward").clicked.connect(
            toggle_motor_exclusive("backward", "move_forward")
        )
