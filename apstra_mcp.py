"""
Apstra MCP Server - FastMCP tool definitions for Apstra network automation.
All tools follow a consistent pattern with proper error handling and user-friendly output.
"""

import datetime
import json
import os
import sys

# Add the script's directory to sys.path to resolve local imports (apstra_core, logger_config) from any working directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ============================================================================
# LOG REDACTION (never write credentials or bearer tokens to disk)
# ============================================================================
_SENSITIVE_LOG_KEYS = ('password', 'token', 'secret', 'api_key', 'authorization', 'authtoken')


def _redact_value(key, value):
    if isinstance(key, str) and any(marker in key.lower() for marker in _SENSITIVE_LOG_KEYS):
        return '***'
    if isinstance(value, dict):
        return {k: _redact_value(k, v) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact_value(key, v) for v in value]
    return value


def _redact_text(data):
    try:
        parsed = json.loads(data)
    except Exception:
        return data
    try:
        return json.dumps(_redact_value(None, parsed))
    except Exception:
        return data


# ============================================================================
# RAW JSON-RPC STREAM LOGGER
# ============================================================================
if os.environ.get('LOG_LEVEL') == 'DEBUG':

    class LoggingStreamWrapper:
        def __init__(self, stream, prefix, log_file):
            self.stream = stream
            self.prefix = prefix
            self.log_file = log_file

        def write(self, data):
            if data.strip():
                timestamp = datetime.datetime.utcnow().isoformat() + "Z"
                try:
                    with open(self.log_file, "a") as f:
                        f.write(f"{timestamp} [Apstra MCP server] [info] Message from {self.prefix}: {_redact_text(data.strip())}\n")
                except Exception:
                    pass
            return self.stream.write(data)

        def readline(self, *args, **kwargs):
            data = self.stream.readline(*args, **kwargs)
            if data.strip():
                timestamp = datetime.datetime.utcnow().isoformat() + "Z"
                try:
                    with open(self.log_file, "a") as f:
                        f.write(f"{timestamp} [Apstra MCP server] [info] Message from {self.prefix}: {_redact_text(data.strip())}\n")
                except Exception:
                    pass
            return data

        def flush(self):
            return self.stream.flush()

    log_filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'apstra_mcp.log')
    sys.stdout = LoggingStreamWrapper(sys.stdout, "server", log_filepath)
    sys.stdin = LoggingStreamWrapper(sys.stdin, "client", log_filepath)

from typing import Optional, List, Dict, Any, Literal, Union

import httpx
import urllib3
from fastmcp import FastMCP

import apstra_core
from logger_config import setup_logger

# ============================================================================
# APSTRA REST API REQUEST/RESPONSE INTERCEPTOR
# ============================================================================

original_send = httpx.Client.send

# Full request/response payload logging is opt-in and always redacted.
_VERBOSE_HTTP_LOG = os.environ.get('APSTRA_HTTP_LOG', 'false').lower() == 'true'


def logged_send(self, request, *args, **kwargs):
    timestamp = datetime.datetime.utcnow().isoformat() + "Z"
    log_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'apstra_mcp.log')

    try:
        with open(log_file, "a") as f:
            f.write(f"{timestamp} [Apstra API Request] {request.method} {request.url}\n")
            if _VERBOSE_HTTP_LOG and request.content:
                try:
                    req_body = _redact_text(request.content.decode('utf-8'))
                except Exception:
                    req_body = "<binary content>"
                f.write(f"Payload: {req_body}\n")
    except Exception:
        pass

    response = original_send(self, request, *args, **kwargs)

    timestamp_res = datetime.datetime.utcnow().isoformat() + "Z"
    try:
        with open(log_file, "a") as f:
            f.write(f"{timestamp_res} [Apstra API Response] {response.status_code} {response.url}\n")
            if _VERBOSE_HTTP_LOG:
                try:
                    res_body = response.text
                except Exception:
                    res_body = "<binary response>"
                trimmed_body = res_body[:1000] + "..." if len(res_body) > 1000 else res_body
                f.write(f"Response: {_redact_text(trimmed_body)}\n")
    except Exception:
        pass

    return response

httpx.Client.send = logged_send



# ============================================================================
# CONFIGURATION & LOGGING
# ============================================================================

logger = setup_logger(__name__, os.environ.get('LOG_LEVEL', 'INFO'))

# Suppress insecure request warnings for lab environments
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Initialize FastMCP server
mcp = FastMCP("Apstra MCP server")

# Initialize Apstra core configuration
try:
    apstra_core.initialize_config('apstra_config.json')
    logger.info("Apstra core initialized successfully")
