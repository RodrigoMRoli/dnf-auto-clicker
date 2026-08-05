# ydotool GUI (Auto-Clicker / Key Repeater) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a GTK4 + libadwaita desktop app on Fedora/Wayland that wraps `ydotool` as a configurable auto-clicker / key-repeater with a global start/stop hotkey.

**Architecture:** Single Python 3 process with three logical components — a GTK4/libadwaita UI (main thread), a `ClickEngine` running the click/key loop on a background thread (subprocess calls to `ydotool`), and a `HotkeyListener` reading the physical keyboard's evdev device on another background thread for global start/stop. A hard startup gate (three checks) runs before the main UI is ever built.

**Tech Stack:** Python 3.11+, PyGObject (`gi`) with GTK4 + Adw 1 (system-provided), `python-evdev`, `pytest`.

## Global Constraints

- Target platform: Fedora, GNOME/Wayland (`XDG_SESSION_TYPE=wayland`).
- `ydotool` + `ydotoold` are already installed on the target machine; do not add install steps for them beyond documenting the daemon-enable command.
- GTK4 and libadwaita GObject Introspection bindings are already available system-wide (`import gi; gi.require_version("Gtk","4.0")` and `Adw` both succeed) — the project venv must be created with `--system-site-packages` so it can see them, since they are not pip-installable.
- The `evdev` Python module is required (used as `import evdev`), installed via the PyPI package **`evdev-binary`** — not plain `python-evdev`. This machine's running kernel (`7.1.4-102.fc43.x86_64`) has no matching `kernel-headers` package in the Fedora repos, so plain `evdev` cannot compile its C extension here; `evdev-binary` is a prebuilt-wheel fork of the same project exposing the identical `evdev` API. This was confirmed and decided by the user on 2026-08-05 after a failed install attempt — do not "fix" this back to plain `evdev` in a later task.
- The Click/Key Engine loop MUST wait via `threading.Event.wait(interval_s)`, never `time.sleep(interval_s)` — this is what makes Stop take effect within the current tick instead of only after the full interval elapses (see design spec's "Stop reliability" note).
- The app's virtual `/dev/uinput` device (used by `ydotool` to inject input) is write-only and must never be treated as a source of input events; hotkey/key-capture reading always targets a real physical keyboard's evdev device.
- The startup gate (input group in, ydotoold reachable, keyboard device found) is all-or-nothing: if any check fails, only the setup/error screen is shown — the real UI must never load in a partially-working state.
- `pyautogui`/similar libraries are explicitly out of scope — clicks and key presses are always sent via `ydotool` subprocess calls.

---

### Task 1: Project Scaffolding & Config Model

**Files:**
- Create: `pyproject.toml`
- Create: `src/auto_clicker/__init__.py`
- Create: `src/auto_clicker/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `ClickConfig` dataclass (module `auto_clicker.config`) with fields `action: Literal["mouse_click","key_press"]`, `mouse_button: Literal["left","right","middle"]`, `key_code: str`, `interval_ms: float`, `stop_mode: Literal["infinite","count","duration"]`, `count: int`, `duration_s: float`, `hotkey: str`. Consumed by Task 3 (`ClickEngine`), Task 4 (key/hotkey fields), Task 5 (UI binding).

- [ ] **Step 1: Create the project skeleton and a venv that can see system GTK bindings**

```bash
mkdir -p src/auto_clicker tests
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
```

`--system-site-packages` is required so the venv's Python can still `import gi` / `Adw`, which are installed at the system level and are not available via pip.

- [ ] **Step 2: Write `pyproject.toml`**

```toml
[project]
name = "auto-clicker"
version = "0.1.0"
description = "GTK4 GUI for ydotool auto-clicking and key repeating"
requires-python = ">=3.11"
dependencies = [
    "evdev>=1.6",
]

[project.optional-dependencies]
dev = ["pytest>=8"]

[project.scripts]
auto-clicker = "auto_clicker.app:main"

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
where = ["src"]
```

- [ ] **Step 3: Create empty `src/auto_clicker/__init__.py`**

Empty file (just needs to exist to mark the package).

- [ ] **Step 4: Install the package in editable mode with dev dependencies**

```bash
pip install -e ".[dev]"
```

Expected: pip reports `Successfully installed auto-clicker-0.1.0 evdev-... pytest-...` (the `auto_clicker.app:main` entry point target doesn't exist yet — that's fine, it isn't invoked until Task 5).

- [ ] **Step 5: Write the failing test `tests/test_config.py`**

```python
from auto_clicker.config import ClickConfig


def test_default_config_values():
    config = ClickConfig()
    assert config.action == "mouse_click"
    assert config.mouse_button == "left"
    assert config.key_code == "KEY_ENTER"
    assert config.interval_ms == 100.0
    assert config.stop_mode == "infinite"
    assert config.count == 10
    assert config.duration_s == 5.0
    assert config.hotkey == "KEY_F6"


def test_config_is_mutable_for_ui_binding():
    config = ClickConfig()
    config.interval_ms = 250.0
    config.stop_mode = "count"
    config.count = 5
    assert config.interval_ms == 250.0
    assert config.stop_mode == "count"
    assert config.count == 5
```

- [ ] **Step 6: Run the test and confirm it fails**

Run: `pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'auto_clicker.config'`

- [ ] **Step 7: Implement `src/auto_clicker/config.py`**

```python
from dataclasses import dataclass
from typing import Literal

Action = Literal["mouse_click", "key_press"]
MouseButton = Literal["left", "right", "middle"]
StopMode = Literal["infinite", "count", "duration"]


@dataclass
class ClickConfig:
    action: Action = "mouse_click"
    mouse_button: MouseButton = "left"
    key_code: str = "KEY_ENTER"
    interval_ms: float = 100.0
    stop_mode: StopMode = "infinite"
    count: int = 10
    duration_s: float = 5.0
    hotkey: str = "KEY_F6"
```

- [ ] **Step 8: Run the test and confirm it passes**

Run: `pytest tests/test_config.py -v`
Expected: `2 passed`

- [ ] **Step 9: Commit**

```bash
git add pyproject.toml src/auto_clicker/__init__.py src/auto_clicker/config.py tests/test_config.py
git commit -m "feat: add project scaffolding and ClickConfig model"
```

---

### Task 2: Startup Gate Checks

**Files:**
- Create: `src/auto_clicker/startup_checks.py`
- Test: `tests/test_startup_checks.py`

**Interfaces:**
- Consumes: nothing from earlier tasks (standalone module).
- Produces: `check_input_group() -> bool`, `check_ydotoold_socket() -> bool`, `check_keyboard_device() -> bool`, `GateResult` dataclass with fields `input_group_ok: bool`, `ydotoold_ok: bool`, `keyboard_device_ok: bool` and property `all_ok -> bool`, and `run_startup_gate() -> GateResult`. Consumed by Task 5 (`window.py`) to decide whether to show the setup screen or the main UI.

- [ ] **Step 1: Write the failing tests `tests/test_startup_checks.py`**

```python
from unittest.mock import MagicMock, patch

import evdev

from auto_clicker.startup_checks import (
    check_input_group,
    check_keyboard_device,
    check_ydotoold_socket,
    run_startup_gate,
)


def test_check_input_group_true_when_gid_present():
    fake_group = MagicMock(gr_gid=42)
    with patch("auto_clicker.startup_checks.grp.getgrnam", return_value=fake_group), \
         patch("auto_clicker.startup_checks.os.getgroups", return_value=[1000, 42]):
        assert check_input_group() is True


def test_check_input_group_false_when_gid_missing():
    fake_group = MagicMock(gr_gid=42)
    with patch("auto_clicker.startup_checks.grp.getgrnam", return_value=fake_group), \
         patch("auto_clicker.startup_checks.os.getgroups", return_value=[1000]):
        assert check_input_group() is False


def test_check_ydotoold_socket_false_when_path_missing():
    with patch("auto_clicker.startup_checks.os.path.exists", return_value=False):
        assert check_ydotoold_socket() is False


def test_check_ydotoold_socket_true_when_connect_succeeds():
    fake_socket = MagicMock()
    with patch("auto_clicker.startup_checks.os.path.exists", return_value=True), \
         patch("auto_clicker.startup_checks.socket.socket", return_value=fake_socket):
        assert check_ydotoold_socket() is True
    fake_socket.connect.assert_called_once()


def test_check_keyboard_device_true_when_key_capable_device_found():
    fake_device = MagicMock()
    fake_device.capabilities.return_value = {evdev.ecodes.EV_KEY: [evdev.ecodes.KEY_A]}
    with patch("auto_clicker.startup_checks.evdev.list_devices", return_value=["/dev/input/event3"]), \
         patch("auto_clicker.startup_checks.evdev.InputDevice", return_value=fake_device):
        assert check_keyboard_device() is True


def test_check_keyboard_device_false_when_no_devices():
    with patch("auto_clicker.startup_checks.evdev.list_devices", return_value=[]):
        assert check_keyboard_device() is False


def test_run_startup_gate_all_ok():
    with patch("auto_clicker.startup_checks.check_input_group", return_value=True), \
         patch("auto_clicker.startup_checks.check_ydotoold_socket", return_value=True), \
         patch("auto_clicker.startup_checks.check_keyboard_device", return_value=True):
        result = run_startup_gate()
    assert result.all_ok is True


def test_run_startup_gate_fails_if_any_check_fails():
    with patch("auto_clicker.startup_checks.check_input_group", return_value=True), \
         patch("auto_clicker.startup_checks.check_ydotoold_socket", return_value=False), \
         patch("auto_clicker.startup_checks.check_keyboard_device", return_value=True):
        result = run_startup_gate()
    assert result.all_ok is False
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pytest tests/test_startup_checks.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'auto_clicker.startup_checks'`

- [ ] **Step 3: Implement `src/auto_clicker/startup_checks.py`**

```python
import grp
import os
import socket
from dataclasses import dataclass

import evdev


def check_input_group() -> bool:
    try:
        input_gid = grp.getgrnam("input").gr_gid
    except KeyError:
        return False
    return input_gid in os.getgroups()


def check_ydotoold_socket() -> bool:
    socket_path = os.environ.get(
        "YDOTOOL_SOCKET",
        f"/run/user/{os.getuid()}/.ydotool_socket",
    )
    if not os.path.exists(socket_path):
        return False
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.connect(socket_path)
        return True
    except OSError:
        return False
    finally:
        sock.close()


def check_keyboard_device() -> bool:
    for path in evdev.list_devices():
        device = evdev.InputDevice(path)
        capabilities = device.capabilities().get(evdev.ecodes.EV_KEY, [])
        if evdev.ecodes.KEY_A in capabilities:
            return True
    return False


@dataclass
class GateResult:
    input_group_ok: bool
    ydotoold_ok: bool
    keyboard_device_ok: bool

    @property
    def all_ok(self) -> bool:
        return self.input_group_ok and self.ydotoold_ok and self.keyboard_device_ok


def run_startup_gate() -> GateResult:
    return GateResult(
        input_group_ok=check_input_group(),
        ydotoold_ok=check_ydotoold_socket(),
        keyboard_device_ok=check_keyboard_device(),
    )
```

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `pytest tests/test_startup_checks.py -v`
Expected: `8 passed`

- [ ] **Step 5: Commit**

```bash
git add src/auto_clicker/startup_checks.py tests/test_startup_checks.py
git commit -m "feat: add startup gate checks (input group, ydotoold, keyboard device)"
```

---

### Task 3: Click/Key Engine

**Files:**
- Create: `src/auto_clicker/engine.py`
- Test: `tests/test_engine.py`

**Interfaces:**
- Consumes: `ClickConfig` from `auto_clicker.config` (Task 1).
- Produces: `build_command(config: ClickConfig) -> list[str]`; `class ClickEngine` with `__init__(self, config: ClickConfig, run=subprocess.run)`, `start(self) -> None`, `stop(self) -> None`, `is_running(self) -> bool`, attributes `tick_count: int` and `last_error: Exception | None`. Consumed by Task 5 (`window.py`) to run/stop clicking and report status/errors.

- [ ] **Step 1: Write the failing tests `tests/test_engine.py`**

```python
import subprocess
import time
from unittest.mock import MagicMock

from auto_clicker.config import ClickConfig
from auto_clicker.engine import ClickEngine, build_command


def test_build_command_for_mouse_click():
    config = ClickConfig(action="mouse_click", mouse_button="right")
    assert build_command(config) == ["ydotool", "click", "0x01"]


def test_build_command_for_key_press():
    config = ClickConfig(action="key_press", key_code="KEY_A")
    assert build_command(config) == ["ydotool", "key", "KEY_A:1", "KEY_A:0"]


def test_engine_stops_after_configured_count():
    config = ClickConfig(stop_mode="count", count=3, interval_ms=0)
    run = MagicMock()
    engine = ClickEngine(config, run=run)
    engine.start()
    deadline = time.monotonic() + 1.0
    while engine.is_running() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert engine.tick_count == 3
    assert run.call_count == 3


def test_engine_stops_after_configured_duration():
    config = ClickConfig(stop_mode="duration", duration_s=0.1, interval_ms=10)
    run = MagicMock()
    engine = ClickEngine(config, run=run)
    engine.start()
    time.sleep(0.3)
    assert not engine.is_running()
    assert engine.tick_count >= 1


def test_engine_manual_stop_interrupts_long_interval_immediately():
    config = ClickConfig(stop_mode="infinite", interval_ms=5000)
    run = MagicMock()
    engine = ClickEngine(config, run=run)
    engine.start()
    time.sleep(0.05)
    started_at = time.monotonic()
    engine.stop()
    elapsed = time.monotonic() - started_at
    assert elapsed < 1.0
    assert not engine.is_running()


def test_engine_records_error_and_stops_on_subprocess_failure():
    config = ClickConfig(stop_mode="infinite", interval_ms=0)
    failure = subprocess.CalledProcessError(returncode=1, cmd=["ydotool", "click", "0x00"])
    run = MagicMock(side_effect=failure)
    engine = ClickEngine(config, run=run)
    engine.start()
    deadline = time.monotonic() + 1.0
    while engine.is_running() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert engine.last_error is failure
    assert engine.tick_count == 0
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pytest tests/test_engine.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'auto_clicker.engine'`

- [ ] **Step 3: Implement `src/auto_clicker/engine.py`**

```python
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
```

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `pytest tests/test_engine.py -v`
Expected: `6 passed`

- [ ] **Step 5: Commit**

```bash
git add src/auto_clicker/engine.py tests/test_engine.py
git commit -m "feat: add ClickEngine with Event-based interruptible stop"
```

---

### Task 4: Hotkey Listener & Key Capture

**Files:**
- Create: `src/auto_clicker/hotkey.py`
- Test: `tests/test_hotkey.py`

**Interfaces:**
- Consumes: nothing from earlier tasks (standalone; uses `evdev` types directly).
- Produces: `keycode_name(code: int) -> str`; `is_keydown(event) -> bool`; `capture_key(events: Iterable) -> str | None`; `class HotkeyListener` with `__init__(self, device_path: str, hotkey_name: str, on_toggle: Callable[[], None])`, `start(self) -> None`, `stop(self) -> None`, mutable attribute `hotkey_name: str`; `capture_key_with_timeout(device_path: str, timeout_s: float = 10.0) -> str | None`. Consumed by Task 5 (`window.py`) for the global toggle and the hotkey/key "Capture" buttons.

- [ ] **Step 1: Write the failing tests `tests/test_hotkey.py`**

```python
from collections import namedtuple
from unittest.mock import MagicMock, patch

from evdev import ecodes

from auto_clicker.hotkey import (
    HotkeyListener,
    capture_key,
    is_keydown,
    keycode_name,
)

FakeEvent = namedtuple("FakeEvent", ["type", "code", "value"])


def test_keycode_name_resolves_key_a():
    assert keycode_name(ecodes.KEY_A) == "KEY_A"


def test_is_keydown_true_for_press_false_for_release():
    press = FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_A, value=1)
    release = FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_A, value=0)
    assert is_keydown(press) is True
    assert is_keydown(release) is False


