# Auto Clicker

A GTK4 + libadwaita GUI over `ydotool` for auto-clicking and key-repeating on Fedora/Wayland.

## Prerequisites

- `ydotool` and `ydotoold` installed (`sudo dnf install ydotool`).
- Add your user to the `input` group, then log out and back in:
  `sudo usermod -aG input $USER`
- Grant the `input` group access to the daemon's socket. The packaged `ydotool.service` runs `ydotoold` as root with a `0600` socket owned by `root:root`, which no unprivileged user can reach — override it with a drop-in. Note `ydotoold --socket-own` only accepts a numeric GID, not a group name, so look up the `input` group's GID first:

      sudo mkdir -p /etc/systemd/system/ydotool.service.d
      sudo bash -c 'printf "[Service]\nExecStart=\nExecStart=/usr/bin/ydotoold --socket-perm=0660 --socket-own=root:$(getent group input | cut -d: -f3)\n" > /etc/systemd/system/ydotool.service.d/override.conf'
      sudo systemctl daemon-reload

- Enable and start the daemon: `sudo systemctl enable --now ydotool.service` (the systemd unit is named `ydotool.service`, not `ydotoold`, even though the binary it runs is `ydotoold`).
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
