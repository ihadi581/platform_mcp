import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../api/client";
import { configurationApi, networkApi, type NetworkLink } from "../../api/network";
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
  StatusPill,
  WarningBanner,
} from "../../components/ui";
import { LinkIcon, PlusIcon } from "../../components/icons";

export function AggregateLinks() {
  return (
    <BlueprintGuard>
      <AggregateInner />
    </BlueprintGuard>
  );
}

function AggregateInner() {
  const { selected } = useBlueprints();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("tools.write");
  const [links, setLinks] = useState<NetworkLink[]>([]);
  const [p2pLinks, setP2pLinks] = useState<NetworkLink[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [detail, setDetail] = useState<NetworkLink | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<NetworkLink | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [form, setForm] = useState({
    hostname_a: "",
    hostname_b: "",
    member_link_ids: [] as string[],
    port_channel_id: "1",
    lag_mode: "lacp_active",
    confirm: false,
  });

  const load = useCallback(async () => {
    if (!selected) return;
    setLoading(true);
    setError(null);
    try {
      const [aggregateData, p2pData] = await Promise.all([
        configurationApi.aggregateLinks(selected.id),
        configurationApi.p2pLinks(selected.id),
      ]);
      setLinks(aggregateData.items);
      setWarnings(aggregateData.warnings ?? []);
      setP2pLinks(p2pData.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load aggregate links.");
    } finally {
      setLoading(false);
    }
  }, [selected?.id]);

  useEffect(() => { load(); }, [load]);

  const filtered = links.filter((link) => `${link.label} ${link.id}`.toLowerCase().includes(search.toLowerCase()));

  const toggleMember = (id: string) => {
    setForm((current) => ({
      ...current,
      member_link_ids: current.member_link_ids.includes(id)
        ? current.member_link_ids.filter((item) => item !== id)
        : [...current.member_link_ids, id],
    }));
  };

  const submitCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setFormError(null);
    try {
      await configurationApi.createAggregate(selected.id, {
        ...form,
        port_channel_id: Number(form.port_channel_id),
      });
      setCreateOpen(false);
      setForm({ hostname_a: "", hostname_b: "", member_link_ids: [], port_channel_id: "1", lag_mode: "lacp_active", confirm: false });
      setNotice("Aggregate link creation requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to create aggregate link.");
    } finally {
      setBusy(false);
    }
  };

  const submitDelete = async () => {
    if (!selected || !deleteTarget) return;
    setBusy(true);
    setFormError(null);
    try {
      await configurationApi.deleteAggregate(selected.id, deleteTarget.id);
      setDeleteTarget(null);
      setNotice("Aggregate link deletion requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to delete aggregate link.");
    } finally {
      setBusy(false);
    }
  };

  if (!selected) return null;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Configuration"
        title="Aggregate Links"
        subtitle={`LAG / port-channel configuration for ${selected.label}. Aggregate links are built from existing physical links.`}
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={load}>Refresh</button>
            {canWrite ? <button type="button" className="btn-primary" onClick={() => { setCreateOpen(true); setFormError(null); }}><PlusIcon className="h-4 w-4" /> New aggregate</button> : null}
          </>
        }
      />
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      {notice ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{notice}</div> : null}
      <WarningBanner messages={warnings} />
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Aggregate links" value={links.length} icon={<LinkIcon />} />
        <StatCard label="Up links" value={links.filter((link) => link.status.toLowerCase().includes("up")).length} tone="good" />
        <StatCard label="Member P2P links" value={p2pLinks.length} />
      </div>
      <SearchInput value={search} onChange={setSearch} placeholder="Search aggregate links…" className="w-full sm:max-w-md" />
      {loading ? <LoadingBlock label="Loading aggregate links…" /> : filtered.length === 0 ? (
        <EmptyState title="No aggregate links" message="No aggregate links matched this blueprint." icon={<LinkIcon />} />
      ) : (
        <div className="panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="table-head"><tr><th className="px-5 py-3">Aggregate link</th><th className="px-5 py-3">Endpoints</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
              <tbody className="divide-y divide-white/5">
                {filtered.map((link) => (
                  <tr key={link.id || link.label} className="hover:bg-white/[0.02]">
                    <td className="px-5 py-3"><p className="font-medium text-slate-100">{link.label}</p><p className="font-mono text-[10px] text-slate-600">{link.id}</p></td>
                    <td className="px-5 py-3 text-xs text-slate-300">
                      {link.endpoints.map((endpoint, index) => <span key={index} className="block">{endpoint.hostname || endpoint.system_id || "—"} : {endpoint.ifname || "—"}</span>)}
                    </td>
                    <td className="px-5 py-3"><StatusPill status={link.status} /></td>
                    <td className="px-5 py-3">
                      <div className="flex justify-end gap-2">
                        <button type="button" className="text-xs text-accent-soft hover:text-accent" onClick={() => setDetail(link)}>Inspect</button>
                        {canWrite ? <button type="button" className="text-xs text-rose-300 hover:text-rose-200" onClick={() => setDeleteTarget(link)}>Delete</button> : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <DetailDrawer open={Boolean(detail)} title={detail?.label || "Aggregate link"} subtitle={detail?.status} onClose={() => setDetail(null)}>
        {detail ? (
          <>
            <div className="space-y-2">
              {detail.endpoints.map((endpoint, index) => (
                <div key={index} className="rounded-lg border border-white/10 bg-noc-950/50 p-3 text-sm">
                  <p className="font-mono text-xs text-slate-200">{endpoint.hostname || endpoint.system_id || "unknown system"}</p>
                  <p className="mt-1 text-xs text-slate-500">{endpoint.ifname || "unknown interface"}</p>
                </div>
              ))}
            </div>
            <JsonViewer value={detail.raw} />
          </>
        ) : null}
      </DetailDrawer>

      <Modal
        open={createOpen}
        title="Create aggregate link"
        onClose={() => setCreateOpen(false)}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setCreateOpen(false)}>Cancel</button>
            <button type="submit" form="aggregate-form" className="btn-primary" disabled={busy || !form.confirm || !form.member_link_ids.length}>Create aggregate</button>
          </>
        }
      >
        <form id="aggregate-form" onSubmit={submitCreate} className="space-y-4">
          {formError ? <ErrorBanner message={formError} /> : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <div><label className="label" htmlFor="aggregate-a">Hostname A</label><input id="aggregate-a" className="input" value={form.hostname_a} onChange={(e) => setForm({ ...form, hostname_a: e.target.value })} required /></div>
            <div><label className="label" htmlFor="aggregate-b">Hostname B</label><input id="aggregate-b" className="input" value={form.hostname_b} onChange={(e) => setForm({ ...form, hostname_b: e.target.value })} required /></div>
            <div><label className="label" htmlFor="aggregate-pc">Port-channel ID</label><input id="aggregate-pc" type="number" min={1} className="input" value={form.port_channel_id} onChange={(e) => setForm({ ...form, port_channel_id: e.target.value })} required /></div>
            <div><label className="label" htmlFor="aggregate-mode">LAG mode</label><select id="aggregate-mode" className="input" value={form.lag_mode} onChange={(e) => setForm({ ...form, lag_mode: e.target.value })}><option value="lacp_active">lacp_active</option><option value="lacp_passive">lacp_passive</option><option value="static">static</option></select></div>
          </div>
          <div>
            <p className="label">Member P2P links</p>
            <div className="max-h-48 space-y-1 overflow-y-auto rounded-lg border border-white/10 bg-noc-950/50 p-2">
              {p2pLinks.length === 0 ? <p className="p-2 text-xs text-slate-500">No P2P links available.</p> : p2pLinks.map((link) => (
                <label key={link.id} className="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-xs text-slate-300 hover:bg-white/5">
                  <input type="checkbox" className="h-4 w-4 rounded border-white/20 bg-noc-950 text-accent" checked={form.member_link_ids.includes(link.id)} onChange={() => toggleMember(link.id)} />
                  <span className="font-mono">{link.label}</span>
                  <span className="text-slate-600">{link.id}</span>
                </label>
              ))}
            </div>
          </div>
          <label className="flex items-start gap-3 rounded-lg border border-amber-400/20 bg-amber-400/5 px-3 py-2.5 text-xs text-amber-100">
            <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-amber-300/30 bg-noc-950 text-amber-400" checked={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.checked })} />
            I confirm this will create an aggregate link.
          </label>
        </form>
      </Modal>

      <ConfirmDialog open={Boolean(deleteTarget)} title="Delete aggregate link" message={<>Delete <strong>{deleteTarget?.label}</strong>? Member links are not deleted automatically.</>} confirmLabel="Delete aggregate" danger busy={busy} onClose={() => setDeleteTarget(null)} onConfirm={submitDelete} />
    </div>
  );
}
