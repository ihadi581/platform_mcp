"""Advanced MCP Tool Console API using the shared permission-checked gateway."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.schemas import ToolExecuteRequest
from app.security.deps import AuthContext, get_auth_context, require_csrf
from app.services.mcp_gateway import call_tool
from app.services.tool_registry import get_tool_specs

router = APIRouter(prefix="/api/tools", tags=["tools"])


@router.get("")
def list_tools(auth: AuthContext = Depends(get_auth_context)) -> dict:
    specs = get_tool_specs(auth.user.role)
    return {
        "tools": specs,
        "categories": ["read", "write", "deploy", "onboard"],
    }


@router.post("/{tool_name}")
def run_tool(
    tool_name: str,
    payload: ToolExecuteRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    args = payload.args or {}
    result = call_tool(db, auth.user, request, tool_name, args)
    return {
        "success": result.ok,
        "tool": tool_name,
        "action": args.get("action"),
        "result": result.raw,
        "message": result.message,
        "error": result.error_type,
    }
