import subprocess
import sys
import os
import time
from inspect import getsourcefile
from server_status import is_available

if __name__ == "__main__":
    if not is_available():
        import server

        script = os.path.abspath(getsourcefile(server))
        subprocess.Popen(
            [sys.executable, script],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )

        timeout = 10
        t = time.time()
        while True:
            if time.time() - t < timeout:
                if is_available():
                    print("Server started.")
                    break
                else:
                    time.sleep(0.1)
            else:
                print(f"Server was started but not responsive for atleast {timeout}s.")
                break

    else:
        print("Server already started.")
