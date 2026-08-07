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
    "ydotoold_ok": "sudo systemctl enable --now ydotool.service",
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
    list_box = Gtk.ListBox()
    list_box.add_css_class("boxed-list")
    list_box.set_selection_mode(Gtk.SelectionMode.NONE)
    for field, ok in (
        ("input_group_ok", gate.input_group_ok),
        ("ydotoold_ok", gate.ydotoold_ok),
        ("keyboard_device_ok", gate.keyboard_device_ok),
    ):
        if ok:
            continue
        row = Adw.ActionRow(title=CHECK_LABELS[field], subtitle=FIX_COMMANDS[field])
        list_box.append(row)
    box.append(list_box)
    retry_button = Gtk.Button(label="Retry")
    retry_button.add_css_class("suggested-action")
    retry_button.connect("clicked", lambda _btn: on_retry())
    box.append(retry_button)
    status.set_child(box)
    return status


def first_keyboard_device_path() -> Optional[str]:
    for path in evdev.list_devices():
        device = evdev.InputDevice(path)
        if "ydotool" in device.name.lower():
            continue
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
        # Always drop any previous listener before rebuilding the UI: this
        # method can be re-entered (Retry button, or engine-error recovery),
        # and without this a stale listener either duplicates toggles or
        # keeps controlling the engine after the setup/error screen replaces
        # the main UI it was bound to.
        if self.hotkey_listener is not None:
            self.hotkey_listener.stop()
            self.hotkey_listener = None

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

        # Pause the listener while capturing so pressing the currently
        # configured hotkey mid-capture doesn't also toggle the engine, and
        # so only one InputDevice reader is active on the device at a time.
        # (If a second capture starts concurrently, _start_hotkey_listener's
        # own stop-existing-first guard is what ultimately prevents two
        # listeners from ending up alive.)
        if self.hotkey_listener is not None:
            self.hotkey_listener.stop()
            self.hotkey_listener = None

        def worker() -> None:
            key_name = capture_key_with_timeout(device_path)
            GLib.idle_add(self._finish_capture, row, field, key_name)

        threading.Thread(target=worker, daemon=True).start()

    def _finish_capture(
        self, row: Adw.ActionRow, field: str, key_name: Optional[str]
    ) -> bool:
        if key_name is not None:
            self._apply_captured_key(row, field, key_name)
        # Resume listening whether the capture succeeded or timed out. A
        # fresh listener is built from self.config, so it naturally picks up
        # any hotkey change without needing to mutate an existing instance.
        # Only do so if the gate still passes: this callback can fire after
        # an engine error caused the gate to fail and the setup screen to
        # replace the main UI, in which case arming a listener here would
        # let hotkey presses drive widgets that are no longer on screen.
        if run_startup_gate().all_ok:
            self._start_hotkey_listener()
        return False

    def _apply_captured_key(self, row: Adw.ActionRow, field: str, key_name: str) -> None:
        setattr(self.config, field, key_name)
        row.set_subtitle(key_name)

    def _start_hotkey_listener(self) -> None:
        # Always stop-then-replace any existing listener here rather than
        # relying on every caller to do it first. This makes the method safe
        # to call from any code path (including concurrently-finishing
        # captures) without ever leaving two HotkeyListener instances alive.
        if self.hotkey_listener is not None:
            self.hotkey_listener.stop()
            self.hotkey_listener = None
        device_path = first_keyboard_device_path()
        if device_path is None:
            return
        self.hotkey_listener = HotkeyListener(
            device_path, self.config.hotkey, lambda: GLib.idle_add(self._toggle_engine)
        )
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
                # Only rebuild the UI (and thus clobber the error message we
                # just set) if the gate would now actually fail. If it still
                # passes, leave the error visible instead of silently
                # replacing it with a freshly-built, error-free status row.
                gate = run_startup_gate()
                if not gate.all_ok:
                    self._load_gate_or_main()
            else:
                self.status_row.set_subtitle(f"Stopped after {self.engine.tick_count} actions")
            return False
        self.status_row.set_subtitle(f"Running… {self.engine.tick_count} actions")
        return True
