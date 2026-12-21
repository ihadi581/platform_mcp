import { useEffect, useRef, useState } from "react";
import { ApiError } from "../api/client";
import { assistantApi } from "../api/network";
import { useBlueprints } from "../context/BlueprintContext";
import { EmptyState, ErrorBanner, PageHeader, StatusPill } from "../components/ui";
import { AssistantIcon } from "../components/icons";

interface Message {
  role: "user" | "assistant";
  content: string;
  mode?: "ai" | "fallback";
  warning?: string | null;
}

const SUGGESTIONS = [
  "Summarize the health of the active blueprint.",
  "What are the most important anomalies right now?",
  "Explain the device roles and topology layout.",
  "What should I check before deploying changes?",
  "Help me troubleshoot disconnected devices.",
];

export function Assistant() {
  const { selected } = useBlueprints();
  const [status, setStatus] = useState<{ provider_configured: boolean; provider: string; model: string | null } | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    assistantApi.status().then(setStatus).catch(() => setStatus(null));
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const send = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    const nextMessages: Message[] = [...messages, { role: "user", content: trimmed }];
    setMessages(nextMessages);
    setInput("");
    setLoading(true);
    setError(null);
    try {
      const response = await assistantApi.chat({
        messages: nextMessages.map(({ role, content }) => ({ role, content })),
        blueprint_id: selected?.id,
      });
      setMessages((current) => [
        ...current,
        { role: "assistant", content: response.reply, mode: response.mode, warning: response.warning },
      ]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The assistant could not respond.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Workspace intelligence"
        title="AI Network Assistant"
        subtitle="Ask about the active blueprint, device health, anomalies, links, resources, and deployments. The assistant is read-only and cannot execute network changes."
        actions={
          <div className="flex items-center gap-2">
            {selected ? <StatusPill status={selected.status} /> : null}
            <span className="badge border-white/10 bg-white/5 text-slate-300">
              {status?.provider_configured ? `${status.provider} · ${status.model}` : "Fallback summaries"}
            </span>
          </div>
        }
      />

      {error ? <ErrorBanner message={error} /> : null}

      <div className="panel flex h-[calc(100vh-15rem)] min-h-[32rem] flex-col overflow-hidden">
        <div className="flex-1 space-y-4 overflow-y-auto p-4 sm:p-5">
          {messages.length === 0 ? (
            <div className="mx-auto max-w-2xl py-6">
              <EmptyState
                title="Ask about your network"
                message={`The assistant uses read-only context from ${selected?.label ?? "the active blueprint"} when available. It will not create, update, delete, assign, upload, onboard, or deploy anything.`}
                icon={<AssistantIcon />}
              />
              <div className="mt-5 grid gap-2 sm:grid-cols-2">
                {SUGGESTIONS.map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    className="rounded-lg border border-white/10 bg-noc-900/60 px-3 py-2.5 text-left text-xs text-slate-300 transition hover:border-accent/30 hover:text-accent-soft"
                    onClick={() => send(suggestion)}
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((message, index) => (
              <div key={index} className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}>
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    message.role === "user"
                      ? "bg-accent/15 text-slate-100"
                      : "border border-white/10 bg-noc-950/70 text-slate-300"
                  }`}
                >
                  {message.role === "assistant" ? (
                    <div className="mb-2 flex items-center gap-2">
                      <AssistantIcon className="h-3.5 w-3.5 text-accent" />
                      <span className="text-[10px] uppercase tracking-wider text-slate-500">
                        {message.mode === "ai" ? "AI response" : "Context fallback"}
                      </span>
                    </div>
                  ) : null}
                  <p className="whitespace-pre-wrap">{message.content}</p>
                  {message.warning ? <p className="mt-2 text-[11px] text-amber-300">{message.warning}</p> : null}
                </div>
              </div>
            ))
          )}
          {loading ? (
            <div className="flex justify-start">
              <div className="rounded-2xl border border-white/10 bg-noc-950/70 px-4 py-3 text-sm text-slate-400">
                <span className="mr-2 inline-block h-3 w-3 animate-spin rounded-full border-2 border-white/10 border-t-accent align-middle" />
                Analyzing current network context…
              </div>
            </div>
          ) : null}
          <div ref={endRef} />
        </div>

        <form
          className="border-t border-white/10 bg-noc-900/70 p-3 sm:p-4"
          onSubmit={(event) => {
            event.preventDefault();
            send(input);
          }}
        >
          <div className="flex items-end gap-2">
            <textarea
              className="input min-h-[48px] flex-1 resize-none py-3"
              rows={2}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  send(input);
                }
              }}
              placeholder="Ask about blueprints, devices, anomalies, links, or deployments…"
              disabled={loading}
            />
            <button type="submit" className="btn-primary h-[48px]" disabled={loading || !input.trim()}>
              Send
            </button>
          </div>
          <p className="mt-2 text-[10px] text-slate-600">
            AI-generated guidance may be incomplete. Verify critical findings in the relevant workspace module before acting.
          </p>
        </form>
      </div>
    </div>
  );
}