def test_capture_key_returns_first_keydown_name():
    events = [
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_A, value=0),
        FakeEvent(type=ecodes.EV_SYN, code=0, value=0),
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_F6, value=1),
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_B, value=1),
    ]
    assert capture_key(events) == "KEY_F6"


def test_capture_key_returns_none_when_no_keydown_present():
    events = [FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_A, value=0)]
    assert capture_key(events) is None


def test_hotkey_listener_calls_on_toggle_only_for_matching_keydown():
    events = [
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_A, value=1),
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_F6, value=0),
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_F6, value=1),
    ]
    fake_device = MagicMock()
    fake_device.read_loop.return_value = iter(events)
    on_toggle = MagicMock()

    listener = HotkeyListener("/dev/input/event0", "KEY_F6", on_toggle)
    with patch("auto_clicker.hotkey.evdev.InputDevice", return_value=fake_device):
        listener._run()

    on_toggle.assert_called_once()
```

- [ ] **Step 2: Run the tests and confirm they fail**

Run: `pytest tests/test_hotkey.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'auto_clicker.hotkey'`

- [ ] **Step 3: Implement `src/auto_clicker/hotkey.py`**

```python
import queue
import threading
from typing import Callable, Iterable, Optional

import evdev
from evdev import ecodes


def keycode_name(code: int) -> str:
    name = ecodes.KEY[code]
    if isinstance(name, list):
        return name[0]
    return name


