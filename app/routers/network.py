"""Blueprint, dashboard, device, topology, anomaly, and deployment APIs."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.schemas_network import (
    BlueprintCreate,
    ConfirmRequest,
    DeployRequest,
    OnboardRequest,
    ProfileAssignRequest,
    ProfileImportRequest,
)
from app.security.deps import AuthContext, get_auth_context, require_csrf
from app.services.network_service import NetworkService

router = APIRouter(prefix="/api/network", tags=["network"])


def _service(db: DbSession, auth: AuthContext, request: Optional[Request]) -> NetworkService:
    return NetworkService(db, auth.user, request)


def _require_confirm(confirm: bool, action: str) -> None:
    if not confirm:
        raise HTTPException(status_code=400, detail=f"Explicit confirmation is required to {action}")


def _write_response(result) -> dict:
    return {"success": result.ok, "message": result.message, "data": result.data}


@router.get("/dashboard")
def dashboard(
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).dashboard()


@router.get("/blueprints")
def list_blueprints(
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).blueprints()


@router.post("/blueprints")
def create_blueprint(
    payload: BlueprintCreate,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _require_confirm(payload.confirm, "create a blueprint")
    if payload.kind == "datacenter" and not payload.template_id:
        raise HTTPException(status_code=400, detail="template_id is required for datacenter blueprints")
    result = _service(db, auth, request).create_blueprint(
        payload.kind, payload.blueprint_name, payload.template_id
    )
    return _write_response(result)


@router.get("/blueprints/{blueprint_id}")
def blueprint_detail(
    blueprint_id: str,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    service = _service(db, auth, request)
    listing = service.blueprints()
    if not listing["configured"]:
        raise HTTPException(
            status_code=503,
            detail=(listing["warnings"] or ["Apstra is not configured"])[0],
        )
    blueprint = next((item for item in listing["items"] if item["id"] == blueprint_id), None)
    if not blueprint:
        raise HTTPException(status_code=404, detail="Blueprint not found")
    devices = service.devices(blueprint_id)
    anomalies = service.anomalies(blueprint_id)
    return {
        "blueprint": blueprint,
        "counts": {
            "devices": len(devices["items"]),
            "connected": sum(1 for device in devices["items"] if device["connected"]),
            "anomalies": len(anomalies["items"]),
        },
        "devices": devices["items"][:8],
        "anomalies": anomalies["items"][:8],
        "deployment_history": service.deployment_history(blueprint_id, limit=8),
        "warnings": list(dict.fromkeys(devices["warnings"] + anomalies["warnings"])),
    }


@router.delete("/blueprints/{blueprint_id}")
def delete_blueprint(
    blueprint_id: str,
    payload: ConfirmRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _require_confirm(payload.confirm, "delete a blueprint")
    return _write_response(_service(db, auth, request).delete_blueprint(blueprint_id))


@router.get("/blueprints/{blueprint_id}/devices")
def list_devices(
    blueprint_id: str,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).devices(blueprint_id)


@router.post("/blueprints/{blueprint_id}/onboard")
def onboard_device(
    blueprint_id: str,
    payload: OnboardRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _require_confirm(payload.confirm, "onboard a device")
    return _write_response(
        _service(db, auth, request).onboard_device(blueprint_id, payload.model_dump())
    )


@router.get("/device-profiles")
def list_device_profiles(
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).device_profiles()


@router.post("/blueprints/{blueprint_id}/profiles/import")
def import_device_profile(
    blueprint_id: str,
    payload: ProfileImportRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _require_confirm(payload.confirm, "import a device profile")
    return _write_response(
        _service(db, auth, request).import_device_profile(
            blueprint_id, payload.device_profile_id
        )
    )


@router.post("/blueprints/{blueprint_id}/profiles/assign")
def assign_device_profile(
    blueprint_id: str,
    payload: ProfileAssignRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _require_confirm(payload.confirm, "assign a device profile")
    return _write_response(
        _service(db, auth, request).assign_device_profile(
            blueprint_id, payload.node_id, payload.device_profile_id
        )
    )


@router.get("/blueprints/{blueprint_id}/topology")
def topology(
    blueprint_id: str,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).topology(blueprint_id)


@router.get("/blueprints/{blueprint_id}/anomalies")
def anomalies(
    blueprint_id: str,
    request: Request,
    q: str = "",
    severity: Optional[str] = None,
    status: Optional[str] = None,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    data = _service(db, auth, request).anomalies(blueprint_id)
    items = data["items"]
    if q:
        needle = q.lower()
        items = [
            item
            for item in items
            if needle in " ".join(
                str(item.get(key) or "")
                for key in ("description", "device", "severity", "status")
            ).lower()
        ]
    if severity:
        items = [item for item in items if item["severity"] == severity.lower()]
    if status:
        items = [item for item in items if str(item["status"]).lower() == status.lower()]
    return {**data, "items": items}


@router.get("/blueprints/{blueprint_id}/deployments")
def deployments(
    blueprint_id: str,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return {
        "items": _service(db, auth, request).deployment_history(blueprint_id),
        "pending_changes_supported": False,
        "note": "The current MCP integration cannot enumerate pending changes or retrieve the staging version. Enter the staging version when deploying.",
    }


@router.post("/blueprints/{blueprint_id}/deploy")
def deploy(
    blueprint_id: str,
    payload: DeployRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _require_confirm(payload.confirm, "deploy blueprint changes")
    return _write_response(
        _service(db, auth, request).deploy(
            blueprint_id, payload.description, payload.staging_version
        )
    )
