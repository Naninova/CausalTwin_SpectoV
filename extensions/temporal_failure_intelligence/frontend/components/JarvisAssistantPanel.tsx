"use client";

import React, { useEffect, useState } from "react";
import { Bell, Bot, Mic, Send, Volume2 } from "lucide-react";
import { TEMPORAL_PALETTE } from "../styles/theme";
import { tfiFetch } from "../hooks/useTemporalApi";

interface JarvisMessage {
  id: string;
  role: "engineer" | "jarvis";
  content: string;
  evidence_refs: string[];
  suggested_actions: string[];
  created_at: string;
}

export function JarvisAssistantPanel({
  incidentId,
  projectId,
  openAlertsCount,
}: {
  incidentId: string | null;
  projectId: string;
  openAlertsCount: number;
}) {
  const [messages, setMessages] = useState<JarvisMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [autoSpeak, setAutoSpeak] = useState(false);

  useEffect(() => {
    const qs = new URLSearchParams({ project_id: projectId });
    if (incidentId) qs.set("incident_id", incidentId);
    tfiFetch<JarvisMessage[]>(`/assistant/history?${qs.toString()}`)
      .then(setMessages)
      .catch(() => {});
  }, [projectId, incidentId]);

  const speakText = (text: string) => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      window.speechSynthesis.speak(utter);
    }
  };

  const sendQuestion = async (text: string) => {
    if (!text.trim()) return;
    setSending(true);
    setVoiceError(null);
    try {
      const reply = await tfiFetch<JarvisMessage>("/assistant/chat", {
        method: "POST",
        body: JSON.stringify({
          question: text.trim(),
          incident_id: incidentId,
          project_id: projectId,
        }),
      });
      setMessages((prev) => [
        ...prev,
        {
          id: `q-${Date.now()}`,
          role: "engineer",
          content: text.trim(),
          evidence_refs: [],
          suggested_actions: [],
          created_at: new Date().toISOString(),
        },
        reply,
      ]);
      setInput("");
      if (autoSpeak) speakText(reply.content);
    } finally {
      setSending(false);
    }
  };

  const startVoiceCapture = () => {
    setVoiceError(null);
    const SpeechRec =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setVoiceError("Browser Web Speech recognition is not supported in this browser.");
      return;
    }
    try {
      const rec = new SpeechRec();
      rec.lang = "en-US";
      rec.onerror = (ev: any) => {
        setVoiceError(`Microphone permission/capture error: ${ev.error || "unavailable"}`);
      };
      rec.onresult = (event: any) => {
        const transcript = event.results?.[0]?.[0]?.transcript;
        if (transcript) setInput(transcript);
      };
      rec.start();
    } catch {
      setVoiceError("Unable to access microphone.");
    }
  };

  return (
    <div
      className="rounded-xl border p-4 flex flex-col gap-4"
      style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Bot className="h-5 w-5" style={{ color: TEMPORAL_PALETTE.cyan }} />
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              JARVIS — Justified Analytical Reasoning & Verification Intelligence System
            </h3>
            <p className="text-[11px] text-slate-400">
              Project-isolated ({projectId}) • Grounded in stored telemetry, branches, and memory
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3 text-xs">
          <span className="flex items-center gap-1 text-amber-300">
            <Bell className="h-3.5 w-3.5" />
            {openAlertsCount} open alert(s)
          </span>
          <label className="flex items-center gap-1.5 text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={autoSpeak}
              onChange={(e) => setAutoSpeak(e.target.checked)}
              className="accent-cyan-400"
            />
            Speak replies
          </label>
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {[
          "Which sensors contributed to this anomaly?",
          "Explain discovered candidate causal relationships.",
          "What happened in the what-if intervention simulation?",
          "What is the minimal effective intervention?",
          "Why was a branch downgraded?",
          "Summarize this investigation for an engineer.",
        ].map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => sendQuestion(q)}
            className="rounded border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-1 text-[11px] text-cyan-200 hover:bg-cyan-500/20"
          >
            {q}
          </button>
        ))}
      </div>

      {voiceError && (
        <p className="rounded border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
          {voiceError}
        </p>
      )}

      <div
        className="space-y-3 rounded-lg border border-slate-800 p-3 min-h-[260px] max-h-[420px] overflow-y-auto"
        style={{ backgroundColor: TEMPORAL_PALETTE.background }}
      >
        {messages.length === 0 ? (
          <p className="text-xs text-slate-500 text-center py-12">
            Ask JARVIS about contributing sensors, competing hypotheses, branch downgrades, or project memory.
          </p>
        ) : (
          messages.map((m) => (
            <div
              key={m.id}
              className={`rounded-lg p-3 text-xs whitespace-pre-wrap space-y-2 ${
                m.role === "engineer"
                  ? "bg-slate-800/80 text-slate-100 ml-8"
                  : "border border-cyan-500/30 bg-cyan-500/5 text-slate-200 mr-8"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-[10px] uppercase text-cyan-300">
                  {m.role === "jarvis" ? "JARVIS" : "Engineer"}
                </span>
                {m.role === "jarvis" && (
                  <button
                    type="button"
                    onClick={() => speakText(m.content)}
                    className="text-slate-400 hover:text-cyan-300"
                    title="Speak response"
                  >
                    <Volume2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
              <div>{m.content}</div>
              {m.evidence_refs && m.evidence_refs.length > 0 && (
                <div className="flex flex-wrap gap-1 pt-1">
                  {m.evidence_refs.map((ref) => (
                    <span
                      key={ref}
                      className="rounded bg-slate-900 border border-slate-700 px-1.5 py-0.5 font-mono text-[10px] text-cyan-300"
                    >
                      {ref}
                    </span>
                  ))}
                </div>
              )}
              {m.suggested_actions && m.suggested_actions.length > 0 && (
                <div className="text-[11px] text-amber-300 pt-1">
                  Suggested next: {m.suggested_actions.join(" • ")}
                </div>
              )}
            </div>
          ))
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion(input);
        }}
        className="flex gap-2"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask JARVIS about anomalies, branches, or historical incidents..."
          className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
        />
        <button
          type="button"
          onClick={startVoiceCapture}
          className="rounded-lg border border-slate-700 px-3 py-2 text-slate-300 hover:text-cyan-300"
          title="Optional voice input"
        >
          <Mic className="h-4 w-4" />
        </button>
        <button
          type="submit"
          disabled={sending}
          className="rounded-lg px-4 py-2 text-xs font-semibold text-slate-950 flex items-center gap-1.5"
          style={{ backgroundColor: TEMPORAL_PALETTE.cyan }}
        >
          <Send className="h-3.5 w-3.5" />
          Ask
        </button>
      </form>
    </div>
  );
}
