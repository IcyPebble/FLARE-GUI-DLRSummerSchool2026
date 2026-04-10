import cv2 as cv
import numpy as np
from threading import Lock


class ThermalCamera:
    def __init__(self, device):
        self.cap = cv.VideoCapture(device, cv.CAP_V4L)
        if self.cap is not None:
            self.cap.set(cv.CAP_PROP_CONVERT_RGB, value=0.0)

        self.lock = Lock()

    def ok(self):
        return self.cap is not None and self.cap.isOpened()

    def _read(self):
        if self.ok():
            with self.lock:
                for _ in range(20):
                    self.cap.grab()
                ret, frame = self.cap.read()

            if ret:
                return frame

    def value(self):
        frame = self._read()

        if frame is None:
            return

        imdata, thdata = np.array_split(frame, 2)
        img = cv.cvtColor(imdata, cv.COLOR_YUV2GRAY_YUYV).astype(np.uint8)

        thdata = thdata.astype(np.float32)
        hi = thdata[..., 0]
        lo = thdata[..., 1] * 256
        temperature = (lo + hi) / 64

        return temperature, img

    def close(self):
        if self.cap is not None:
            self.cap.release()
