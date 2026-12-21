import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../api/client";
import { configurationApi, type ResourceItem } from "../../api/network";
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
import { PlusIcon, ResourceIcon } from "../../components/icons";

export function Generators() {
  return <BlueprintGuard><GeneratorsInner /></BlueprintGuard>;
}

function GeneratorsInner() {
  const { selected } = useBlueprints();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("tools.write");
  const [items, setItems] = useState<ResourceItem[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [detail, setDetail] = useState<ResourceItem | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<ResourceItem | null>(null);
  const [form, setForm] = useState({
    group_label: "",
    resource_type: "asn",
    label: "",
    allocated_from: "",
    prefix: "",
    link_type: "ethernet",
  });
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!selected) return;
    setLoading(true);
    setError(null);
    try {
      const response = await configurationApi.generators(selected.id);
      setItems(response.items);
      setWarnings(response.warnings ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load resource generators.");
    } finally {
      setLoading(false);
    }
  }, [selected?.id]);

  useEffect(() => { load(); }, [load]);

  const filtered = items.filter((item) => `${item.label} ${item.id}`.toLowerCase().includes(search.toLowerCase()));

  const submitCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setFormError(null);
    try {
      await configurationApi.createGenerator(selected.id, {
        ...form,
        prefix: form.prefix ? Number(form.prefix) : null,
        allocated_from: form.allocated_from || null,
        group_label: form.group_label || null,
        label: form.label || null,
      });
      setCreateOpen(false);
      setForm({ group_label: "", resource_type: "asn", label: "", allocated_from: "", prefix: "", link_type: "ethernet" });
      setConfirm(false);
      setNotice("Resource generator creation requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to create resource generator.");
    } finally {
      setBusy(false);
    }
  };

  const submitDelete = async () => {
    if (!selected || !deleteTarget) return;
    setBusy(true);
    setFormError(null);
    try {
      await configurationApi.deleteGenerator(selected.id, deleteTarget.id);
      setDeleteTarget(null);
      setNotice("Resource generator deletion requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to delete resource generator.");
    } finally {
      setBusy(false);
    }
  };

  if (!selected) return null;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Configuration"
        title="Resource Generators"
        subtitle={`Dynamic resource generators for ASN, loopback, and link allocation in ${selected.label}.`}
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={load}>Refresh</button>
            {canWrite ? <button type="button" className="btn-primary" onClick={() => { setCreateOpen(true); setFormError(null); }}><PlusIcon className="h-4 w-4" /> New generator</button> : null}
          </>
        }
      />
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      {notice ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{notice}</div> : null}
      <WarningBanner messages={warnings} />
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Generators" value={items.length} icon={<ResourceIcon />} />
        <StatCard label="Blueprint" value={selected.label} />
        <StatCard label="Warnings" value={warnings.length} tone={warnings.length ? "warn" : "default"} />
      </div>
      <SearchInput value={search} onChange={setSearch} placeholder="Search generators…" className="w-full sm:max-w-md" />
      {loading ? <LoadingBlock label="Loading resource generators…" /> : filtered.length === 0 ? (
        <EmptyState title="No resource generators" message="No generators matched this blueprint." icon={<ResourceIcon />} />
      ) : (
        <div className="panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="table-head"><tr><th className="px-5 py-3">Generator</th><th className="px-5 py-3">ID</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
              <tbody className="divide-y divide-white/5">
                {filtered.map((item) => (
                  <tr key={item.id || item.label}>
                    <td className="px-5 py-3 font-medium text-slate-100">{item.label}</td>
                    <td className="px-5 py-3 font-mono text-[11px] text-slate-500">{item.id || "—"}</td>
                    <td className="px-5 py-3 text-xs text-slate-400">{item.status || "—"}</td>
                    <td className="px-5 py-3">
                      <div className="flex justify-end gap-2">
                        <button type="button" className="text-xs text-accent-soft hover:text-accent" onClick={() => setDetail(item)}>Inspect</button>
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

      <DetailDrawer open={Boolean(detail)} title={detail?.label || "Resource generator"} subtitle={detail?.id} onClose={() => setDetail(null)}>
        {detail ? <JsonViewer value={detail.raw} /> : null}
      </DetailDrawer>

      <Modal
        open={createOpen}
        title="Create resource generator"
        onClose={() => setCreateOpen(false)}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setCreateOpen(false)}>Cancel</button>
            <button type="submit" form="generator-form" className="btn-primary" disabled={busy || !confirm}>Create generator</button>
          </>
        }
      >
        <form id="generator-form" onSubmit={submitCreate} className="space-y-4">
          {formError ? <ErrorBanner message={formError} /> : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <div><label className="label" htmlFor="generator-group">Group label</label><input id="generator-group" className="input" value={form.group_label} onChange={(e) => setForm({ ...form, group_label: e.target.value })} placeholder="underlay" /></div>
            <div><label className="label" htmlFor="generator-type">Resource type</label><select id="generator-type" className="input" value={form.resource_type} onChange={(e) => setForm({ ...form, resource_type: e.target.value })}><option value="asn">asn</option><option value="loopback">loopback</option><option value="link">link</option></select></div>
            <div><label className="label" htmlFor="generator-label">Label</label><input id="generator-label" className="input" value={form.label} onChange={(e) => setForm({ ...form, label: e.target.value })} /></div>
            <div><label className="label" htmlFor="generator-from">Allocated from</label><input id="generator-from" className="input" value={form.allocated_from} onChange={(e) => setForm({ ...form, allocated_from: e.target.value })} /></div>
            <div><label className="label" htmlFor="generator-prefix">Prefix</label><input id="generator-prefix" type="number" className="input" value={form.prefix} onChange={(e) => setForm({ ...form, prefix: e.target.value })} /></div>
            <div><label className="label" htmlFor="generator-link">Link type</label><select id="generator-link" className="input" value={form.link_type} onChange={(e) => setForm({ ...form, link_type: e.target.value })}><option value="ethernet">ethernet</option><option value="aggregate_link">aggregate_link</option></select></div>
          </div>
          <label className="flex items-start gap-3 rounded-lg border border-amber-400/20 bg-amber-400/5 px-3 py-2.5 text-xs text-amber-100">
            <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-amber-300/30 bg-noc-950 text-amber-400" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
            I confirm this will create a resource generator.
          </label>
        </form>
      </Modal>

      <ConfirmDialog open={Boolean(deleteTarget)} title="Delete resource generator" message={<>Delete <strong>{deleteTarget?.label}</strong>?</>} confirmLabel="Delete generator" danger busy={busy} onClose={() => setDeleteTarget(null)} onConfirm={submitDelete} />
    </div>
  );
}