except Exception as e:
    logger.warning(f"Apstra core initialization warning: {str(e)}")


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def format_success(data: Any, message: str = "Operation completed successfully") -> str:
    """Format successful response with emoji and data."""
    return f"✅ {message}\n\n{json.dumps(data, indent=2)}"


def format_error(message: str, error_type: str = "ERROR") -> str:
    """Format error response with emoji."""
    return f"❌ {error_type}: {message}"


def format_info(message: str) -> str:
    """Format informational response with emoji."""
    return f"ℹ️ {message}"


# ============================================================================
# BLUEPRINT MANAGEMENT TOOLS
# ============================================================================

@mcp.tool()
def get_bp() -> str:
    """Returns a list of all Blueprints with their IDs and Status."""
    try:
        result = apstra_core.get_blueprints()
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        blueprints = result.get("data", [])
        if not blueprints:
            return format_info("No blueprints found")
        
        # Format as table
        table = "| ID | Label | Status |\n|---|---|---|\n"
        for bp in blueprints:
            table += f"| {bp['id']} | {bp['label']} | {bp['status']} |\n"
        
        return format_success(table, f"Retrieved {len(blueprints)} blueprints")
    except Exception as e:
        logger.error(f"Error in get_bp: {str(e)}")
        return format_error(str(e), type(e).__name__)


@mcp.tool()
def create_datacenter_blueprint(blueprint_name: str, template_id: str) -> str:
    """Create a new datacenter blueprint from a template"""
    try:
        if not blueprint_name or not template_id:
            return format_error("blueprint_name and template_id are required", "VALIDATION_ERROR")
        
        result = apstra_core.create_datacenter_blueprint(blueprint_name, template_id)
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        return format_success(result.get("data"), result.get("message"))
    except Exception as e:
        logger.error(f"Error in create_datacenter_blueprint: {str(e)}")
        return format_error(str(e), type(e).__name__)


@mcp.tool()
def create_freeform_blueprint(blueprint_name: str) -> str:
    """Create a new freeform blueprint"""
    try:
        if not blueprint_name:
            return format_error("blueprint_name is required", "VALIDATION_ERROR")
        
        result = apstra_core.create_freeform_blueprint(blueprint_name)
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        return format_success(result.get("data"), result.get("message"))
    except Exception as e:
        logger.error(f"Error in create_freeform_blueprint: {str(e)}")
        return format_error(str(e), type(e).__name__)


@mcp.tool()
def delete_blueprint(blueprint_id: str = "") -> str:
    """Delete a blueprint"""
    try:
        result = apstra_core.delete_blueprint(blueprint_id)
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        return format_success({}, result.get("message"))
    except Exception as e:
        logger.error(f"Error in delete_blueprint: {str(e)}")
        return format_error(str(e), type(e).__name__)


# ============================================================================
# SYSTEM & DEVICE MANAGEMENT TOOLS
# ============================================================================

@mcp.tool()
def get_system_info(blueprint_id: str = "") -> str:
    """Get systems (devices) in a blueprint"""
    try:
        result = apstra_core.get_system_info(blueprint_id)
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        systems = result.get("data", [])
        if not systems:
            return format_info("No systems found in blueprint")
        
        return format_success(systems, f"Retrieved {len(systems)} systems")
    except Exception as e:
        logger.error(f"Error in get_system_info: {str(e)}")
        return format_error(str(e), type(e).__name__)


@mcp.tool()
def freefrom_generic_system(
    action: Literal["get", "create", "delete"],
    blueprint_id: str = "",
    label: Optional[str] = None,
    system_type: Optional[str] = None,
    system_id: Optional[str] = None,
    device_profile_id: Optional[str] = None,
    deploy_mode: str = "undeploy",
    hostname: Optional[str] = None,
    tags: Optional[List[str]] = None
) -> str:
    """
    Manage freeform systems.

    Actions:
        - get
        - create
        - delete

    Notes:
        - Use alphanumeric ID for device_profile_id
        - system_id required for delete
        - label and system_type required for create
        - tags: optional list of strings to apply as system tags (e.g. ['spine'] or ['leaf'])
    """
    try:
        if not action:
            return format_error(
                "action is required",
                "VALIDATION_ERROR"
            )

        action = action.lower()

        if action not in ["get", "create", "delete"]:
            return format_error(
                "action must be one of: get, create, delete",
                "VALIDATION_ERROR"
            )

        result = apstra_core.freefrom_generic_system(
            blueprint_id=blueprint_id,
            action=action,
            label=label,
            system_type=system_type,
            system_id=system_id,
            device_profile_id=device_profile_id,
            deploy_mode=deploy_mode,
            hostname=hostname,
            tags=tags
        )

        if not result.get("success"):
            return format_error(
                result.get("message"),
                result.get("error", "API_ERROR")
            )

        return format_success(
            result.get("data"),
            result.get("message")
        )

    except Exception as e:
        logger.error(f"Error in freeform_system_action: {str(e)}")
        return format_error(str(e), type(e).__name__)


