# JARVIS

JARVIS is a lightweight Windows desktop AI assistant. Its entire interface is
one compact, always-on-top Dynamic Island-style pill; there is no dashboard
mode and no full-screen HUD.

## Runtime architecture

- `main.py` starts one application process, the existing skill/service core,
  one Gemini Live agent, and the local event bridge.
- `hud/desktop_window.py` hosts the single frameless pywebview window.
- `ui/index.html` is the complete floating interface: idle, listening,
  thinking, speaking, executing, reconnecting and error states are driven by
  the existing HUD event bus.
- `voice/agent.py` remains the sole owner of the Gemini Live session,
  microphone capture, speaker output, typed input and interruption logic.
- `core/dispatcher.py`, the registered skills, permissions and existing
  configuration remain the execution backend.

The event bridge at `http://127.0.0.1:8766` is process-local and exists only to
deliver live state events to the pill. It is not a remote dashboard service.

## Run

Create a Python environment, install `requirements.txt`, configure the values
in `.env`, then run:

```powershell
python run_jarvis.py
```

The pill opens at the top-center of the primary monitor. Click it to expand;
use `Ctrl+Alt+J` to restore it after hiding. `Exit` performs a complete
shutdown and releases the voice resources.

By default, JARVIS selects the first non-primary monitor. Set
`JARVIS_MONITOR=primary`, `JARVIS_MONITOR=external`, or a detected device such
as `JARVIS_MONITOR=\\.\DISPLAY2` to choose the display explicitly. The setting
is re-evaluated whenever the island is restored.

## Verification

Offline checks:

```powershell
python -m compileall -q main.py hud ui voice core skills config
python -m pytest -q
```

Credentialed Gemini Live, microphone, speaker, WebView2 and multi-monitor
behavior require a Windows runtime with the configured API key and audio
devices. Those checks must be performed on the target laptop.

## Repository hygiene

Source manifests and required runtime assets are kept. Generated frontend
directories (`hud/web/.next` and `hud/web/node_modules`) are intentionally not
part of the application and are ignored by `.gitignore`; the native runtime
does not start Next.js or load the old frontend.
