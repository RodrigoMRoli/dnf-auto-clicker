# Auto Clicker

A GTK4 + libadwaita GUI over [`ydotool`](https://github.com/ReimuNotMoe/ydotool) for auto-clicking and key-repeating on Fedora/Wayland.

`xdotool` and similar X11 tools don't work under Wayland's security model. `ydotool` gets around this by injecting input events at the kernel level (`/dev/uinput`), which works on both X11 and Wayland — but it's a command-line tool with no GUI and a fiddly setup (a root daemon, socket permissions, raw keycodes). This app wraps that setup in a native GNOME app: pick mouse click or key press, set an interval and a stop condition, optionally bind a global hotkey, and go.

## Features

- **Mouse click or key press** — click a mouse button (left/right/middle) or repeat a keypress on an interval.
- **Configurable stop condition** — run infinitely, for a fixed repeat count, or for a fixed duration.
- **Global hotkey** — start/stop from any window, even when the app isn't focused, by capturing a key on the physical keyboard.
- **Setup gate** — on launch, the app checks that the `input` group membership, the `ydotoold` daemon, and a physical keyboard device are all in place, and tells you exactly what to fix if not.

## Install (Fedora)

1. Download the latest `.rpm` from the [Releases page](https://github.com/RodrigoMRoli/auto-clicker/releases).
2. Install it:

       sudo dnf install ./auto-clicker-*.noarch.rpm

   This pulls in `ydotool`, GTK4, libadwaita, and the Python bindings automatically, and sets up the `ydotool` daemon for you.

3. One manual step remains — Linux group membership can't be granted by a package install for a specific user:

       sudo usermod -aG input $USER

   Then log out and back in.

4. Launch **Auto Clicker** from the GNOME app grid.

## How it works

Three pieces run inside one process:

- **UI (main thread)** — the Adwaita window holding all the settings widgets and the Start/Stop button.
- **Click/key engine (worker thread)** — loops calling `ydotool click`/`ydotool key` via `subprocess` at the configured interval until told to stop.
- **Global hotkey listener (background thread)** — reads the physical keyboard's `evdev` device directly (since `ydotool`'s injected device is write-only) and toggles the engine when the configured hotkey is pressed, regardless of window focus.

See [`docs/superpowers/specs/`](docs/superpowers/specs) for the full design docs behind the app and the RPM packaging.

## Developing

Want to build from source, run the app locally, or work on a change? See [CONTRIBUTING.md](CONTRIBUTING.md) for environment setup, running tests, and how to submit changes.

## Releasing

Pushing a tag matching `v*` (e.g. `v0.2.0`) triggers `.github/workflows/release.yml`, which builds, lints, and smoke-tests the RPM and attaches it to the corresponding GitHub Release.

## License

[MIT](LICENSE)
