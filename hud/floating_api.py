"""Local contracts used by the floating presentation surface."""

from __future__ import annotations

from dataclasses import dataclass


HUD_BRIDGE_URL = "http://127.0.0.1:8766"
JARVIS_DASHBOARD_URL = "http://127.0.0.1:8765"
FLOATING_PATH = "/floating"


@dataclass(frozen=True)
class FloatingEndpoints:
    """Stable local endpoints shared by the dashboard and floating UI."""

    bridge_url: str = HUD_BRIDGE_URL
    dashboard_url: str = JARVIS_DASHBOARD_URL

    @property
    def enter(self) -> str:
        return f"{self.bridge_url}/floating/enter"

    @property
    def restore(self) -> str:
        return f"{self.bridge_url}/floating/restore"

    @property
    def status(self) -> str:
        return f"{self.bridge_url}/floating/status"


FLOATING_ENDPOINTS = FloatingEndpoints()