def is_keydown(event) -> bool:
    return event.type == ecodes.EV_KEY and event.value == 1


def capture_key(events: Iterable) -> Optional[str]:
    for event in events:
        if is_keydown(event):
            return keycode_name(event.code)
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
            if is_keydown(event) and keycode_name(event.code) == self.hotkey_name:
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
```

Note: `HotkeyListener.stop()` does not join its thread — `device.read_loop()` blocks indefinitely with no timeout, so there is no clean way to interrupt it short of closing the device. The thread is a daemon thread and exits with the process; this is intentional for this tool's scope.

- [ ] **Step 4: Run the tests and confirm they pass**

Run: `pytest tests/test_hotkey.py -v`
Expected: `5 passed`

- [ ] **Step 5: Commit**

```bash
git add src/auto_clicker/hotkey.py tests/test_hotkey.py
git commit -m "feat: add global hotkey listener and key capture"
```

---

### Task 5: Main Window, App Entry Point, Setup Docs

**Files:**
- Create: `src/auto_clicker/window.py`
- Create: `src/auto_clicker/app.py`
- Create: `README.md`
- Test: `tests/test_window.py`

**Interfaces:**
- Consumes: `ClickConfig` (Task 1), `ClickEngine`/`build_command` (Task 3), `GateResult`/`run_startup_gate` (Task 2), `HotkeyListener`/`capture_key_with_timeout` (Task 4).
- Produces: `AutoClickerWindow` (`Adw.ApplicationWindow` subclass), `AutoClickerApp` (`Adw.Application` subclass), `main() -> int` entry point (already wired in `pyproject.toml`'s `[project.scripts]` from Task 1).

- [ ] **Step 1: Write the failing smoke test `tests/test_window.py`**

```python
import os

