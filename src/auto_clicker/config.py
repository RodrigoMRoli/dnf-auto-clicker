from dataclasses import dataclass
from typing import Literal

Action = Literal["mouse_click", "key_press"]
MouseButton = Literal["left", "right", "middle"]
StopMode = Literal["infinite", "count", "duration"]


@dataclass
class ClickConfig:
    action: Action = "mouse_click"
    mouse_button: MouseButton = "left"
    key_code: str = "KEY_ENTER"
    interval_ms: float = 100.0
    stop_mode: StopMode = "infinite"
    count: int = 10
    duration_s: float = 5.0
    hotkey: str = "KEY_F6"
