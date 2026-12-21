import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useBlueprints } from "../context/BlueprintContext";
import { RoleBadge } from "./Badges";
import {
  AnomalyIcon,
  AssistantIcon,
  AuditIcon,
  BlueprintIcon,
  CloseIcon,
  DashboardIcon,
  DeployIcon,
  DevicesIcon,
  KeyIcon,
  LinkIcon,
  LogoutIcon,
  MenuIcon,
  NetworkIcon,
  ResourceIcon,
  RoleIcon,
  SessionIcon,
  SettingsIcon,
  TemplateIcon,
  ToolsIcon,
  TopologyIcon,
  UsersIcon,
} from "./icons";

interface NavItem {
  to: string;
  label: string;
  icon: (props: { className?: string }) => JSX.Element;
  permission?: string;
}

interface NavGroup {
  label: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    label: "Operations",
    items: [
      { to: "/", label: "Dashboard", icon: DashboardIcon },
      { to: "/blueprints", label: "Blueprints", icon: BlueprintIcon, permission: "tools.read" },
      { to: "/topology", label: "Topology", icon: TopologyIcon, permission: "tools.read" },
      { to: "/devices", label: "Devices", icon: DevicesIcon, permission: "tools.read" },
      { to: "/anomalies", label: "Anomalies", icon: AnomalyIcon, permission: "tools.read" },
      { to: "/deployment", label: "Deployment", icon: DeployIcon, permission: "tools.read" },
    ],
  },
  {
    label: "Configuration",
    items: [
      { to: "/configuration/p2p-links", label: "P2P Links", icon: LinkIcon, permission: "tools.read" },
      { to: "/configuration/aggregate-links", label: "Aggregate Links", icon: LinkIcon, permission: "tools.read" },
      { to: "/configuration/resource-pools", label: "Resource Pools", icon: ResourceIcon, permission: "tools.read" },
      { to: "/configuration/resource-groups", label: "Resource Groups", icon: ResourceIcon, permission: "tools.read" },
      { to: "/configuration/allocations", label: "Allocations", icon: ResourceIcon, permission: "tools.read" },
      { to: "/configuration/generators", label: "Generators", icon: ResourceIcon, permission: "tools.read" },
      { to: "/configuration/templates", label: "Config Templates", icon: TemplateIcon, permission: "tools.read" },
    ],
  },
  {
    label: "Workspace",
    items: [{ to: "/assistant", label: "AI Network Assistant", icon: AssistantIcon, permission: "tools.read" }],
  },
  {
    label: "Advanced",
    items: [{ to: "/advanced/mcp", label: "MCP Tool Console", icon: ToolsIcon, permission: "tools.read" }],
  },
  {
    label: "Administration",
    items: [
      { to: "/admin/users", label: "User Management", icon: UsersIcon, permission: "users.read" },
      { to: "/admin/roles", label: "Role Management", icon: RoleIcon, permission: "users.read" },
      { to: "/admin/sessions", label: "Session Management", icon: SessionIcon, permission: "sessions.read" },
      { to: "/admin/audit", label: "Audit Log", icon: AuditIcon, permission: "audit.read" },
      { to: "/admin/settings", label: "Settings", icon: SettingsIcon, permission: "settings.read" },
    ],
  },
];

function initials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");
}

function pageTitle(pathname: string) {
  if (pathname.startsWith("/blueprints/")) return "Blueprint Workspace";
  const match = NAV_GROUPS.flatMap((group) => group.items).find(
    (item) => item.to !== "/" && pathname.startsWith(item.to),
  );
  if (match) return match.label;
  if (pathname.startsWith("/profile")) return "Profile";
  return "Network Operations";
}

