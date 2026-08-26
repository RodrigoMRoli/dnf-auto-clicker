# RPM Packaging + Desktop Launch Design

## Purpose

Today, installing and running Auto Clicker requires a developer workflow:
clone the repo, create a venv, `pip install -e`, and run `auto-clicker` from
a terminal. The goal is to let a non-developer find the GitHub repo, download
a package from the Releases page, and end up with the app in their GNOME
app grid — no Python packaging knowledge required.

## Environment Assumptions

- Fedora only (matches the project's existing scope — no cross-distro or
  cross-desktop-environment support is in scope here).
- GitHub Actions is available for this repo and can publish Release assets.
- The one Linux-level prerequisite that cannot be automated by any package
  manager — adding the invoking user to the `input` group and re-logging in
  — remains a manual, documented step regardless of packaging approach.

## Architecture

A `noarch` RPM, built by a GitHub Actions workflow on every `v*` tag push,
attached as a Release asset. End-user flow:

1. Open the repo's Releases page.
2. Download `auto-clicker-<version>-1.fc<N>.noarch.rpm`.
3. `sudo dnf install ./auto-clicker-*.rpm` — pulls in `python3-gobject`,
   `gtk4`, `libadwaita`, `python3-evdev`, and `ydotool` as real RPM
   dependencies.
4. The app appears in the GNOME app grid.
5. One remaining manual step (documented, not automated):
   `sudo usermod -aG input $USER`, then log out and back in.

This does not replace the existing pip/venv path — that stays documented
under a "Developing" heading for contributors who want an editable install.

## Components

### `auto-clicker.spec` (repo root)

A pragmatic, hand-written spec — not aimed at inclusion in Fedora's official
repos (that would require Packaging Guidelines compliance and fighting
`%pyproject_*` macros' automatic dependency generation, which chokes on the
project's `evdev-binary` PyPI shim since that package doesn't exist as a
Fedora `python3dist()` name). Instead:

- `%install` copies `src/auto_clicker/` directly into `%{python3_sitelib}`
  and writes the `auto-clicker` console-script wrapper (equivalent to the
  entry point in `pyproject.toml`), rather than invoking pip/wheel machinery.
- `BuildArch: noarch` (pure Python + GTK bindings, no compiled extension of
  our own).
- `Requires: python3-gobject gtk4 libadwaita python3-evdev ydotool` —
  declared explicitly by hand, not generated. Note `python3-evdev` (Fedora's
  prebuilt binary package) is used here instead of the `evdev-binary` PyPI
  package the pip-install path uses; both provide the same importable
  `evdev` module, so no code changes are needed. The `evdev-binary` /
  kernel-headers problem documented in the README only affects building
  from source via pip — Fedora's own prebuilt `python3-evdev` sidesteps it
  entirely.
- `%post` enables and starts `ydotool.service`, and writes the socket-perm
  systemd drop-in override (`/etc/systemd/system/ydotool.service.d/override.conf`)
  that today is a manual step in the README. This is deterministic
  system-wide config, safe to automate.

### `data/dev.rodrigomroli.AutoClicker.desktop`

```
[Desktop Entry]
Type=Application
Name=Auto Clicker
Comment=GTK4 auto-clicker and key-repeater for Wayland
Exec=auto-clicker
Icon=input-mouse
Terminal=false
Categories=Utility;
StartupWMClass=dev.rodrigomroli.AutoClicker
```

- `Icon=input-mouse` is a stock Adwaita/hicolor icon name — a generic
  placeholder, no image asset to ship or maintain. Swappable later for a
  custom icon by adding a file under `data/icons/` and changing `Icon=`.
- `StartupWMClass` matches the existing `application_id` already set in
  `app.py`, so GNOME Shell correctly associates the running window with the
  launcher/taskbar icon.
- Installed by the spec's `%install` to `/usr/share/applications/`.

### `.github/workflows/release.yml`

- Trigger: push of a tag matching `v*`.
- Runs inside a `fedora:latest` container.
- Installs `rpm-build`, `rpmdevtools`, `rpmlint`.
- Runs `rpmbuild -bb auto-clicker.spec`.
- Runs `rpmlint` on the built RPM (fails the workflow on errors).
- Smoke-tests the RPM: installs it fresh inside the same Fedora container
  via `dnf install`, then verifies the `auto-clicker` console script exists
  and `python3 -c "import auto_clicker"` succeeds — catches missing
  `Requires` before anything ships.
- Uploads the resulting `.rpm` to the GitHub Release for that tag (creating
  the release from the tag if it doesn't already exist).

### README updates

- New "Install (Fedora)" section at the top: link to Releases, `dnf install
  ./auto-clicker-*.rpm`, then the one remaining `usermod -aG input` +
  relogin step.
- Existing venv/pip instructions move under a "Developing" heading, kept
  as-is for contributors.

## Data Flow

Tag push (`v0.2.0`) → Actions builds + lints + smoke-tests the RPM → RPM
attached to the GitHub Release → user downloads and `dnf install`s it →
Fedora resolves `Requires` from its own repos → `%post` wires up the
ydotool daemon → user does the one-time `usermod -aG input` + relogin →
app launches from the GNOME app grid.

## Testing

- `rpmlint` in CI on the built package.
- CI installs the freshly-built RPM into a clean `fedora:latest` container
  and verifies the console script and Python import both work — this is
  the regression check for missing/wrong `Requires`.
- The existing `pytest` suite is untouched; this work only adds packaging,
  it does not change `auto_clicker` application code.

## Out of Scope

- Cross-distro packaging (Flatpak, `.deb`, AppImage) — Flatpak's sandbox
  actively fights `ydotool`'s need for raw `/tmp/.ydotool_socket` and evdev
  device access, and the project only targets Fedora today.
- Submitting the package to Fedora's official repos / COPR — possible
  future work, but a materially different (and heavier) process than what's
  needed here.
- Automating `usermod -aG input $USER` — inherently requires knowing which
  interactive user to modify and a relogin, which no package install step
  can do generically.
