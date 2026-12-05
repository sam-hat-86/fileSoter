import sys
from typing import Any, Optional

try:
    from .constants import (
        MUTEX_NAME,
        WINDOW_TITLE,
        MUTEX_ALERT_TITLE,
        MUTEX_ALREADY_RUNNING_MSG,
    )
except (ImportError, ValueError):
    from constants import (
        MUTEX_NAME,
        WINDOW_TITLE,
        MUTEX_ALERT_TITLE,
        MUTEX_ALREADY_RUNNING_MSG,
    )

class SingleInstanceMutex:
    def __init__(self, name: str = MUTEX_NAME):
        self.name = name
        self.mutex: Optional[Any] = None
        self.is_already_running: bool = False

    def acquire(self, show_alert: bool = True) -> bool:
        """Attempt to acquire named mutex on Windows. Return True if first instance, False if already running."""
        if sys.platform != "win32":
            return True

        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            user32 = ctypes.windll.user32

            # Create or open named mutex
            self.mutex = kernel32.CreateMutexW(None, False, self.name)
            last_error = kernel32.GetLastError()
            ERROR_ALREADY_EXISTS = 183

            if last_error == ERROR_ALREADY_EXISTS:
                self.is_already_running = True
                # Close the duplicate handle immediately
                if self.mutex:
                    kernel32.CloseHandle(self.mutex)
                    self.mutex = None

                if show_alert:
                    # Bring existing window to front if possible
                    hwnd = user32.FindWindowW(None, WINDOW_TITLE)
                    if hwnd:
                        user32.ShowWindow(hwnd, 9)  # SW_RESTORE = 9
                        user32.SetForegroundWindow(hwnd)

                    user32.MessageBoxW(
                        0,
                        MUTEX_ALREADY_RUNNING_MSG,
                        MUTEX_ALERT_TITLE,
                        0x40  # MB_ICONINFORMATION
                    )
                return False

            return True
        except Exception as e:
            print(f"Error checking single instance mutex: {e}")
            return True

    def release(self):
        if sys.platform == "win32" and self.mutex:
            try:
                import ctypes
                ctypes.windll.kernel32.CloseHandle(self.mutex)
                self.mutex = None
            except Exception:
                pass
