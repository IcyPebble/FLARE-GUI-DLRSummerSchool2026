from concurrent.futures import ThreadPoolExecutor
from .ui.app import App
from .logic import Logic


def run(service):
    executer = ThreadPoolExecutor()

    print(service.setup())

    app = App()

    logic = Logic(app, service, executer)
    logic.init()
    logic.setup()

    app.run()

    # Cleanup
    logic.cleanup()
    executer.shutdown(cancel_futures=True)
