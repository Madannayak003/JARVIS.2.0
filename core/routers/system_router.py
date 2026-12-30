import re

from core.assistant_name import get_assistant_aliases
from core.skill_categories import LOCAL_APPLICATIONS

SYSTEM = {

    # * ---------------------------------------------------------
    # * JARVIS APPLICATION SHUTDOWN
    # * ---------------------------------------------------------

    "shutdown": {
        "action": "shutdown"
    },

    "shut down": {
        "action": "shutdown"
    },

    "shutdown jarvis": {
        "action": "shutdown"
    },

    "shut down jarvis": {
        "action": "shutdown"
    },

    "exit": {
        "action": "shutdown"
    },

    "quit": {
        "action": "shutdown"
    },

    "stop jarvis": {
        "action": "shutdown"
    },

    "terminate": {
        "action": "terminate_jarvis"
    },

    "go terminate": {
        "action": "terminate_jarvis"
    },

    "close jarvis": {
        "action": "terminate_jarvis"
    },

    "exit jarvis": {
        "action": "terminate_jarvis"
    },

    "quit jarvis": {
        "action": "terminate_jarvis"
    },

    # * ---------------------------------------------------------
    # * SYSTEM ACTIONS
    # * ---------------------------------------------------------

    "sleep": {
        "action": "sleep"
    },

    "lock": {
        "action": "lock"
    },

    "battery": {
        "action": "battery"
    },

    "battery status": {
        "action": "battery"
    },

    "show battery": {
        "action": "battery"
    },

    "show battery status": {
        "action": "battery"
    },

    "brightness up": {
        "action": "brightness",
        "direction": "up"
    },

    "brightness down": {
        "action": "brightness",
        "direction": "down"
    },

    "increase brightness": {
        "action": "brightness",
        "direction": "up"
    },

    "decrease brightness": {
        "action": "brightness",
        "direction": "down"
    },

    "increase volume": {
        "action": "volume",
        "direction": "up"
    },

    "decrease volume": {
        "action": "volume",
        "direction": "down"
    },

    "screenshot": {
        "action": "screenshot"
    },

    "take screenshot": {
        "action": "screenshot"
    },

    "time": {
        "action": "time"
    },

    "what time is it": {
        "action": "time"
    },

    # * Keep legacy/generic command callers compatible with natural time
    # * paraphrases. Live-first requests should prefer jarvis_capability__time,
    # * but these aliases prevent a compatibility command from falling into the
    # * general chat worker.
    "what time is it right now": {
        "action": "time"
    },

    "what time is it now": {
        "action": "time"
    },

    "what is the current time": {
        "action": "time"
    },

    "tell me the current time": {
        "action": "time"
    },

    "tell me the time": {
        "action": "time"
    },

    "what time is it at the moment": {
        "action": "time"
    },

    "what's the time at the moment": {
        "action": "time"
    },

    "current time": {
        "action": "time"
    },

    "date": {
        "action": "date"
    },

    "start agent": {
        "action": "start_agent"
    },

    "stop agent": {
        "action": "stop_agent"
    },

    "agent status": {
        "action": "agent_status"
    },
}


def system_route(command):

    command = command.lower().strip()

    if command.startswith("close "):
        app = command[len("close "):].strip()
        if app in LOCAL_APPLICATIONS:
            return [
                {
                    "action": "close_process",
                    "process": app,
                }
            ]

    assistant_shutdown_commands = {
        f"{prefix} {alias}"
        for prefix in ("close", "exit", "quit")
        for alias in get_assistant_aliases()
    }
    if command in assistant_shutdown_commands:
        return [{"action": "shutdown"}]

    if command in {
        "shutdown jarvis",
        "shut down jarvis",
        "shut yourself down",
        "shut down yourself",
        "close the jarvis application",
        "exit the jarvis application",
        "quit the jarvis application",
    }:
        return [{"action": "shutdown"}]

    # * ---------- Windows Running Applications ----------

    if command in {
        "running apps",
        "running applications",
        "list running apps",
        "list running applications",
        "show running apps",
        "what apps are open on my computer",
        "what applications are open on my computer",
    }:
        return [{"action": "running_apps"}]

    # * ---------- Lock ----------

    if command in [
        "lock",
        "lock computer",
        "lock pc",
        "lock laptop",
        "lock screen",
        "lock my screen",
        "lock this computer",
        "lock this pc",
        "lock my pc",
        "lock my laptop",
    ]:
        return [{"action": "lock"}]

    # * ---------- Windows Shutdown ----------

    if command in [
        "shutdown computer",
        "shut down my computer",
        "turn off windows",
        "turn off my computer",
        "power off my computer",
        "shutdown pc",
        "shutdown my pc",
        "shutdown system",
        "shut down computer",
        "shut down system",
        "power off computer",
        "power off system",
        "turn off my pc",
        "power off my pc",
        "shutdown my laptop",
        "shut down my laptop",
        "turn off my laptop",
        "power off laptop",
    ]:
        return [{"action": "pc_shutdown"}]

    # * ---------- Restart ----------

    if command in [
        "restart my pc",
        "restart computer",
        "restart the computer",
        "restart pc",
        "reboot computer",
        "reboot my pc",
        "restart my laptop",
        "reboot my laptop",
    ]:
        return [{"action": "pc_restart"}]

    # * ---------- Sleep ----------

    if command in [
        "sleep my pc",
        "sleep computer",
        "sleep the computer",
        "sleep pc",
        "put computer to sleep",
        "put my computer to sleep",
        "sleep my laptop",
        "put my laptop to sleep",
    ]:
        return [{"action": "sleep"}]
    
    # * ---------- Fixed Volume ----------

    match = re.fullmatch(
        r"(?:set|change)\s+(?:the\s+)?volume\s+(?:to\s+)?(\d{1,3})(?:\s*(?:percent|%))?",
        command,
    )

    if match:
        percent = int(match.group(1))

        if 0 <= percent <= 100:
            return [
                {
                    "action": "volume",
                    "percent": percent,
                }
            ]

        return None

    # * ---------- Fixed Brightness ----------

    match = re.fullmatch(
        r"(?:set|change)\s+(?:the\s+)?brightness\s+(?:to\s+)?(\d{1,3})(?:\s*(?:percent|%))?",
        command,
    )

    if match:
        percent = int(match.group(1))

        if 0 <= percent <= 100:
            return [
                {
                    "action": "brightness",
                    "percent": percent,
                }
            ]

        return None

    # * ---------- Exact system commands ----------

    if command in SYSTEM:
        return [SYSTEM[command]]

    return None
