import os

import pytest

pytestmark = pytest.mark.skipif(
    "WAYLAND_DISPLAY" not in os.environ and "DISPLAY" not in os.environ,
    reason="requires a running graphical session",
)


def test_window_builds_without_crashing():
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw

    Adw.init()
    window = None
    try:
        from auto_clicker.window import AutoClickerWindow

        app = Adw.Application(application_id="dev.rodrigomroli.AutoClickerTest")
        window = AutoClickerWindow(application=app)
        assert window.get_title() == "Auto Clicker"
    finally:
        if window is not None:
            window.destroy()
