import { useEffect, useMemo, useState } from "react";
import {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { networkApi, type TopologyData, type TopologyEdge, type TopologyNode } from "../api/network";
import { useBlueprints } from "../context/BlueprintContext";
import {
  BlueprintGuard,
  DetailDrawer,
  EmptyState,
  ErrorBanner,
  JsonViewer,
  LoadingBlock,
  PageHeader,
  SearchInput,
  StatusPill,
  WarningBanner,
} from "../components/ui";
import { NetworkIcon } from "../components/icons";

function layerFor(role: string | null): "spine" | "leaf" | "other" {
  const value = (role || "").toLowerCase();
  if (value.includes("spine") || value.includes("super")) return "spine";
  if (value.includes("leaf")) return "leaf";
  return "other";
}

function buildFlow(topology: TopologyData, roleFilter: string, statusFilter: string, search: string) {
  const needle = search.toLowerCase();
  const visible = topology.nodes.filter((node) => {
    if (roleFilter && layerFor(node.role) !== roleFilter) return false;
    if (statusFilter === "connected" && !node.connected) return false;
    if (statusFilter === "disconnected" && node.connected) return false;
    if (needle && !`${node.hostname} ${node.role} ${node.management_ip}`.toLowerCase().includes(needle)) return false;
    return true;
  });
  const visibleIds = new Set(visible.map((node) => node.id));
  const groups: Record<string, TopologyNode[]> = { spine: [], leaf: [], other: [] };
  visible.forEach((node) => groups[layerFor(node.role)].push(node));

  const nodes: Node[] = [];
  (["spine", "leaf", "other"] as const).forEach((layer, layerIndex) => {
    groups[layer].forEach((node, index) => {
      const count = groups[layer].length;
      nodes.push({
        id: node.id,
        position: { x: (index - (count - 1) / 2) * 240 + 500, y: layerIndex * 190 + 40 },
        data: {
          label: (
            <div className="w-44 text-left">
              <div className="flex items-center justify-between gap-2">
                <span className="truncate font-mono text-xs font-semibold text-slate-100">{node.hostname}</span>
                <span className={`h-2 w-2 shrink-0 rounded-full ${node.connected ? "bg-emerald-400" : "bg-rose-400"}`} />
              </div>
              <p className="mt-1 text-[10px] uppercase tracking-wider text-slate-400">{node.role || "unknown role"}</p>
              <p className="truncate text-[10px] text-slate-500">{node.management_ip || "no management IP"}</p>
            </div>
          ),
          device: node,
        },
        style: {
          borderRadius: 10,
          border: `1px solid ${node.connected ? "rgba(52,211,153,0.45)" : "rgba(251,113,133,0.45)"}`,
          background: layer === "spine" ? "rgba(34,211,238,0.10)" : layer === "leaf" ? "rgba(16,185,129,0.08)" : "rgba(148,163,184,0.08)",
          color: "#e2e8f0",
          padding: 10,
          width: 190,
        },
      });
    });
  });

  const edges: Edge[] = topology.edges
    .filter((edge) => visibleIds.has(edge.source) && visibleIds.has(edge.target))
    .map((edge) => ({
      id: edge.id,
      source: edge.source,
      target: edge.target,
      label: `${edge.type.toUpperCase()} · ${edge.status}`,
      data: { link: edge },
      animated: edge.type === "aggregate",
      style: {
        stroke: edge.type === "aggregate" ? "#a78bfa" : edge.status.toLowerCase().includes("down") ? "#fb7185" : "#22d3ee",
        strokeWidth: 1.6,
      },
      labelStyle: { fill: "#94a3b8", fontSize: 9 },
      labelBgStyle: { fill: "#0a1220", fillOpacity: 0.9 },
      markerEnd: { type: MarkerType.ArrowClosed, color: "#22d3ee" },
    }));

  return { nodes, edges };
}

export function Topology() {
  return (
    <BlueprintGuard>
      <TopologyInner />
    </BlueprintGuard>
  );
}

function TopologyInner() {
  const { selected } = useBlueprints();
  const [data, setData] = useState<TopologyData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [roleFilter, setRoleFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [nodeDetail, setNodeDetail] = useState<TopologyNode | null>(null);
  const [edgeDetail, setEdgeDetail] = useState<TopologyEdge | null>(null);

  const load = () => {
    if (!selected) return;
    setLoading(true);
    setError(null);
    networkApi.topology(selected.id)
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : "Unable to load topology."))
      .finally(() => setLoading(false));
  };

  useEffect(load, [selected?.id]);

  const flow = useMemo(
    () => (data ? buildFlow(data, roleFilter, statusFilter, search) : { nodes: [], edges: [] }),
    [data, roleFilter, statusFilter, search],
  );

  if (!selected) return null;

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Fabric visualization"
        title="Network Topology"
        subtitle={`Interactive device and link map for ${selected.label}. Click a device or link to inspect its properties.`}
        actions={<button type="button" className="btn-secondary" onClick={load}>Refresh</button>}
      />

      {error ? <ErrorBanner message={error} onRetry={load} /> : null}
      {loading ? <LoadingBlock label="Building topology from systems and links…" /> : null}

      {data && !loading ? (
        <>
          <WarningBanner messages={data.warnings} />
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="panel p-4"><p className="text-[11px] uppercase tracking-wider text-slate-500">Devices</p><p className="mt-1 text-xl font-semibold text-white">{data.summary.nodes}</p></div>
            <div className="panel p-4"><p className="text-[11px] uppercase tracking-wider text-slate-500">Links</p><p className="mt-1 text-xl font-semibold text-white">{data.summary.edges}</p></div>
            <div className="panel p-4"><p className="text-[11px] uppercase tracking-wider text-slate-500">P2P / Aggregate</p><p className="mt-1 text-xl font-semibold text-white">{data.summary.p2p_links} / {data.summary.aggregate_links}</p></div>
            <div className="panel p-4"><p className="text-[11px] uppercase tracking-wider text-slate-500">Connected</p><p className="mt-1 text-xl font-semibold text-emerald-200">{data.summary.connected}</p></div>
          </div>

          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex flex-wrap gap-2">
              <select className="input w-auto" value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)} aria-label="Filter role">
                <option value="">All roles</option>
                <option value="spine">Spine</option>
                <option value="leaf">Leaf</option>
                <option value="other">Other</option>
              </select>
              <select className="input w-auto" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} aria-label="Filter status">
                <option value="">All statuses</option>
                <option value="connected">Connected</option>
                <option value="disconnected">Disconnected</option>
              </select>
              <SearchInput value={search} onChange={setSearch} placeholder="Search devices…" className="w-full sm:w-64" />
            </div>
            <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-500">
              <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-cyan-400" /> Spine</span>
              <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-emerald-400" /> Leaf</span>
              <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-violet-400" /> Aggregate</span>
            </div>
          </div>

          {data.nodes.length === 0 ? (
            <EmptyState
              title="No topology data"
              message="No managed devices or links were returned for this blueprint. Verify systems are onboarded and links exist."
              icon={<NetworkIcon />}
            />
          ) : (
            <div className="panel h-[36rem] overflow-hidden p-0">
              <ReactFlow
                nodes={flow.nodes}
                edges={flow.edges}
                fitView
                minZoom={0.2}
                maxZoom={1.8}
                onNodeClick={(_, node) => {
                  const device = (node.data as { device?: TopologyNode }).device;
                  if (device) setNodeDetail(device);
                }}
                onEdgeClick={(_, edge) => {
                  const link = (edge.data as { link?: TopologyEdge } | undefined)?.link;
                  if (link) setEdgeDetail(link);
                }}
              >
                <Background color="#1a2d45" gap={24} />
                <Controls />
                <MiniMap nodeColor={() => "#22d3ee"} maskColor="rgba(6,11,20,0.75)" />
              </ReactFlow>
            </div>
          )}

          {data.unresolved.length ? (
            <div className="rounded-lg border border-amber-400/20 bg-amber-400/5 px-4 py-3 text-xs text-amber-100">
              <p className="font-semibold">Unresolved links</p>
              {data.unresolved.slice(0, 6).map((item, index) => (
                <p key={index}>• {item.link || "Unnamed link"}: {item.reason}</p>
              ))}
            </div>
          ) : null}
        </>
      ) : null}

      <DetailDrawer
        open={Boolean(nodeDetail)}
        title={nodeDetail?.hostname || "Device"}
        subtitle={nodeDetail?.management_ip || "No management IP"}
        onClose={() => setNodeDetail(null)}
      >
        {nodeDetail ? (
          <>
            <div className="flex flex-wrap gap-2">
              <StatusPill status={nodeDetail.status} connected={nodeDetail.connected} />
              <span className="badge border-white/10 bg-white/5 text-slate-300">{nodeDetail.role || "unknown role"}</span>
            </div>
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between gap-3"><dt className="text-slate-500">Hostname</dt><dd className="text-slate-200">{nodeDetail.hostname}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-slate-500">Management IP</dt><dd className="font-mono text-xs text-slate-200">{nodeDetail.management_ip || "—"}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-slate-500">Connected</dt><dd className="text-slate-200">{nodeDetail.connected ? "Yes" : "No"}</dd></div>
            </dl>
            {nodeDetail.device ? <JsonViewer value={nodeDetail.device.raw} /> : null}
          </>
        ) : null}
      </DetailDrawer>

      <DetailDrawer
        open={Boolean(edgeDetail)}
        title={edgeDetail?.label || "Link"}
        subtitle={edgeDetail ? `${edgeDetail.type.toUpperCase()} · ${edgeDetail.status}` : undefined}
        onClose={() => setEdgeDetail(null)}
      >
        {edgeDetail ? (
          <>
            <div className="space-y-2">
              {edgeDetail.endpoints.map((endpoint, index) => (
                <div key={index} className="rounded-lg border border-white/10 bg-noc-950/50 p-3 text-sm">
                  <p className="font-mono text-xs text-slate-200">{endpoint.hostname || endpoint.system_id || "unknown system"}</p>
                  <p className="mt-1 text-xs text-slate-500">{endpoint.ifname || "unknown interface"} · {endpoint.speed || "speed unknown"}</p>
                </div>
              ))}
            </div>
            <JsonViewer value={edgeDetail.raw} />
          </>
        ) : null}
      </DetailDrawer>
    </div>
  );
}
