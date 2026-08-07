import subprocess
import time
from unittest.mock import MagicMock

from auto_clicker.config import ClickConfig
from auto_clicker.engine import ClickEngine, build_command


def test_build_command_for_mouse_click():
    config = ClickConfig(action="mouse_click", mouse_button="right")
    assert build_command(config) == ["ydotool", "click", "0xC1"]


def test_build_command_for_key_press():
    # ydotool key only accepts raw numeric Linux keycodes (per `man ydotool`
    # / the binary's own usage string: "we're using raw keycodes now"), so
    # symbolic KEY_* names must be converted before being passed to ydotool.
    # KEY_A's real evdev keycode is 30.
    config = ClickConfig(action="key_press", key_code="KEY_A")
    assert build_command(config) == ["ydotool", "key", "30:1", "30:0"]


def test_engine_stops_after_configured_count():
    config = ClickConfig(stop_mode="count", count=3, interval_ms=0)
    run = MagicMock()
    engine = ClickEngine(config, run=run)
    engine.start()
    deadline = time.monotonic() + 1.0
    while engine.is_running() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert engine.tick_count == 3
    assert run.call_count == 3


def test_engine_stops_after_configured_duration():
    config = ClickConfig(stop_mode="duration", duration_s=0.1, interval_ms=10)
    run = MagicMock()
    engine = ClickEngine(config, run=run)
    engine.start()
    time.sleep(0.3)
    assert not engine.is_running()
    assert engine.tick_count >= 1


def test_engine_manual_stop_interrupts_long_interval_immediately():
    config = ClickConfig(stop_mode="infinite", interval_ms=5000)
    run = MagicMock()
    engine = ClickEngine(config, run=run)
    engine.start()
    time.sleep(0.05)
    started_at = time.monotonic()
    engine.stop()
    elapsed = time.monotonic() - started_at
    assert elapsed < 1.0
    assert not engine.is_running()


def test_engine_records_error_and_stops_on_subprocess_failure():
    config = ClickConfig(stop_mode="infinite", interval_ms=0)
    failure = subprocess.CalledProcessError(returncode=1, cmd=["ydotool", "click", "0x00"])
    run = MagicMock(side_effect=failure)
    engine = ClickEngine(config, run=run)
    engine.start()
    deadline = time.monotonic() + 1.0
    while engine.is_running() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert engine.last_error is failure
    assert engine.tick_count == 0