# ============================================================================
# DEVICE PROFILE TOOLS
# ============================================================================

@mcp.tool()
def list_global_device_profiles() -> str:
    """List all global device profiles"""
    try:
        result = apstra_core.get_global_device_profiles()
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        profiles = result.get("data", [])
        if not profiles:
            return format_info("No device profiles found")
        
        # Format as list
        profile_list = "\n".join([f"- **{p['label']}** (ID: {p['id']})" for p in profiles])
        return format_success(profile_list, f"Retrieved {len(profiles)} device profiles")
    except Exception as e:
        logger.error(f"Error in list_global_device_profiles: {str(e)}")
        return format_error(str(e), type(e).__name__)


@mcp.tool()
def import_profile_to_bp(device_profile_id: str, blueprint_id: str = "") -> str:
    """Import a device profile to a blueprint"""
    try:
        if not device_profile_id:
            return format_error(
                "device_profile_id is required",
                "VALIDATION_ERROR"
            )
        
        result = apstra_core.import_device_profile_to_blueprint(blueprint_id, device_profile_id)
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        return format_success({}, result.get("message"))
    except Exception as e:
        logger.error(f"Error in import_profile_to_bp: {str(e)}")
        return format_error(str(e), type(e).__name__)


@mcp.tool()
def assign_profile_to_node(node_id: str, device_profile_id: str, blueprint_id: str = "") -> str:
    """
    Assigns a Device Profile to an existing node in a Freeform blueprint.
    Use this if the Device Profile shows as 'N/A' in the Apstra UI.
    """
    try:
        if not node_id or not device_profile_id:
            return format_error(
                "node_id and device_profile_id are required",
                "VALIDATION_ERROR"
            )
        
        result = apstra_core.update_node_device_profile(blueprint_id, node_id, device_profile_id)
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        return format_success({}, result.get("message"))
    except Exception as e:
        logger.error(f"Error in assign_profile_to_node: {str(e)}")
        return format_error(str(e), type(e).__name__)


# ============================================================================
# ANOMALY & HEALTH TOOLS
# ============================================================================

@mcp.tool()
def get_anomalies(blueprint_id: str = "") -> str:
    """Get anomalies in a blueprint"""
    try:
        result = apstra_core.get_anomalies(blueprint_id)
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        anomalies = result.get("data", [])
        if not anomalies:
            return format_info("No anomalies found")
        
        return format_success(anomalies, f"Retrieved {len(anomalies)} anomalies")
    except Exception as e:
        logger.error(f"Error in get_anomalies: {str(e)}")
        return format_error(str(e), type(e).__name__)


# ============================================================================
# DEPLOYMENT TOOLS
# ============================================================================

@mcp.tool()
def deploy(description: str, staging_version: int, blueprint_id: str = "") -> str:
    """Deploy blueprint configuration"""
    try:
        if not description or staging_version is None:
            return format_error(
                "description and staging_version are required",
                "VALIDATION_ERROR"
            )
        
        result = apstra_core.deploy(blueprint_id, description, staging_version)
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        return format_success(result.get("data"), result.get("message"))
    except Exception as e:
        logger.error(f"Error in deploy: {str(e)}")
        return format_error(str(e), type(e).__name__)


# ============================================================================
# SYSTEM AGENT TOOLS
# ============================================================================

@mcp.tool()
def onboard_device_system_agent(
    management_ip: str,
    username: str,
    password: str,
    agent_type: str = "offbox",
    platform: str = "junos",
    install: str = "install",
    confirm: bool = False
) -> str:
    """
    Onboard device as Apstra Offbox System Agent.
    
    Example:
      management_ip = "192.168.5.162"
    """
    try:
        if not confirm:
            return format_info(
                "Onboarding not executed. Set confirm=True to proceed with system-agent creation."
            )
        
        if not management_ip or not username or not password:
            return format_error(
                "management_ip, username, and password are required",
                "VALIDATION_ERROR"
            )
        
        result = apstra_core.create_system_agent(
            management_ip=management_ip,
            username=username,
            password=password,
            agent_type=agent_type,
            platform=platform,
            install=install
        )
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        return format_success(result.get("data"), result.get("message"))
    except Exception as e:
        logger.error(f"Error in onboard_device_system_agent: {str(e)}")
        return format_error(str(e), type(e).__name__)


