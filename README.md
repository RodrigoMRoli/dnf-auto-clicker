# Auto Clicker

A GTK4 + libadwaita GUI over `ydotool` for auto-clicking and key-repeating on Fedora/Wayland.

## Prerequisites

- `ydotool` and `ydotoold` installed (`sudo dnf install ydotool`).
- Enable and start the daemon: `sudo systemctl enable --now ydotool.service` (the systemd unit is named `ydotool.service`, not `ydotoold`, even though the binary it runs is `ydotoold`).
- Add your user to the `input` group, then log out and back in:
  `sudo usermod -aG input $USER`
- GTK4 and libadwaita GObject Introspection bindings (`sudo dnf install python3-gobject gtk4 libadwaita`).

Note: this project depends on `evdev-binary` rather than plain `evdev` (python-evdev), since compiling the latter's C extension requires a `kernel-headers` package matching your exact running kernel version, which isn't always available in the Fedora repos. `evdev-binary` is a prebuilt-wheel fork exposing the identical `evdev` API.

## Setup

    python3 -m venv --system-site-packages .venv
    source .venv/bin/activate
    pip install -e ".[dev]"

## Run

    auto-clicker

## Test

    pytest
