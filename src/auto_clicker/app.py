import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gio

from auto_clicker.window import AutoClickerWindow


class AutoClickerApp(Adw.Application):
    def __init__(self):
        super().__init__(
            application_id="dev.rodrigomroli.AutoClicker",
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )
        self.connect("activate", self._on_activate)

    def _on_activate(self, app: Adw.Application) -> None:
        window = AutoClickerWindow(application=app)
        window.present()


def main() -> int:
    app = AutoClickerApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
