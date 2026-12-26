from skills.system import brightness as brightness_module


def test_brightness_reports_unavailable_without_backend(monkeypatch):
    monkeypatch.setattr(brightness_module, "sbc", None)
    monkeypatch.setattr(brightness_module, "speak", lambda _message: None)

    result = brightness_module.brightness({"direction": "status"})

    assert result["ok"] is False
    assert result["status"] == "unavailable"
    assert result["action"] == "brightness"


def test_brightness_uses_existing_backend_when_available(monkeypatch):
    class Backend:
        def get_brightness(self):
            return [42]

        def set_brightness(self, _percent):
            return None

    monkeypatch.setattr(brightness_module, "sbc", Backend())
    monkeypatch.setattr(brightness_module, "speak", lambda _message: None)

    assert brightness_module.brightness({"direction": "status"}) is True
