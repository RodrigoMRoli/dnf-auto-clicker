# ydotool GUI — Auto-Clicker / Key Repeater Design

## Purpose

A GTK4 + libadwaita desktop app for Fedora (Wayland) that provides an easy
GUI over `ydotool`, focused specifically on auto-clicking and key-repeating:
configurable interval, mouse button or key selection, a stop condition
(infinite / count / duration), and a global hotkey to start/stop from any
window, even when the GUI itself doesn't have focus.

## Environment Assumptions

- Fedora, GNOME/Wayland (`XDG_SESSION_TYPE=wayland`).
- `ydotool` + `ydotoold` already installed.
- GTK4 and libadwaita Python bindings (`gi` / `Adw`) available.
- `python-evdev` will be added as a dependency (not yet installed).

## Architecture

Single Python 3 process, three logical components:

- **UI (main thread)** — Adwaita window: all settings widgets, status
  display, Start/Stop button.
- **Click/Key Engine (worker thread)** — reads the current `ClickConfig`,
  loops calling `ydotool click` / `ydotool key` via `subprocess.run` at the
  configured interval, honors the stop condition, stops immediately when
  signaled.
- **Global Hotkey Listener (background thread)** — opens the physical
  keyboard's evdev device via `python-evdev`, watches for the configured
  hotkey to toggle the engine on/off, and is reused transiently in
  "capture mode" when the user is picking a hotkey or repeat-key in the UI.

Worker/listener threads never touch GTK directly; they marshal back to the
UI thread via `GLib.idle_add`.

**Stop reliability**: the Engine loop must wait on a `threading.Event`
(`stop_event.wait(interval_s)`), never `time.sleep(interval_s)`. `Event.wait`
returns immediately the moment another thread calls `.set()`, so Stop (from
the UI button or the hotkey listener) takes effect within the current tick
instead of only being noticed after the sleep finishes. This is unrelated to
Python's GIL — the GIL only serializes bytecode execution and doesn't block
thread scheduling for I/O-bound work like ours; the reliability issue in
naive auto-clicker scripts (e.g. pyautogui examples) is almost always an
uninterruptible `sleep` or no dedicated control thread at all, not the
language runtime itself.

`ydotool`'s virtual `/dev/uinput` device is **write-only** (used to inject
clicks/keys) — it cannot be read from. Detecting the hotkey requires reading
the real physical keyboard's evdev device instead.

## Config Model

Plain dataclass `ClickConfig`:

- `action`: `"mouse_click"` | `"key_press"`
- `mouse_button`: left / right / middle (used when action = mouse_click)
- `key_code`: evdev `KEY_*` name (used when action = key_press)
- `interval_ms`: float
- `stop_mode`: `"infinite"` | `"count"` | `"duration"` (mutually exclusive)
- `count`: int (used when stop_mode = count)
- `duration_s`: float (used when stop_mode = duration)
- `hotkey`: evdev `KEY_*` name for global start/stop toggle (default e.g.
  `KEY_F6`)

## UI Layout

Single Adwaita window, no tabs (one shared engine, not two separate tools):

- `PreferencesGroup` "Action": toggle Mouse Click vs Key Press; Mouse Click
  reveals a button dropdown (Left/Right/Middle), Key Press reveals a
  "Key: [capture button]" row.
- `PreferencesGroup` "Timing": interval spin row (ms); stop-mode radio
  (Infinite / Repeat count [spin row] / Duration [spin row, seconds]).
- `PreferencesGroup` "Hotkey": "Start/Stop hotkey: [capture button]" row.
- Status row + large Start/Stop button (mirrors the hotkey, for when the
  window has focus) with a live counter ("Clicked 142 times", "Running…
  3.2s elapsed").

**Key/hotkey capture**: clicking a capture button puts the evdev listener
into one-shot mode — the next keydown read from the device is captured,
converted to its `KEY_*` name, and written into the config. No GTK-level
key handling is needed since evdev is already running. If no key is
pressed within ~10s, capture auto-cancels back to the previous value.

## Data Flow (running)

UI builds `ClickConfig` → passes to Engine → Engine loop:
`stop_event.wait(interval)` → subprocess `ydotool click <button>` or
`ydotool key <code>:1 <code>:0`
→ check stop condition → on stop, `GLib.idle_add` back to UI to reset
button state and show final count. The hotkey listener can toggle the
Engine independently of UI focus.

## Startup Gate

Before building the main window, the app synchronously runs three
prerequisite checks:

1. Current user is in the `input` group (needed to read evdev devices).
2. `ydotoold`'s socket is reachable.
3. At least one physical keyboard evdev device can be enumerated/opened.

If **any** check fails, the app shows only a setup/error screen — the real
UI never loads. The screen lists which check(s) failed, the exact fix
command for each (e.g. `sudo usermod -aG input $USER` + relogin;
`sudo systemctl enable --now ydotoold`), and a **Retry** button that
re-runs all three checks. Passing all three unlocks the actual clicker UI.

Rationale: if a core feature (the global hotkey) is already known not to
work, the app should not present itself as fully functional — no silent
partial-failure modes.

## Error Handling

- **Engine failures mid-run**: a failing `ydotool` subprocess call (e.g.
  daemon died mid-session) stops the engine, surfaces the error in the
  status row, and re-runs the full startup gate — the app drops back to
  the setup screen if a requirement is genuinely gone.
- **Capture mode timeout**: auto-cancel back to the previous value if no
  key is pressed within ~10s.

## Testing Strategy

Core logic is kept free of GTK/evdev imports specifically so it can be
unit tested without a display, root, or real hardware:

- **Config & Engine logic**: click vs. key-press command construction, and
  each stop mode (infinite+manual-stop, count, duration), using a mocked
  `subprocess.run` and a fake clock — no real `ydotool` invoked.
- **Startup gate**: each of the three checks (`os.getgroups`, socket
  connect, `evdev.list_devices`) is an independent, mockable function;
  tests cover pass/fail combinations and gate aggregation.
- **Hotkey/key capture**: fed a fake evdev event stream (plain iterable of
  synthetic `InputEvent`s) rather than a real device.
- **GTK widgets**: stay thin (read/write `ClickConfig`, call Engine
  methods, no logic of their own) — covered by a couple of smoke tests
  that the window builds without crashing, nothing deeper.
- **Manual/exploratory checklist** (not automated): real clicks landing in
  a target app, hotkey toggling while another window has focus, the setup
  screen appearing when a prerequisite is missing, Retry recovering once
  fixed.

Coverage target is "core features work correctly," not exhaustive UI
testing — appropriate for a personal single-user tool.