import pytest

pytestmark = pytest.mark.skipif(
    "WAYLAND_DISPLAY" not in os.environ and "DISPLAY" not in os.environ,
    reason="requires a running graphical session",
)


def test_window_builds_without_crashing():
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw

    Adw.init()
    window = None
    try:
        from auto_clicker.window import AutoClickerWindow

        app = Adw.Application(application_id="dev.rodrigomroli.AutoClickerTest")
        window = AutoClickerWindow(application=app)
        assert window.get_title() == "Auto Clicker"
    finally:
        if window is not None:
            window.destroy()
```

- [ ] **Step 2: Run the test and confirm it fails**

Run: `pytest tests/test_window.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'auto_clicker.window'` (or SKIPPED if run outside a graphical session — if skipped, come back and run it interactively later in Step 6 to actually verify).

- [ ] **Step 3: Implement `src/auto_clicker/window.py`**

```python
import threading
from typing import Optional

import evdev
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, GLib, Gtk

from auto_clicker.config import ClickConfig
from auto_clicker.engine import ClickEngine
from auto_clicker.hotkey import HotkeyListener, capture_key_with_timeout
from auto_clicker.startup_checks import GateResult, run_startup_gate

FIX_COMMANDS = {
    "input_group_ok": "sudo usermod -aG input $USER   (then log out and back in)",
    "ydotoold_ok": "sudo systemctl enable --now ydotoold",
    "keyboard_device_ok": "No physical keyboard device could be found. Connect a keyboard and retry.",
}

