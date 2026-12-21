"""Read-only AI network assistant with deterministic fallback."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy.orm import Session as DbSession

from app.models import User
from app.services.network_service import NetworkService
from app.services.settings_store import get_ai_settings

SYSTEM_PROMPT = """You are the Apstra Network Workspace assistant.
You help network operators understand Apstra blueprints, devices, topology, anomalies,
resources, templates, and deployments. You are strictly read-only: never claim to have
changed, deployed, created, deleted, uploaded, or assigned anything. Never reveal
credentials, tokens, or secrets. Use only the provided application context and general
Apstra/networking knowledge. If the context is missing or the data is unavailable, say so
clearly. Keep answers concise, operational, and structured. Recommend using the dedicated
workspace workflows for any changes, with explicit confirmation and appropriate permissions.
"""


def _compact_devices(devices: List[Dict[str, Any]]) -> Dict[str, Any]:
    roles: Dict[str, int] = {}
    for device in devices:
        role = (device.get("role") or "unknown").lower()
        roles[role] = roles.get(role, 0) + 1
    return {
        "total": len(devices),
        "connected": sum(1 for device in devices if device.get("connected")),
        "roles": roles,
        "sample": [
            {
                "hostname": device.get("hostname"),
                "role": device.get("role"),
                "status": device.get("status"),
                "management_ip": device.get("management_ip"),
            }
            for device in devices[:12]
        ],
    }


def build_context(service: NetworkService, blueprint_id: Optional[str]) -> Dict[str, Any]:
    blueprint_data = service.blueprints()
    if not blueprint_data["configured"]:
        return {
            "configured": False,
            "warnings": blueprint_data["warnings"],
            "message": "Apstra connection is not configured or unavailable.",
        }

    blueprints = blueprint_data["items"]
    selected = None
    if blueprint_id:
        selected = next((item for item in blueprints if item["id"] == blueprint_id), None)
    if selected is None:
        selected = next(
            (item for item in blueprints if (item.get("status") or "").lower() == "active"),
            blueprints[0] if blueprints else None,
        )

    if not selected:
        return {
            "configured": True,
            "warnings": blueprint_data["warnings"],
            "message": "No blueprints exist yet.",
            "blueprints": [],
        }

    devices = service.devices(selected["id"])["items"]
    anomalies = service.anomalies(selected["id"])["items"]
    p2p = service.p2p_links(selected["id"])["items"]
    aggregate = service.aggregate_links(selected["id"])["items"]
    deployments = service.deployment_history(selected["id"], limit=5)

    context = {
        "configured": True,
        "blueprint": {
            "id": selected["id"],
            "label": selected["label"],
            "status": selected["status"],
        },
        "blueprint_count": len(blueprints),
        "devices": _compact_devices(devices),
        "anomalies": {
            "total": len(anomalies),
            "critical": sum(
                1 for anomaly in anomalies
                if anomaly.get("severity") in {"critical", "major", "high"}
            ),
            "sample": [
                {
                    "severity": anomaly.get("severity"),
                    "device": anomaly.get("device"),
                    "description": anomaly.get("description"),
                    "status": anomaly.get("status"),
                }
                for anomaly in anomalies[:10]
            ],
        },
        "links": {
            "p2p": len(p2p),
            "aggregate": len(aggregate),
            "sample": [
                {
                    "label": link.get("label"),
                    "type": link.get("type"),
                    "status": link.get("status"),
                }
                for link in (p2p + aggregate)[:10]
            ],
        },
        "deployments": [
            {
                "created_at": str(item.get("created_at")),
                "username": item.get("username"),
                "description": item.get("description"),
                "staging_version": item.get("staging_version"),
                "success": item.get("success"),
            }
            for item in deployments
        ],
    }
    return context


def fallback_reply(context: Dict[str, Any], question: str) -> str:
    if not context.get("configured"):
        return (
            "I cannot inspect live Apstra data yet because the Apstra connection is not "
            "configured or is unavailable.\n\n"
            "A Super Admin can configure it under Administration → Settings → Apstra "
            "Connection. Once configured, ask me about blueprints, devices, anomalies, "
            "links, or deployments."
        )

    blueprint = context.get("blueprint")
    if not blueprint:
        return (
            "No blueprint is available yet. Create a blueprint in Blueprint Management, "
            "then select it as the active blueprint and ask again."
        )

    devices = context.get("devices", {})
    anomalies = context.get("anomalies", {})
    links = context.get("links", {})
    deployments = context.get("deployments", [])
    total_devices = devices.get("total", 0)
    connected = devices.get("connected", 0)
    health = round((connected / total_devices) * 100) if total_devices else 0

    lines = [
        f"Blueprint: {blueprint['label']} ({blueprint['status']})",
        f"Devices: {total_devices} total, {connected} connected ({health}% health indicator)",
        f"Anomalies: {anomalies.get('total', 0)} total, {anomalies.get('critical', 0)} high/critical",
        f"Links: {links.get('p2p', 0)} P2P, {links.get('aggregate', 0)} aggregate",
    ]

    sample_anomalies = anomalies.get("sample") or []
    if sample_anomalies:
        lines.append("")
        lines.append("Top anomalies:")
        for anomaly in sample_anomalies[:5]:
            lines.append(
                f"- [{anomaly.get('severity')}] {anomaly.get('device') or 'Unknown device'}: "
                f"{anomaly.get('description')}"
            )

    if deployments:
        lines.append("")
        lines.append("Recent deployments:")
        for item in deployments[:3]:
            outcome = "success" if item.get("success") else "recorded"
            lines.append(
                f"- {item.get('created_at')} by {item.get('username') or 'unknown'}: "
                f"{item.get('description') or 'deployment'} ({outcome})"
            )

    lines.append("")
    lines.append(
        "AI provider is not configured, so this is a deterministic summary from live "
        "workspace data. Configure an AI provider under Settings for conversational analysis."
    )
    return "\n".join(lines)


def chat(
    db: DbSession,
    user: User,
    service: NetworkService,
    messages: List[Dict[str, str]],
    blueprint_id: Optional[str],
) -> Dict[str, Any]:
    context = build_context(service, blueprint_id)
    question = next(
        (message["content"] for message in reversed(messages) if message["role"] == "user"),
        "",
    )
    settings = get_ai_settings(db)
    base_url = (settings.get("base_url") or "").rstrip("/")
    model = settings.get("model") or ""
    api_key = settings.get("api_key") or ""

    if not base_url or not model:
        return {
            "mode": "fallback",
            "reply": fallback_reply(context, question),
            "context": {
                "blueprint": context.get("blueprint"),
                "configured": context.get("configured"),
            },
            "warning": "AI provider is not configured.",
        }

    system_content = (
        SYSTEM_PROMPT
        + "\n\nApplication context (read-only, authoritative for this turn):\n"
        + json.dumps(context, indent=2, default=str)[:20000]
    )
    payload_messages = [{"role": "system", "content": system_content}]
    payload_messages.extend(
        {"role": message["role"], "content": message["content"]}
        for message in messages[-12:]
    )
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    try:
        response = httpx.post(
            f"{base_url}/chat/completions",
            headers=headers,
            json={
                "model": model,
                "messages": payload_messages,
                "temperature": 0.2,
                "max_tokens": 1200,
            },
            timeout=60.0,
        )
        response.raise_for_status()
        data = response.json()
        reply = data["choices"][0]["message"]["content"]
        return {
            "mode": "ai",
            "reply": reply,
            "context": {
                "blueprint": context.get("blueprint"),
                "configured": context.get("configured"),
            },
            "warning": None,
        }
    except Exception as exc:
        return {
            "mode": "fallback",
            "reply": fallback_reply(context, question),
            "context": {
                "blueprint": context.get("blueprint"),
                "configured": context.get("configured"),
            },
            "warning": f"AI provider request failed ({type(exc).__name__}); showing live data summary.",
        }
