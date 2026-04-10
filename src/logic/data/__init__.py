from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFileDialog, QMenu
from click.types import Path
from ...ui.app import App
from ...utils import local_resource
from .files import RasterFile, DataFile
import time
import shutil


class DataManager:
    def __init__(self, app: App):
        self.app = app
        self.dir = local_resource(lambda: "../../data")
        self.tempdir = self.dir / "temp"

        if self.tempdir.exists():
            shutil.rmtree(self.tempdir)
        self.tempdir.mkdir()

        (self.tempdir / "temperature").mkdir()
        self.temperature = RasterFile(self.tempdir / "temperature/temperature.vrt")
        self.gas = DataFile(
            self.tempdir / "gas.geojson",
            ["altitude", "H2O", "CO2", "H2S", "SO2"],
        )

        self.session_id = int(time.time())

    def setup(self):
        save = self.app(QAction, "save")
        save.triggered.connect(self.save)

        def add_action(menu: QMenu, file, type: str, ext: str):
            def export():
                filterstr = f"{type} (*{ext});;All Files (*)"
                path, _ = QFileDialog.getSaveFileName(
                    parent=None, caption=f"Export as {type}", filter=filterstr
                )

                try:
                    if path == "":
                        raise ValueError("No path selected")
                    file.save_as(path, type)
                    self.app.show_msg("File saved!")
                except Exception as e:
                    self.app.show_msg("Failed to save file:", str(e))

            action = menu.addAction(type)
            action.triggered.connect(export)

        temperature_menu: QMenu = self.app(QMenu, "menu_temperature")
        gas_menu: QMenu = self.app(QMenu, "menu_gas")

        for type, ext in self.temperature.export_types.items():
            add_action(temperature_menu, self.temperature, type, ext)

        for type, ext in self.gas.export_types.items():
            add_action(gas_menu, self.gas, type, ext)

    def save(self):
        if not any(f.is_file() for f in self.tempdir.rglob("*")):
            self.app.show_msg("Failed to save: No data")
            return

        dirname = f"{time.strftime('%Y%m%d')}"
        path = self.dir / f"{dirname}_{self.session_id}"
        shutil.copytree(self.tempdir, path, dirs_exist_ok=True)

        self.app.show_msg("Saved!")
