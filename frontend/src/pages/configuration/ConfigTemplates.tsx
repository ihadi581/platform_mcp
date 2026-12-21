import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../api/client";
import { configurationApi, type TemplateItem } from "../../api/network";
import { useAuth } from "../../auth/AuthContext";
import { useBlueprints } from "../../context/BlueprintContext";
import { Modal } from "../../components/Modal";
import {
  BlueprintGuard,
  ConfirmDialog,
  DetailDrawer,
  EmptyState,
  ErrorBanner,
  JsonViewer,
  LoadingBlock,
  PageHeader,
  SearchInput,
  StatCard,
  WarningBanner,
} from "../../components/ui";
import { PlusIcon, TemplateIcon } from "../../components/icons";

export function ConfigTemplates() {
  return <BlueprintGuard><TemplatesInner /></BlueprintGuard>;
}

function TemplatesInner() {
  const { selected } = useBlueprints();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("tools.write");
  const [items, setItems] = useState<TemplateItem[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [detail, setDetail] = useState<unknown | null>(null);
  const [detailLabel, setDetailLabel] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [assignOpen, setAssignOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<TemplateItem | null>(null);
  const [label, setLabel] = useState("");
  const [text, setText] = useState("");
  const [tags, setTags] = useState("imported, jinja2");
  const [overwrite, setOverwrite] = useState(false);
  const [assignments, setAssignments] = useState('{\n  "node-id": "template.jinja"\n}');
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!selected) return;
    setLoading(true);
    setError(null);
    try {
      const response = await configurationApi.templates(selected.id);
      setItems(response.items);
      setWarnings(response.warnings ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load config templates.");
    } finally {
      setLoading(false);
    }
  }, [selected?.id]);

  useEffect(() => { load(); }, [load]);

  const filtered = items.filter((item) => `${item.label} ${item.tags.join(" ")}`.toLowerCase().includes(search.toLowerCase()));

  const openDetail = async (item: TemplateItem) => {
    setDetailLabel(item.label);
    setDetail(item.raw);
    try {
      const response = await configurationApi.template(selected!.id, item.label);
      setDetail(response.template ?? item.raw);
    } catch {
      // keep list payload
    }
  };

  const readFile = async (file: File | null) => {
    if (!file) return;
    const content = await file.text();
    setText(content);
    if (!label) setLabel(file.name);
  };

  const submitCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setFormError(null);
    try {
      await configurationApi.createTemplate(selected.id, {
        label,
        text,
        tags: tags.split(",").map((tag) => tag.trim()).filter(Boolean),
        overwrite,
      });
      setCreateOpen(false);
      setLabel("");
      setText("");
      setOverwrite(false);
      setConfirm(false);
      setNotice("Config template creation requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to create config template.");
    } finally {
      setBusy(false);
    }
  };

  const submitAssign = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setFormError(null);
    try {
      await configurationApi.assignTemplate(selected.id, { assignments: JSON.parse(assignments) });
      setAssignOpen(false);
      setConfirm(false);
      setNotice("Template assignment requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to assign template. Verify JSON.");
    } finally {
      setBusy(false);
    }
  };

  const submitDelete = async () => {
    if (!selected || !deleteTarget) return;
    setBusy(true);
    setFormError(null);
    try {
      await configurationApi.deleteTemplate(selected.id, deleteTarget.label);
      setDeleteTarget(null);
      setNotice("Config template deletion requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to delete config template.");
    } finally {
      setBusy(false);
    }
  };

  if (!selected) return null;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Configuration"
        title="Config Templates"
        subtitle={`Jinja2 configuration templates in ${selected.label}. Create from text or upload a .jinja file, then assign to nodes.`}
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={load}>Refresh</button>
            {canWrite ? <button type="button" className="btn-secondary" onClick={() => { setAssignOpen(true); setFormError(null); }}>Assign</button> : null}
            {canWrite ? <button type="button" className="btn-primary" onClick={() => { setCreateOpen(true); setFormError(null); }}><PlusIcon className="h-4 w-4" /> New template</button> : null}
          </>
        }
      />
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      {notice ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{notice}</div> : null}
      <WarningBanner messages={warnings} />
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Templates" value={items.length} icon={<TemplateIcon />} />
        <StatCard label="Blueprint" value={selected.label} />
        <StatCard label="Warnings" value={warnings.length} tone={warnings.length ? "warn" : "default"} />
      </div>
      <SearchInput value={search} onChange={setSearch} placeholder="Search templates…" className="w-full sm:max-w-md" />
      {loading ? <LoadingBlock label="Loading config templates…" /> : filtered.length === 0 ? (
        <EmptyState title="No config templates" message="No templates matched this blueprint." icon={<TemplateIcon />} />
      ) : (
        <div className="panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="table-head"><tr><th className="px-5 py-3">Template</th><th className="px-5 py-3">Tags</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
              <tbody className="divide-y divide-white/5">
                {filtered.map((item) => (
                  <tr key={item.label}>
                    <td className="px-5 py-3 font-mono text-xs text-slate-100">{item.label}</td>
                    <td className="px-5 py-3 text-xs text-slate-500">{item.tags.length ? item.tags.join(", ") : "—"}</td>
                    <td className="px-5 py-3">
                      <div className="flex justify-end gap-2">
                        <button type="button" className="text-xs text-accent-soft hover:text-accent" onClick={() => openDetail(item)}>View</button>
                        {canWrite ? <button type="button" className="text-xs text-rose-300 hover:text-rose-200" onClick={() => setDeleteTarget(item)}>Delete</button> : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <DetailDrawer open={Boolean(detail)} title={detailLabel || "Config template"} subtitle="Rendered Apstra template payload" onClose={() => setDetail(null)}>
        {detail ? <JsonViewer value={detail} /> : null}
      </DetailDrawer>

      <Modal
        open={createOpen}
        title="Create config template"
        onClose={() => setCreateOpen(false)}
        size="lg"
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setCreateOpen(false)}>Cancel</button>
            <button type="submit" form="template-form" className="btn-primary" disabled={busy || !confirm || !label.trim() || !text.trim()}>Create template</button>
          </>
        }
      >
        <form id="template-form" onSubmit={submitCreate} className="space-y-4">
          {formError ? <ErrorBanner message={formError} /> : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <div><label className="label" htmlFor="template-label">Template label</label><input id="template-label" className="input" value={label} onChange={(e) => setLabel(e.target.value)} placeholder="junos_configuration.jinja" required /></div>
            <div><label className="label" htmlFor="template-tags">Tags</label><input id="template-tags" className="input" value={tags} onChange={(e) => setTags(e.target.value)} /></div>
          </div>
          <div>
            <label className="label" htmlFor="template-file">Upload .jinja file</label>
            <input id="template-file" type="file" accept=".jinja,.j2,.txt" className="input" onChange={(e) => readFile(e.target.files?.[0] ?? null)} />
          </div>
          <div>
            <label className="label" htmlFor="template-text">Template content</label>
            <textarea id="template-text" className="input min-h-[16rem] font-mono text-xs" value={text} onChange={(e) => setText(e.target.value)} placeholder="set system host-name {{ hostname }}" required />
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-300">
            <input type="checkbox" className="h-4 w-4 rounded border-white/20 bg-noc-950 text-accent" checked={overwrite} onChange={(e) => setOverwrite(e.target.checked)} />
            Overwrite existing template with the same label
          </label>
          <label className="flex items-start gap-3 rounded-lg border border-amber-400/20 bg-amber-400/5 px-3 py-2.5 text-xs text-amber-100">
            <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-amber-300/30 bg-noc-950 text-amber-400" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
            I confirm this will create or overwrite a configuration template.
          </label>
        </form>
      </Modal>

      <Modal
        open={assignOpen}
        title="Assign config template"
        onClose={() => setAssignOpen(false)}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setAssignOpen(false)}>Cancel</button>
            <button type="submit" form="assign-form" className="btn-primary" disabled={busy || !confirm}>Assign template</button>
          </>
        }
      >
        <form id="assign-form" onSubmit={submitAssign} className="space-y-4">
          {formError ? <ErrorBanner message={formError} /> : null}
          <div>
            <label className="label" htmlFor="assign-json">Assignments (JSON object)</label>
            <textarea id="assign-json" className="input min-h-[10rem] font-mono text-xs" value={assignments} onChange={(e) => setAssignments(e.target.value)} required />
            <p className="mt-1.5 text-[11px] text-slate-500">Map blueprint node IDs to template labels.</p>
          </div>
          <label className="flex items-start gap-3 rounded-lg border border-amber-400/20 bg-amber-400/5 px-3 py-2.5 text-xs text-amber-100">
            <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-amber-300/30 bg-noc-950 text-amber-400" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
            I confirm this will assign configuration templates to nodes.
          </label>
        </form>
      </Modal>

      <ConfirmDialog open={Boolean(deleteTarget)} title="Delete config template" message={<>Delete <strong>{deleteTarget?.label}</strong>?</>} confirmLabel="Delete template" danger busy={busy} onClose={() => setDeleteTarget(null)} onConfirm={submitDelete} />
    </div>
  );
}