# ============================================================================
# P2P LINK TOOLS
# ============================================================================

@mcp.tool()
def p2p_link(
    action: Literal["create", "get", "delete"],
    blueprint_id: str = "",
    hostname_a: Optional[str] = None,
    hostname_b: Optional[str] = None,
    ifname_a: Optional[str] = None,
    ifname_b: Optional[str] = None,
    speed: Optional[str] = None,
    confirm: bool = False
) -> str:
    """Unified P2P Link Manager"""
    try:
        
        result = apstra_core.p2p_link_manager(
            action=action,
            blueprint_id=blueprint_id,
            hostname_a=hostname_a,
            hostname_b=hostname_b,
            ifname_a=ifname_a,
            ifname_b=ifname_b,
            speed=speed,
            confirm=confirm
        )
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        return format_success(result.get("data"), result.get("message"))
    except Exception as e:
        logger.error(f"Error in p2p_link: {str(e)}")
        return format_error(str(e), type(e).__name__)
    
# ============================================================================
# RESOURCE AGGREGATE LINK TOOLS
# ============================================================================

@mcp.tool()
def aggregate_link(
    action: Literal["get", "create", "delete"],
    blueprint_id: str = "",
    hostname_a: Optional[str] = None,
    hostname_b: Optional[str] = None,
    member_link_ids: Optional[Union[List[str], str]] = None,
    aggregate_link_id: Optional[str] = None,
    port_channel_id: int = 1,
    lag_mode: str = "lacp_active",
    confirm: bool = False
) -> str:
    """
    Manage Aggregate Link / LAG / Port-Channel.

    Actions:
        get    -> list aggregate links
        create -> create aggregate link using existing physical link IDs
        delete -> delete aggregate link by aggregate_link_id
    """

    try:
        if not action:
            return format_error("action is required", "VALIDATION_ERROR")

        action = action.lower()
        if action not in ["get", "create", "delete"]:
            return format_error("action must be one of: get, create, delete", "VALIDATION_ERROR")

        if action in ["create", "delete"] and not confirm:
            return format_info(f"Confirmation required for {action} action. Set confirm=True.")

        if action == "create":
            if not hostname_a or not hostname_b:
                return format_error("hostname_a and hostname_b are required for create action", "VALIDATION_ERROR")

            if isinstance(member_link_ids, str):
                member_link_ids = json.loads(member_link_ids)

            if not isinstance(member_link_ids, list) or not member_link_ids:
                return format_error("member_link_ids must be a non-empty list for create action", "VALIDATION_ERROR")

        if action == "delete":
            if not aggregate_link_id:
                return format_error("aggregate_link_id is required for delete action", "VALIDATION_ERROR")

        result = apstra_core.aggregate_link_manager(
            action=action,
            blueprint_id=blueprint_id,
            hostname_a=hostname_a,
            hostname_b=hostname_b,
            member_link_ids=member_link_ids,
            aggregate_link_id=aggregate_link_id,
            port_channel_id=port_channel_id,
            lag_mode=lag_mode,
            confirm=confirm
        )

        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))

        return format_success(result.get("data"), result.get("message"))

    except Exception as e:
        logger.error(f"Error in aggregate_link: {str(e)}")
        return format_error(str(e), type(e).__name__)
        
# ============================================================================
# RESOURCE POOL TOOLS
# ============================================================================

@mcp.tool()
def resource_global_pool(
    action: Literal["get", "create", "delete"],
    resource_type: Literal["asn-pools", "ip-pools", "integer-pools"],
    display_name: Optional[str] = None,
    ranges: Optional[List[Dict]] = None,
    subnets: Optional[List[Dict]] = None,
    tags: Optional[List[str]] = None
) -> str:
    """
    Manage Apstra Global Resource Pools
    
    Actions:
    - get: Retrieve all pools of specified type
    - create: Create a new resource pool
    - delete: Delete a resource pool
    """
    try:
        if not resource_type:
            return format_error("resource_type is required", "VALIDATION_ERROR")
        
        result = apstra_core.resource_global_pool(
            action=action,
            resource_type=resource_type,
            display_name=display_name,
            ranges=ranges,
            subnets=subnets,
            tags=tags
        )
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        return format_success(result.get("data"), result.get("message"))
    except Exception as e:
        logger.error(f"Error in resource_global_pool: {str(e)}")
        return format_error(str(e), type(e).__name__)


