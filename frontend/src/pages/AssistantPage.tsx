import { Bot, Mic, RotateCcw, Send, Square, User, Volume2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { AssistantResponse } from "../types";

interface ChatMsg {
  role: "user" | "assistant";
  text: string;
  meta?: AssistantResponse;
}

const SUGGESTIONS = [
  "Naa account lo suspicious transactions emaina unnaya?",
  "Today entha amount receive ayyindi?",
  "Last one hour lo enni transactions jarigayi?",
  "Ee 4500 transaction endhuku flag ayyindi?",
  "Nenu ee transaction cheyyaledhu. Ippudu em cheyyali?",
  "Last seven days lo na expenses entha?",
];

export function AssistantPage({
  userId,
  language,
  onLanguageChange,
}: {
  userId: string;
  language: string;
  onLanguageChange: (lang: string) => void;
}) {
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      role: "assistant",
      text: "Namaskaram! I am Paytm Saathi. Powered by LangGraph + Groq LLM + Sarvam AI voice — ask or speak in Telugu, English, Hindi, Tamil, or Kannada.",
    },
  ]);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(false);
  const [recording, setRecording] = useState(false);
  const [speakingIdx, setSpeakingIdx] = useState<number | null>(null);
  const [voiceNotice, setVoiceNotice] = useState<string | null>(null);
  const [showTraceIdx, setShowTraceIdx] = useState<number | null>(null);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    api.getAssistantHistory(userId)
      .then((res) => {
        const latest = res.sessions?.[0];
        if (latest && latest.messages?.length > 0) {
          setSessionId(latest.session_id);
          setMessages(
            latest.messages.map((m) => ({
              role: m.role,
              text: m.content,
              meta:
                m.role === "assistant"
                  ? {
                      session_id: latest.session_id,
                      intent: m.intent || "GENERAL_SAFETY",
                      detected_language: m.language || language,
                      response_language: m.language || language,
                      response_text: m.content,
                      data: {},
                      sources: m.sources || [],
                      requires_confirmation: false,
                      agent_trace: [],
                      orchestrator: "langgraph",
                    }
                  : undefined,
            }))
          );
        }
      })
      .catch(() => null);
  }, [userId]);

  const startNewConversation = () => {
    setSessionId(undefined);
    setMessages([
      {
        role: "assistant",
        text: "New conversation started. Ask me in Telugu, English, Hindi, Tamil, or Kannada — I only answer from your actual database records.",
      },
    ]);
    setVoiceNotice(null);
  };

  const send = async (textOverride?: string) => {
    const q = (textOverride ?? input).trim();
    if (!q || loading) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", text: q }]);
    setLoading(true);
    try {
      const res = await api.askAssistant(userId, q, language, sessionId);
      setSessionId(res.session_id);
      setMessages((m) => [...m, { role: "assistant", text: res.response_text, meta: res }]);
    } catch (err) {
      setMessages((m) => [...m, { role: "assistant", text: `Error: ${err instanceof Error ? err.message : "query failed"}` }]);
    } finally {
      setLoading(false);
    }
  };

  const toggleRecording = async () => {
    if (recording && recorderRef.current) {
      recorderRef.current.stop();
      setRecording(false);
      return;
    }
    try {
      setVoiceNotice(null);
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      chunksRef.current = [];
      rec.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const baseMime = (rec.mimeType || "audio/webm").split(";")[0].trim() || "audio/webm";
        const blob = new Blob(chunksRef.current, { type: baseMime });
        setVoiceNotice("Transcribing with Sarvam AI (Saaras)...");
        try {
          const res = await api.transcribeAudio(userId, blob, language);
          if (res.success && res.transcript) {
            setInput(res.transcript);
            setVoiceNotice(`Transcript ready (${res.language_code}) — review & press Send.`);
          } else {
            setVoiceNotice(res.message || "Could not transcribe audio. Please try typing.");
          }
        } catch (err) {
          setVoiceNotice(`Sarvam STT error: ${err instanceof Error ? err.message : "failed"}`);
        }
      };
      recorderRef.current = rec;
      rec.start();
      setRecording(true);
      setVoiceNotice("Listening... tap the stop button when finished speaking.");
    } catch {
      setVoiceNotice("Microphone access denied or unavailable. Please allow mic access or type below.");
    }
  };

  const handleVoiceSpeak = async (text: string, idx: number) => {
    setSpeakingIdx(idx);
    setVoiceNotice(null);
    try {
      if (audioRef.current) {
        audioRef.current.pause();
      }
      const res = await api.speakText(userId, text, language);
      if (res.success && res.audio_base64) {
        const mime = res.mime_type || "audio/wav";
        const audio = new Audio(`data:${mime};base64,${res.audio_base64}`);
        audioRef.current = audio;
        audio.onended = () => setSpeakingIdx(null);
        audio.onerror = () => {
          setSpeakingIdx(null);
          setVoiceNotice("Could not play returned audio.");
        };
        await audio.play();
      } else {
        setVoiceNotice(res.message || "Sarvam AI voice synthesis is unavailable.");
        setSpeakingIdx(null);
      }
    } catch (err) {
      setVoiceNotice(`Sarvam TTS error: ${err instanceof Error ? err.message : "failed"}`);
      setSpeakingIdx(null);
    }
  };

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm flex flex-col h-[calc(100vh-11rem)] min-h-[520px]">
      {/* Header */}
      <div className="px-5 py-3.5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-full bg-[#002970] text-[#00BAF2] flex items-center justify-center">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <div className="font-semibold text-slate-900 text-sm">Paytm Saathi Assistant</div>
            <div className="text-[11px] text-slate-500">LangGraph 11-node · Groq LLM · Sarvam AI Voice</div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={startNewConversation}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RotateCcw className="w-3.5 h-3.5" /> New Chat
          </button>
          <select
            value={language}
            onChange={(e) => onLanguageChange(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium bg-white"
          >
          <option value="te">తెలుగు (Telugu + Eng)</option>
          <option value="en">English</option>
          <option value="hi">हिन्दी (Hindi)</option>
          <option value="ta">தமிழ் (Tamil)</option>
          <option value="kn">ಕನ್ನಡ (Kannada)</option>
        </select>
        </div>
      </div>

      {voiceNotice && (
        <div className="mx-4 mt-3 px-3 py-2 rounded-lg bg-sky-50 border border-sky-200 text-sky-900 text-xs flex justify-between items-center">
          <span>{voiceNotice}</span>
          <button onClick={() => setVoiceNotice(null)} className="text-sky-700 font-semibold ml-3">Dismiss</button>
        </div>
      )}

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {messages.map((m, idx) => (
          <div key={idx} className={`flex gap-3 ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            {m.role === "assistant" && (
              <div className="w-7 h-7 rounded-full bg-[#002970] text-white flex items-center justify-center shrink-0 mt-0.5">
                <Bot className="w-4 h-4" />
              </div>
            )}
            <div className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${m.role === "user" ? "bg-[#002970] text-white" : "bg-slate-100 text-slate-900"}`}>
              <div>{m.text}</div>
              {m.meta && (
                <div className="mt-2.5 pt-2 border-t border-slate-200 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-600">
                    <span className="px-1.5 py-0.5 rounded bg-white border border-slate-200 font-mono">
                      {m.meta.intent}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-white border border-slate-200">
                      lang: {m.meta.detected_language}
                    </span>
                    {Boolean(m.meta.data?.llm_used) && (
                      <span className="px-1.5 py-0.5 rounded bg-teal-50 text-teal-700 border border-teal-200">
                        Groq grounded
                      </span>
                    )}
                    <button
                      onClick={() => handleVoiceSpeak(m.text, idx)}
                      disabled={speakingIdx === idx}
                      className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-white border border-slate-200 hover:bg-slate-50 disabled:opacity-60"
                    >
                      <Volume2 className="w-3 h-3" /> {speakingIdx === idx ? "Playing..." : "Speak (Sarvam)"}
                    </button>
                    <button onClick={() => setShowTraceIdx(showTraceIdx === idx ? null : idx)} className="text-[#002970] font-medium hover:underline">
                      {showTraceIdx === idx ? "Hide trace" : "11-node trace"}
                    </button>
                  </div>
                  {m.meta.sources.length > 0 && (
                    <div className="text-[11px] text-slate-500">
                      Sources: {m.meta.sources.slice(0, 4).map((s) => `${s.id}${s.verification_level ? ` [${s.verification_level}]` : ""}`).join(" · ")}
                    </div>
                  )}
                  {showTraceIdx === idx && (
                    <div className="text-[10px] font-mono bg-white border border-slate-200 rounded p-2 text-slate-600">
                      {m.meta.agent_trace.join(" → ")} ({m.meta.orchestrator})
                    </div>
                  )}
                </div>
              )}
            </div>
            {m.role === "user" && (
              <div className="w-7 h-7 rounded-full bg-teal-600 text-white flex items-center justify-center shrink-0 mt-0.5">
                <User className="w-4 h-4" />
              </div>
            )}
          </div>
        ))}
        {loading && <div className="text-xs text-slate-500 italic">Retrieving database records & composing grounded reply...</div>}
      </div>

      {/* Suggestions */}
      <div className="px-4 py-2 border-t border-slate-100 flex gap-2 overflow-x-auto">
        {SUGGESTIONS.map((s) => (
          <button
            key={s}
            onClick={() => send(s)}
            className="shrink-0 text-xs px-3 py-1.5 rounded-full bg-slate-100 hover:bg-sky-50 hover:text-[#002970] text-slate-700 border border-slate-200 transition"
          >
            {s}
          </button>
        ))}
      </div>

      {/* Composer */}
      <div className="p-3 border-t border-slate-200 flex gap-2">
        <button
          onClick={toggleRecording}
          title={recording ? "Stop recording" : "Speak with Sarvam AI STT"}
          className={`p-2.5 rounded-xl border transition ${
            recording
              ? "bg-red-50 border-red-400 text-red-700 animate-pulse"
              : "border-slate-300 text-slate-600 hover:bg-slate-50"
          }`}
        >
          {recording ? <Square className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
        </button>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder="Ask or tap mic in Telugu, English, Hindi, Tamil, or Kannada..."
          className="flex-1 px-4 py-2.5 text-sm rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-[#00BAF2]"
        />
        <button
          onClick={() => send()}
          disabled={loading}
          className="px-4 py-2.5 rounded-xl bg-[#002970] hover:bg-[#0A3A82] text-white text-sm font-medium inline-flex items-center gap-1.5"
        >
          <Send className="w-4 h-4" />
          Send
        </button>
      </div>
    </div>
  );
}
