"""Domain services that turn existing MCP tools into workspace data."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from app.models import AuditLog, User
from app.security.rbac import Permission, has_permission
from app.services.mcp_gateway import call_read, call_write
from app.services.settings_store import is_apstra_configured
from app.services.mcp_result import (
    MCPResult,
    as_items,
    is_active_blueprint,
    is_connected,
    normalize_anomaly,
    normalize_blueprint,
    normalize_device,
    normalize_link,
    normalize_resource,
    normalize_template,
)


class NetworkService:
    def __init__(self, db: DbSession, user: User, request: Optional[Request] = None):
        self.db = db
        self.user = user
        self.request = request

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _configured(self) -> bool:
        return is_apstra_configured(self.db)

    def _safe_read(self, tool: str, args: Dict[str, Any]) -> MCPResult:
        if not self._configured():
            return MCPResult(
                ok=False,
                message="Apstra connection is not configured",
                error_type="NOT_CONFIGURED",
            )
        try:
            return call_read(self.db, self.user, self.request, tool, args)
        except HTTPException as exc:
            return MCPResult(ok=False, message=str(exc.detail), error_type="API_ERROR")

    def _write(self, tool: str, args: Dict[str, Any]) -> MCPResult:
        if not self._configured():
            raise HTTPException(
                status_code=503,
                detail="Apstra connection is not configured. Configure it under Settings first.",
            )
        return call_write(self.db, self.user, self.request, tool, args)

    @staticmethod
    def _warn(result: MCPResult) -> Optional[str]:
        if result.ok:
            return None
        return result.message or result.error_type or "Apstra operation failed"

    # ------------------------------------------------------------------
    # Blueprints
    # ------------------------------------------------------------------
    def blueprints(self) -> Dict[str, Any]:
        result = self._safe_read("get_bp", {})
        items = [normalize_blueprint(item) for item in as_items(result.data)]
        return {
            "configured": result.ok,
            "items": items,
            "warnings": [self._warn(result)] if not result.ok else [],
            "message": result.message,
        }

    def create_blueprint(self, kind: str, name: str, template_id: Optional[str]) -> MCPResult:
        if kind == "datacenter":
            return self._write(
                "create_datacenter_blueprint",
                {"blueprint_name": name, "template_id": template_id or ""},
            )
        return self._write("create_freeform_blueprint", {"blueprint_name": name})

    def delete_blueprint(self, blueprint_id: str) -> MCPResult:
        return self._write("delete_blueprint", {"blueprint_id": blueprint_id})

    # ------------------------------------------------------------------
    # Devices
    # ------------------------------------------------------------------
    def devices(self, blueprint_id: str) -> Dict[str, Any]:
        warnings: List[str] = []
        merged: Dict[str, Dict[str, Any]] = {}

        primary = self._safe_read("get_system_info", {"blueprint_id": blueprint_id})
        if primary.ok:
            for raw in as_items(primary.data):
                if isinstance(raw, dict):
                    device = normalize_device(raw)
                    key = device["id"] or device["hostname"].lower()
                    merged[key] = device
        else:
            warning = self._warn(primary)
            if warning:
                warnings.append(warning)

        generic = self._safe_read(
            "freefrom_generic_system",
            {"action": "get", "blueprint_id": blueprint_id},
        )
        if generic.ok:
            for raw in as_items(generic.data):
                if isinstance(raw, dict):
                    device = normalize_device(raw)
                    key = device["id"] or device["hostname"].lower()
                    merged.setdefault(key, device)
        else:
            warning = self._warn(generic)
            if warning and (not primary.ok or not merged) and warning not in warnings:
                warnings.append(warning)

        items = sorted(merged.values(), key=lambda item: (item["hostname"] or "").lower())
        return {
            "items": items,
            "warnings": warnings,
            "message": f"{len(items)} devices",
        }

    def onboard_device(self, blueprint_id: str, payload: Dict[str, Any]) -> MCPResult:
        args = {
            "management_ip": payload["management_ip"],
            "username": payload["username"],
            "password": payload["password"],
            "agent_type": payload.get("agent_type", "offbox"),
            "platform": payload.get("platform", "junos"),
            "install": payload.get("install", "install"),
            "confirm": True,
        }
        return self._write("onboard_device_system_agent", args)

    # ------------------------------------------------------------------
    # Anomalies
    # ------------------------------------------------------------------
    def anomalies(self, blueprint_id: str) -> Dict[str, Any]:
        result = self._safe_read("get_anomalies", {"blueprint_id": blueprint_id})
        items = [
            normalize_anomaly(raw)
            for raw in as_items(result.data)
            if isinstance(raw, dict)
        ]
        return {
            "items": items,
            "warnings": [self._warn(result)] if not result.ok else [],
            "message": result.message,
        }

    # ------------------------------------------------------------------
    # Links / topology
    # ------------------------------------------------------------------
    def p2p_links(self, blueprint_id: str) -> Dict[str, Any]:
        result = self._safe_read(
            "p2p_link", {"action": "get", "blueprint_id": blueprint_id}
        )
        items = [
            normalize_link(raw, "p2p")
            for raw in as_items(result.data)
            if isinstance(raw, dict)
        ]
        return {
            "items": items,
            "warnings": [self._warn(result)] if not result.ok else [],
            "message": result.message,
        }

    def aggregate_links(self, blueprint_id: str) -> Dict[str, Any]:
        result = self._safe_read(
            "aggregate_link", {"action": "get", "blueprint_id": blueprint_id}
        )
        items = [
            normalize_link(raw, "aggregate")
            for raw in as_items(result.data)
            if isinstance(raw, dict)
        ]
        return {
            "items": items,
            "warnings": [self._warn(result)] if not result.ok else [],
            "message": result.message,
        }

    def topology(self, blueprint_id: str) -> Dict[str, Any]:
        devices_data = self.devices(blueprint_id)
        p2p_data = self.p2p_links(blueprint_id)
        aggregate_data = self.aggregate_links(blueprint_id)

        warnings = list(
            dict.fromkeys(
                devices_data["warnings"] + p2p_data["warnings"] + aggregate_data["warnings"]
            )
        )
        nodes: Dict[str, Dict[str, Any]] = {}
        for device in devices_data["items"]:
            node_id = device["id"] or device["hostname"]
            nodes[node_id] = {
                "id": node_id,
                "hostname": device["hostname"],
                "label": device["hostname"],
                "role": device["role"] or "other",
                "status": device["status"],
                "connected": device["connected"],
                "management_ip": device["management_ip"],
                "device": device,
            }

        edges: List[Dict[str, Any]] = []
        unresolved: List[Dict[str, Any]] = []

        for link in p2p_data["items"] + aggregate_data["items"]:
            endpoints = link.get("endpoints") or []
            if len(endpoints) < 2:
                unresolved.append({"link": link.get("label"), "reason": "Missing endpoints"})
                continue

            resolved = []
            for endpoint in endpoints[:2]:
                system_id = endpoint.get("system_id")
                hostname = endpoint.get("hostname")
                node_id = None
                if system_id and system_id in nodes:
                    node_id = system_id
                elif hostname:
                    match = next(
                        (
                            key
                            for key, node in nodes.items()
                            if (node.get("hostname") or "").lower() == hostname.lower()
                        ),
                        None,
                    )
                    node_id = match
                if not node_id and hostname:
                    node_id = f"host:{hostname.lower()}"
                    nodes[node_id] = {
                        "id": node_id,
                        "hostname": hostname,
                        "label": hostname,
                        "role": "unknown",
                        "status": "unknown",
                        "connected": False,
                        "management_ip": None,
                        "device": None,
                    }
                resolved.append(node_id)

            if resolved[0] and resolved[1]:
                edges.append(
                    {
                        "id": link["id"] or f"{link['type']}-{len(edges)}",
                        "source": resolved[0],
                        "target": resolved[1],
                        "label": link["label"],
                        "type": link["type"],
                        "status": link["status"],
                        "endpoints": endpoints,
                        "raw": link.get("raw"),
                    }
                )
            else:
                unresolved.append(
                    {"link": link.get("label"), "reason": "Unable to resolve endpoints"}
                )

        role_counts: Dict[str, int] = {}
        for node in nodes.values():
            role = (node.get("role") or "other").lower()
            role_counts[role] = role_counts.get(role, 0) + 1

        return {
            "nodes": list(nodes.values()),
            "edges": edges,
            "unresolved": unresolved,
            "warnings": warnings,
            "summary": {
                "nodes": len(nodes),
                "edges": len(edges),
                "p2p_links": len(p2p_data["items"]),
                "aggregate_links": len(aggregate_data["items"]),
                "roles": role_counts,
                "connected": sum(1 for node in nodes.values() if node.get("connected")),
            },
        }

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------
    def deployment_history(self, blueprint_id: str, limit: int = 25) -> List[Dict[str, Any]]:
        rows = (
            self.db.query(AuditLog)
            .filter(AuditLog.event.in_(["deploy", "tool_execute"]))
            .order_by(AuditLog.created_at.desc())
            .limit(400)
            .all()
        )
        history = []
        for row in rows:
            details = row.details or {}
            if details.get("tool") not in (None, "deploy"):
                continue
            args = details.get("args") or {}
            if args.get("blueprint_id") != blueprint_id:
                continue
            history.append(
                {
                    "id": row.id,
                    "created_at": row.created_at,
                    "username": row.username,
                    "description": args.get("description"),
                    "staging_version": args.get("staging_version"),
                    "success": details.get("success", row.event == "deploy"),
                }
            )
            if len(history) >= limit:
                break
        return history

    def dashboard(self) -> Dict[str, Any]:
        blueprints_data = self.blueprints()
        if not blueprints_data["configured"]:
            return {
                "configured": False,
                "warnings": blueprints_data["warnings"],
                "stats": {
                    "total_blueprints": 0,
                    "active_blueprints": 0,
                    "total_devices": 0,
                    "connected_devices": 0,
                    "device_health_percent": 0,
                    "anomalies": 0,
                    "critical_anomalies": 0,
                },
                "blueprints": [],
                "anomalies": [],
                "recent_activities": [],
                "deployment": None,
                "health": {},
            }

        rows: List[Dict[str, Any]] = []
        all_devices: List[Dict[str, Any]] = []
        all_anomalies: List[Dict[str, Any]] = []
        warnings = list(blueprints_data["warnings"])

        for blueprint in blueprints_data["items"]:
            devices_data = self.devices(blueprint["id"])
            anomalies_data = self.anomalies(blueprint["id"])
            warnings.extend(devices_data["warnings"])
            warnings.extend(anomalies_data["warnings"])
            all_devices.extend(devices_data["items"])
            all_anomalies.extend(anomalies_data["items"])
            rows.append(
                {
                    **blueprint,
                    "device_count": len(devices_data["items"]),
                    "connected_count": sum(
                        1 for device in devices_data["items"] if device["connected"]
                    ),
                    "anomaly_count": len(anomalies_data["items"]),
                }
            )

        total_devices = len(all_devices)
        connected = sum(1 for device in all_devices if device["connected"])
        health = int(round((connected / total_devices) * 100)) if total_devices else 0
        active = [row for row in rows if is_active_blueprint(row["status"])]
        critical = [
            anomaly
            for anomaly in all_anomalies
            if anomaly["severity"] in {"critical", "major", "high"}
        ]

        selected_for_deploy = active[0] if active else (rows[0] if rows else None)
        deployment = None
        if selected_for_deploy:
            deployment = {
                "blueprint_id": selected_for_deploy["id"],
                "label": selected_for_deploy["label"],
                "status": selected_for_deploy["status"],
                "history": self.deployment_history(selected_for_deploy["id"], limit=5),
            }

        recent_activities: List[Dict[str, Any]] = []
        if has_permission(self.user.role, Permission.AUDIT_READ):
            audit_rows = (
                self.db.query(AuditLog)
                .order_by(AuditLog.created_at.desc())
                .limit(8)
                .all()
            )
            recent_activities = [
                {
                    "id": row.id,
                    "created_at": row.created_at,
                    "event": row.event,
                    "username": row.username,
                    "details": row.details,
                }
                for row in audit_rows
            ]
        else:
            recent_activities = [
                {
                    "id": anomaly["id"],
                    "created_at": anomaly["timestamp"],
                    "event": "anomaly",
                    "username": None,
                    "details": {
                        "description": anomaly["description"],
                        "severity": anomaly["severity"],
                    },
                }
                for anomaly in all_anomalies[:8]
            ]

        return {
            "configured": True,
            "warnings": list(dict.fromkeys(warnings)),
            "stats": {
                "total_blueprints": len(rows),
                "active_blueprints": len(active),
                "total_devices": total_devices,
                "connected_devices": connected,
                "device_health_percent": health,
                "anomalies": len(all_anomalies),
                "critical_anomalies": len(critical),
            },
            "blueprints": rows,
            "anomalies": all_anomalies[:10],
            "recent_activities": recent_activities,
            "deployment": deployment,
            "health": {
                "connected": connected,
                "disconnected": max(0, total_devices - connected),
                "unknown": sum(
                    1
                    for device in all_devices
                    if (device.get("status") or "").lower() in {"unknown", ""}
                ),
            },
        }

    # ------------------------------------------------------------------
    # Deployment
    # ------------------------------------------------------------------
    def deploy(self, blueprint_id: str, description: str, staging_version: int) -> MCPResult:
        return self._write(
            "deploy",
            {
                "description": description,
                "staging_version": staging_version,
                "blueprint_id": blueprint_id,
            },
        )

    # ------------------------------------------------------------------
    # P2P / aggregate writes
    # ------------------------------------------------------------------
    def create_p2p(self, blueprint_id: str, payload: Dict[str, Any]) -> MCPResult:
        return self._write(
            "p2p_link",
            {
                "action": "create",
                "blueprint_id": blueprint_id,
                "hostname_a": payload["hostname_a"],
                "hostname_b": payload["hostname_b"],
                "ifname_a": payload["ifname_a"],
                "ifname_b": payload["ifname_b"],
                "speed": payload["speed"],
                "confirm": True,
            },
        )

    def delete_p2p(self, blueprint_id: str, payload: Dict[str, Any]) -> MCPResult:
        return self._write(
            "p2p_link",
            {
                "action": "delete",
                "blueprint_id": blueprint_id,
                "matched_link": payload.get("matched_link"),
                "hostname_a": payload.get("hostname_a"),
                "hostname_b": payload.get("hostname_b"),
                "ifname_a": payload.get("ifname_a"),
                "ifname_b": payload.get("ifname_b"),
                "confirm": True,
            },
        )

    def create_aggregate(self, blueprint_id: str, payload: Dict[str, Any]) -> MCPResult:
        return self._write(
            "aggregate_link",
            {
                "action": "create",
                "blueprint_id": blueprint_id,
                "hostname_a": payload["hostname_a"],
                "hostname_b": payload["hostname_b"],
                "member_link_ids": payload["member_link_ids"],
                "port_channel_id": payload.get("port_channel_id", 1),
                "lag_mode": payload.get("lag_mode", "lacp_active"),
                "confirm": True,
            },
        )

    def delete_aggregate(self, blueprint_id: str, aggregate_link_id: str) -> MCPResult:
        return self._write(
            "aggregate_link",
            {
                "action": "delete",
                "blueprint_id": blueprint_id,
                "aggregate_link_id": aggregate_link_id,
                "confirm": True,
            },
        )

    # ------------------------------------------------------------------
    # Resources
    # ------------------------------------------------------------------
    def resource_pools(self, pool_type: str) -> Dict[str, Any]:
        result = self._safe_read(
            "resource_global_pool", {"action": "get", "resource_type": pool_type}
        )
        items = [
            normalize_resource(raw) for raw in as_items(result.data) if isinstance(raw, dict)
        ]
        return {
            "items": items,
            "warnings": [self._warn(result)] if not result.ok else [],
            "message": result.message,
        }

    def create_resource_pool(self, pool_type: str, payload: Dict[str, Any]) -> MCPResult:
        args: Dict[str, Any] = {
            "action": "create",
            "resource_type": pool_type,
            "display_name": payload["display_name"],
        }
        if payload.get("ranges") is not None:
            args["ranges"] = payload["ranges"]
        if payload.get("subnets") is not None:
            args["subnets"] = payload["subnets"]
        if payload.get("tags") is not None:
            args["tags"] = payload["tags"]
        return self._write("resource_global_pool", args)

    def delete_resource_pool(self, pool_type: str) -> MCPResult:
        return self._write(
            "resource_global_pool", {"action": "delete", "resource_type": pool_type}
        )

    def resource_groups(self, blueprint_id: str) -> Dict[str, Any]:
        result = self._safe_read(
            "resource_group", {"action": "get", "blueprint_id": blueprint_id}
        )
        items = [
            normalize_resource(raw) for raw in as_items(result.data) if isinstance(raw, dict)
        ]
        return {
            "items": items,
            "warnings": [self._warn(result)] if not result.ok else [],
            "message": result.message,
        }

    def create_resource_group(self, blueprint_id: str, payload: Dict[str, Any]) -> MCPResult:
        return self._write(
            "resource_group",
            {
                "action": "create",
                "blueprint_id": blueprint_id,
                "label": payload["label"],
                "parent_label": payload.get("parent_label"),
                "data": payload.get("data"),
            },
        )

    def delete_resource_group(self, blueprint_id: str, payload: Dict[str, Any]) -> MCPResult:
        return self._write(
            "resource_group",
            {
                "action": "delete",
                "blueprint_id": blueprint_id,
                "label": payload.get("label"),
                "group_id": payload.get("group_id"),
            },
        )

    def resource_allocations(self, blueprint_id: str) -> Dict[str, Any]:
        result = self._safe_read(
            "resource_group_allocation", {"action": "get", "blueprint_id": blueprint_id}
        )
        items = [
            normalize_resource(raw) for raw in as_items(result.data) if isinstance(raw, dict)
        ]
        return {
            "items": items,
            "warnings": [self._warn(result)] if not result.ok else [],
            "message": result.message,
        }

    def create_resource_allocation(self, blueprint_id: str, payload: Dict[str, Any]) -> MCPResult:
        return self._write(
            "resource_group_allocation",
            {
                "action": "create",
                "blueprint_id": blueprint_id,
                "resource_type": payload["resource_type"],
                "manual_group_name": payload["manual_group_name"],
                "pool_ids": payload.get("pool_ids"),
            },
        )

    def delete_resource_allocation(self, blueprint_id: str, payload: Dict[str, Any]) -> MCPResult:
        return self._write(
            "resource_group_allocation",
            {
                "action": "delete",
                "blueprint_id": blueprint_id,
                "resource_type": payload["resource_type"],
                "manual_group_name": payload["manual_group_name"],
            },
        )

    def allocated_resources(
        self,
        blueprint_id: str,
        resource_type: str = "integer",
        group_id: str = "",
        label: str = "",
    ) -> Dict[str, Any]:
        result = self._safe_read(
            "ra_resources",
            {
                "action": "get",
                "blueprint_id": blueprint_id,
                "resource_type": resource_type,
                "group_id": group_id,
                "label": label,
            },
        )
        items = [
            normalize_resource(raw) for raw in as_items(result.data) if isinstance(raw, dict)
        ]
        return {
            "items": items,
            "warnings": [self._warn(result)] if not result.ok else [],
            "message": result.message,
        }

    def resource_generators(self, blueprint_id: str) -> Dict[str, Any]:
        result = self._safe_read(
            "resource_generator", {"action": "get", "blueprint_id": blueprint_id}
        )
        items = [
            normalize_resource(raw) for raw in as_items(result.data) if isinstance(raw, dict)
        ]
        return {
            "items": items,
            "warnings": [self._warn(result)] if not result.ok else [],
            "message": result.message,
        }

    def create_resource_generator(self, blueprint_id: str, payload: Dict[str, Any]) -> MCPResult:
        args: Dict[str, Any] = {
            "action": "create",
            "blueprint_id": blueprint_id,
            "group_label": payload.get("group_label"),
            "resource_type": payload.get("resource_type"),
            "label": payload.get("label"),
            "link_type": payload.get("link_type", "ethernet"),
        }
        for key in ("allocated_from", "prefix"):
            if payload.get(key) is not None:
                args[key] = payload[key]
        return self._write("resource_generator", args)

    def delete_resource_generator(self, blueprint_id: str, resource_id: str) -> MCPResult:
        return self._write(
            "resource_generator",
            {
                "action": "delete",
                "blueprint_id": blueprint_id,
                "resource_id": resource_id,
            },
        )

    # ------------------------------------------------------------------
    # Config templates
    # ------------------------------------------------------------------
    def config_templates(self, blueprint_id: str) -> Dict[str, Any]:
        result = self._safe_read(
            "config_template",
            {"action": "list", "blueprint_id": blueprint_id},
        )
        items = [
            normalize_template(raw) for raw in as_items(result.data) if isinstance(raw, dict)
        ]
        return {
            "items": items,
            "warnings": [self._warn(result)] if not result.ok else [],
            "message": result.message,
        }

    def get_config_template(self, blueprint_id: str, label: str) -> Dict[str, Any]:
        result = self._safe_read(
            "config_template",
            {"action": "get", "blueprint_id": blueprint_id, "label": label},
        )
        return {
            "template": result.data if result.ok else None,
            "warnings": [self._warn(result)] if not result.ok else [],
            "message": result.message,
        }

    def create_config_template(self, blueprint_id: str, payload: Dict[str, Any]) -> MCPResult:
        return self._write(
            "config_template",
            {
                "action": "create",
                "blueprint_id": blueprint_id,
                "label": payload["label"],
                "text": payload["text"],
                "tags": payload.get("tags"),
                "overwrite": bool(payload.get("overwrite", False)),
            },
        )

    def delete_config_template(self, blueprint_id: str, label: str) -> MCPResult:
        return self._write(
            "config_template",
            {"action": "delete", "blueprint_id": blueprint_id, "label": label},
        )

    def assign_config_template(self, blueprint_id: str, payload: Dict[str, Any]) -> MCPResult:
        assignments = payload.get("assignments")
        return self._write(
            "config_template",
            {
                "action": "assign",
                "blueprint_id": blueprint_id,
                "assignments": json.dumps(assignments or {}),
            },
        )

    # ------------------------------------------------------------------
    # Device profiles
    # ------------------------------------------------------------------
    def device_profiles(self) -> Dict[str, Any]:
        result = self._safe_read("list_global_device_profiles", {})
        items = [
            normalize_resource(raw) for raw in as_items(result.data) if isinstance(raw, dict)
        ]
        return {
            "items": items,
            "warnings": [self._warn(result)] if not result.ok else [],
            "message": result.message,
        }

    def import_device_profile(self, blueprint_id: str, device_profile_id: str) -> MCPResult:
        return self._write(
            "import_profile_to_bp",
            {"blueprint_id": blueprint_id, "device_profile_id": device_profile_id},
        )

    def assign_device_profile(self, blueprint_id: str, node_id: str, device_profile_id: str) -> MCPResult:
        return self._write(
            "assign_profile_to_node",
            {
                "blueprint_id": blueprint_id,
                "node_id": node_id,
                "device_profile_id": device_profile_id,
            },
        )
