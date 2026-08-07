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
