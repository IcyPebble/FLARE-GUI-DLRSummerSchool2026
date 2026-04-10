import rpyc


def is_available():
    try:
        conn = rpyc.connect("localhost", 18812)
        conn.close()
        return True
    except ConnectionRefusedError:
        return False


if __name__ == "__main__":
    print(int(is_available()))