CHECK_LABELS = {
    "input_group_ok": "User is in the 'input' group",
    "ydotoold_ok": "ydotoold daemon is reachable",
    "keyboard_device_ok": "A physical keyboard device was found",
}


def build_gate_screen(gate: GateResult, on_retry) -> Gtk.Widget:
    status = Adw.StatusPage(
        icon_name="dialog-warning-symbolic",
        title="Setup Required",
        description="Fix the items below, then press Retry.",
    )
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    for field, ok in (
        ("input_group_ok", gate.input_group_ok),
        ("ydotoold_ok", gate.ydotoold_ok),
        ("keyboard_device_ok", gate.keyboard_device_ok),
    ):
        if ok:
            continue
        row = Adw.ActionRow(title=CHECK_LABELS[field], subtitle=FIX_COMMANDS[field])
        box.append(row)
    retry_button = Gtk.Button(label="Retry")
    retry_button.add_css_class("suggested-action")
    retry_button.connect("clicked", lambda _btn: on_retry())
    box.append(retry_button)
    status.set_child(box)
    return status


def first_keyboard_device_path() -> Optional[str]:
    for path in evdev.list_devices():
        device = evdev.InputDevice(path)
        if evdev.ecodes.KEY_A in device.capabilities().get(evdev.ecodes.EV_KEY, []):
            return path
    return None


