import subprocess
import threading
import time
from typing import Optional

from auto_clicker.config import ClickConfig

MOUSE_BUTTON_CODES = {
    "left": "0x00",
    "right": "0x01",
    "middle": "0x02",
}


def build_command(config: ClickConfig) -> list[str]:
    if config.action == "mouse_click":
        return ["ydotool", "click", MOUSE_BUTTON_CODES[config.mouse_button]]
    return ["ydotool", "key", f"{config.key_code}:1", f"{config.key_code}:0"]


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
                self._run(command, check=True)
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
            self._thread.join()