export function Layout() {
  const { user, logout, hasPermission } = useAuth();
  const { blueprints, selected, selectBlueprint, loading: blueprintsLoading, configured } = useBlueprints();
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setSidebarOpen(false);
    setMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    const onOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onOutside);
    return () => document.removeEventListener("mousedown", onOutside);
  }, []);

  if (!user) return null;

  const onLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const groups = NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => !item.permission || hasPermission(item.permission)),
  })).filter((group) => group.items.length > 0);

  return (
    <div className="flex min-h-screen bg-noc-950 text-slate-100">
      {sidebarOpen ? (
        <div className="fixed inset-0 z-30 bg-black/60 backdrop-blur-sm lg:hidden" onClick={() => setSidebarOpen(false)} />
      ) : null}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 transform flex-col border-r border-white/10 bg-noc-900/95 backdrop-blur transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-white/10 px-5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-accent/30 bg-accent/10 text-accent">
              <NetworkIcon className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-semibold leading-tight text-white">Apstra</p>
              <p className="text-[11px] uppercase tracking-[0.18em] text-slate-400">Network Workspace</p>
            </div>
          </div>
          <button className="rounded-lg p-1.5 text-slate-400 hover:bg-white/5 lg:hidden" onClick={() => setSidebarOpen(false)} aria-label="Close navigation">
            <CloseIcon />
          </button>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4" aria-label="Main navigation">
          {groups.map((group) => (
            <div key={group.label}>
              <p className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-600">
                {group.label}
              </p>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === "/"}
                      className={({ isActive }) =>
                        `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                          isActive
                            ? "border border-accent/20 bg-accent/10 text-accent-soft"
                            : "border border-transparent text-slate-300 hover:bg-white/5 hover:text-white"
                        }`
                      }
                    >
                      <Icon className="h-[17px] w-[17px]" />
                      {item.label}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-white/10 px-5 py-4">
          <div className="rounded-lg border border-white/10 bg-noc-950/60 p-3">
            <p className="text-[11px] uppercase tracking-wider text-slate-500">Signed in as</p>
            <p className="mt-1 truncate text-sm font-medium text-slate-200">{user.full_name}</p>
            <div className="mt-2">
              <RoleBadge role={user.role} />
            </div>
          </div>
          <p className="mt-3 text-[10px] text-slate-600">Apstra Network Workspace v2.0 · RBAC enforced</p>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex min-h-16 flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-noc-950/85 px-4 py-2.5 backdrop-blur sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              className="rounded-lg p-2 text-slate-300 hover:bg-white/5 lg:hidden"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <MenuIcon />
            </button>
            <div className="min-w-0">
              <h1 className="truncate text-base font-semibold text-white">{pageTitle(location.pathname)}</h1>
              <p className="hidden text-xs text-slate-500 sm:block">Centralized Apstra operations workspace</p>
              <p className="truncate text-[10px] text-accent-soft md:hidden">
                {selected ? `Blueprint: ${selected.label}` : "No active blueprint"}
              </p>
            </div>
          </div>

          <div className="flex min-w-0 items-center gap-2 sm:gap-3">
            <div className="hidden min-w-0 items-center gap-2 rounded-lg border border-white/10 bg-noc-900/70 px-2.5 py-1.5 md:flex">
              <BlueprintIcon className="h-4 w-4 shrink-0 text-accent/80" />
              {blueprintsLoading ? (
                <span className="text-xs text-slate-500">Loading blueprints…</span>
              ) : !configured ? (
                <span className="text-xs text-rose-300">Apstra not configured</span>
              ) : blueprints.length ? (
                <select
                  value={selected?.id ?? ""}
                  onChange={(event) => selectBlueprint(event.target.value)}
                  className="max-w-[13rem] bg-transparent text-xs font-medium text-slate-200 outline-none"
                  aria-label="Active blueprint"
                >
                  {blueprints.map((blueprint) => (
                    <option key={blueprint.id} value={blueprint.id} className="bg-noc-900">
                      {blueprint.label} · {blueprint.status}
                    </option>
                  ))}
                </select>
              ) : (
                <button type="button" onClick={() => navigate("/blueprints")} className="text-xs text-accent-soft">
                  Create first blueprint
                </button>
              )}
            </div>

            <div className="relative" ref={menuRef}>
              <button
                type="button"
                onClick={() => setMenuOpen((value) => !value)}
                className="flex items-center gap-3 rounded-full border border-white/10 bg-noc-900/80 py-1.5 pl-1.5 pr-3 transition hover:border-accent/30 hover:bg-white/5"
                aria-haspopup="menu"
                aria-expanded={menuOpen}
              >
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-accent/15 text-xs font-bold text-accent-soft">
                  {initials(user.full_name) || "AU"}
                </span>
                <span className="hidden text-left sm:block">
                  <span className="block max-w-[12rem] truncate text-sm font-medium text-slate-100">{user.full_name}</span>
                  <span className="block text-[10px] uppercase tracking-wider text-slate-500">{user.role.replace(/_/g, " ")}</span>
                </span>
              </button>

              {menuOpen ? (
                <div className="absolute right-0 mt-2 w-64 overflow-hidden rounded-xl border border-white/10 bg-noc-900 shadow-2xl" role="menu">
                  <div className="border-b border-white/10 px-4 py-3">
                    <p className="truncate text-sm font-medium text-white">{user.full_name}</p>
                    <p className="truncate text-xs text-slate-400">{user.email}</p>
                    <div className="mt-2">
                      <RoleBadge role={user.role} />
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => navigate("/profile")}
                    className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-sm text-slate-200 hover:bg-white/5"
                    role="menuitem"
                  >
                    <KeyIcon className="h-4 w-4" /> Change password
                  </button>
                  <button
                    type="button"
                    onClick={onLogout}
                    className="flex w-full items-center gap-3 border-t border-white/10 px-4 py-2.5 text-left text-sm text-rose-200 hover:bg-rose-500/10"
                    role="menuitem"
                  >
                    <LogoutIcon className="h-4 w-4" /> Logout
                  </button>
                </div>
              ) : null}
            </div>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto w-full max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
