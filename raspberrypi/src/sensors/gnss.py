from threading import Lock
from serial import Serial
import re
import time


# Using the NMEA 0183 specification
# See Wikipedia and https://receiverhelp.trimble.com/alloy-gnss/en-us/NMEA-0183messages_MessageOverview.html
class GNSSSensor:
    def __init__(self, port, baudrate=9600) -> None:
        self.serial = Serial(port, baudrate=baudrate, timeout=2)
        self.lock = Lock()

    def ok(self):
        with self.lock:
            with self.serial as s:
                b = s.read()

        return bool(len(b))

    def _read(self, message_type, talker_id=None):
        if not self.ok():
            return

        talker_id = talker_id or r".{2}"
        pattern = r"^\$" + talker_id + message_type + ".*$\n"
        with self.lock:
            with self.serial as s:
                i = 0
                t = time.time()
                while re.search(pattern, line := s.readline().decode()) is None:
                    if time.time() - t > 5:
                        raise Exception("Timeout")
                    if (i := i + 1) >= 100:
                        raise Exception(
                            f"No data found for ${talker_id + message_type} after 100 lines."
                        )

        checksum = line.strip()[line.find("*") :].replace("*", "")
        line = line.strip()[: line.find("*")].replace("$", "")
        data = line.split(",")

        return (*data, line, checksum)

    def value(self):
        r = self._read("GGA")

        if r is None:
            return

        *data, _, _ = r

        time = (
            (int(data[1][:2]), int(data[1][2:4]), float(data[1][4:]))
            if data[1]
            else None
        )

        if data[2]:
            lat_deg = float(data[2][:2])
            lat_min = float(data[2][2:])
            lat_ori = {"N": 1, "S": -1}[data[3]]
            lat = lat_ori * (lat_deg + lat_min / 60)
        else:
            lat = None

        if data[4]:
            lon_deg = float(data[4][:3])
            lon_min = float(data[4][3:])
            lon_ori = {"E": 1, "W": -1}[data[5]]
            lon = lon_ori * (lon_deg + lon_min / 60)
        else:
            lon = None

        alt = float(data[9]) if data[9] else None

        return {"time": time, "lat": lat, "lon": lon, "alt": alt}
