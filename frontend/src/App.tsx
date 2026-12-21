import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { PublicOnly, RequireAuth, RequireSetup } from "./auth/ProtectedRoute";
import { Layout } from "./components/Layout";
import { BlueprintProvider } from "./context/BlueprintContext";
import { AuditLog } from "./pages/AuditLog";
import { Assistant } from "./pages/Assistant";
import { AdvancedMcp } from "./pages/AdvancedMcp";
import { Anomalies } from "./pages/Anomalies";
import { BlueprintWorkspace, Blueprints } from "./pages/Blueprints";
import { Dashboard } from "./pages/Dashboard";
import { Deployment } from "./pages/Deployment";
import { Devices } from "./pages/Devices";
import { Forbidden } from "./pages/Forbidden";
import { Login } from "./pages/Login";
import { NotFound } from "./pages/NotFound";
import { Profile } from "./pages/Profile";
import { Settings } from "./pages/Settings";
import { Setup } from "./pages/Setup";
import { Topology } from "./pages/Topology";
import { UserManagement } from "./pages/UserManagement";
import { Roles } from "./pages/admin/Roles";
import { Sessions } from "./pages/admin/Sessions";
import { AggregateLinks } from "./pages/configuration/AggregateLinks";
import { Allocations } from "./pages/configuration/Allocations";
import { ConfigTemplates } from "./pages/configuration/ConfigTemplates";
import { Generators } from "./pages/configuration/Generators";
import { P2PLinks } from "./pages/configuration/P2PLinks";
import { ResourceGroups } from "./pages/configuration/ResourceGroups";
import { ResourcePools } from "./pages/configuration/ResourcePools";

function PermissionGate({ permission, children }: { permission: string; children: React.ReactNode }) {
  const { hasPermission } = useAuth();
  if (!hasPermission(permission)) return <Navigate to="/403" replace />;
  return <>{children}</>;
}

function ToolsGate({ children }: { children: React.ReactNode }) {
  return <PermissionGate permission="tools.read">{children}</PermissionGate>;
}

export function App() {
  return (
    <Routes>
      <Route element={<PublicOnly />}>
        <Route path="/login" element={<Login />} />
      </Route>

      <Route element={<RequireSetup />}>
        <Route path="/setup" element={<Setup />} />
      </Route>

      <Route element={<RequireAuth />}>
        <Route element={<BlueprintProvider><Layout /></BlueprintProvider>}>
          <Route index element={<Dashboard />} />

          <Route path="blueprints" element={<ToolsGate><Blueprints /></ToolsGate>} />
          <Route path="blueprints/:blueprintId" element={<ToolsGate><BlueprintWorkspace /></ToolsGate>} />
          <Route path="topology" element={<ToolsGate><Topology /></ToolsGate>} />
          <Route path="devices" element={<ToolsGate><Devices /></ToolsGate>} />
          <Route path="anomalies" element={<ToolsGate><Anomalies /></ToolsGate>} />
          <Route path="deployment" element={<ToolsGate><Deployment /></ToolsGate>} />

          <Route path="configuration/p2p-links" element={<ToolsGate><P2PLinks /></ToolsGate>} />
          <Route path="configuration/aggregate-links" element={<ToolsGate><AggregateLinks /></ToolsGate>} />
          <Route path="configuration/resource-pools" element={<ToolsGate><ResourcePools /></ToolsGate>} />
          <Route path="configuration/resource-groups" element={<ToolsGate><ResourceGroups /></ToolsGate>} />
          <Route path="configuration/allocations" element={<ToolsGate><Allocations /></ToolsGate>} />
          <Route path="configuration/generators" element={<ToolsGate><Generators /></ToolsGate>} />
          <Route path="configuration/templates" element={<ToolsGate><ConfigTemplates /></ToolsGate>} />

          <Route path="assistant" element={<ToolsGate><Assistant /></ToolsGate>} />
          <Route path="advanced/mcp" element={<ToolsGate><AdvancedMcp /></ToolsGate>} />

          <Route path="admin/users" element={<PermissionGate permission="users.read"><UserManagement /></PermissionGate>} />
          <Route path="admin/roles" element={<PermissionGate permission="users.read"><Roles /></PermissionGate>} />
          <Route path="admin/sessions" element={<PermissionGate permission="sessions.read"><Sessions /></PermissionGate>} />
          <Route path="admin/audit" element={<PermissionGate permission="audit.read"><AuditLog /></PermissionGate>} />
          <Route path="admin/settings" element={<PermissionGate permission="settings.read"><Settings /></PermissionGate>} />

          <Route path="profile" element={<Profile />} />
          <Route path="403" element={<Forbidden />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>

      <Route path="/tools" element={<Navigate to="/advanced/mcp" replace />} />
      <Route path="/users" element={<Navigate to="/admin/users" replace />} />
      <Route path="/audit" element={<Navigate to="/admin/audit" replace />} />
      <Route path="/settings" element={<Navigate to="/admin/settings" replace />} />
    </Routes>
  );
}