# ============================================================================
# RESOURCE GROUP ALLOCATION TOOLS
# ============================================================================

@mcp.tool()
def resource_group_allocation(
    action: Literal["create", "get", "delete"],
    blueprint_id: str = "",
    resource_type: Literal["ip", "asn", "integer"] = "integer",
    manual_group_name: str = "",
    pool_ids: Optional[List[str]] = None
) -> str:
    """
    Apstra Resource Group Allocation MCP Tool
    
    manual_group_name: User-defined name for the allocation resource group.
    
    Actions:
    - create: Create a new resource group allocation
    - get: Retrieve resource group allocations
    - delete: Delete a resource group allocation
    """
    try:
        if action != "get" and (not resource_type or not manual_group_name):
            return format_error(
                "resource_type and manual_group_name are required for create/delete",
                "VALIDATION_ERROR"
            )
        
        result = apstra_core.resource_group_allocation(
            action=action,
            blueprint_id=blueprint_id,
            resource_type=resource_type,
            manual_group_name=manual_group_name,
            pool_ids=pool_ids
        )
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        return format_success(result.get("data"), result.get("message"))
    except Exception as e:
        logger.error(f"Error in resource_group_allocation: {str(e)}")
        return format_error(str(e), type(e).__name__)


# ============================================================================
# RESOURCE GROUP TOOLS
# ============================================================================
@mcp.tool()
def resource_group(
    action: Literal["get", "create", "delete"],
    blueprint_id: str = "",
    label: Optional[str] = None,
    group_id: Optional[str] = None,
    parent_label: Optional[str] = None,
    bgp_irb: Literal["enable", "disable"] = "disable",
    vrf_name: str = "",
    peer_ipv4_loopback: str = "",
    bfd_minimum: str = "",
    peer_asn: str = "",
    bfd_multiplier: str = "",
    l3: Literal["enable", "disable"] = "disable",
    static_route_irb: Literal["enable", "disable"] = "disable",
    mode_style: Literal["ent-style", "sp-style"] = "ent-style",
    l3_gw_crb: Literal["enable", "disable"] = "disable",
    vrf_dci: Literal["enable", "disable"] = "disable",
    local_pref: str = "",
    vrf_leaking: Literal["enable", "disable"] = "disable",
    vrf_parent: Optional[str] = None,
    confirm: bool = False,
    data: Optional[str] = None,
) -> str:
    """
    Manage Apstra Resource Groups.

    Actions:
    - get: Retrieve resource groups
    - create: Create a new resource group
    - delete: Delete a resource group

    Create behavior:
    - If parent_label is provided, the resource group will be created under that parent resource group.
    - If creating under parent_label "vlans", this tool will send VLAN data payload.
    - If creating under parent_label "vrfs", this tool will send VRF data payload.
    - Optional values can be provided manually.
    - If optional values are not provided, safe default/empty values will be used.

    Optional VLAN data parameters:
    - bgp_irb: enable or disable
    - vrf_name: VRF name
    - peer_ipv4_loopback: Peer IPv4 loopback
    - bfd_minimum: BFD minimum value
    - peer_asn: Peer ASN
    - bfd_multiplier: BFD multiplier
    - l3: enable or disable
    - static_route_irb: enable or disable
    - mode_style: ent-style or sp-style

    Optional VRF data parameters:
    - vrf_dci: enable or disable
    - local_pref: Local Preference value
    - vrf_leaking: enable or disable
    - vrf_parent: Optional JSON array string or comma-separated list of parents

    - confirm: Set to True to confirm creation with the specified parameters
    - data: Optional custom JSON data payload string
    """
    try:

        if action == "create" and parent_label == "vlans" and not confirm:
            return format_info(
                "📋 **VLAN Resource Group Creation Detected**\n\n"
                "Please choose your VLAN payload parameters manually in the tool inputs, or review the current defaults:\n"
                f"  - **bfd_minimum**: `{bfd_minimum}`\n"
                f"  - **bfd_multiplier**: `{bfd_multiplier}`\n"
                f"  - **bgp_irb**: `{bgp_irb}`\n"
                f"  - **l3**: `{l3}`\n"
                f"  - **l3_gw_crb**: `{l3_gw_crb}`\n"
                f"  - **mode_style**: `{mode_style}`\n"
                f"  - **peer_asn**: `{peer_asn}`\n"
                f"  - **peer_ipv4_loopback**: `{peer_ipv4_loopback}`\n"
                f"  - **static_route_irb**: `{static_route_irb}`\n"
                f"  - **vrf_name**: `{vrf_name}`\n\n"
                "**Action Required**:\n"
                "If you want to create with these values, please re-run this tool with **`confirm=True`**. Otherwise, you can modify any of the parameters above first."
            )

        if action == "create" and parent_label == "vrfs" and not confirm:
            return format_info(
                "📋 **VRF Resource Group Creation Detected**\n\n"
                "Please choose your VRF payload parameters manually in the tool inputs, or review the current defaults:\n"
                f"  - **vrf_dci**: `{vrf_dci}`\n"
                f"  - **local_pref**: `{local_pref if local_pref else '(empty)'}`\n"
                f"  - **vrf_leaking**: `{vrf_leaking}`\n"
                f"  - **vrf_parent**: `{vrf_parent if vrf_parent else '[]'}`\n\n"
                "**Action Required**:\n"
                "If you want to create with these values, please re-run this tool with **`confirm=True`**. Otherwise, you can modify any of the parameters above first."
            )

        parsed_data = None
        if data:
            try:
                parsed_data = json.loads(data)
            except Exception as e:
                return format_error(f"Failed to parse data JSON string: {str(e)}", "VALIDATION_ERROR")

        if parsed_data is not None:
            data_payload = parsed_data
        else:
            # Parse vrf_parent
            parsed_vrf_parent = []
            if vrf_parent:
                try:
                    if vrf_parent.strip().startswith('['):
                        parsed_vrf_parent = json.loads(vrf_parent)
                    else:
                        parsed_vrf_parent = [x.strip() for x in vrf_parent.split(",") if x.strip()]
                except Exception:
                    parsed_vrf_parent = [vrf_parent]

            data_payload = {
                "bfd_minimum": bfd_minimum,
                "bfd_multiplier": bfd_multiplier,
                "bgp_irb": bgp_irb,
                "l3": l3,
                "l3_gw_crb": l3_gw_crb,
                "mode_style": mode_style,
                "peer_asn": peer_asn,
                "peer_ipv4_loopback": peer_ipv4_loopback,
                "static_route_irb": static_route_irb,
                "vrf_name": vrf_name,
                "vrf_dci": vrf_dci,
                "local_pref": local_pref,
                "vrf_leaking": vrf_leaking,
                "vrf_parent": parsed_vrf_parent,
            }

        logger.info(
            f"resource_group data payload: {data_payload}"
        )

        result = apstra_core.resource_group(
            blueprint_id=blueprint_id,
            action=action,
            label=label,
            group_id=group_id,
            parent_label=parent_label,
            data=data_payload,
        )

        if not result.get("success"):
            return format_error(
                result.get("message"),
                result.get("error", "API_ERROR"),
            )

        return format_success(
            result.get("data"),
            result.get("message"),
        )

    except Exception as e:
        logger.error(f"Error in resource_group: {str(e)}")

        return format_error(
            str(e),
            type(e).__name__,
        )

