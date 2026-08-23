import ctypes
import platform

if platform.system() == "Windows":
    _ES_CONTINUOUS = 0x80000000
    _ES_SYSTEM_REQUIRED = 0x00000001
    _ES_DISPLAY_REQUIRED = 0x00000002
    _kernel32 = ctypes.windll.kernel32

    def keep_awake(display: bool = False):
        flags = _ES_CONTINUOUS | _ES_SYSTEM_REQUIRED
        if display:
            flags |= _ES_DISPLAY_REQUIRED
        _kernel32.SetThreadExecutionState(flags)

    def allow_sleep():
        _kernel32.SetThreadExecutionState(_ES_CONTINUOUS)
else:
    def keep_awake(display: bool = False):
        pass
    def allow_sleep():
        pass


class KeepAwake:
    def __init__(self, display: bool = False):
        self.display = display

    def __enter__(self):
        keep_awake(self.display)
        return self

    def __exit__(self, *args):
        allow_sleep()
