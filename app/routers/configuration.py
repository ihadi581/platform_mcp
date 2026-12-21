"""Dedicated network-configuration workflows built on existing MCP tools."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.schemas_network import (
    AggregateCreate,
    AggregateDelete,
    AllocationCreate,
    AllocationDelete,
    ConfigTemplateAssign,
    ConfigTemplateCreate,
    ConfirmRequest,
    GeneratorCreate,
    GeneratorDelete,
    P2PCreate,
    P2PDelete,
    ResourceGroupCreate,
    ResourceGroupDelete,
    ResourcePoolCreate,
)
from app.security.deps import AuthContext, get_auth_context, require_csrf
from app.services.network_service import NetworkService

router = APIRouter(prefix="/api/configuration", tags=["configuration"])

POOL_TYPES = {"asn-pools", "ip-pools", "integer-pools"}


def _service(db: DbSession, auth: AuthContext, request: Optional[Request]) -> NetworkService:
    return NetworkService(db, auth.user, request)


def _confirm(value: bool, action: str) -> None:
    if not value:
        raise HTTPException(status_code=400, detail=f"Explicit confirmation is required to {action}")


def _response(result) -> dict:
    return {"success": result.ok, "message": result.message, "data": result.data}


def _pool_type(value: str) -> str:
    if value not in POOL_TYPES:
        raise HTTPException(status_code=400, detail="Invalid resource pool type")
    return value


# ---------------------------------------------------------------------------
# P2P links
# ---------------------------------------------------------------------------
@router.get("/blueprints/{blueprint_id}/p2p-links")
def list_p2p(
    blueprint_id: str,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).p2p_links(blueprint_id)


@router.post("/blueprints/{blueprint_id}/p2p-links")
def create_p2p(
    blueprint_id: str,
    payload: P2PCreate,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "create a P2P link")
    return _response(_service(db, auth, request).create_p2p(blueprint_id, payload.model_dump()))


@router.delete("/blueprints/{blueprint_id}/p2p-links")
def delete_p2p(
    blueprint_id: str,
    payload: P2PDelete,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "delete a P2P link")
    return _response(_service(db, auth, request).delete_p2p(blueprint_id, payload.model_dump()))


# ---------------------------------------------------------------------------
# Aggregate links
# ---------------------------------------------------------------------------
@router.get("/blueprints/{blueprint_id}/aggregate-links")
def list_aggregate(
    blueprint_id: str,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).aggregate_links(blueprint_id)


@router.post("/blueprints/{blueprint_id}/aggregate-links")
def create_aggregate(
    blueprint_id: str,
    payload: AggregateCreate,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "create an aggregate link")
    return _response(
        _service(db, auth, request).create_aggregate(blueprint_id, payload.model_dump())
    )


@router.delete("/blueprints/{blueprint_id}/aggregate-links/{aggregate_link_id}")
def delete_aggregate(
    blueprint_id: str,
    aggregate_link_id: str,
    payload: ConfirmRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "delete an aggregate link")
    return _response(
        _service(db, auth, request).delete_aggregate(blueprint_id, aggregate_link_id)
    )


# ---------------------------------------------------------------------------
# Resource pools
# ---------------------------------------------------------------------------
@router.get("/resource-pools/{pool_type}")
def list_pools(
    pool_type: str,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).resource_pools(_pool_type(pool_type))


@router.post("/resource-pools/{pool_type}")
def create_pool(
    pool_type: str,
    payload: ResourcePoolCreate,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "create a resource pool")
    return _response(
        _service(db, auth, request).create_resource_pool(
            _pool_type(pool_type), payload.model_dump()
        )
    )


@router.delete("/resource-pools/{pool_type}")
def delete_pool(
    pool_type: str,
    payload: ConfirmRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "delete resource pools of this type")
    return _response(
        _service(db, auth, request).delete_resource_pool(_pool_type(pool_type))
    )


# ---------------------------------------------------------------------------
# Resource groups
# ---------------------------------------------------------------------------
@router.get("/blueprints/{blueprint_id}/resource-groups")
def list_groups(
    blueprint_id: str,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).resource_groups(blueprint_id)


@router.post("/blueprints/{blueprint_id}/resource-groups")
def create_group(
    blueprint_id: str,
    payload: ResourceGroupCreate,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "create a resource group")
    return _response(
        _service(db, auth, request).create_resource_group(blueprint_id, payload.model_dump())
    )


@router.delete("/blueprints/{blueprint_id}/resource-groups")
def delete_group(
    blueprint_id: str,
    payload: ResourceGroupDelete,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "delete a resource group")
    return _response(
        _service(db, auth, request).delete_resource_group(blueprint_id, payload.model_dump())
    )


# ---------------------------------------------------------------------------
# Resource allocations
# ---------------------------------------------------------------------------
@router.get("/blueprints/{blueprint_id}/resource-allocations")
def list_allocations(
    blueprint_id: str,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).resource_allocations(blueprint_id)


@router.post("/blueprints/{blueprint_id}/resource-allocations")
def create_allocation(
    blueprint_id: str,
    payload: AllocationCreate,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "create a resource allocation")
    return _response(
        _service(db, auth, request).create_resource_allocation(
            blueprint_id, payload.model_dump()
        )
    )


@router.delete("/blueprints/{blueprint_id}/resource-allocations")
def delete_allocation(
    blueprint_id: str,
    payload: AllocationDelete,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "delete a resource allocation")
    return _response(
        _service(db, auth, request).delete_resource_allocation(
            blueprint_id, payload.model_dump()
        )
    )


@router.get("/blueprints/{blueprint_id}/allocated-resources")
def allocated_resources(
    blueprint_id: str,
    request: Request,
    resource_type: str = "integer",
    group_id: str = "",
    label: str = "",
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).allocated_resources(
        blueprint_id, resource_type, group_id, label
    )


# ---------------------------------------------------------------------------
# Resource generators
# ---------------------------------------------------------------------------
@router.get("/blueprints/{blueprint_id}/resource-generators")
def list_generators(
    blueprint_id: str,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).resource_generators(blueprint_id)


@router.post("/blueprints/{blueprint_id}/resource-generators")
def create_generator(
    blueprint_id: str,
    payload: GeneratorCreate,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "create a resource generator")
    return _response(
        _service(db, auth, request).create_resource_generator(
            blueprint_id, payload.model_dump()
        )
    )


@router.delete("/blueprints/{blueprint_id}/resource-generators/{resource_id}")
def delete_generator(
    blueprint_id: str,
    resource_id: str,
    payload: ConfirmRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "delete a resource generator")
    return _response(
        _service(db, auth, request).delete_resource_generator(blueprint_id, resource_id)
    )


# ---------------------------------------------------------------------------
# Config templates
# ---------------------------------------------------------------------------
@router.get("/blueprints/{blueprint_id}/config-templates")
def list_templates(
    blueprint_id: str,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).config_templates(blueprint_id)


@router.get("/blueprints/{blueprint_id}/config-templates/{label}")
def get_template(
    blueprint_id: str,
    label: str,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: DbSession = Depends(get_db),
) -> dict:
    return _service(db, auth, request).get_config_template(blueprint_id, label)


@router.post("/blueprints/{blueprint_id}/config-templates")
def create_template(
    blueprint_id: str,
    payload: ConfigTemplateCreate,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "create a config template")
    return _response(
        _service(db, auth, request).create_config_template(
            blueprint_id, payload.model_dump()
        )
    )


@router.delete("/blueprints/{blueprint_id}/config-templates/{label}")
def delete_template(
    blueprint_id: str,
    label: str,
    payload: ConfirmRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "delete a config template")
    return _response(
        _service(db, auth, request).delete_config_template(blueprint_id, label)
    )


@router.post("/blueprints/{blueprint_id}/config-templates/assign")
def assign_template(
    blueprint_id: str,
    payload: ConfigTemplateAssign,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: DbSession = Depends(get_db),
) -> dict:
    _confirm(payload.confirm, "assign a config template")
    return _response(
        _service(db, auth, request).assign_config_template(
            blueprint_id, payload.model_dump()
        )
    )