# ============================================================================
# RESOURCE GENERATOR TOOLS
# ============================================================================

@mcp.tool()
def resource_generator(
    action: Literal["get", "create", "delete"],
    blueprint_id: str = "",
    group_label: Optional[str] = None,
    resource_type: Optional[Literal["asn", "loopback", "link"]] = None,
    label: Optional[str] = None,
    allocated_from: Optional[str] = None,
    prefix: Optional[int] = None,
    resource_id: Optional[str] = None,
    link_type: Literal["ethernet", "aggregate_link"] = "ethernet"
) -> str:
    """
    Manual input menu style MCP tool for resource generation
    
    Resource types:
    - asn: ASN (no prefix required)
    - loopback: Loopback IP (prefix required)
    - link: Link IP (prefix required)
    """
    try:
        
        # Validate resource_type if provided
        if resource_type and resource_type not in ["asn", "loopback", "link"]:
            return format_error(
                f"Invalid resource_type: {resource_type}. Must be: asn, loopback, or link",
                "VALIDATION_ERROR"
            )
        
        # Validate prefix requirement for create action
        if action == "create" and resource_type in ["loopback", "link"] and prefix is None:
            return format_error(
                f"prefix is required for {resource_type} resource type",
                "VALIDATION_ERROR"
            )
        
        result = apstra_core.resource_generator(
            blueprint_id=blueprint_id,
            action=action,
            group_label=group_label,
            resource_type=resource_type,
            label=label,
            allocated_from=allocated_from,
            prefix=prefix,
            resource_id=resource_id,
            link_type=link_type
        )
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        return format_success(result.get("data"), result.get("message"))
    except Exception as e:
        logger.error(f"Error in resource_generator: {str(e)}")
        return format_error(str(e), type(e).__name__)


