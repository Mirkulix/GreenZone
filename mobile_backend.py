import sys
import types

from backend import main as _backend_main


class _MobileBackendProxy(types.ModuleType):
    def __getattr__(self, name):
        return getattr(_backend_main, name)

    def __setattr__(self, name, value):
        if hasattr(_backend_main, name):
            setattr(_backend_main, name, value)
        return super().__setattr__(name, value)


_proxy = _MobileBackendProxy(__name__)
_proxy.__dict__.update(
    {
        "__file__": __file__,
        "__package__": None,
        "__spec__": None,
    }
)
sys.modules[__name__] = _proxy
