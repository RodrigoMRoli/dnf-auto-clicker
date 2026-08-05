import grp
import os
import socket
from dataclasses import dataclass

import evdev


def check_input_group() -> bool:
    try:
        input_gid = grp.getgrnam("input").gr_gid
    except KeyError:
        return False
    return input_gid in os.getgroups()


def check_ydotoold_socket() -> bool:
    socket_path = os.environ.get(
        "YDOTOOL_SOCKET",
        f"/run/user/{os.getuid()}/.ydotool_socket",
    )
    if not os.path.exists(socket_path):
        return False
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.connect(socket_path)
        return True
    except OSError:
        return False
    finally:
        sock.close()


def check_keyboard_device() -> bool:
    for path in evdev.list_devices():
        try:
            device = evdev.InputDevice(path)
            if "ydotool" in device.name.lower():
                continue
            capabilities = device.capabilities().get(evdev.ecodes.EV_KEY, [])
        except PermissionError:
            continue
        if evdev.ecodes.KEY_A in capabilities:
            return True
    return False


@dataclass
class GateResult:
    input_group_ok: bool
    ydotoold_ok: bool
    keyboard_device_ok: bool

    @property
    def all_ok(self) -> bool:
        return self.input_group_ok and self.ydotoold_ok and self.keyboard_device_ok


def run_startup_gate() -> GateResult:
    return GateResult(
        input_group_ok=check_input_group(),
        ydotoold_ok=check_ydotoold_socket(),
        keyboard_device_ok=check_keyboard_device(),
    )