# ============================================================================
# CONFIG TEMPLATE TOOLS
# ============================================================================

@mcp.tool()
def config_template(
    action: Literal["list", "create", "get", "delete", "upload", "upload_bulk", "assign"],
    blueprint_id: str = "",
    label: Optional[str] = None,
    text: Optional[str] = None,
    tags: Optional[List[str]] = None,
    filepath: Optional[str] = None,
    directory: Optional[str] = None,
    pattern: str = "*.jinja",
    overwrite: bool = False,
    assignments: Optional[str] = None,
) -> str:
    """
    Manage Apstra Config Templates (Jinja2) in a Freeform blueprint.
    
    Actions:
        list        - List all config templates in a blueprint
        create      - Create a new config template from text content
        get         - Get a specific config template by label
        delete      - Delete a config template by label
        upload      - Upload a single .jinja file as a config template
        upload_bulk - Upload all .jinja files from a directory
    
    Args:
        action: Action to perform
        blueprint_id: Blueprint ID
        label: Template label/name (must end with .jinja for create/get/delete)
        text: Jinja2 template content (for create action)
        tags: List of tags (default: ["imported", "jinja2"])
        filepath: Path to .jinja file (for upload action)
        directory: Directory containing .jinja files (for upload_bulk action)
        pattern: File glob pattern (default: "*.jinja")
        overwrite: If True, delete existing template first if conflict
    """
    try:
        
        # Validate action-specific requirements
        if action == "create" and not text:
            return format_error("text is required for create action", "VALIDATION_ERROR")
        if action == "upload" and not filepath:
            return format_error("filepath is required for upload action", "VALIDATION_ERROR")
        if action == "upload_bulk" and not directory:
            return format_error("directory is required for upload_bulk action", "VALIDATION_ERROR")
        if action == "assign" and not assignments:
            return format_error("assignments JSON string is required for assign action", "VALIDATION_ERROR")

        parsed_assignments = None
        if assignments:
            try:
                parsed_assignments = json.loads(assignments)
            except Exception as e:
                return format_error(f"Failed to parse assignments JSON string: {str(e)}", "VALIDATION_ERROR")

        result = apstra_core.config_template(
            action=action,
            blueprint_id=blueprint_id,
            label=label,
            text=text,
            tags=tags,
            filepath=filepath,
            directory=directory,
            pattern=pattern,
            overwrite=overwrite,
            assignments=parsed_assignments,
        )
        
        if not result.get("success"):
            return format_error(result.get("message"), result.get("error", "API_ERROR"))
        
        return format_success(result.get("data"), result.get("message"))
    except Exception as e:
        logger.error(f"Error in config_template: {str(e)}")
        return format_error(str(e), type(e).__name__)


