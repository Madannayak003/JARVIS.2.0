"""Retired interface-mode router tests."""

import unittest

raise unittest.SkipTest(
    "The old skills.system.interface_mode module was retired; HUD mode routing is now in the current HUD/voice paths"
)

from unittest.mock import patch

from core.routers.system_router import system_route
from skills.system.interface_mode import interface_mode_for_text


def test_explicit_interface_commands_are_intercepted_locally():
    cases = {
        "Switch to HUMANOID": "humanoid",
        "enable humanoid mode.": "humanoid",
        "Open humanoid interface!": "humanoid",
        "Return to Ultron": "ultron",
        "Exit humanoid mode": "ultron",
    }

    for command, mode in cases.items():
        with patch("skills.system.interface_mode.HUDAdapter.interface_mode") as emit:
            assert interface_mode_for_text(command) is True
            emit.assert_called_once_with(mode)


def test_non_explicit_humanoid_discussion_is_not_intercepted():
    with patch("skills.system.interface_mode.HUDAdapter.interface_mode") as emit:
        assert interface_mode_for_text("What is humanoid mode?") is False
        emit.assert_not_called()


def test_system_router_preserves_local_mode_action():
    assert system_route("open humanoid interface") == [
        {"action": "switch_interface", "mode": "humanoid"}
    ]
    assert system_route("exit humanoid mode") == [
        {"action": "switch_interface", "mode": "ultron"}
    ]
