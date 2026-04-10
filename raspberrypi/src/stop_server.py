import rpyc
from server_status import is_available

if __name__ == "__main__":
    if is_available():
        conn = rpyc.connect("localhost", 18812)
        conn.root.cleanup()
        conn.root.stop_server()
        conn.close()
        print("Server stopped.")
    else:
        print("Server already stopped.")