class AutoClickerWindow(Adw.ApplicationWindow):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.set_default_size(420, 480)
        self.set_title("Auto Clicker")

        self.config = ClickConfig()
        self.engine: Optional[ClickEngine] = None
        self.hotkey_listener: Optional[HotkeyListener] = None

        self.toolbar_view = Adw.ToolbarView()
        self.toolbar_view.add_top_bar(Adw.HeaderBar())
        self.set_content(self.toolbar_view)

        self._load_gate_or_main()

    def _load_gate_or_main(self) -> None:
        gate = run_startup_gate()
        if gate.all_ok:
            self.toolbar_view.set_content(self._build_main_ui())
            self._start_hotkey_listener()
        else:
            self.toolbar_view.set_content(build_gate_screen(gate, self._load_gate_or_main))

    def _build_main_ui(self) -> Gtk.Widget:
        page = Adw.PreferencesPage()

        action_group = Adw.PreferencesGroup(title="Action")
        self.action_combo = Adw.ComboRow(
            title="Action", model=Gtk.StringList.new(["Mouse Click", "Key Press"])
        )
        self.action_combo.connect("notify::selected", self._on_action_changed)
        action_group.add(self.action_combo)

        self.button_combo = Adw.ComboRow(
            title="Mouse Button", model=Gtk.StringList.new(["Left", "Right", "Middle"])
        )
        action_group.add(self.button_combo)

        self.key_row = Adw.ActionRow(title="Key", subtitle=self.config.key_code)
        key_capture_button = Gtk.Button(label="Capture")
        key_capture_button.connect("clicked", self._on_capture_key)
        self.key_row.add_suffix(key_capture_button)
        self.key_row.set_visible(False)
        action_group.add(self.key_row)

        timing_group = Adw.PreferencesGroup(title="Timing")
        self.interval_row = Adw.SpinRow(
            title="Interval (ms)",
            adjustment=Gtk.Adjustment(lower=1, upper=60000, step_increment=10, value=100),
        )
        timing_group.add(self.interval_row)

        self.stop_mode_combo = Adw.ComboRow(
            title="Stop Condition",
            model=Gtk.StringList.new(["Infinite", "Repeat Count", "Duration (s)"]),
        )
        self.stop_mode_combo.connect("notify::selected", self._on_stop_mode_changed)
        timing_group.add(self.stop_mode_combo)

        self.count_row = Adw.SpinRow(
            title="Repeat Count",
            adjustment=Gtk.Adjustment(lower=1, upper=1000000, step_increment=1, value=10),
        )
        self.count_row.set_visible(False)
        timing_group.add(self.count_row)

        self.duration_row = Adw.SpinRow(
            title="Duration (s)",
            adjustment=Gtk.Adjustment(lower=1, upper=86400, step_increment=1, value=5),
        )
        self.duration_row.set_visible(False)
        timing_group.add(self.duration_row)

        hotkey_group = Adw.PreferencesGroup(title="Hotkey")
        self.hotkey_row = Adw.ActionRow(title="Start/Stop Hotkey", subtitle=self.config.hotkey)
        hotkey_capture_button = Gtk.Button(label="Capture")
        hotkey_capture_button.connect("clicked", self._on_capture_hotkey)
        self.hotkey_row.add_suffix(hotkey_capture_button)
        hotkey_group.add(self.hotkey_row)

        status_group = Adw.PreferencesGroup()
        self.status_row = Adw.ActionRow(title="Status", subtitle="Idle")
        self.start_stop_button = Gtk.Button(label="Start")
        self.start_stop_button.add_css_class("suggested-action")
        self.start_stop_button.connect("clicked", self._on_start_stop_clicked)
        self.status_row.add_suffix(self.start_stop_button)
        status_group.add(self.status_row)

        page.add(action_group)
        page.add(timing_group)
        page.add(hotkey_group)
        page.add(status_group)
        return page

    def _on_action_changed(self, combo, _param) -> None:
        is_key = combo.get_selected() == 1
        self.key_row.set_visible(is_key)
        self.button_combo.set_visible(not is_key)

    def _on_stop_mode_changed(self, combo, _param) -> None:
        selected = combo.get_selected()
        self.count_row.set_visible(selected == 1)
        self.duration_row.set_visible(selected == 2)

    def _on_capture_key(self, _button) -> None:
        self._capture_into(self.key_row, "key_code")

    def _on_capture_hotkey(self, _button) -> None:
        self._capture_into(self.hotkey_row, "hotkey")

    def _capture_into(self, row: Adw.ActionRow, field: str) -> None:
        device_path = first_keyboard_device_path()
        if device_path is None:
            return

        def worker() -> None:
            key_name = capture_key_with_timeout(device_path)
            if key_name is not None:
                GLib.idle_add(self._apply_captured_key, row, field, key_name)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_captured_key(self, row: Adw.ActionRow, field: str, key_name: str) -> bool:
        setattr(self.config, field, key_name)
        row.set_subtitle(key_name)
        if field == "hotkey" and self.hotkey_listener is not None:
            self.hotkey_listener.hotkey_name = key_name
        return False

    def _start_hotkey_listener(self) -> None:
        device_path = first_keyboard_device_path()
        if device_path is None:
            return
        self.hotkey_listener = HotkeyListener(device_path, self.config.hotkey, self._toggle_engine)
        self.hotkey_listener.start()

    def _sync_config_from_ui(self) -> None:
        self.config.action = "key_press" if self.action_combo.get_selected() == 1 else "mouse_click"
        self.config.mouse_button = ["left", "right", "middle"][self.button_combo.get_selected()]
        self.config.interval_ms = self.interval_row.get_value()
        self.config.stop_mode = ["infinite", "count", "duration"][self.stop_mode_combo.get_selected()]
        self.config.count = int(self.count_row.get_value())
        self.config.duration_s = self.duration_row.get_value()

    def _toggle_engine(self) -> None:
        if self.engine is not None and self.engine.is_running():
            self._stop_engine()
        else:
            self._start_engine()

    def _on_start_stop_clicked(self, _button) -> None:
        self._toggle_engine()

    def _start_engine(self) -> None:
        self._sync_config_from_ui()
        self.engine = ClickEngine(self.config)
        self.engine.start()
        self.start_stop_button.set_label("Stop")
        self.status_row.set_subtitle("Running…")
        GLib.timeout_add(200, self._poll_engine)

    def _stop_engine(self) -> None:
        if self.engine is not None:
            self.engine.stop()
        self.start_stop_button.set_label("Start")
        self.status_row.set_subtitle(f"Stopped after {self.engine.tick_count if self.engine else 0} actions")

    def _poll_engine(self) -> bool:
        if self.engine is None:
            return False
        if not self.engine.is_running():
            self.start_stop_button.set_label("Start")
            if self.engine.last_error is not None:
                self.status_row.set_subtitle(f"Error: {self.engine.last_error}")
                self._load_gate_or_main()
            else:
                self.status_row.set_subtitle(f"Stopped after {self.engine.tick_count} actions")
            return False
        self.status_row.set_subtitle(f"Running… {self.engine.tick_count} actions")
        return True
