from . import remote
from . import run


ssh = remote.ssh_connect()

remote.start_server(ssh)

try:
    remote.employ(ssh, run)

finally:
    remote.stop_server(ssh)
