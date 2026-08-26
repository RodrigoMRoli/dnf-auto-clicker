Name:           auto-clicker
Version:        0.1.0
Release:        1%{?dist}
Summary:        GTK4 auto-clicker and key-repeater for Wayland

License:        MIT
URL:            https://github.com/RodrigoMRoli/auto-clicker
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch

Requires:       python3
Requires:       python(abi) = %{python3_version}
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       python3-evdev
Requires:       ydotool

BuildRequires:  python3-devel

# Known rpmlint findings, accepted:
# - E: spelling-error (libadwaita, ydotool) — not in rpmlint's en_US dictionary; not real defects.
# - E: explicit-lib-dependency libadwaita — Fedora convention expects this dependency
#   auto-generated; hand-written here by design since this package isn't targeting
#   Fedora's official repos. Requires: libadwaita is intentional.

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
systemctl enable ydotool.service >/dev/null 2>&1 || :
systemctl restart ydotool.service >/dev/null 2>&1 || :

%postun
if [ "$1" -eq 0 ]; then
    rm -f /etc/systemd/system/ydotool.service.d/override.conf
    systemctl daemon-reload >/dev/null 2>&1 || :
fi

%changelog
* Wed Aug 26 2026 Rodrigo Roli <rodrigo.monteiro.roli@gmail.com> - 0.1.0-1
- Initial RPM packaging
