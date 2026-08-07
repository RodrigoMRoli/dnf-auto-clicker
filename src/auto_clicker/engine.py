import os
import subprocess
import threading
import time
from typing import Optional

from evdev import ecodes

from auto_clicker.config import ClickConfig

# Matches the default in startup_checks.check_ydotoold_socket: the packaged
# ydotool.service runs ydotoold as root with no XDG_RUNTIME_DIR, so its
# socket lands in /tmp rather than the user's /run/user/<uid> runtime dir.
_DEFAULT_YDOTOOL_ENV = {**os.environ, "YDOTOOL_SOCKET": os.environ.get("YDOTOOL_SOCKET", "/tmp/.ydotool_socket")}

# ydotool click requires the down+up bits set (0x40 = down, 0x80 = up);
# the bare button codes (0x00/0x01/0x02) are explicit no-ops.
MOUSE_BUTTON_CODES = {
    "left": "0xC0",
    "right": "0xC1",
    "middle": "0xC2",
}


def build_command(config: ClickConfig) -> list[str]:
    if config.action == "mouse_click":
        return ["ydotool", "click", MOUSE_BUTTON_CODES[config.mouse_button]]
    # ydotool key only accepts raw numeric Linux keycodes (per `man ydotool` /
    # the binary's own usage string: "we're using raw keycodes now"), so the
    # symbolic KEY_* name stored on the config must be converted here.
    key_code = ecodes.ecodes[config.key_code]
    return ["ydotool", "key", f"{key_code}:1", f"{key_code}:0"]


class ClickEngine:
    def __init__(self, config: ClickConfig, run=subprocess.run):
        self.config = config
        self._run = run
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.tick_count = 0
        self.last_error: Optional[Exception] = None
        self._start_time = 0.0

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _should_continue(self) -> bool:
        if self.config.stop_mode == "count":
            return self.tick_count < self.config.count
        if self.config.stop_mode == "duration":
            return (time.monotonic() - self._start_time) < self.config.duration_s
        return True

    def _loop(self) -> None:
        self._start_time = time.monotonic()
        command = build_command(self.config)
        self.last_error = None
        while not self._stop_event.is_set() and self._should_continue():
            try:
                self._run(
                    command,
                    check=True,
                    env=_DEFAULT_YDOTOOL_ENV,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except subprocess.CalledProcessError as exc:
                self.last_error = exc
                return
            self.tick_count += 1
            self._stop_event.wait(self.config.interval_ms / 1000)

    def start(self) -> None:
        self._stop_event.clear()
        self.tick_count = 0
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            # Bounded so a wedged ydotool subprocess can't freeze the GTK
            # main thread forever; if still alive after this, is_running()
            # will correctly continue reporting True.
            self._thread.join(timeout=5.0)
