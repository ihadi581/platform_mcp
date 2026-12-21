import { useEffect, useMemo, useState } from "react";
import { ApiError, toolsApi, type ToolSpec } from "../api/client";
import { CategoryBadge } from "../components/Badges";
import { SearchIcon, ShieldIcon, ToolsIcon } from "../components/icons";

type Args = Record<string, any>;

const CATEGORIES = ["all", "read", "write", "deploy", "onboard"] as const;

function defaultArgs(tool: ToolSpec): Args {
  const values: Args = {};
  for (const [name, prop] of Object.entries(tool.schema.properties ?? {})) {
    if (name === "action") continue;
    if (prop && typeof prop === "object" && "default" in prop && prop.default !== null) {
      values[name] = prop.default;
    } else if (prop?.type === "boolean") {
      values[name] = false;
    }
  }
  if (tool.schema.properties?.action) {
    values.action = tool.allowed_actions[0] ?? tool.actions[0] ?? "";
  }
  return values;
}

function formatResult(value: unknown): string {
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

export function ToolConsole() {
  const [tools, setTools] = useState<ToolSpec[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState<(typeof CATEGORIES)[number]>("all");
  const [selected, setSelected] = useState<ToolSpec | null>(null);
  const [args, setArgs] = useState<Args>({});
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmed, setConfirmed] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const data = await toolsApi.list();
        const allowed = data.tools.filter((tool) => tool.allowed);
        setTools(allowed);
        if (allowed.length) {
          setSelected(allowed[0]);
          setArgs(defaultArgs(allowed[0]));
        }
      } catch (err) {
        setLoadError(err instanceof Error ? err.message : "Unable to load tools.");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const filtered = useMemo(
    () =>
      tools.filter((tool) => {
        if (category !== "all" && tool.category !== category) return false;
        if (search && !`${tool.name} ${tool.description}`.toLowerCase().includes(search.toLowerCase())) return false;
        return true;
      }),
    [tools, category, search],
  );

  const dangerous = selected ? ["write", "deploy", "onboard"].includes(selected.category) : false;

  const choose = (tool: ToolSpec) => {
    setSelected(tool);
    setArgs(defaultArgs(tool));
    setResult(null);
    setError(null);
    setConfirmed(false);
  };

  const updateArg = (name: string, value: any) => setArgs((current) => ({ ...current, [name]: value }));

  const onSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected || running) return;
    if (dangerous && !confirmed) {
      setError("Please confirm that you understand this operation may change the network.");
      return;
    }
    setRunning(true);
    setResult(null);
    setError(null);

    const payload: Args = {};
    try {
      for (const [name, prop] of Object.entries(selected.schema.properties ?? {})) {
        const value = args[name];
        if (value === undefined || value === "") {
          if (selected.schema.required.includes(name)) payload[name] = value ?? "";
          continue;
        }
        if (prop?.type === "array" || prop?.type === "object") {
          if (typeof value === "string") {
            payload[name] = value.trim() ? JSON.parse(value) : undefined;
          } else {
            payload[name] = value;
          }
        } else if (prop?.type === "integer") {
          payload[name] = Number.parseInt(String(value), 10);
        } else if (prop?.type === "number") {
          payload[name] = Number(value);
        } else if (prop?.type === "boolean") {
          payload[name] = Boolean(value);
        } else {
          payload[name] = value;
        }
      }
    } catch {
      setRunning(false);
      setError("One or more JSON fields are invalid.");
      return;
    }

    try {
      const response = await toolsApi.run(selected.name, payload);
      setResult(formatResult(response.result));
      setConfirmed(false);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.status === 403 ? "Your role is not permitted to execute this operation." : err.message);
      } else {
        setError(err instanceof Error ? err.message : "Tool execution failed.");
      }
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="panel p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-start gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-lg border border-accent/20 bg-accent/10 text-accent">
              <ToolsIcon className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-lg font-semibold text-white">MCP Tool Console</h2>
              <p className="mt-0.5 text-sm text-slate-400">
                Execute Apstra operations through the authenticated gateway. Every call is permission-checked and audited.
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {CATEGORIES.map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => setCategory(item)}
                className={`rounded-full border px-3 py-1.5 text-xs font-medium capitalize transition ${
                  category === item
                    ? "border-accent/30 bg-accent/10 text-accent-soft"
                    : "border-white/10 text-slate-400 hover:border-white/20 hover:text-slate-200"
                }`}
              >
                {item}
              </button>
            ))}
          </div>
        </div>
      </div>

      {loadError ? <div className="rounded-lg border border-rose-400/25 bg-rose-400/10 px-4 py-3 text-sm text-rose-200">{loadError}</div> : null}

      <div className="grid gap-5 xl:grid-cols-[22rem_1fr]">
        <aside className="panel flex max-h-[70vh] flex-col overflow-hidden">
          <div className="border-b border-white/10 p-3">
            <div className="relative">
              <SearchIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
              <input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search tools…"
                className="input pl-9"
                aria-label="Search tools"
              />
            </div>
          </div>
          <div className="flex-1 overflow-y-auto p-2">
            {loading ? (
              <p className="p-4 text-sm text-slate-500">Loading tools…</p>
            ) : filtered.length === 0 ? (
              <p className="p-4 text-sm text-slate-500">No tools available for your role.</p>
            ) : (
              filtered.map((tool) => (
                <button
                  key={tool.name}
                  type="button"
                  onClick={() => choose(tool)}
                  className={`mb-1 w-full rounded-lg border p-3 text-left transition ${
                    selected?.name === tool.name
                      ? "border-accent/30 bg-accent/10"
                      : "border-transparent hover:border-white/10 hover:bg-white/5"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-mono text-xs font-semibold text-slate-100">{tool.name}</span>
                    <CategoryBadge category={tool.category} />
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-500">{tool.description}</p>
                </button>
              ))
            )}
          </div>
        </aside>

        <section className="panel min-w-0">
          {!selected ? (
            <div className="p-8 text-center text-sm text-slate-500">Select a tool to begin.</div>
          ) : (
            <>
              <div className="panel-header flex-wrap">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <h3 className="truncate font-mono text-sm font-semibold text-white">{selected.name}</h3>
                    <CategoryBadge category={selected.category} />
                  </div>
                  <p className="mt-1 text-xs text-slate-500">{selected.description}</p>
                </div>
                <span className="badge border-white/10 bg-white/5 text-slate-400">{selected.required_permission ?? "read"}</span>
              </div>

              <form onSubmit={onSubmit} className="space-y-5 p-5">
                <div className="grid gap-4 md:grid-cols-2">
                  {Object.entries(selected.schema.properties ?? {}).map(([name, prop]) => {
                    const required = selected.schema.required.includes(name);
                    const isAction = name === "action";
                    const enumValues: string[] = isAction ? selected.allowed_actions : prop?.enum ?? [];
                    const value = args[name];

                    if (isAction || (enumValues.length && prop?.type === "string")) {
                      return (
                        <div key={name}>
                          <label className="label" htmlFor={`arg-${name}`}>
                            {name} {required ? <span className="text-rose-300">*</span> : null}
                          </label>
                          <select
                            id={`arg-${name}`}
                            className="input"
                            value={value ?? ""}
                            onChange={(event) => updateArg(name, event.target.value)}
                            required={required}
                          >
                            <option value="">Select…</option>
                            {enumValues.map((option) => (
                              <option key={option} value={option}>{option}</option>
                            ))}
                          </select>
                        </div>
                      );
                    }

                    if (prop?.type === "boolean") {
                      return (
                        <label key={name} className="flex items-center gap-3 rounded-lg border border-white/10 bg-noc-950/40 px-3 py-3 text-sm text-slate-200">
                          <input
                            type="checkbox"
                            className="h-4 w-4 rounded border-white/20 bg-noc-950 text-accent focus:ring-accent/40"
                            checked={Boolean(value)}
                            onChange={(event) => updateArg(name, event.target.checked)}
                          />
                          <span className="font-mono text-xs">{name}</span>
                        </label>
                      );
                    }

                    if (prop?.type === "integer" || prop?.type === "number") {
                      return (
                        <div key={name}>
                          <label className="label" htmlFor={`arg-${name}`}>
                            {name} {required ? <span className="text-rose-300">*</span> : null}
                          </label>
                          <input
                            id={`arg-${name}`}
                            type="number"
                            className="input"
                            value={value ?? ""}
                            onChange={(event) => updateArg(name, event.target.value)}
                            required={required}
                            placeholder={required ? "Required" : "Optional"}
                          />
                        </div>
                      );
                    }

                    if (prop?.type === "array" || prop?.type === "object") {
                      return (
                        <div key={name} className="md:col-span-2">
                          <label className="label" htmlFor={`arg-${name}`}>
                            {name} (JSON) {required ? <span className="text-rose-300">*</span> : null}
                          </label>
                          <textarea
                            id={`arg-${name}`}
                            className="input min-h-[88px] font-mono text-xs"
                            value={typeof value === "string" ? value : value ? JSON.stringify(value, null, 2) : ""}
                            onChange={(event) => updateArg(name, event.target.value)}
                            placeholder={prop?.type === "array" ? "[]" : "{}"}
                          />
                        </div>
                      );
                    }

                    return (
                      <div key={name}>
                        <label className="label" htmlFor={`arg-${name}`}>
                          {name} {required ? <span className="text-rose-300">*</span> : null}
                        </label>
                        <input
                          id={`arg-${name}`}
                          className="input"
                          value={value ?? ""}
                          onChange={(event) => updateArg(name, event.target.value)}
                          required={required}
                          placeholder={required ? "Required" : "Optional"}
                        />
                      </div>
                    );
                  })}
                </div>

                {dangerous ? (
                  <label className="flex items-start gap-3 rounded-lg border border-amber-400/20 bg-amber-400/5 px-4 py-3 text-sm text-amber-100">
                    <input
                      type="checkbox"
                      className="mt-0.5 h-4 w-4 rounded border-amber-300/30 bg-noc-950 text-amber-400 focus:ring-amber-400/40"
                      checked={confirmed}
                      onChange={(event) => setConfirmed(event.target.checked)}
                    />
                    <span>
                      <ShieldIcon className="mr-1 inline h-4 w-4" />
                      I understand this is a <strong>{selected.category}</strong> operation and may change network state.
                    </span>
                  </label>
                ) : null}

                {error ? (
                  <div className="rounded-lg border border-rose-400/25 bg-rose-400/10 px-4 py-3 text-sm text-rose-200" role="alert">
                    {error}
                  </div>
                ) : null}

                <div className="flex flex-wrap items-center gap-3">
                  <button type="submit" className="btn-primary" disabled={running || (dangerous && !confirmed)}>
                    {running ? "Executing…" : `Execute ${selected.name}`}
                  </button>
                  <span className="text-xs text-slate-500">
                    Authorization is validated server-side before the MCP tool is invoked.
                  </span>
                </div>
              </form>

              {result ? (
                <div className="border-t border-white/10 p-5">
                  <div className="mb-2 flex items-center justify-between">
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Result</h4>
                    <button
                      type="button"
                      className="text-xs text-slate-400 hover:text-white"
                      onClick={() => navigator.clipboard?.writeText(result)}
                    >
                      Copy
                    </button>
                  </div>
                  <pre className="max-h-[24rem] overflow-auto rounded-lg border border-white/10 bg-noc-950 p-4 font-mono text-xs leading-relaxed text-emerald-200">
                    {result}
                  </pre>
                </div>
              ) : null}
            </>
          )}
        </section>
      </div>

    </div>
  );
}
