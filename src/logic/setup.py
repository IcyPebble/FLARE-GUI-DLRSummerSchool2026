from ..utils import set_interval, print_error, as_promise


class Setup:
    _setup = []

    def setup(self):
        for fn in Setup._setup:
            fn(self)

    @staticmethod
    def interval(interval):
        def decorator(fn):
            def setup(this):
                func = getattr(this, fn.__name__)
                this.intervals.append(set_interval(interval, func))

            Setup._setup.append(setup)

            return fn

        return decorator

    @staticmethod
    def signal(element, name, signal):
        def decorator(fn):
            def setup(this):
                func = print_error(getattr(this, fn.__name__))
                sig = getattr(this.app(element, name), signal)
                sig.connect(as_promise(func, this.executer))

            Setup._setup.append(setup)

            return fn

        return decorator
