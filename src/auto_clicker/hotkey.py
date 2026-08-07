import queue
import threading
from typing import Callable, Iterable, Optional

import evdev
from evdev import ecodes


def keycode_name(code: int) -> Optional[str]:
    name = ecodes.KEY.get(code)
    if isinstance(name, (list, tuple)):
        return name[0]
    return name


def is_keydown(event) -> bool:
    return event.type == ecodes.EV_KEY and event.value == 1


def capture_key(events: Iterable) -> Optional[str]:
    for event in events:
        if is_keydown(event):
            name = keycode_name(event.code)
            if name is not None:
                return name
    return None


class HotkeyListener:
    def __init__(self, device_path: str, hotkey_name: str, on_toggle: Callable[[], None]):
        self.device_path = device_path
        self.hotkey_name = hotkey_name
        self.on_toggle = on_toggle
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def _run(self) -> None:
        device = evdev.InputDevice(self.device_path)
        for event in device.read_loop():
            if self._stop_event.is_set():
                return
            if is_keydown(event):
                name = keycode_name(event.code)
                if name == self.hotkey_name:
                    self.on_toggle()

    def start(self) -> None:
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()


def capture_key_with_timeout(device_path: str, timeout_s: float = 10.0) -> Optional[str]:
    result: "queue.Queue[Optional[str]]" = queue.Queue(maxsize=1)

    def reader() -> None:
        device = evdev.InputDevice(device_path)
        key = capture_key(device.read_loop())
        result.put(key)

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    try:
        return result.get(timeout=timeout_s)
    except queue.Empty:
        return None
