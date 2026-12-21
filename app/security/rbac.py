"""Role-based access control definitions and MCP tool permission policy."""

from __future__ import annotations

from enum import Enum
from typing import Dict, Optional, Set, Tuple


class Role(str, Enum):
    SUPER_ADMIN = "SUPER_ADMIN"
    ADMIN = "ADMIN"
    NETWORK_OPERATOR = "NETWORK_OPERATOR"
    VIEWER = "VIEWER"


ROLE_LABELS = {
    Role.SUPER_ADMIN: "Super Admin",
    Role.ADMIN: "Admin",
    Role.NETWORK_OPERATOR: "Network Operator",
    Role.VIEWER: "Viewer",
}

# Role rank is used for privilege-escalation guards (higher manages lower).
ROLE_RANK = {
    Role.VIEWER: 10,
    Role.NETWORK_OPERATOR: 20,
    Role.ADMIN: 30,
    Role.SUPER_ADMIN: 40,
}


class Permission(str, Enum):
    TOOLS_READ = "tools.read"
    TOOLS_WRITE = "tools.write"
    TOOLS_DEPLOY = "tools.deploy"
    TOOLS_ONBOARD = "tools.onboard"
    USERS_READ = "users.read"
    USERS_WRITE = "users.write"
    USERS_DELETE = "users.delete"
    SETTINGS_READ = "settings.read"
    SETTINGS_WRITE = "settings.write"
    AUDIT_READ = "audit.read"
    SESSIONS_READ = "sessions.read"
    SESSIONS_REVOKE = "sessions.revoke"


ROLE_PERMISSIONS: Dict[Role, Set[Permission]] = {
    Role.SUPER_ADMIN: set(Permission),
    Role.ADMIN: {
        Permission.TOOLS_READ,
        Permission.TOOLS_WRITE,
        Permission.TOOLS_ONBOARD,
        Permission.USERS_READ,
        Permission.USERS_WRITE,
        Permission.USERS_DELETE,
        Permission.SETTINGS_READ,
        Permission.AUDIT_READ,
        Permission.SESSIONS_READ,
        Permission.SESSIONS_REVOKE,
    },
    Role.NETWORK_OPERATOR: {
        Permission.TOOLS_READ,
        Permission.TOOLS_WRITE,
    },
    Role.VIEWER: {
        Permission.TOOLS_READ,
    },
}


def as_role(value) -> Role:
    if isinstance(value, Role):
        return value
    return Role(str(value))


def has_permission(role, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS.get(as_role(role), set())


def role_rank(role) -> int:
    return ROLE_RANK.get(as_role(role), 0)


def can_manage_role(actor_role, target_role) -> bool:
    """SUPER_ADMIN manages everyone; ADMIN manages only below itself."""
    actor = as_role(actor_role)
    target = as_role(target_role)
    if actor == Role.SUPER_ADMIN:
        return True
    if actor == Role.ADMIN:
        return target != Role.SUPER_ADMIN
    return False


# ---------------------------------------------------------------------------
# MCP tool policy
# ---------------------------------------------------------------------------

# Each tool maps to a default permission and optional per-action overrides.
# Actions that mutate state require tools.write; deploy/onboard are distinct.
TOOL_POLICY: Dict[str, Dict[str, object]] = {
    "get_bp": {"category": "read", "permission": Permission.TOOLS_READ},
    "create_datacenter_blueprint": {"category": "write", "permission": Permission.TOOLS_WRITE},
    "create_freeform_blueprint": {"category": "write", "permission": Permission.TOOLS_WRITE},
    "delete_blueprint": {"category": "write", "permission": Permission.TOOLS_WRITE},
    "get_system_info": {"category": "read", "permission": Permission.TOOLS_READ},
    "freefrom_generic_system": {
        "category": "write",
        "permission": Permission.TOOLS_WRITE,
        "actions": {"get": Permission.TOOLS_READ},
    },
    "list_global_device_profiles": {"category": "read", "permission": Permission.TOOLS_READ},
    "import_profile_to_bp": {"category": "write", "permission": Permission.TOOLS_WRITE},
    "assign_profile_to_node": {"category": "write", "permission": Permission.TOOLS_WRITE},
    "get_anomalies": {"category": "read", "permission": Permission.TOOLS_READ},
    "deploy": {"category": "deploy", "permission": Permission.TOOLS_DEPLOY},
    "onboard_device_system_agent": {"category": "onboard", "permission": Permission.TOOLS_ONBOARD},
    "p2p_link": {
        "category": "write",
        "permission": Permission.TOOLS_WRITE,
        "actions": {"get": Permission.TOOLS_READ},
    },
    "aggregate_link": {
        "category": "write",
        "permission": Permission.TOOLS_WRITE,
        "actions": {"get": Permission.TOOLS_READ},
    },
    "resource_global_pool": {
        "category": "write",
        "permission": Permission.TOOLS_WRITE,
        "actions": {"get": Permission.TOOLS_READ},
    },
    "resource_group_allocation": {
        "category": "write",
        "permission": Permission.TOOLS_WRITE,
        "actions": {"get": Permission.TOOLS_READ},
    },
    "resource_group": {
        "category": "write",
        "permission": Permission.TOOLS_WRITE,
        "actions": {"get": Permission.TOOLS_READ},
    },
    "resource_generator": {
        "category": "write",
        "permission": Permission.TOOLS_WRITE,
        "actions": {"get": Permission.TOOLS_READ},
    },
    "config_template": {
        "category": "write",
        "permission": Permission.TOOLS_WRITE,
        "actions": {
            "list": Permission.TOOLS_READ,
            "get": Permission.TOOLS_READ,
        },
    },
    "ra_resources": {
        "category": "write",
        "permission": Permission.TOOLS_WRITE,
        "actions": {"get": Permission.TOOLS_READ},
    },
}

# Network Operator may perform only these state-changing operations.
OPERATOR_WRITE_ALLOWLIST: Set[Tuple[str, Optional[str]]] = {
    ("p2p_link", "create"),
    ("p2p_link", "delete"),
    ("aggregate_link", "create"),
    ("aggregate_link", "delete"),
    ("config_template", "create"),
    ("config_template", "upload"),
    ("config_template", "upload_bulk"),
    ("config_template", "assign"),
    ("resource_global_pool", "create"),
    ("resource_group", "create"),
    ("resource_group_allocation", "create"),
    ("resource_generator", "create"),
    ("ra_resources", "create"),
    ("freefrom_generic_system", "create"),
}


def required_permission(tool_name: str, action: Optional[str]) -> Optional[Permission]:
    policy = TOOL_POLICY.get(tool_name)
    if not policy:
        return None
    actions = policy.get("actions") or {}
    if action and action in actions:
        return actions[action]
    return policy.get("permission")


def can_execute_tool(role, tool_name: str, action: Optional[str]) -> bool:
    role = as_role(role)
    if tool_name not in TOOL_POLICY:
        return False

    permission = required_permission(tool_name, action)
    if permission is None or not has_permission(role, permission):
        return False

    if role == Role.NETWORK_OPERATOR and permission == Permission.TOOLS_WRITE:
        return (tool_name, action) in OPERATOR_WRITE_ALLOWLIST

    return True


def tool_category(tool_name: str) -> str:
    return str(TOOL_POLICY.get(tool_name, {}).get("category", "write"))
