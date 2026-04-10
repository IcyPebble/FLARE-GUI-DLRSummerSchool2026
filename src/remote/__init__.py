from fabric import Connection, Config
import json
import rpyc
from ..utils import local_resource

rpyc.core.protocol.DEFAULT_CONFIG["allow_pickle"] = True
rpyc.core.protocol.DEFAULT_CONFIG["allow_public_attrs"] = True

with local_resource(lambda: "config.json").open() as config_json:
    ssh_config = json.load(config_json)
    ssh_host = ssh_config.pop("host")


def ssh_connect():
    return Connection(ssh_host, config=Config(ssh_config))


def start_server(ssh):
    ssh.run("python src/start_server.py")


def stop_server(ssh):
    ssh.run("python src/stop_server.py")


def employ(ssh, handler):
    if not int(ssh.run("python src/server_status.py").stdout):
        raise ConnectionError("Can't connect to server")

    with ssh.forward_local(5000, 18812):
        conn = rpyc.connect("localhost", 5000, config=rpyc.core.protocol.DEFAULT_CONFIG)

        try:
            handler(conn.root)
        finally:
            conn.close()