```

- [ ] **Step 4: Implement `src/auto_clicker/app.py`**

```python
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gio

from auto_clicker.window import AutoClickerWindow


class AutoClickerApp(Adw.Application):
    def __init__(self):
        super().__init__(
            application_id="dev.rodrigomroli.AutoClicker",
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )
        self.connect("activate", self._on_activate)

    def _on_activate(self, app: Adw.Application) -> None:
        window = AutoClickerWindow(application=app)
        window.present()


def main() -> int:
    app = AutoClickerApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 5: Run the smoke test and confirm it passes (in a graphical session)**

Run (from a terminal inside your actual GNOME/Wayland session, not headless/SSH): `pytest tests/test_window.py -v`
Expected: `1 passed` (or `1 skipped` if genuinely no `WAYLAND_DISPLAY`/`DISPLAY` is set — in that case, re-run it manually once from a real desktop terminal to actually confirm it).

- [ ] **Step 6: Write `README.md`**

```markdown
# Auto Clicker

A GTK4 + libadwaita GUI over `ydotool` for auto-clicking and key-repeating on Fedora/Wayland.

## Prerequisites

- `ydotool` and `ydotoold` installed (`sudo dnf install ydotool`).
- Enable and start the daemon: `sudo systemctl enable --now ydotoold`.
- Add your user to the `input` group, then log out and back in:
  `sudo usermod -aG input $USER`
- GTK4 and libadwaita GObject Introspection bindings (`sudo dnf install python3-gobject gtk4 libadwaita`).

## Setup

    python3 -m venv --system-site-packages .venv
    source .venv/bin/activate
    pip install -e ".[dev]"

## Run

    auto-clicker

## Test

    pytest
```

- [ ] **Step 7: Run the full test suite**

Run: `pytest -v`
Expected: all tests from Tasks 1–5 pass (or the window smoke test skips, per Step 5's note).

- [ ] **Step 8: Manually run the app and verify the golden path**

Run: `auto-clicker`
Verify interactively: the window opens (setup screen if a prerequisite is missing, otherwise the main UI); configure a short interval and a small repeat count targeting e.g. a text editor window, press Start, confirm clicks/keys land and it stops on its own at the count; then start again with Infinite mode and confirm the configured hotkey stops it promptly even while a different window has focus.

- [ ] **Step 9: Commit**

```bash
git add src/auto_clicker/window.py src/auto_clicker/app.py README.md tests/test_window.py
git commit -m "feat: add main window, app entry point, and setup docs"
```
