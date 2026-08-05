from auto_clicker.config import ClickConfig


def test_default_config_values():
    config = ClickConfig()
    assert config.action == "mouse_click"
    assert config.mouse_button == "left"
    assert config.key_code == "KEY_ENTER"
    assert config.interval_ms == 100.0
    assert config.stop_mode == "infinite"
    assert config.count == 10
    assert config.duration_s == 5.0
    assert config.hotkey == "KEY_F6"


def test_config_is_mutable_for_ui_binding():
    config = ClickConfig()
    config.interval_ms = 250.0
    config.stop_mode = "count"
    config.count = 5
    assert config.interval_ms == 250.0
    assert config.stop_mode == "count"
    assert config.count == 5
