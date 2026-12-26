"use client";

import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { HUDBridge, type HUDConnectionStatus, type HUDState } from "@/lib/hudBridge";

const BRIDGE_URL = "http://127.0.0.1:8766";
const DASHBOARD_URL = "http://127.0.0.1:8765";

const EMPTY_STATE: HUDState = {
  status: "idle", voice_mode: "online", ai_model: "", current_task: "", task_status: "",
  listening: false, speaking: false, thinking: false, executing: false, system: {},
  notification: "", error: "", last_event: "", last_update: "",
};

function labelFor(state: HUDState): string {
  if (state.speaking || state.status === "speaking") return "Speaking";
  if (state.executing || state.status === "executing") return "Working";
  if (state.thinking || state.status === "thinking") return "Thinking";
  if (state.listening || state.status === "listening") return "Listening";
  return "Ready";
}

export default function FloatingAssistant() {
  const [state, setState] = useState<HUDState>(EMPTY_STATE);
  const [connection, setConnection] = useState<HUDConnectionStatus>("connecting");
  const [microphone, setMicrophone] = useState(false);
  const [input, setInput] = useState("");
  const [error, setError] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const bridge = new HUDBridge(BRIDGE_URL, setState, undefined, setConnection);
    bridge.connect();
    void fetch(`${DASHBOARD_URL}/api/local/microphone`).then((response) => response.json()).then((payload) => {
      if (payload?.ok) setMicrophone(Boolean(payload.enabled));
    }).catch(() => undefined);
    return () => bridge.disconnect();
  }, []);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.ctrlKey && event.shiftKey && event.key.toLowerCase() === "j") {
        event.preventDefault();
        void fetch(`${BRIDGE_URL}/floating/restore`, { method: "POST" });
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const activity = labelFor(state);
  const connected = connection === "connected";
  const waveform = useMemo(() => Array.from({ length: 17 }, (_, index) => index), []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const text = input.trim();
    if (!text) return;
    setInput("");
    setError("");
    try {
      const response = await fetch(`${DASHBOARD_URL}/api/live/text`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) setError(payload.error || "Command was not accepted.");
    } catch {
      setError("JARVIS communication is unavailable.");
    }
  }

  async function toggleMicrophone() {
    const next = !microphone;
    try {
      const response = await fetch(`${DASHBOARD_URL}/api/local/microphone`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enabled: next }),
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) throw new Error(payload.error || "Microphone unavailable.");
      setMicrophone(Boolean(payload.enabled));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Microphone unavailable.");
    }
  }

  async function interrupt() {
    await fetch(`${DASHBOARD_URL}/api/local/interrupt`, { method: "POST" }).catch(() => undefined);
  }

  return (
    <main className={`floating-shell floating-${activity.toLowerCase()}`}>
      <div className="floating-drag-region" aria-hidden="true" />
      <header className="floating-header">
        <div className="floating-identity"><span className={`floating-status-dot ${connected ? "is-online" : "is-offline"}`} /><span className="floating-brand">JARVIS</span><span className="floating-badge">ULTRA</span></div>
        <div className="floating-connection">{connected ? "ONLINE" : connection.toUpperCase()}</div>
      </header>
      <section className="floating-activity" aria-live="polite">
        <div className="floating-waveform" aria-hidden="true">{waveform.map((bar) => <i key={bar} style={{ "--bar": bar } as React.CSSProperties} />)}</div>
        <div><div className="floating-state">{activity}</div><div className="floating-detail">{state.current_task || state.last_response || "Ready for your next request"}</div></div>
      </section>
      <form className="floating-input-row" onSubmit={submit}>
        <input ref={inputRef} value={input} onChange={(event) => setInput(event.target.value)} placeholder="Ask JARVIS..." aria-label="Ask JARVIS" autoComplete="off" />
        <button type="button" className={`floating-icon-button ${microphone ? "is-active" : ""}`} onClick={() => void toggleMicrophone()} aria-label={microphone ? "Disable microphone" : "Enable microphone"} title={microphone ? "Disable microphone" : "Enable microphone"}>◉</button>
        <button type="submit" className="floating-send" disabled={!input.trim()} aria-label="Send command">↗</button>
      </form>
      <footer className="floating-actions">
        <button type="button" onClick={() => void interrupt()} title="Stop current response">STOP</button>
        <span className="floating-error">{error || state.error}</span>
        <button type="button" onClick={() => void fetch(`${BRIDGE_URL}/floating/restore`, { method: "POST" })} title="Return to dashboard">EXPAND ↗</button>
      </footer>
    </main>
  );
}
