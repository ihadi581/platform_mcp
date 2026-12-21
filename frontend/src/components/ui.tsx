import { useEffect, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useBlueprints } from "../context/BlueprintContext";
import { CloseIcon, SearchIcon } from "./icons";

export function PageHeader({
  eyebrow,
  title,
  subtitle,
  actions,
}: {
  eyebrow?: string;
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
      <div>
        {eyebrow ? (
          <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-accent-soft">{eyebrow}</p>
        ) : null}
        <h1 className="mt-1 text-2xl font-semibold text-white">{title}</h1>
        {subtitle ? <p className="mt-1.5 max-w-3xl text-sm leading-relaxed text-slate-400">{subtitle}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

export function StatCard({
  label,
  value,
  hint,
  icon,
  accent,
  tone = "default",
}: {
  label: string;
  value: ReactNode;
  hint?: string;
  icon?: ReactNode;
  accent?: boolean;
  tone?: "default" | "good" | "warn" | "bad";
}) {
  const tones = {
    default: "border-white/10 bg-noc-900/70",
    good: "border-emerald-400/20 bg-emerald-400/5",
    warn: "border-amber-400/20 bg-amber-400/5",
    bad: "border-rose-400/20 bg-rose-400/5",
  };
  return (
    <div className={`rounded-xl border p-5 ${accent ? "border-accent/25 bg-accent/5" : tones[tone]}`}>
      <div className="flex items-start justify-between gap-3">
        <p className="text-[11px] uppercase tracking-wider text-slate-500">{label}</p>
        {icon ? <span className={accent ? "text-accent" : "text-slate-500"}>{icon}</span> : null}
      </div>
      <p className="mt-2 truncate text-2xl font-semibold text-white">{value}</p>
      {hint ? <p className="mt-1 text-xs text-slate-500">{hint}</p> : null}
    </div>
  );
}

export function EmptyState({
  title,
  message,
  action,
  icon,
}: {
  title: string;
  message: string;
  action?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="panel flex flex-col items-center justify-center px-6 py-14 text-center">
      {icon ? (
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl border border-white/10 bg-white/5 text-slate-400">
          {icon}
        </div>
      ) : null}
      <h3 className="text-base font-semibold text-white">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm leading-relaxed text-slate-500">{message}</p>
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}

export function LoadingBlock({ label = "Loading network data…" }: { label?: string }) {
  return (
    <div className="panel flex items-center justify-center gap-3 px-6 py-14 text-sm text-slate-400">
      <span className="h-5 w-5 animate-spin rounded-full border-2 border-white/10 border-t-accent" />
      {label}
    </div>
  );
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-rose-400/25 bg-rose-400/10 px-4 py-3 text-sm text-rose-200" role="alert">
      <span>{message}</span>
      {onRetry ? (
        <button type="button" className="text-xs font-semibold text-rose-100 underline" onClick={onRetry}>
          Retry
        </button>
      ) : null}
    </div>
  );
}

export function WarningBanner({ messages }: { messages: string[] }) {
  const unique = Array.from(new Set(messages.filter(Boolean)));
  if (!unique.length) return null;
  return (
    <div className="rounded-lg border border-amber-400/20 bg-amber-400/5 px-4 py-3 text-xs leading-relaxed text-amber-100" role="status">
      {unique.slice(0, 4).map((message) => (
        <p key={message}>• {message}</p>
      ))}
    </div>
  );
}

export function StatusPill({ status, connected }: { status?: string | null; connected?: boolean }) {
  const value = (status || "unknown").toLowerCase();
  const good = connected || ["active", "connected", "up", "online", "deployed", "healthy"].some((item) => value.includes(item));
  const bad = ["down", "failed", "error", "critical", "disconnected"].some((item) => value.includes(item));
  const cls = good
    ? "border-emerald-400/30 bg-emerald-400/10 text-emerald-200"
    : bad
      ? "border-rose-400/30 bg-rose-400/10 text-rose-200"
      : "border-slate-400/20 bg-slate-400/10 text-slate-300";
  return <span className={`badge ${cls}`}>{status || "unknown"}</span>;
}

export function SeverityBadge({ severity }: { severity: string }) {
  const value = (severity || "unknown").toLowerCase();
  const cls = ["critical", "major", "high"].includes(value)
    ? "border-rose-400/30 bg-rose-400/10 text-rose-200"
    : ["minor", "medium", "warning"].includes(value)
      ? "border-amber-400/30 bg-amber-400/10 text-amber-200"
      : "border-slate-400/20 bg-slate-400/10 text-slate-300";
  return <span className={`badge ${cls}`}>{severity || "unknown"}</span>;
}

export function JsonViewer({ value }: { value: unknown }) {
  return (
    <pre className="max-h-[26rem] overflow-auto rounded-lg border border-white/10 bg-noc-950 p-3 font-mono text-[11px] leading-relaxed text-slate-400">
      {JSON.stringify(value, null, 2)}
    </pre>
  );
}

export function SearchInput({
  value,
  onChange,
  placeholder = "Search…",
  className = "",
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  className?: string;
}) {
  return (
    <div className={`relative ${className}`}>
      <SearchIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
      <input
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        className="input pl-9"
        aria-label={placeholder}
      />
    </div>
  );
}

export function Tabs({
  tabs,
  active,
  onChange,
}: {
  tabs: Array<{ id: string; label: string }>;
  active: string;
  onChange: (id: string) => void;
}) {
  return (
    <div className="flex flex-wrap gap-1 rounded-lg border border-white/10 bg-noc-900/60 p-1">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          onClick={() => onChange(tab.id)}
          className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
            active === tab.id ? "bg-accent/15 text-accent-soft" : "text-slate-400 hover:bg-white/5 hover:text-slate-200"
          }`}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}

export function DetailDrawer({
  open,
  title,
  subtitle,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={title}>
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      <div className="relative h-full w-full max-w-lg overflow-y-auto border-l border-white/10 bg-noc-900 shadow-2xl">
        <div className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-white/10 bg-noc-900/95 px-5 py-4 backdrop-blur">
          <div>
            <h2 className="text-base font-semibold text-white">{title}</h2>
            {subtitle ? <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p> : null}
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1.5 text-slate-400 hover:bg-white/5 hover:text-white" aria-label="Close details">
            <CloseIcon />
          </button>
        </div>
        <div className="space-y-5 p-5">{children}</div>
      </div>
    </div>
  );
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  danger,
  busy,
  onConfirm,
  onClose,
}: {
  open: boolean;
  title: string;
  message: ReactNode;
  confirmLabel?: string;
  danger?: boolean;
  busy?: boolean;
  onConfirm: () => void;
  onClose: () => void;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div className="absolute inset-0 bg-black/70 backdrop-blur-sm" onClick={onClose} />
      <div className="relative w-full max-w-md rounded-2xl border border-white/10 bg-noc-900 p-5 shadow-2xl">
        <h2 className="text-base font-semibold text-white">{title}</h2>
        <div className="mt-2 text-sm leading-relaxed text-slate-400">{message}</div>
        <div className="mt-5 flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose} disabled={busy}>Cancel</button>
          <button type="button" className={danger ? "btn-danger" : "btn-primary"} onClick={onConfirm} disabled={busy}>
            {busy ? "Working…" : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

export function BlueprintGuard({ children }: { children: ReactNode }) {
  const { selected, loading, configured, blueprints, error } = useBlueprints();
  if (loading) return <LoadingBlock />;
  if (error) return <ErrorBanner message={error} />;
  if (!configured) {
    return (
      <EmptyState
        title="Apstra connection unavailable"
        message="Configure the Apstra controller under Administration → Settings before using network modules."
        action={<Link to="/admin/settings" className="btn-primary">Open settings</Link>}
      />
    );
  }
  if (!blueprints.length) {
    return (
      <EmptyState
        title="No blueprints yet"
        message="Create a blueprint to begin managing devices, topology, anomalies, and configuration."
        action={<Link to="/blueprints" className="btn-primary">Create blueprint</Link>}
      />
    );
  }
  if (!selected) {
    return (
      <EmptyState
        title="Select a blueprint"
        message="Choose an active blueprint from the top navigation to open this workspace module."
        action={<Link to="/blueprints" className="btn-primary">Browse blueprints</Link>}
      />
    );
  }
  return <>{children}</>;
}
