"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Bot, Mic, Send, Volume2 } from "lucide-react";
import { tfiFetch } from "@/lib/tfiApi";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";

export function JarvisAssistantPanel({
  projectId,
  incidentId,
  openAlertsCount,
}: {
  projectId: string;
  incidentId: string | null;
  openAlertsCount: number;
}) {
  const [messages, setMessages] = useState<any[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [autoSpeak, setAutoSpeak] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    try {
      const qs = new URLSearchParams({ project_id: projectId });
      if (incidentId) qs.set("incident_id", incidentId);
      const hist = await tfiFetch<any[]>(`/assistant/history?${qs.toString()}`);
      setMessages(hist);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load JARVIS history.");
    }
  }, [projectId, incidentId]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const speakText = (text: string) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 1.02;
    window.speechSynthesis.speak(utter);
  };

  const sendQuestion = async (questionText: string) => {
    const q = questionText.trim();
    if (!q) return;
    setSending(true);
    setErrorMsg(null);
    try {
      const reply = await tfiFetch<any>("/assistant/chat", {
        method: "POST",
        body: JSON.stringify({
          question: q,
          incident_id: incidentId,
          project_id: projectId,
        }),
      });
      await loadHistory();
      if (autoSpeak && reply?.content) {
        speakText(reply.content);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "JARVIS request failed.");
    } finally {
      setSending(false);
    }
  };

  const startVoiceCapture = () => {
    if (typeof window === "undefined") return;
    const SpeechRec =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setErrorMsg("Browser speech recognition is unavailable; type your question instead.");
      return;
    }
    const rec = new SpeechRec();
    rec.lang = "en-US";
    rec.onresult = (event: any) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) setInput(transcript);
    };
    rec.start();
  };

  const quickPrompts = [
    "Which sensors contributed to this anomaly?",
    "Explain discovered candidate causal relationships.",
    "What happened in the what-if intervention simulation?",
    "What is the minimal effective intervention?",
    "Why was a branch downgraded?",
    "Summarize this investigation for an engineer.",
  ];

  return (
    <Card>
      <CardHeader
        title="JARVIS — Justified Analytical Reasoning & Verification Intelligence System"
        subtitle="Grounded in active investigations, temporal branches, causal discovery, what-if & minimal intervention runs"
        action={
          <div className="flex items-center gap-3">
            <Badge tone={openAlertsCount > 0 ? "warning" : "success"}>
              {openAlertsCount} open alert(s)
            </Badge>
            <label className="flex items-center gap-1.5 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={autoSpeak}
                onChange={(e) => setAutoSpeak(e.target.checked)}
              />
              Speak replies
            </label>
          </div>
        }
      />
      <CardContent className="space-y-4">
        <div className="flex flex-wrap gap-2">
          {quickPrompts.map((p) => (
            <button
              key={p}
              type="button"
              disabled={sending}
              onClick={() => sendQuestion(p)}
              className="rounded-lg border border-slate-700/80 bg-navy-950/80 px-3 py-1.5 text-xs text-cyan-200 hover:border-cyan-500/50 transition-colors"
            >
              {p}
            </button>
          ))}
        </div>

        {errorMsg && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
            {errorMsg}
          </div>
        )}

        <div className="max-h-[420px] overflow-y-auto space-y-3 rounded-lg border border-slate-800 bg-navy-950/80 p-4">
          {messages.length === 0 ? (
            <div className="flex items-center gap-2 text-xs text-slate-400">
              <Bot className="h-4 w-4 text-cyan-400" />
              Ask JARVIS about anomalies, failure branches, causal discovery, or minimal
              interventions.
            </div>
          ) : (
            messages.map((m) => (
              <div
                key={m.id}
                className={`rounded-lg border p-3 text-xs space-y-1.5 ${
                  m.role === "jarvis"
                    ? "border-cyan-500/25 bg-navy-900/90 text-slate-100"
                    : "border-slate-700/70 bg-slate-900/60 text-slate-200 ml-8"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono font-semibold text-cyan-300 uppercase">
                    {m.role === "jarvis" ? "JARVIS" : "Engineer"}
                  </span>
                  {m.role === "jarvis" && (
                    <button
                      type="button"
                      onClick={() => speakText(m.content)}
                      title="Speak response"
                      className="text-slate-400 hover:text-cyan-300"
                    >
                      <Volume2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>
                <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>
                {Array.isArray(m.evidence_refs) && m.evidence_refs.length > 0 && (
                  <div className="flex flex-wrap gap-1 pt-1">
                    {m.evidence_refs.map((ref: string, idx: number) => (
                      <Badge key={idx} tone="neutral">
                        {ref}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            const q = input;
            setInput("");
            sendQuestion(q);
          }}
          className="flex gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask JARVIS about anomalies, branches, causal discovery, or interventions..."
            className="flex-1 rounded-lg border border-slate-700/80 bg-navy-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500/70 focus:outline-none"
          />
          <Button type="button" variant="secondary" size="md" onClick={startVoiceCapture} title="Voice input">
            <Mic className="h-4 w-4" />
          </Button>
          <Button type="submit" size="md" disabled={sending || !input.trim()}>
            <Send className="h-4 w-4" />
            {sending ? "Thinking..." : "Ask"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
