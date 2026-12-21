"""Single gateway for permission-checked, audited MCP tool execution."""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from app.models import User
from app.security.rbac import Permission, can_execute_tool, required_permission, tool_category
from app.services.audit import log_event
from app.services.cache import apstra_cache
from app.services.mcp_result import MCPResult, parse_mcp_output
from app.services.tool_registry import execute_tool, sanitize_args, validate_tool_args


def _cache_key(tool: str, args: Dict[str, Any]) -> str:
    return json.dumps({"tool": tool, "args": args}, sort_keys=True, default=str)


def _is_read(tool: str, action: Optional[str]) -> bool:
    return required_permission(tool, action) == Permission.TOOLS_READ


def call_tool(
    db: DbSession,
    user: User,
    request: Optional[Request],
    tool: str,
    args: Dict[str, Any],
    *,
    use_cache: bool = True,
    raise_on_error: bool = False,
) -> MCPResult:
    args = args or {}
    action = args.get("action")
    if action is not None and not isinstance(action, str):
        raise HTTPException(status_code=400, detail="Invalid action value")

    if not can_execute_tool(user.role, tool, action):
        log_event(
            db,
            "tool_denied",
            user=user,
            request=request,
            details={"tool": tool, "action": action, "args": sanitize_args(args)},
        )
        raise HTTPException(status_code=403, detail="Insufficient permissions for this operation")

    try:
        validate_tool_args(tool, args)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown tool")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    read_only = _is_read(tool, action)
    cache_key = _cache_key(tool, args)
    if read_only and use_cache:
        cached = apstra_cache.get(cache_key)
        if cached is not None:
            return cached

    try:
        raw = execute_tool(tool, args)
    except Exception as exc:
        log_event(
            db,
            "tool_error",
            user=user,
            request=request,
            details={"tool": tool, "action": action, "error": type(exc).__name__},
        )
        raise HTTPException(status_code=502, detail=f"Tool execution failed: {type(exc).__name__}")

    result = parse_mcp_output(raw)

    if read_only and result.ok and use_cache:
        apstra_cache.set(cache_key, result)

    if not read_only:
        apstra_cache.clear()
        event = "deploy" if tool == "deploy" else "onboard" if tool == "onboard_device_system_agent" else "tool_execute"
        log_event(
            db,
            event,
            user=user,
            request=request,
            details={
                "tool": tool,
                "action": action,
                "args": sanitize_args(args),
                "success": result.ok,
            },
        )
    if raise_on_error and not result.ok:
        raise HTTPException(status_code=502, detail=result.message or "Apstra operation failed")

    return result


def call_read(db: DbSession, user: User, request: Optional[Request], tool: str, args: Dict[str, Any]) -> MCPResult:
    return call_tool(db, user, request, tool, args, raise_on_error=True)


def call_write(db: DbSession, user: User, request: Optional[Request], tool: str, args: Dict[str, Any]) -> MCPResult:
    return call_tool(db, user, request, tool, args, use_cache=False, raise_on_error=True)


def invalidate_cache() -> None:
    apstra_cache.clear()


def tool_mode(tool: str, action: Optional[str] = None) -> str:
    return tool_category(tool)
