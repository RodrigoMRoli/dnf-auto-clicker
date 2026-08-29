# Contributing to Auto Clicker

Thanks for wanting to help out. This project is a small GTK4/libadwaita app, so most contributions are straightforward — this guide covers environment setup, running the app and tests, and how to submit a change.

## Prerequisites

This app targets Fedora on Wayland and depends on system packages that aren't available via `pip`, so development happens on a Fedora machine (or a Fedora container/VM).

- `ydotool` and `ydotoold` installed: `sudo dnf install ydotool`.
- Your user in the `input` group, then log out and back in:

      sudo usermod -aG input $USER

- The `input` group needs access to the daemon's socket. The packaged `ydotool.service` runs `ydotoold` as root with a `0600` socket owned by `root:root`, which no unprivileged user can reach — override it with a drop-in. `ydotoold --socket-own` only accepts a numeric GID, not a group name, so look up the `input` group's GID first:

      sudo mkdir -p /etc/systemd/system/ydotool.service.d
      sudo bash -c 'printf "[Service]\nExecStart=\nExecStart=/usr/bin/ydotoold --socket-perm=0660 --socket-own=root:$(getent group input | cut -d: -f3)\n" > /etc/systemd/system/ydotool.service.d/override.conf'
      sudo systemctl daemon-reload

- Enable and start the daemon: `sudo systemctl enable --now ydotool.service` (the systemd unit is named `ydotool.service`, not `ydotoold`, even though the binary it runs is `ydotoold`).
- GTK4 and libadwaita GObject Introspection bindings: `sudo dnf install python3-gobject gtk4 libadwaita`.

> **Note:** this project depends on `evdev-binary` rather than plain `evdev` (`python-evdev`), since compiling the latter's C extension requires a `kernel-headers` package matching your exact running kernel version, which isn't always available in the Fedora repos. `evdev-binary` is a prebuilt-wheel fork exposing the identical `evdev` API. The packaged RPM instead depends on Fedora's prebuilt `python3-evdev`, which doesn't have this problem — that's why `auto-clicker.spec` and `pyproject.toml` list different `evdev` dependencies on purpose.

## Setup

    python3 -m venv --system-site-packages .venv
    source .venv/bin/activate
    pip install -e ".[dev]"

`--system-site-packages` is required so the venv can see the system-installed `gi` (PyGObject) bindings, which aren't pip-installable.

## Running the app

    auto-clicker

On launch, the app runs a startup gate (input group membership, `ydotoold` reachability, a physical keyboard device) and will tell you exactly what's missing if any check fails.

## Running tests

    pytest

Tests cover the engine, hotkey capture, config, and startup checks, and mock out `subprocess`/`evdev` calls, so they don't require a real `ydotoold` daemon or physical keyboard to run.

## Project layout

    src/auto_clicker/
      app.py             # Adw.Application entry point
      window.py           # main window: UI layout + wiring
      engine.py           # click/key-repeat worker loop
      hotkey.py           # global hotkey listener + key capture
      config.py           # ClickConfig dataclass
      startup_checks.py   # pre-flight environment gate
    tests/                 # pytest suite, mirrors src/ layout
    data/                  # .desktop launcher
    auto-clicker.spec      # Fedora RPM packaging
    docs/superpowers/       # design specs and implementation plans

If you're planning a non-trivial change, skim the relevant design doc under [`docs/superpowers/specs/`](docs/superpowers/specs) first — it explains the *why* behind the threading model, the startup gate, and the RPM packaging choices.

## Making a change

1. Open an issue first for anything beyond a small fix, so we can agree on the approach before you invest time.
2. Create a branch off `master`.
3. Keep changes focused — one logical change per PR.
4. Add or update tests for behavior you change. `engine.py` and `hotkey.py` are both designed to accept injected fakes (e.g. `ClickEngine(config, run=fake_run)`) specifically so they're testable without touching real hardware — follow that pattern for new code.
5. Run `pytest` and make sure it passes.
6. Open a pull request describing what changed and why.

### Threading rules

The engine and hotkey listener run on background threads and must never touch GTK widgets directly — marshal back to the UI thread with `GLib.idle_add`. The click/hotkey loops wait on a `threading.Event` (`stop_event.wait(interval)`) rather than `time.sleep`, so `Stop` takes effect immediately instead of waiting for the current sleep to finish. Keep this pattern for any new background work.

## Releasing (maintainers)

Pushing a tag matching `v*` (e.g. `v0.2.0`) triggers `.github/workflows/release.yml`, which builds, lints, and smoke-tests the RPM and attaches it to the corresponding GitHub Release.

## Reporting issues

Please include your Fedora version, whether you're on Wayland or X11, and the output of `pytest` or the app's startup-gate screen if relevant.
