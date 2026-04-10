if __name__ == "__main__":
    from rpyc.utils.server import ThreadedServer
    from rpyc.core.protocol import DEFAULT_CONFIG
    from service import IOService

    DEFAULT_CONFIG["allow_pickle"] = True
    DEFAULT_CONFIG["allow_public_attrs"] = True
    server = ThreadedServer(IOService, port=18812, protocol_config=DEFAULT_CONFIG)
    IOService.server = server
    server.start()
