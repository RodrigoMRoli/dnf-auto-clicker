# RPM Packaging + Desktop Launch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let a non-developer download a `.rpm` from the project's GitHub Releases page and end up with Auto Clicker installed and launchable from the GNOME app grid, instead of requiring a pip/venv developer workflow.

**Architecture:** A hand-written, pragmatic `auto-clicker.spec` (not aimed at Fedora's official repos) builds a `noarch` RPM that copies the existing `src/auto_clicker` package into `%{python3_sitelib}`, installs a `.desktop` launcher, and declares real RPM `Requires` for GTK4/libadwaita/evdev/ydotool. A GitHub Actions workflow builds, lints, and smoke-tests this spec inside a `fedora:latest` container on every `v*` tag push, then attaches the resulting `.rpm` to the GitHub Release.

**Tech Stack:** RPM spec (rpmbuild), systemd unit drop-in, GitHub Actions (container job), desktop-file-utils.

## Global Constraints

- Fedora only — no cross-distro packaging in this plan (per spec's "Out of Scope").
- License is MIT (per user decision during brainstorming — not yet declared anywhere in the repo).
- `python3-evdev` (Fedora's prebuilt package) is used in the RPM, not the `evdev-binary` PyPI shim used by the existing pip/venv path — both provide the same importable `evdev` module, so no application code changes.
- The `input` group GID is a static, Fedora-assigned system GID (confirmed via `/usr/lib/sysusers.d/setup.conf: g input 104`) — safe to look up dynamically at install time via `getent group input`, matching the existing README's manual instructions.
- One prerequisite remains manual regardless of packaging: `sudo usermod -aG input $USER` + relogin.
- Existing `pytest` suite and application code (`src/auto_clicker/*`) are not modified by this plan.

---

### Task 1: Add MIT license

**Files:**
- Create: `LICENSE`
- Modify: `pyproject.toml`

**Interfaces:**
- Produces: `LICENSE` file at repo root; `license = "MIT"` field in `pyproject.toml`, consumed by Task 3's spec `License:` tag.

- [ ] **Step 1: Create the LICENSE file**

```
MIT License

Copyright (c) 2026 Rodrigo Roli

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

- [ ] **Step 2: Add the license field to `pyproject.toml`**

In `pyproject.toml`, add `license = "MIT"` right after the `description` line:

```toml
[project]
name = "auto-clicker"
version = "0.1.0"
description = "GTK4 GUI for ydotool auto-clicking and key repeating"
license = "MIT"
requires-python = ">=3.11"
```

- [ ] **Step 3: Verify**

Run: `python3 -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['license'])"`
Expected: `MIT`

- [ ] **Step 4: Commit**

```bash
git add LICENSE pyproject.toml
git commit -m "docs: add MIT license"
```

---

### Task 2: Add the desktop launcher file

**Files:**
- Create: `data/dev.rodrigomroli.AutoClicker.desktop`

**Interfaces:**
- Produces: `data/dev.rodrigomroli.AutoClicker.desktop`, consumed by Task 3's spec `%install`/`%files`.

- [ ] **Step 1: Create the directory and desktop file**

```bash
mkdir -p data
```

`data/dev.rodrigomroli.AutoClicker.desktop`:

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

- [ ] **Step 2: Validate the desktop file**

Run: `desktop-file-validate data/dev.rodrigomroli.AutoClicker.desktop`
Expected: no output (no errors/warnings). If `desktop-file-validate` is not installed, run `sudo dnf install -y desktop-file-utils` first.

- [ ] **Step 3: Commit**

```bash
git add data/dev.rodrigomroli.AutoClicker.desktop
git commit -m "feat: add desktop launcher file"
```

---

### Task 3: Write the RPM spec and verify it builds locally

**Files:**
- Create: `auto-clicker.spec`

**Interfaces:**
- Consumes: `LICENSE` (Task 1), `data/dev.rodrigomroli.AutoClicker.desktop` (Task 2), `src/auto_clicker/*` (existing).
- Produces: `auto-clicker.spec` at repo root, consumed by Task 4's GitHub Actions workflow. Package name `auto-clicker`, binary `/usr/bin/auto-clicker`, desktop file at `/usr/share/applications/dev.rodrigomroli.AutoClicker.desktop`.

- [ ] **Step 1: Install local RPM build tools**

```bash
sudo dnf install -y rpm-build rpmlint rpmdevtools
```

- [ ] **Step 2: Write `auto-clicker.spec`**

```spec
Name:           auto-clicker
Version:        0.1.0
Release:        1%{?dist}
Summary:        GTK4 auto-clicker and key-repeater for Wayland

License:        MIT
URL:            https://github.com/RodrigoMRoli/auto-clicker
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch

Requires:       python3
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       python3-evdev
Requires:       ydotool

%description
A GTK4 + libadwaita GUI over ydotool for auto-clicking and key-repeating
on Fedora/Wayland. Provides configurable click/key repeat intervals, a
stop condition, and a global hotkey to start/stop from any window.

%prep
%autosetup

%build
# Pure Python, nothing to compile.

%install
rm -rf %{buildroot}

install -d %{buildroot}%{python3_sitelib}/auto_clicker
cp -r src/auto_clicker/* %{buildroot}%{python3_sitelib}/auto_clicker/
find %{buildroot}%{python3_sitelib}/auto_clicker -name '__pycache__' -exec rm -rf {} +

install -d %{buildroot}%{_bindir}
cat > %{buildroot}%{_bindir}/auto-clicker <<'WRAPPER'
#!/usr/bin/python3
import sys
from auto_clicker.app import main
if __name__ == "__main__":
    sys.exit(main())
WRAPPER
chmod 755 %{buildroot}%{_bindir}/auto-clicker

install -d %{buildroot}%{_datadir}/applications
install -m 644 data/dev.rodrigomroli.AutoClicker.desktop \
    %{buildroot}%{_datadir}/applications/dev.rodrigomroli.AutoClicker.desktop

%files
%license LICENSE
%{python3_sitelib}/auto_clicker/
%{_bindir}/auto-clicker
%{_datadir}/applications/dev.rodrigomroli.AutoClicker.desktop

%post
INPUT_GID=$(getent group input | cut -d: -f3)
if [ -n "$INPUT_GID" ]; then
    mkdir -p /etc/systemd/system/ydotool.service.d
    printf '[Service]\nExecStart=\nExecStart=/usr/bin/ydotoold --socket-perm=0660 --socket-own=root:%s\n' "$INPUT_GID" \
        > /etc/systemd/system/ydotool.service.d/override.conf
    systemctl daemon-reload >/dev/null 2>&1 || :
fi
systemctl enable --now ydotool.service >/dev/null 2>&1 || :

%postun
if [ "$1" -eq 0 ]; then
    rm -f /etc/systemd/system/ydotool.service.d/override.conf
    systemctl daemon-reload >/dev/null 2>&1 || :
fi

%changelog
* Wed Aug 26 2026 Rodrigo Roli <rodrigo.monteiro.roli@gmail.com> - 0.1.0-1
- Initial RPM packaging
```

- [ ] **Step 3: Build the source tarball and RPM locally**

```bash
mkdir -p ~/rpmbuild/{SOURCES,SPECS,BUILD,RPMS,SRPMS}
git archive --format=tar.gz --prefix=auto-clicker-0.1.0/ -o ~/rpmbuild/SOURCES/auto-clicker-0.1.0.tar.gz HEAD
cp auto-clicker.spec ~/rpmbuild/SPECS/
rpmbuild -bb ~/rpmbuild/SPECS/auto-clicker.spec
```

Expected: build succeeds, ending with a line like `Wrote: /home/<you>/rpmbuild/RPMS/noarch/auto-clicker-0.1.0-1.<dist>.noarch.rpm`. This only writes into `~/rpmbuild/` — it does not touch the host system.

- [ ] **Step 4: Lint the built package**

```bash
rpmlint ~/rpmbuild/RPMS/noarch/auto-clicker-0.1.0-1.*.noarch.rpm
```

Expected: no `E:` (error) lines. `W:` (warning) lines are acceptable for this non-Fedora-official package.

- [ ] **Step 5: Inspect package contents and dependencies without installing**

```bash
rpm -qlp ~/rpmbuild/RPMS/noarch/auto-clicker-0.1.0-1.*.noarch.rpm
rpm -qp --requires ~/rpmbuild/RPMS/noarch/auto-clicker-0.1.0-1.*.noarch.rpm
```

Expected: file list includes `/usr/bin/auto-clicker`, `/usr/share/applications/dev.rodrigomroli.AutoClicker.desktop`, and the `auto_clicker` package files under site-packages; requires list includes `python3-gobject`, `gtk4`, `libadwaita`, `python3-evdev`, `ydotool`.

- [ ] **Step 6: Commit**

```bash
git add auto-clicker.spec
git commit -m "feat: add RPM spec for packaging auto-clicker"
```

---

### Task 4: Automate RPM build + release via GitHub Actions

**Files:**
- Create: `.github/workflows/release.yml`

**Interfaces:**
- Consumes: `auto-clicker.spec` (Task 3), repo contents via `actions/checkout`.
- Produces: on `v*` tag push, a GitHub Release with a `.rpm` asset attached.

- [ ] **Step 1: Write the workflow file**

`.github/workflows/release.yml`:

```yaml
name: Release RPM

on:
  push:
    tags:
      - "v*"

jobs:
  build-rpm:
    runs-on: ubuntu-latest
    container:
      image: fedora:latest
    steps:
      - name: Install build tools
        run: dnf install -y git rpm-build rpmlint rpmdevtools

      - name: Mark workspace as safe for git
        run: git config --global --add safe.directory "$GITHUB_WORKSPACE"

      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Compute version from tag
        id: version
        run: |
          VERSION="${GITHUB_REF_NAME#v}"
          echo "version=$VERSION" >> "$GITHUB_OUTPUT"

      - name: Set spec version to match tag
        run: |
          sed -i "s/^Version:.*/Version:        ${{ steps.version.outputs.version }}/" auto-clicker.spec

      - name: Build source tarball
        run: |
          mkdir -p ~/rpmbuild/{SOURCES,SPECS,BUILD,RPMS,SRPMS}
          git archive --format=tar.gz \
            --prefix=auto-clicker-${{ steps.version.outputs.version }}/ \
            -o ~/rpmbuild/SOURCES/auto-clicker-${{ steps.version.outputs.version }}.tar.gz \
            HEAD
          cp auto-clicker.spec ~/rpmbuild/SPECS/

      - name: Build RPM
        run: rpmbuild -bb ~/rpmbuild/SPECS/auto-clicker.spec

      - name: Lint RPM
        run: rpmlint ~/rpmbuild/RPMS/noarch/auto-clicker-*.noarch.rpm

      - name: Smoke-test install
        run: |
          dnf install -y ~/rpmbuild/RPMS/noarch/auto-clicker-*.noarch.rpm
          test -x /usr/bin/auto-clicker
          python3 -c "import auto_clicker"

      - name: Move RPM for upload
        run: cp ~/rpmbuild/RPMS/noarch/auto-clicker-*.noarch.rpm .

      - name: Upload to GitHub Release
        uses: softprops/action-gh-release@v2
        with:
          files: auto-clicker-*.noarch.rpm
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

- [ ] **Step 2: Validate workflow YAML syntax locally**

```bash
python3 -c "import yaml; yaml.safe_load(open('.github/workflows/release.yml'))"
```

Expected: no error (prints nothing).

- [ ] **Step 3: Commit**

```bash
git add .github/workflows/release.yml
git commit -m "ci: build and publish RPM on version tag push"
```

- [ ] **Step 4: Push and verify with a real tag**

```bash
git push origin master
git tag v0.1.0
git push origin v0.1.0
```

Then check the Actions tab for the `Release RPM` run and confirm it completes successfully and the tag's Release page has `auto-clicker-0.1.0-1.<dist>.noarch.rpm` attached.

---

### Task 5: Update README for non-dev install

**Files:**
- Modify: `README.md`

**Interfaces:**
- Consumes: nothing new — restructures existing content.

- [ ] **Step 1: Restructure `README.md`**

Replace the full file contents with:

```markdown
# Auto Clicker

A GTK4 + libadwaita GUI over `ydotool` for auto-clicking and key-repeating on Fedora/Wayland.

## Install (Fedora)

1. Download the latest `.rpm` from the [Releases page](https://github.com/RodrigoMRoli/auto-clicker/releases).
2. Install it:

       sudo dnf install ./auto-clicker-*.noarch.rpm

   This pulls in `ydotool`, GTK4, libadwaita, and the Python bindings automatically, and sets up the `ydotool` daemon for you.

3. One manual step remains — Linux group membership can't be granted by a package install for a specific user:

       sudo usermod -aG input $USER

   Then log out and back in.

4. Launch **Auto Clicker** from the GNOME app grid.

## Developing

- `ydotool` and `ydotoold` installed (`sudo dnf install ydotool`).
- Add your user to the `input` group, then log out and back in:
  `sudo usermod -aG input $USER`
- Grant the `input` group access to the daemon's socket. The packaged `ydotool.service` runs `ydotoold` as root with a `0600` socket owned by `root:root`, which no unprivileged user can reach — override it with a drop-in. Note `ydotoold --socket-own` only accepts a numeric GID, not a group name, so look up the `input` group's GID first:

      sudo mkdir -p /etc/systemd/system/ydotool.service.d
      sudo bash -c 'printf "[Service]\nExecStart=\nExecStart=/usr/bin/ydotoold --socket-perm=0660 --socket-own=root:$(getent group input | cut -d: -f3)\n" > /etc/systemd/system/ydotool.service.d/override.conf'
      sudo systemctl daemon-reload

- Enable and start the daemon: `sudo systemctl enable --now ydotool.service` (the systemd unit is named `ydotool.service`, not `ydotoold`, even though the binary it runs is `ydotoold`).
- GTK4 and libadwaita GObject Introspection bindings (`sudo dnf install python3-gobject gtk4 libadwaita`).

Note: this project depends on `evdev-binary` rather than plain `evdev` (python-evdev), since compiling the latter's C extension requires a `kernel-headers` package matching your exact running kernel version, which isn't always available in the Fedora repos. `evdev-binary` is a prebuilt-wheel fork exposing the identical `evdev` API. The RPM package instead depends on Fedora's prebuilt `python3-evdev`, which doesn't have this problem.

### Setup

    python3 -m venv --system-site-packages .venv
    source .venv/bin/activate
    pip install -e ".[dev]"

### Run

    auto-clicker

### Test

    pytest

## Releasing

Pushing a tag matching `v*` (e.g. `v0.2.0`) triggers `.github/workflows/release.yml`, which builds, lints, and smoke-tests the RPM and attaches it to the corresponding GitHub Release.
```

- [ ] **Step 2: Verify links/formatting render correctly**

Run: `python3 -c "import pathlib; print(len(pathlib.Path('README.md').read_text()))"`
Expected: prints a nonzero character count (sanity check the file isn't empty/truncated).

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: document RPM install path, move dev setup under Developing"
```
