from threading import Timer, Lock
from PySide6.QtUiTools import QUiLoader
from PySide6.QtCore import QFile
from PySide6.QtWidgets import QApplication, QStatusBar
from ..utils import local_resource
from .custom_widgets import ImageLabel


class App(QApplication):
    def __init__(self, args=[], **kwargs):
        super().__init__(args, **kwargs)

        loader = QUiLoader()
        loader.registerCustomWidget(ImageLabel)

        file = QFile(local_resource(lambda: "layout.ui"))

        file.open(QFile.ReadOnly)
        self.R = loader.load(file)
        file.close()

        self.cache = {}
        self.msg_timeout_lock = Lock()
        self.msg_timeout = None

    def __call__(self, element, name):
        return self.find(element, name)

    def find(self, element, name):
        if (element, name) not in self.cache:
            self.cache[element, name] = self.R.findChild(element, name)

        return self.cache[element, name]

    def show_msg(self, text):
        with self.msg_timeout_lock:
            if self.msg_timeout:
                self.msg_timeout.cancel()

            self.find(QStatusBar, "statusbar").showMessage(text)
            self.msg_timeout = Timer(4, self.clear_msg)
            self.msg_timeout.start()

    def clear_msg(self):
        self.find(QStatusBar, "statusbar").clearMessage()

    def run(self):
        self.R.show()
        return self.exec()
