import type { Role } from "../api/client";

export const ROLE_LABELS: Record<Role, string> = {
  SUPER_ADMIN: "Super Admin",
  ADMIN: "Admin",
  NETWORK_OPERATOR: "Network Operator",
  VIEWER: "Viewer",
};

const roleStyles: Record<Role, string> = {
  SUPER_ADMIN: "border-fuchsia-400/30 bg-fuchsia-400/10 text-fuchsia-200",
  ADMIN: "border-cyan-400/30 bg-cyan-400/10 text-cyan-200",
  NETWORK_OPERATOR: "border-emerald-400/30 bg-emerald-400/10 text-emerald-200",
  VIEWER: "border-slate-400/30 bg-slate-400/10 text-slate-300",
};

export function RoleBadge({ role }: { role: Role }) {
  return <span className={`badge ${roleStyles[role] ?? roleStyles.VIEWER}`}>{ROLE_LABELS[role] ?? role}</span>;
}

export function StatusBadge({ active }: { active: boolean }) {
  return (
    <span
      className={`badge ${
        active
          ? "border-emerald-400/30 bg-emerald-400/10 text-emerald-200"
          : "border-rose-400/30 bg-rose-400/10 text-rose-200"
      }`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${active ? "bg-emerald-300" : "bg-rose-300"}`} />
      {active ? "Active" : "Disabled"}
    </span>
  );
}

export function CategoryBadge({ category }: { category: string }) {
  const styles: Record<string, string> = {
    read: "border-sky-400/30 bg-sky-400/10 text-sky-200",
    write: "border-amber-400/30 bg-amber-400/10 text-amber-200",
    deploy: "border-fuchsia-400/30 bg-fuchsia-400/10 text-fuchsia-200",
    onboard: "border-emerald-400/30 bg-emerald-400/10 text-emerald-200",
  };
  return <span className={`badge ${styles[category] ?? styles.write}`}>{category}</span>;
}
