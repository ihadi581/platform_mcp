"""Parse formatted MCP tool output and normalize it into workspace DTOs."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional


@dataclass
class MCPResult:
    ok: bool
    message: str = ""
    data: Any = None
    raw: str = ""
    error_type: Optional[str] = None
    meta: Dict[str, Any] = field(default_factory=dict)


def _parse_markdown_table(text: str) -> List[Dict[str, str]]:
    rows: List[List[str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip().strip("`") for cell in stripped.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", cell or "-") for cell in cells):
            continue
        rows.append(cells)
    if len(rows) < 2:
        return []
    headers = [header.lower().replace(" ", "_") for header in rows[0]]
    output = []
    for row in rows[1:]:
        if len(row) != len(headers):
            continue
        output.append(dict(zip(headers, row)))
    return output


def parse_mcp_output(raw: str) -> MCPResult:
    text = (raw or "").strip()
    if not text:
        return MCPResult(ok=True, raw=raw)

    if text.startswith("❌"):
        body = text[len("❌"):].strip()
        error_type, _, message = body.partition(":")
        return MCPResult(
            ok=False,
            message=message.strip() or body,
            error_type=error_type.strip() or "ERROR",
            raw=raw,
        )

    if text.startswith("ℹ️"):
        return MCPResult(ok=True, message=text[len("ℹ️"):].strip(), data=None, raw=raw)

    if text.startswith("✅"):
        body = text[len("✅"):].strip()
        if "\n\n" in body:
            message, payload = body.split("\n\n", 1)
        else:
            message, payload = body, ""
        message = message.strip()
        payload = payload.strip()
        if not payload:
            return MCPResult(ok=True, message=message, data=None, raw=raw)
        try:
            data = json.loads(payload)
            # get_bp returns a markdown table as a JSON-encoded string
            # (format_success JSON-dumps the table string). Decode that one
            # level further so callers receive structured rows.
            if isinstance(data, str) and data.lstrip().startswith("|"):
                data = _parse_markdown_table(data)
            return MCPResult(ok=True, message=message, data=data, raw=raw)
        except Exception:
            pass
        if payload.lstrip().startswith("|"):
            rows = _parse_markdown_table(payload)
            return MCPResult(ok=True, message=message, data=rows, raw=raw)
        return MCPResult(ok=True, message=message, data=payload, raw=raw)

    try:
        return MCPResult(ok=True, data=json.loads(text), raw=raw)
    except Exception:
        return MCPResult(ok=True, data=text, raw=raw)


def as_items(data: Any) -> List[Any]:
    if data is None:
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        items = data.get("items")
        if isinstance(items, list):
            return items
        nested = data.get("data")
        if isinstance(nested, list):
            return nested
        return [data]
    return []


def _text(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, dict):
        for key in ("label", "value", "name", "state", "status", "hostname"):
            if key in value and not isinstance(value[key], (dict, list)):
                return str(value[key])
    return None


def _first(raw: Dict[str, Any], keys: Iterable[str]) -> Optional[str]:
    for key in keys:
        if key in raw:
            value = _text(raw[key])
            if value:
                return value
    return None


def _nested_label(value: Any) -> Optional[str]:
    if isinstance(value, dict):
        return _text(value.get("label") or value.get("name") or value.get("id"))
    return _text(value)


def _tags(raw: Dict[str, Any]) -> List[str]:
    raw_tags = raw.get("tags")
    if isinstance(raw_tags, list):
        return [str(tag) for tag in raw_tags]
    if isinstance(raw_tags, str):
        return [raw_tags]
    return []


def _infer_role(raw: Dict[str, Any]) -> Optional[str]:
    for key in ("role", "system_type", "type"):
        value = _text(raw.get(key))
        if value:
            return value
    for tag in _tags(raw):
        lowered = tag.lower()
        for candidate in ("spine", "leaf", "border", "access", "super", "peer"):
            if candidate in lowered:
                return candidate
    return None


def is_connected(*values: Any) -> bool:
    healthy = {"connected", "managed", "online", "up", "full_control", "ok", "healthy", "active"}
    for value in values:
        text = _text(value)
        if not text:
            continue
        lowered = text.lower().replace(" ", "_")
        if lowered in healthy or any(marker in lowered for marker in ("connected", "managed", "healthy")):
            return True
    return False


def is_active_blueprint(status: Optional[str]) -> bool:
    return (status or "").strip().lower() in {"active", "deployed", "ready"}


def normalize_blueprint(raw: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": _text(raw.get("id")) or "",
        "label": _text(raw.get("label") or raw.get("name")) or "Unnamed blueprint",
        "status": _text(raw.get("status")) or "unknown",
        "raw": raw,
    }


def normalize_device(raw: Dict[str, Any]) -> Dict[str, Any]:
    status = _first(raw, ("status", "agent_status", "management_level", "state"))
    management_level = _first(raw, ("management_level", "management_status"))
    tags = _tags(raw)
    return {
        "id": _text(raw.get("id")) or _text(raw.get("system_id")) or "",
        "hostname": _first(raw, ("hostname", "label", "name", "display_name")) or "Unnamed device",
        "label": _first(raw, ("label", "display_name", "hostname")) or "",
        "management_ip": _first(
            raw,
            ("management_ip", "mgmt_ip", "management_address", "ip", "ip_address", "address"),
        ),
        "role": _infer_role(raw),
        "model": _nested_label(raw.get("device_profile")) or _first(raw, ("model", "platform", "device_model")),
        "status": status or "unknown",
        "agent_status": _first(raw, ("agent_status", "agent_state")),
        "management_level": management_level,
        "connected": is_connected(status, management_level, raw.get("agent_status")),
        "tags": tags,
        "raw": raw,
    }


def _endpoint(endpoint: Dict[str, Any]) -> Dict[str, Any]:
    system = endpoint.get("system") if isinstance(endpoint.get("system"), dict) else {}
    interface = endpoint.get("interface") if isinstance(endpoint.get("interface"), dict) else {}
    return {
        "system_id": _text(system.get("id")) or _text(endpoint.get("system_id")),
        "hostname": _first(system, ("hostname", "label", "name"))
        or _first(endpoint, ("hostname", "label")),
        "ifname": _first(interface, ("if_name", "name", "ifname"))
        or _first(endpoint, ("if_name", "ifname")),
        "speed": _nested_label(interface.get("speed")) or _text(endpoint.get("speed")),
        "raw": endpoint,
    }


def normalize_link(raw: Dict[str, Any], link_type: str) -> Dict[str, Any]:
    endpoints = raw.get("endpoints")
    if not isinstance(endpoints, list):
        endpoints = []
    normalized_endpoints = [_endpoint(ep) for ep in endpoints if isinstance(ep, dict)]
    return {
        "id": _text(raw.get("id")) or _text(raw.get("link_id")) or "",
        "label": _text(raw.get("label") or raw.get("name")) or f"{link_type} link",
        "type": link_type,
        "status": _first(raw, ("status", "operational_status", "state")) or "unknown",
        "endpoints": normalized_endpoints,
        "raw": raw,
    }


def normalize_anomaly(raw: Dict[str, Any]) -> Dict[str, Any]:
    device = raw.get("system") or raw.get("device")
    if isinstance(device, dict):
        device_name = _first(device, ("hostname", "label", "name"))
    else:
        device_name = _text(device) or _first(raw, ("hostname", "device_name"))
    return {
        "id": _text(raw.get("id")) or "",
        "severity": (_first(raw, ("severity", "importance", "level")) or "unknown").lower(),
        "device": device_name,
        "description": _first(raw, ("description", "message", "title", "type")) or "Anomaly",
        "status": _first(raw, ("status", "detection_status", "state")) or "unknown",
        "timestamp": _first(
            raw,
            ("timestamp", "detected_at", "last_modified_at", "created_at", "time"),
        ),
        "raw": raw,
    }


def normalize_resource(raw: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": _text(raw.get("id")) or "",
        "label": _first(raw, ("label", "display_name", "name", "group_name")) or "Unnamed resource",
        "status": _first(raw, ("status", "state")),
        "raw": raw,
    }


def normalize_template(raw: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "label": _first(raw, ("label", "name")) or "Unnamed template",
        "tags": _tags(raw),
        "raw": raw,
    }