# ============================================================================
# MCP TOOL - RA RESOURCES
# ============================================================================
@mcp.tool()
def ra_resources(
    blueprint_id: str = "",
    resource_type: Literal["ip", "asn", "integer"] = "integer",
    group_id: str = "",
    label: str = "",
    action: Literal["get", "create", "delete"] = "get",
    value: Optional[str] = None,
    resource_id: Optional[str] = None,
    assign_to: Optional[Union[List[str], str]] = None,
    bgp_irb: Literal["enable", "disable"] = "disable",
    vrf_name: str = "",
    peer_ipv4_loopback: str = "",
    bfd_minimum: str = "",
    peer_asn: str = "",
    bfd_multiplier: str = "",
    l3: Literal["enable", "disable"] = "disable",
    static_route_irb: Literal["enable", "disable"] = "disable",
    mode_style: Literal["ent-style", "sp-style"] = "ent-style",
    l3_gw_crb: Literal["enable", "disable"] = "disable",
    confirm: bool = False,
    data: Optional[str] = None,
    allocated_from: Optional[str] = None,
) -> str:
    """
    Manage Apstra Blueprint Resources.

    Strict Resource Naming Rules (Must match Junos Jinja templates):
    - Under any VLAN group (parent 'vlans', e.g. group 'vlan-103'):
      Allowed labels (label): '<vlan-name>' (e.g. 'vlan-103'), 'vni', 'rt', 'network', 'ipv4_address'
    - Under any VRF group (parent 'vrfs', e.g. group 'blue'):
      Allowed labels (label): 'vrf_vxlan_id', 'ipv4-loopback-vrf'
    - Under the 'overlay' group:
      Allowed labels (label): 'overlay_asn'
    - Under the 'underlay' group:
      Allowed labels (label): 'ipv4_loopback', 'underlay_asn', 'underlay-link-gen', 'test-asn-1'
    """
    try:
        if not blueprint_id:
            try:
                blueprint_id = apstra_core.resolve_blueprint_id(blueprint_id)
            except Exception as e:
                return format_error(str(e), "VALIDATION_ERROR")

        if action == "create":
            # If resource_id + assign_to, this is assignment retry only
            if resource_id and assign_to:
                pass
            elif not group_id or not label or not resource_type:
                return format_error(
                    "group_id, label, and resource_type are required for create",
                    "VALIDATION_ERROR",
                )

            # Check if this resource belongs to the "vlans" group hierarchy to prompt for confirmation
            is_vlans_group = False
            if group_id.startswith("vlan-") or group_id == "vlans":
                is_vlans_group = True
            else:
                try:
                    headers = apstra_core.authenticate()
                    if headers:
                        config = apstra_core.get_config()
                        groups_res = httpx.get(
                            f"https://{config['server']}/api/blueprints/{blueprint_id}/ra-groups",
                            headers=headers,
                            verify=False,
                            timeout=5
                        )
                        if groups_res.status_code == 200:
                            groups_items = groups_res.json().get("items", [])
                            vlans_group_id = next((g["id"] for g in groups_items if g.get("label") == "vlans"), None)
                            if vlans_group_id:
                                if group_id == vlans_group_id:
                                    is_vlans_group = True
                                else:
                                    target_group = next((g for g in groups_items if g["id"] == group_id or g.get("label") == group_id), None)
                                    if target_group and (target_group.get("parent_id") == vlans_group_id or target_group.get("label") == "vlans"):
                                        is_vlans_group = True
                except Exception:
                    pass

            if is_vlans_group and not confirm:
                return format_info(
                    "📋 **VLAN Resource Creation Detected**\n\n"
                    "Please choose your VLAN payload parameters manually in the tool inputs, or review the current defaults:\n"
                    f"  - **bfd_minimum**: `{bfd_minimum}`\n"
                    f"  - **bfd_multiplier**: `{bfd_multiplier}`\n"
                    f"  - **bgp_irb**: `{bgp_irb}`\n"
                    f"  - **l3**: `{l3}`\n"
                    f"  - **l3_gw_crb**: `{l3_gw_crb}`\n"
                    f"  - **mode_style**: `{mode_style}`\n"
                    f"  - **peer_asn**: `{peer_asn}`\n"
                    f"  - **peer_ipv4_loopback**: `{peer_ipv4_loopback}`\n"
                    f"  - **static_route_irb**: `{static_route_irb}`\n"
                    f"  - **vrf_name**: `{vrf_name}`\n\n"
                    "**Action Required**:\n"
                    "If you want to create and assign this VLAN resource with these values, please re-run this tool with **`confirm=True`**. Otherwise, you can modify any of the parameters above first."
                )

        if action == "delete" and not resource_id:
            return format_error(
                "resource_id is required for delete",
                "VALIDATION_ERROR",
            )

        parsed_data = None
        if data:
            try:
                parsed_data = json.loads(data)
            except Exception as e:
                return format_error(f"Failed to parse data JSON string: {str(e)}", "VALIDATION_ERROR")

        # Build resource data payload for create action
        data_payload = None
        if parsed_data is not None:
            data_payload = parsed_data
        elif action == "create":
            data_payload = {
                "bfd_minimum": bfd_minimum,
                "bfd_multiplier": bfd_multiplier,
                "bgp_irb": bgp_irb,
                "l3": l3,
                "l3_gw_crb": l3_gw_crb,
                "mode_style": mode_style,
                "peer_asn": peer_asn,
                "peer_ipv4_loopback": peer_ipv4_loopback,
                "static_route_irb": static_route_irb,
                "vrf_name": vrf_name,
            }

        result = apstra_core.ra_resources(
            blueprint_id=blueprint_id,
            group_id=group_id,
            resource_type=resource_type,
            label=label,
            action=action,
            value=value,
            resource_id=resource_id,
            assign_to=assign_to,
            data=data_payload,
            allocated_from=allocated_from,
        )

        if not result.get("success"):
            return format_error(
                result.get("message", "RA resource operation failed"),
                result.get("error", "API_ERROR"),
            )

        return format_success(
            result.get("data", {}),
            result.get("message", f"Resource {action} completed successfully"),
        )

    except Exception as e:
        logger.error(f"Error in MCP ra_resources: {str(e)}")
        return format_error(str(e), type(e).__name__)


if __name__ == "__main__":
    mcp.run()