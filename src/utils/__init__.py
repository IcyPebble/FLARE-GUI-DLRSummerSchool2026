from concurrent.futures import CancelledError, Future, ThreadPoolExecutor
from pathlib import Path
from inspect import getsourcefile
from PySide6.QtGui import QPixmap, QImage
import traceback
from threading import Thread, Event


def local_resource(pathfunc):
    return Path(Path(getsourcefile(pathfunc)).absolute().parent / pathfunc()).resolve()


def as_qpixmap(arr, *, channels=3, format=QImage.Format.Format_RGB888):
    h, w = arr.shape[:2]
    img = QImage(arr.tobytes(), w, h, w * channels, format)

    return QPixmap(img)


def as_promise(fn, executer: ThreadPoolExecutor):
    def _promise(*args, **kwargs):
        return executer.submit(fn, *args, **kwargs)

    return _promise


def await_promise(promise, default=None, timeout=None):
    if not isinstance(promise, Future):
        return promise, TypeError("Promise must be a Future")

    res = default
    err = None
    try:
        err = promise.exception(timeout)
        if err is None:
            res = promise.result(timeout)
    except (TimeoutError, CancelledError):
        res = default

    return res, err


def print_error(fn):
    def _fn(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception:
            traceback.print_exc()
            raise

    return _fn


def set_interval(interval, fn, *args, **kwargs):
    cancelled = Event()

    def loop():
        while not cancelled.wait(interval):
            fn(*args, **kwargs)

    t = Thread(target=loop)
    t.start()

    def cancel():
        cancelled.set()
        t.join()

    return cancel
