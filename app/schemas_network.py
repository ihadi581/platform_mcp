"""Request schemas for network-management workflows."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class BlueprintCreate(BaseModel):
    kind: Literal["freeform", "datacenter"] = "freeform"
    blueprint_name: str = Field(min_length=1, max_length=200)
    template_id: Optional[str] = Field(default=None, max_length=200)
    confirm: bool = False


class ConfirmRequest(BaseModel):
    confirm: bool = False


class OnboardRequest(BaseModel):
    management_ip: str = Field(min_length=1, max_length=100)
    username: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=1, max_length=1024)
    agent_type: str = "offbox"
    platform: str = "junos"
    install: str = "install"
    confirm: bool = False


class P2PCreate(BaseModel):
    hostname_a: str
    hostname_b: str
    ifname_a: str
    ifname_b: str
    speed: str
    confirm: bool = False


class P2PDelete(BaseModel):
    matched_link: Optional[str] = None
    hostname_a: Optional[str] = None
    hostname_b: Optional[str] = None
    ifname_a: Optional[str] = None
    ifname_b: Optional[str] = None
    confirm: bool = False


class AggregateCreate(BaseModel):
    hostname_a: str
    hostname_b: str
    member_link_ids: List[str] = Field(min_length=1)
    port_channel_id: int = 1
    lag_mode: str = "lacp_active"
    confirm: bool = False


class AggregateDelete(BaseModel):
    aggregate_link_id: str
    confirm: bool = False


class ResourcePoolCreate(BaseModel):
    display_name: str
    ranges: Optional[List[Dict[str, Any]]] = None
    subnets: Optional[List[Dict[str, Any]]] = None
    tags: Optional[List[str]] = None
    confirm: bool = False


class ResourceGroupCreate(BaseModel):
    label: str
    parent_label: Optional[str] = None
    data: Optional[Dict[str, Any]] = None
    confirm: bool = False


class ResourceGroupDelete(BaseModel):
    label: Optional[str] = None
    group_id: Optional[str] = None
    confirm: bool = False


class AllocationCreate(BaseModel):
    resource_type: Literal["ip", "asn", "integer"] = "integer"
    manual_group_name: str
    pool_ids: Optional[List[str]] = None
    confirm: bool = False


class AllocationDelete(BaseModel):
    resource_type: Literal["ip", "asn", "integer"] = "integer"
    manual_group_name: str
    confirm: bool = False


class GeneratorCreate(BaseModel):
    group_label: Optional[str] = None
    resource_type: Optional[Literal["asn", "loopback", "link"]] = None
    label: Optional[str] = None
    allocated_from: Optional[str] = None
    prefix: Optional[int] = None
    link_type: Literal["ethernet", "aggregate_link"] = "ethernet"
    confirm: bool = False


class GeneratorDelete(BaseModel):
    resource_id: str
    confirm: bool = False


class ConfigTemplateCreate(BaseModel):
    label: str
    text: str
    tags: Optional[List[str]] = None
    overwrite: bool = False
    confirm: bool = False


class ConfigTemplateAssign(BaseModel):
    assignments: Dict[str, str] = Field(default_factory=dict)
    confirm: bool = False


class DeployRequest(BaseModel):
    description: str = Field(min_length=1, max_length=500)
    staging_version: int = Field(ge=0)
    confirm: bool = False


class ProfileImportRequest(BaseModel):
    device_profile_id: str
    confirm: bool = False


class ProfileAssignRequest(BaseModel):
    node_id: str
    device_profile_id: str
    confirm: bool = False


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    messages: List[ChatMessage] = Field(min_length=1, max_length=20)
    blueprint_id: Optional[str] = None
