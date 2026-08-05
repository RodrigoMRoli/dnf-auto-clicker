from unittest.mock import MagicMock, patch

import evdev

from auto_clicker.startup_checks import (
    check_input_group,
    check_keyboard_device,
    check_ydotoold_socket,
    run_startup_gate,
)


def test_check_input_group_true_when_gid_present():
    fake_group = MagicMock(gr_gid=42)
    with patch("auto_clicker.startup_checks.grp.getgrnam", return_value=fake_group), \
         patch("auto_clicker.startup_checks.os.getgroups", return_value=[1000, 42]):
        assert check_input_group() is True


def test_check_input_group_false_when_gid_missing():
    fake_group = MagicMock(gr_gid=42)
    with patch("auto_clicker.startup_checks.grp.getgrnam", return_value=fake_group), \
         patch("auto_clicker.startup_checks.os.getgroups", return_value=[1000]):
        assert check_input_group() is False


def test_check_ydotoold_socket_false_when_path_missing():
    with patch("auto_clicker.startup_checks.os.path.exists", return_value=False):
        assert check_ydotoold_socket() is False


def test_check_ydotoold_socket_true_when_connect_succeeds():
    fake_socket = MagicMock()
    with patch("auto_clicker.startup_checks.os.path.exists", return_value=True), \
         patch("auto_clicker.startup_checks.socket.socket", return_value=fake_socket):
        assert check_ydotoold_socket() is True
    fake_socket.connect.assert_called_once()


def test_check_keyboard_device_true_when_key_capable_device_found():
    fake_device = MagicMock()
    fake_device.capabilities.return_value = {evdev.ecodes.EV_KEY: [evdev.ecodes.KEY_A]}
    with patch("auto_clicker.startup_checks.evdev.list_devices", return_value=["/dev/input/event3"]), \
         patch("auto_clicker.startup_checks.evdev.InputDevice", return_value=fake_device):
        assert check_keyboard_device() is True


def test_check_keyboard_device_false_when_no_devices():
    with patch("auto_clicker.startup_checks.evdev.list_devices", return_value=[]):
        assert check_keyboard_device() is False


def test_check_keyboard_device_false_when_only_ydotool_virtual_device():
    fake_device = MagicMock()
    fake_device.name = "ydotoold virtual device"
    fake_device.capabilities.return_value = {evdev.ecodes.EV_KEY: [evdev.ecodes.KEY_A]}
    with patch("auto_clicker.startup_checks.evdev.list_devices", return_value=["/dev/input/event3"]), \
         patch("auto_clicker.startup_checks.evdev.InputDevice", return_value=fake_device):
        assert check_keyboard_device() is False


def test_check_keyboard_device_skips_permission_error_and_finds_real_device():
    fake_real_device = MagicMock()
    fake_real_device.name = "Real Keyboard"
    fake_real_device.capabilities.return_value = {evdev.ecodes.EV_KEY: [evdev.ecodes.KEY_A]}

    def fake_input_device(path):
        if path == "/dev/input/event1":
            raise PermissionError
        return fake_real_device

    with patch("auto_clicker.startup_checks.evdev.list_devices", return_value=["/dev/input/event1", "/dev/input/event2"]), \
         patch("auto_clicker.startup_checks.evdev.InputDevice", side_effect=fake_input_device):
        assert check_keyboard_device() is True


def test_run_startup_gate_all_ok():
    with patch("auto_clicker.startup_checks.check_input_group", return_value=True), \
         patch("auto_clicker.startup_checks.check_ydotoold_socket", return_value=True), \
         patch("auto_clicker.startup_checks.check_keyboard_device", return_value=True):
        result = run_startup_gate()
    assert result.all_ok is True


def test_run_startup_gate_fails_if_any_check_fails():
    with patch("auto_clicker.startup_checks.check_input_group", return_value=True), \
         patch("auto_clicker.startup_checks.check_ydotoold_socket", return_value=False), \
         patch("auto_clicker.startup_checks.check_keyboard_device", return_value=True):
        result = run_startup_gate()
    assert result.all_ok is False
