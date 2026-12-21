import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../api/client";
import { configurationApi, networkApi, type Device, type NetworkLink } from "../../api/network";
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

export function P2PLinks() {
  return (
    <BlueprintGuard>
      <P2PInner />
    </BlueprintGuard>
  );
}

function P2PInner() {
  const { selected } = useBlueprints();
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("tools.write");
  const [links, setLinks] = useState<NetworkLink[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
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
    ifname_a: "",
    ifname_b: "",
    speed: "10g",
    confirm: false,
  });

  const load = useCallback(async () => {
    if (!selected) return;
    setLoading(true);
    setError(null);
    try {
      const [linkData, deviceData] = await Promise.all([
        configurationApi.p2pLinks(selected.id),
        networkApi.devices(selected.id),
      ]);
      setLinks(linkData.items);
      setWarnings(linkData.warnings ?? []);
      setDevices(deviceData.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load P2P links.");
    } finally {
      setLoading(false);
    }
  }, [selected?.id]);

  useEffect(() => { load(); }, [load]);

  const filtered = links.filter((link) =>
    `${link.label} ${link.endpoints.map((endpoint) => `${endpoint.hostname} ${endpoint.ifname}`).join(" ")}`
      .toLowerCase()
      .includes(search.toLowerCase()),
  );

  const submitCreate = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setFormError(null);
    try {
      await configurationApi.createP2P(selected.id, form);
      setCreateOpen(false);
      setForm({ hostname_a: "", hostname_b: "", ifname_a: "", ifname_b: "", speed: "10g", confirm: false });
      setNotice("P2P link creation requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to create P2P link.");
    } finally {
      setBusy(false);
    }
  };

  const submitDelete = async () => {
    if (!selected || !deleteTarget) return;
    setBusy(true);
    setFormError(null);
    try {
      await configurationApi.deleteP2P(selected.id, { matched_link: deleteTarget.id });
      setDeleteTarget(null);
      setNotice("P2P link deletion requested.");
      await load();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Unable to delete P2P link.");
    } finally {
      setBusy(false);
    }
  };

  if (!selected) return null;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Configuration"
        title="P2P Links"
        subtitle={`Physical point-to-point links in ${selected.label}. Create and remove links through the existing Apstra MCP tools.`}
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={load}>Refresh</button>
            {canWrite ? <button type="button" className="btn-primary" onClick={() => { setCreateOpen(true); setFormError(null); }}><PlusIcon className="h-4 w-4" /> New P2P link</button> : null}
          </>
        }
      />
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      {notice ? <div className="rounded-lg border border-emerald-400/25 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">{notice}</div> : null}
      <WarningBanner messages={warnings} />
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="P2P links" value={links.length} icon={<LinkIcon />} />
        <StatCard label="Up links" value={links.filter((link) => link.status.toLowerCase().includes("up")).length} tone="good" />
        <StatCard label="Other links" value={links.filter((link) => !link.status.toLowerCase().includes("up")).length} />
      </div>
      <SearchInput value={search} onChange={setSearch} placeholder="Search links, hostnames, interfaces…" className="w-full sm:max-w-md" />
      {loading ? <LoadingBlock label="Loading P2P links…" /> : filtered.length === 0 ? (
        <EmptyState title="No P2P links" message="No point-to-point links matched this blueprint." icon={<LinkIcon />} />
      ) : (
        <div className="panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="table-head"><tr><th className="px-5 py-3">Link</th><th className="px-5 py-3">Endpoint A</th><th className="px-5 py-3">Endpoint B</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Actions</th></tr></thead>
              <tbody className="divide-y divide-white/5">
                {filtered.map((link) => (
                  <tr key={link.id || link.label} className="hover:bg-white/[0.02]">
                    <td className="px-5 py-3"><p className="font-medium text-slate-100">{link.label}</p><p className="font-mono text-[10px] text-slate-600">{link.id}</p></td>
                    {[0, 1].map((index) => {
                      const endpoint = link.endpoints[index];
                      return <td key={index} className="px-5 py-3 text-xs text-slate-300">{endpoint ? `${endpoint.hostname || "—"} : ${endpoint.ifname || "—"}` : "—"}</td>;
                    })}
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

      <DetailDrawer open={Boolean(detail)} title={detail?.label || "P2P link"} subtitle={detail?.status} onClose={() => setDetail(null)}>
        {detail ? (
          <>
            <div className="space-y-2">
              {detail.endpoints.map((endpoint, index) => (
                <div key={index} className="rounded-lg border border-white/10 bg-noc-950/50 p-3 text-sm">
                  <p className="font-mono text-xs text-slate-200">{endpoint.hostname || endpoint.system_id || "unknown system"}</p>
                  <p className="mt-1 text-xs text-slate-500">{endpoint.ifname || "unknown interface"} · {endpoint.speed || "speed unknown"}</p>
                </div>
              ))}
            </div>
            <JsonViewer value={detail.raw} />
          </>
        ) : null}
      </DetailDrawer>

      <Modal
        open={createOpen}
        title="Create P2P link"
        onClose={() => setCreateOpen(false)}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={() => setCreateOpen(false)}>Cancel</button>
            <button type="submit" form="p2p-form" className="btn-primary" disabled={busy || !form.confirm}>Create link</button>
          </>
        }
      >
        <form id="p2p-form" onSubmit={submitCreate} className="space-y-4">
          {formError ? <ErrorBanner message={formError} /> : null}
          <div className="grid gap-4 sm:grid-cols-2">
            {(["hostname_a", "hostname_b"] as const).map((key) => (
              <div key={key}>
                <label className="label" htmlFor={`p2p-${key}`}>{key.replace("_", " ")}</label>
                <input id={`p2p-${key}`} list="device-hostnames" className="input" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} required />
              </div>
            ))}
            {(["ifname_a", "ifname_b"] as const).map((key) => (
              <div key={key}>
                <label className="label" htmlFor={`p2p-${key}`}>{key.replace("_", " ")}</label>
                <input id={`p2p-${key}`} className="input" value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} placeholder="xe-0/0/0" required />
              </div>
            ))}
          </div>
          <div>
            <label className="label" htmlFor="p2p-speed">Speed</label>
            <input id="p2p-speed" className="input" value={form.speed} onChange={(e) => setForm({ ...form, speed: e.target.value })} placeholder="10g" required />
          </div>
          <datalist id="device-hostnames">{devices.map((device) => <option key={device.id || device.hostname} value={device.hostname} />)}</datalist>
          <label className="flex items-start gap-3 rounded-lg border border-amber-400/20 bg-amber-400/5 px-3 py-2.5 text-xs text-amber-100">
            <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-amber-300/30 bg-noc-950 text-amber-400" checked={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.checked })} />
            I confirm this will create a physical link in the blueprint.
          </label>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete P2P link"
        message={<>Delete <strong>{deleteTarget?.label}</strong>? This removes the link from the blueprint.</>}
        confirmLabel="Delete link"
        danger
        busy={busy}
        onClose={() => setDeleteTarget(null)}
        onConfirm={submitDelete}
      />
    </div>
  );
}
