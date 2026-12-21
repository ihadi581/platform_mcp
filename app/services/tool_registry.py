"""Registry that exposes existing Apstra MCP tools to the authenticated web app."""

from __future__ import annotations

import inspect
from functools import lru_cache
from typing import Any, Dict, List, Literal, Union, get_args, get_origin

from app.security.rbac import (
    TOOL_POLICY,
    can_execute_tool,
    required_permission,
)

SENSITIVE_KEYS = ("password", "token", "secret", "api_key", "authorization")


TOOL_DESCRIPTIONS: Dict[str, str] = {
    "get_bp": "List all blueprints with IDs and status.",
    "create_datacenter_blueprint": "Create a datacenter blueprint from a template.",
    "create_freeform_blueprint": "Create a freeform blueprint.",
    "delete_blueprint": "Delete a blueprint.",
    "get_system_info": "Get systems and devices in a blueprint.",
    "freefrom_generic_system": "Get, create, or delete generic systems in a freeform blueprint.",
    "list_global_device_profiles": "List global device profiles.",
    "import_profile_to_bp": "Import a device profile into a blueprint.",
    "assign_profile_to_node": "Assign a device profile to a blueprint node.",
    "get_anomalies": "List blueprint anomalies.",
    "deploy": "Deploy staged changes to the network.",
    "onboard_device_system_agent": "Onboard a device system agent.",
    "p2p_link": "Create, get, or delete point-to-point links.",
    "aggregate_link": "Create, get, or delete aggregate/LAG links.",
    "resource_global_pool": "Get, create, or delete global resource pools.",
    "resource_group_allocation": "Create, get, or delete resource group allocations.",
    "resource_group": "Get, create, or delete resource groups.",
    "resource_generator": "Get, create, or delete resource generators.",
    "config_template": "List, create, upload, assign, or delete Junos config templates.",
    "ra_resources": "Get, create, assign, or delete resource allocations.",
}


def _sanitize_value(key: str, value: Any) -> Any:
    if any(marker in key.lower() for marker in SENSITIVE_KEYS):
        return "***"
    if isinstance(value, dict):
        return {k: _sanitize_value(k, v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize_value(key, item) for item in value]
    return value


def sanitize_args(args: Dict[str, Any]) -> Dict[str, Any]:
    return {key: _sanitize_value(key, value) for key, value in (args or {}).items()}


@lru_cache(maxsize=1)
def _tool_functions() -> Dict[str, Any]:
    import apstra_mcp

    functions: Dict[str, Any] = {}
    for name in TOOL_POLICY:
        fn = getattr(apstra_mcp, name, None)
        if fn is not None:
            functions[name] = fn
    return functions


def _schema_for_annotation(annotation: Any) -> Dict[str, Any]:
    if annotation is inspect.Parameter.empty or annotation is Any:
        return {}
    origin = get_origin(annotation)
    args = get_args(annotation)

    if origin is Literal:
        values = list(args)
        schema: Dict[str, Any] = {"enum": values}
        if all(isinstance(v, str) for v in values):
            schema["type"] = "string"
        elif all(isinstance(v, bool) for v in values):
            schema["type"] = "boolean"
        elif all(isinstance(v, int) for v in values):
            schema["type"] = "integer"
        return schema

    if origin is Union:
        non_none = [a for a in args if a is not type(None)]
        if len(non_none) == 1:
            schema = _schema_for_annotation(non_none[0])
            schema["nullable"] = True
            return schema
        return {"anyOf": [_schema_for_annotation(a) for a in non_none]}

    if origin in (list, List):
        item = _schema_for_annotation(args[0]) if args else {}
        return {"type": "array", "items": item}

    if origin in (dict, Dict):
        return {"type": "object"}

    if annotation is str:
        return {"type": "string"}
    if annotation is int:
        return {"type": "integer"}
    if annotation is float:
        return {"type": "number"}
    if annotation is bool:
        return {"type": "boolean"}
    if annotation is dict:
        return {"type": "object"}
    if annotation is list:
        return {"type": "array"}
    return {}


def build_schema(func: Any) -> Dict[str, Any]:
    signature = inspect.signature(func)
    properties: Dict[str, Any] = {}
    required: List[str] = []
    for name, param in signature.parameters.items():
        prop = _schema_for_annotation(param.annotation)
        if param.default is not inspect.Parameter.empty:
            if param.default is not None:
                prop.setdefault("default", param.default)
        else:
            required.append(name)
        properties[name] = prop
    return {"type": "object", "properties": properties, "required": required}


def _actions_for_schema(schema: Dict[str, Any]) -> List[str]:
    action = schema.get("properties", {}).get("action", {})
    return list(action.get("enum", []) or [])


def get_tool_specs(role) -> List[Dict[str, Any]]:
    functions = _tool_functions()
    specs: List[Dict[str, Any]] = []
    for name, policy in TOOL_POLICY.items():
        func = functions.get(name)
        schema = build_schema(func) if func else {"type": "object", "properties": {}}
        actions = _actions_for_schema(schema)
        category = str(policy.get("category", "write"))
        if actions:
            allowed_actions = [
                action for action in actions
                if can_execute_tool(role, name, action)
            ]
            allowed = bool(allowed_actions) or can_execute_tool(role, name, None)
        else:
            allowed_actions = []
            allowed = can_execute_tool(role, name, None)
        specs.append(
            {
                "name": name,
                "description": TOOL_DESCRIPTIONS.get(name, ""),
                "category": category,
                "required_permission": (required_permission(name, None) or "").value if required_permission(name, None) else None,
                "actions": actions,
                "allowed_actions": allowed_actions,
                "allowed": allowed,
                "schema": schema,
            }
        )
    return specs


def execute_tool(name: str, args: Dict[str, Any]) -> Any:
    functions = _tool_functions()
    func = functions.get(name)
    if func is None:
        raise KeyError(f"Unknown tool: {name}")
    result = func(**args)
    if inspect.isawaitable(result):
        import asyncio

        result = asyncio.get_event_loop().run_until_complete(result)
    return result



def validate_tool_args(name: str, args: Dict[str, Any]) -> None:
    functions = _tool_functions()
    func = functions.get(name)
    if func is None:
        raise KeyError(f"Unknown tool: {name}")
    signature = inspect.signature(func)
    allowed = set(signature.parameters)
    unknown = set(args) - allowed
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
    missing = [
        param_name
        for param_name, param in signature.parameters.items()
        if param.default is inspect.Parameter.empty and param_name not in args
    ]
    if missing:
        raise ValueError(f"Missing required argument(s): {', '.join(missing)}")
