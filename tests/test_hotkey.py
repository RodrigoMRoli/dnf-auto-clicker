from collections import namedtuple
from unittest.mock import MagicMock, patch

from evdev import ecodes

from auto_clicker.hotkey import (
    HotkeyListener,
    capture_key,
    is_keydown,
    keycode_name,
)

FakeEvent = namedtuple("FakeEvent", ["type", "code", "value"])


def test_keycode_name_resolves_key_a():
    assert keycode_name(ecodes.KEY_A) == "KEY_A"


def test_keycode_name_returns_first_alias_as_str_for_tuple_aliases():
    # Some codes (e.g. 113) resolve to a tuple of aliases in ecodes.KEY on
    # this evdev build, not a list; keycode_name must unwrap tuples too and
    # return a plain str, not the raw tuple (which crashes downstream GTK
    # and evdev.ecodes.ecodes[] lookups).
    expected = ecodes.KEY[113][0]
    result = keycode_name(113)
    assert isinstance(result, str)
    assert result == expected


def test_keycode_name_returns_none_for_non_key_code():
    # Combo keyboard/mouse devices can emit EV_KEY events for button codes
    # (e.g. BTN_LEFT) that aren't in the ecodes.KEY dict; this must not raise.
    assert keycode_name(ecodes.BTN_LEFT) is None


def test_is_keydown_true_for_press_false_for_release():
    press = FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_A, value=1)
    release = FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_A, value=0)
    assert is_keydown(press) is True
    assert is_keydown(release) is False


def test_capture_key_returns_first_keydown_name():
    events = [
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_A, value=0),
        FakeEvent(type=ecodes.EV_SYN, code=0, value=0),
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_F6, value=1),
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_B, value=1),
    ]
    assert capture_key(events) == "KEY_F6"


def test_capture_key_returns_none_when_no_keydown_present():
    events = [FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_A, value=0)]
    assert capture_key(events) is None


def test_capture_key_skips_non_key_keydown_event():
    events = [
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.BTN_LEFT, value=1),
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_F6, value=1),
    ]
    assert capture_key(events) == "KEY_F6"


def test_hotkey_listener_calls_on_toggle_only_for_matching_keydown():
    events = [
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_A, value=1),
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_F6, value=0),
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_F6, value=1),
    ]
    fake_device = MagicMock()
    fake_device.read_loop.return_value = iter(events)
    on_toggle = MagicMock()

    listener = HotkeyListener("/dev/input/event0", "KEY_F6", on_toggle)
    with patch("auto_clicker.hotkey.evdev.InputDevice", return_value=fake_device):
        listener._run()

    on_toggle.assert_called_once()


def test_hotkey_listener_skips_non_key_events_without_raising():
    events = [
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.BTN_LEFT, value=1),
        FakeEvent(type=ecodes.EV_KEY, code=ecodes.KEY_F6, value=1),
    ]
    fake_device = MagicMock()
    fake_device.read_loop.return_value = iter(events)
    on_toggle = MagicMock()

    listener = HotkeyListener("/dev/input/event0", "KEY_F6", on_toggle)
    with patch("auto_clicker.hotkey.evdev.InputDevice", return_value=fake_device):
        listener._run()

    on_toggle.assert_called_once()
