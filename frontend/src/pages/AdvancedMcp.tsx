import { PageHeader } from "../components/ui";
import { ToolsIcon } from "../components/icons";
import { ToolConsole } from "./ToolConsole";

export function AdvancedMcp() {
  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Advanced diagnostics"
        title="MCP Tool Console"
        subtitle="Developer diagnostics and manual MCP execution. Day-to-day operations should use the dedicated workspace modules."
        actions={<span className="flex h-10 w-10 items-center justify-center rounded-lg border border-white/10 bg-white/5 text-slate-400"><ToolsIcon /></span>}
      />
      <div className="rounded-lg border border-amber-400/20 bg-amber-400/5 px-4 py-3 text-xs leading-relaxed text-amber-100">
        This console exposes raw MCP tools and responses. Permissions, CSRF, and audit logging are still enforced server-side. Prefer Blueprints, Topology, Devices, Configuration, Anomalies, and Deployment for normal workflows.
      </div>
      <ToolConsole />
    </div>
  );
}
