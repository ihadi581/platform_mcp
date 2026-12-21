"""
Core Apstra API functions for blueprint management, system configuration, and resource allocation.
All functions follow a consistent pattern: return dict with success status, data, and message.
"""
import base64
import time
import httpx
import json
import os
import sys
import urllib.parse
from typing import Optional, List, Dict, Any, Literal, Union
from logger_config import setup_logger

# ============================================================================
# CONFIGURATION & LOGGING
# ============================================================================

logger = setup_logger(__name__, os.environ.get('LOG_LEVEL', 'INFO'))

# Default Apstra server configuration.
# Credentials are never hardcoded; provide them via environment or encrypted
# application settings (Super Admin > Settings > Apstra connection).
DEFAULT_CONFIG = {
    'server': os.environ.get('APSTRA_SERVER', '192.168.5.137'),
    'port': os.environ.get('APSTRA_PORT', '443'),
    'username': os.environ.get('APSTRA_USERNAME', ''),
    'password': os.environ.get('APSTRA_PASSWORD', '')
}

# Global configuration (can be overridden via initialize_config)
_config = DEFAULT_CONFIG.copy()
_auth_headers = None


def initialize_config(config_file: Optional[str] = None) -> dict:
    """
    Initialize Apstra configuration from file or use defaults.
    
    Args:
        config_file: Path to JSON config file
        
    Returns:
        dict: Configuration dictionary
    """
    global _config, _auth_headers
    
    try:
        if config_file and os.path.exists(config_file):
            with open(config_file, 'r') as f:
                file_config = json.load(f)
                _config.update(file_config)
                logger.info(f"Configuration loaded from {config_file}")
                # Reset auth cache on config reload
                _auth_headers = None
        else:
            logger.info("Using default Apstra configuration")
        
        return _config
    except Exception as e:
        logger.error(f"Config initialization error: {str(e)}")
        return _config


def get_config() -> dict:
    """Get current Apstra configuration."""
    return _config.copy()


# ============================================================================
# AUTHENTICATION
# ============================================================================

def authenticate() -> Optional[Dict[str, str]]:
    """
    Authenticate with Apstra server and return auth headers.
    
    Returns:
        dict: Headers with AuthToken and Content-Type, or None if failed
    """
    global _auth_headers
    
    # Check if we have cached headers and if the token is still valid
    if _auth_headers and 'AuthToken' in _auth_headers:
        try:
            token = _auth_headers['AuthToken']
            parts = token.split('.')
            if len(parts) >= 2:
                payload_b64 = parts[1]
                payload_b64 += '=' * ((4 - len(payload_b64) % 4) % 4)
                payload_json = json.loads(base64.b64decode(payload_b64).decode('utf-8'))
                exp = payload_json.get('exp')
                # If token is valid for more than 5 minutes, reuse it
                if exp and exp > time.time() + 300:
                    logger.debug("Using cached authentication token")
                    return _auth_headers
        except Exception as e:
            logger.debug(f"Failed to check cached token validity: {str(e)}")

    try:
        config = get_config()
        url_login = f"https://{config['server']}/api/user/login"
        headers = {'Content-Type': 'application/json'}
        data = {
            'username': config['username'],
            'password': config['password']
        }
        
        response = httpx.post(url_login, json=data, verify=False, timeout=30)
        
        if response.status_code != 201:
            logger.error(f"Authentication failed: {response.status_code}")
            return None
        
        auth_token = response.json().get('token')
        _auth_headers = {
            'AuthToken': auth_token,
            'Content-Type': 'application/json'
        }
        logger.info("Successfully authenticated with Apstra and cached the token")
        return _auth_headers
    except Exception as e:
        logger.error(f"Authentication error: {str(e)}")
        return None


# ============================================================================
# BLUEPRINT MANAGEMENT
# ============================================================================

def get_blueprints() -> dict:
    """
    Retrieve all blueprints from Apstra.
    
    Returns:
        dict: {"success": bool, "data": list, "message": str}
    """
    try:
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": [],
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/blueprints"
        response = httpx.get(url, headers=headers, verify=False, timeout=30)
        
        if response.status_code != 200:
            return {
                "success": False,
                "data": [],
                "message": f"Failed to retrieve blueprints: {response.status_code}",
                "error": "API_ERROR"
            }
        
        items = response.json().get('items', [])
        summary = [
            {
                "id": item['id'],
                "label": item['label'],
                "status": item.get('status', 'unknown')
            }
            for item in items
        ]
        
        return {
            "success": True,
            "data": summary,
            "message": f"Retrieved {len(summary)} blueprints"
        }
    except Exception as e:
        logger.error(f"Error retrieving blueprints: {str(e)}")
        return {
            "success": False,
            "data": [],
            "message": str(e),
            "error": type(e).__name__
        }


def resolve_blueprint_id(blueprint_id: Optional[str]) -> str:
    """
    Resolve blueprint_id to a valid UUID. If empty, uses the default or first blueprint.
    """
    if blueprint_id:
        return blueprint_id
    
    # Try the default blueprint first
    default_id = "47119c82-b077-4397-8776-d768346964d9"
    try:
        headers = authenticate()
        if headers:
            config = get_config()
            url = f"https://{config['server']}/api/blueprints/{default_id}"
            response = httpx.get(url, headers=headers, verify=False, timeout=5)
            if response.status_code == 200:
                logger.info(f"Using default blueprint_id: '{default_id}'")
                return default_id
    except Exception as e:
        logger.debug(f"Failed to verify default blueprint_id: {str(e)}")

    bps = get_blueprints()
    if bps.get("success") and bps.get("data"):
        resolved_id = bps["data"][0]["id"]
        logger.info(f"Automatically resolved empty blueprint_id to first blueprint: '{resolved_id}'")
        return resolved_id
    
    # Hard fallback to the default blueprint ID anyway
    logger.warning(f"No active blueprints found, falling back to default blueprint ID: '{default_id}'")
    return default_id


def create_datacenter_blueprint(blueprint_name: str, template_id: str) -> dict:
    """
    Create a new datacenter blueprint from a template.
    
    Args:
        blueprint_name: Name for the new blueprint
        template_id: Template ID to use
        
    Returns:
        dict: {"success": bool, "data": dict, "message": str}
    """
    try:
        if not blueprint_name or not template_id:
            return {
                "success": False,
                "data": {},
                "message": "blueprint_name and template_id are required",
                "error": "VALIDATION_ERROR"
            }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": {},
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/blueprints"
        payload = {
            "label": blueprint_name,
            "template_id": template_id
        }
        
        response = httpx.post(url, json=payload, headers=headers, verify=False, timeout=30)
        
        if response.status_code not in [200, 201]:
            return {
                "success": False,
                "data": {},
                "message": f"Failed to create blueprint: {response.status_code}",
                "error": "API_ERROR"
            }
        
        blueprint_data = response.json()
        return {
            "success": True,
            "data": blueprint_data,
            "message": f"Blueprint '{blueprint_name}' created successfully"
        }
    except Exception as e:
        logger.error(f"Error creating datacenter blueprint: {str(e)}")
        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }


def create_freeform_blueprint(blueprint_name: str) -> dict:
    """
    Create a new freeform blueprint.
    
    Args:
        blueprint_name: Name for the new blueprint
        
    Returns:
        dict: {"success": bool, "data": dict, "message": str}
    """
    try:
        if not blueprint_name:
            return {
                "success": False,
                "data": {},
                "message": "blueprint_name is required",
                "error": "VALIDATION_ERROR"
            }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": {},
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/blueprints"
        payload = {
            "label": blueprint_name,
            "design": "freeform"
        }
        
        response = httpx.post(url, json=payload, headers=headers, verify=False, timeout=30)
        
        if response.status_code not in [200, 201]:
            return {
                "success": False,
                "data": {},
                "message": f"Failed to create freeform blueprint: {response.status_code}",
                "error": "API_ERROR"
            }
        
        blueprint_data = response.json()
        return {
            "success": True,
            "data": blueprint_data,
            "message": f"Freeform blueprint '{blueprint_name}' created successfully"
        }
    except Exception as e:
        logger.error(f"Error creating freeform blueprint: {str(e)}")
        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }


def delete_blueprint(blueprint_id: str) -> dict:
    """
    Delete a blueprint.
    
    Args:
        blueprint_id: ID of blueprint to delete
        
    Returns:
        dict: {"success": bool, "message": str}
    """
    try:
        try:
            blueprint_id = resolve_blueprint_id(blueprint_id)
        except Exception as e:
            return {
                "success": False,
                "message": str(e),
                "error": "VALIDATION_ERROR"
            }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/blueprints/{blueprint_id}"
        response = httpx.delete(url, headers=headers, verify=False, timeout=30)
        
        if response.status_code not in [200, 204]:
            return {
                "success": False,
                "message": f"Failed to delete blueprint: {response.status_code}",
                "error": "API_ERROR"
            }
        
        return {
            "success": True,
            "message": f"Blueprint '{blueprint_id}' deleted successfully"
        }
    except Exception as e:
        logger.error(f"Error deleting blueprint: {str(e)}")
        return {
            "success": False,
            "message": str(e),
            "error": type(e).__name__
        }


# ============================================================================
# SYSTEM & DEVICE MANAGEMENT
# ============================================================================

def get_system_info(blueprint_id: str) -> dict:
    """
    Get systems (devices) in a blueprint.
    
    Args:
        blueprint_id: Blueprint ID
        
    Returns:
        dict: {"success": bool, "data": list, "message": str}
    """
    try:
        try:
            blueprint_id = resolve_blueprint_id(blueprint_id)
        except Exception as e:
            return {
                "success": False,
                "data": [],
                "message": str(e),
                "error": "VALIDATION_ERROR"
            }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": [],
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/blueprints/{blueprint_id}/systems"
        response = httpx.get(url, headers=headers, verify=False, timeout=30)
        
        if response.status_code != 200:
            return {
                "success": False,
                "data": [],
                "message": f"Failed to retrieve systems: {response.status_code}",
                "error": "API_ERROR"
            }
        
        systems = response.json().get('items', [])
        return {
            "success": True,
            "data": systems,
            "message": f"Retrieved {len(systems)} systems"
        }
    except Exception as e:
        logger.error(f"Error retrieving system info: {str(e)}")
        return {
            "success": False,
            "data": [],
            "message": str(e),
            "error": type(e).__name__
        }


def freefrom_generic_system(
    blueprint_id: str,
    action: str,
    label: Optional[str] = None,
    system_type: Optional[str] = None,
    system_id: Optional[str] = None,
    device_profile_id: Optional[str] = None,
    deploy_mode: str = "undeploy",
    hostname: Optional[str] = None,
    tags: Optional[List[str]] = None
) -> dict:
    """
    Actions:
        get    -> list generic systems
        create -> create generic system
        delete -> delete generic system by system_id
    """
    try:
        try:
            blueprint_id = resolve_blueprint_id(blueprint_id)
        except Exception as e:
            return {
                "success": False,
                "data": {},
                "message": str(e),
                "error": "VALIDATION_ERROR"
            }
        if not action:
            return {
                "success": False,
                "data": {},
                "message": "action is required",
                "error": "VALIDATION_ERROR"
            }

        action = action.lower()
        if action not in ["get", "create", "delete"]:
            return {
                "success": False,
                "data": {},
                "message": "action must be one of: get, create, delete",
                "error": "VALIDATION_ERROR"
            }

        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": {},
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }

        config = get_config()
        target_server = config["server"]

        base_url = (
            f"https://{target_server}/api/blueprints/"
            f"{blueprint_id}/generic-systems"
        )

        if action == "get":
            response = httpx.get(
                base_url,
                headers=headers,
                verify=False,
                timeout=30
            )

        elif action == "create":
            if not label or not system_type:
                return {
                    "success": False,
                    "data": {},
                    "message": "label and system_type are required for create action",
                    "error": "VALIDATION_ERROR"
                }

            target_hostname = hostname or label
            stype = system_type.lower()
            is_internal = stype == "internal"

            if not is_internal:
                device_profile_id = None

            if is_internal and device_profile_id:
                profile_url = (
                    f"https://{target_server}/api/blueprints/"
                    f"{blueprint_id}/device-profiles"
                )

                profile_resp = httpx.get(
                    profile_url,
                    headers=headers,
                    verify=False,
                    timeout=30.0
                )

                if profile_resp.status_code == 200:
                    profiles = profile_resp.json().get("items", [])

                    for profile in profiles:
                        if (
                            profile.get("id") == device_profile_id
                            or profile.get("label") == device_profile_id
                            or profile.get("device_profile_id") == device_profile_id
                        ):
                            device_profile_id = profile["id"]
                            break

            payload = {
                "system_type": stype,
                "label": label,
                "hostname": target_hostname,
                "deploy_mode": deploy_mode,
                "management_level": "full_control" if is_internal else "unmanaged",
                "port_channel_id": None,
                "tags": tags or []
            }

            if is_internal:
                payload["device_profile_id"] = device_profile_id

            response = httpx.post(
                f"{base_url}?allow_unsafe=true",
                json=payload,
                headers=headers,
                verify=False,
                timeout=30.0
            )

        elif action == "delete":
            if not system_id:
                return {
                    "success": False,
                    "data": {},
                    "message": "system_id is required for delete action",
                    "error": "VALIDATION_ERROR"
                }

            response = httpx.delete(
                f"{base_url}/{system_id}",
                headers=headers,
                verify=False,
                timeout=30
            )

        if response.status_code not in [200, 201, 202, 204]:
            return {
                "success": False,
                "data": {},
                "message": f"Failed to {action} generic system: {response.status_code} - {response.text}",
                "error": "API_ERROR"
            }

        data = {}
        if response.status_code != 204 and response.text:
            data = response.json()

        return {
            "success": True,
            "data": data,
            "message": f"Generic system {action} completed successfully"
        }

    except Exception as e:
        logger.error(f"Error in generic system action: {str(e)}")
        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }

# ============================================================================
# DEVICE PROFILES
# ============================================================================

def get_global_device_profiles() -> dict:
    """
    Get list of global device profiles.
    
    Returns:
        dict: {"success": bool, "data": list, "message": str}
    """
    try:
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": [],
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/device-profiles"
        response = httpx.get(url, headers=headers, verify=False, timeout=30)
        
        if response.status_code != 200:
            return {
                "success": False,
                "data": [],
                "message": f"Failed to retrieve device profiles: {response.status_code}",
                "error": "API_ERROR"
            }
        
        profiles = response.json().get('items', [])
        return {
            "success": True,
            "data": profiles,
            "message": f"Retrieved {len(profiles)} device profiles"
        }
    except Exception as e:
        logger.error(f"Error retrieving device profiles: {str(e)}")
        return {
            "success": False,
            "data": [],
            "message": str(e),
            "error": type(e).__name__
        }


def import_device_profile_to_blueprint(blueprint_id: str, device_profile_id: str) -> dict:
    """
    Import a device profile to a blueprint.
    Supports both Freeform (via official /import endpoint) and standard 3-stage designs.
    
    Args:
        blueprint_id: Blueprint ID
        device_profile_id: Device profile ID
        
    Returns:
        dict: {"success": bool, "message": str}
    """
    try:
        try:
            blueprint_id = resolve_blueprint_id(blueprint_id)
        except Exception as e:
            return {
                "success": False,
                "message": str(e),
                "error": "VALIDATION_ERROR"
            }
        if not device_profile_id:
            return {
                "success": False,
                "message": "device_profile_id is required",
                "error": "VALIDATION_ERROR"
            }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        
        # 1. Try official Freeform import endpoint first
        freeform_url = f"https://{config['server']}/api/blueprints/{blueprint_id}/device-profiles/import"
        freeform_payload = {"device_profile_ids": [device_profile_id]}
        
        response = httpx.post(freeform_url, json=freeform_payload, headers=headers, verify=False, timeout=30)
        
        # 2. Fall back to standard 3-stage blueprint endpoint if Freeform URL is not found (404)
        if response.status_code == 404 and "Url not found" in response.text:
            logger.info("Freeform device-profiles/import not found. Falling back to standard blueprint import...")
            standard_url = f"https://{config['server']}/api/blueprints/{blueprint_id}/device-profiles"
            standard_payload = {"device_profile_id": device_profile_id}
            
            response = httpx.post(standard_url, json=standard_payload, headers=headers, verify=False, timeout=30)
            
            # 3. Double-fallback for custom or legacy Freeform environments using direct graph nodes modification
            if response.status_code == 404 and "Url not found" in response.text:
                logger.info("Standard import not available either. Attempting Freeform graph node import fallback...")
                
                # Fetch the global device profile payload
                global_dp_url = f"https://{config['server']}/api/device-profiles/{device_profile_id}"
                global_dp_res = httpx.get(global_dp_url, headers=headers, verify=False, timeout=30)
                
                if global_dp_res.status_code != 200:
                    return {
                        "success": False,
                        "message": f"Global device profile '{device_profile_id}' not found: {global_dp_res.status_code}",
                        "error": "NOT_FOUND"
                    }
                
                global_dp_data = global_dp_res.json()
                
                # Format payload for graph node
                node_payload = global_dp_data.copy()
                node_payload["type"] = "device_profile"
                node_payload["device_profile_id"] = node_payload.get("id", device_profile_id)
                if "id" in node_payload:
                    del node_payload["id"]
                if "created_at" in node_payload:
                    del node_payload["created_at"]
                if "last_modified_at" in node_payload:
                    del node_payload["last_modified_at"]
                    
                # POST as graph node with allow_unsafe=true
                nodes_url = f"https://{config['server']}/api/blueprints/{blueprint_id}/nodes?allow_unsafe=true"
                graph_res = httpx.post(nodes_url, json=node_payload, headers=headers, verify=False, timeout=30)
                
                if graph_res.status_code not in [200, 201]:
                    if graph_res.status_code == 409 or "already exists" in graph_res.text:
                        return {
                            "success": True,
                            "message": "Device profile already exists in blueprint"
                        }
                    return {
                        "success": False,
                        "message": f"Failed to import device profile via Freeform graph: {graph_res.status_code} - {graph_res.text}",
                        "error": "API_ERROR"
                    }
                    
                return {
                    "success": True,
                    "data": graph_res.json(),
                    "message": "Device profile imported successfully into Freeform blueprint via graph fallback"
                }
        
        if response.status_code not in [200, 201]:
            # If it already exists in the graph or catalog
            if response.status_code == 409 or "already exists" in response.text:
                return {
                    "success": True,
                    "message": "Device profile already exists in blueprint"
                }
            return {
                "success": False,
                "message": f"Failed to import device profile: {response.status_code} - {response.text}",
                "error": "API_ERROR"
            }
            
        return {
            "success": True,
            "data": response.json() if response.content else {},
            "message": "Device profile imported successfully"
        }
    except Exception as e:
        logger.error(f"Error importing device profile: {str(e)}")
        return {
            "success": False,
            "message": str(e),
            "error": type(e).__name__
        }


def update_node_device_profile(blueprint_id: str, node_id: str, device_profile_id: str) -> dict:
    """
    Assign a device profile to a node.
    
    Args:
        blueprint_id: Blueprint ID
        node_id: Node ID
        device_profile_id: Device profile ID
        
    Returns:
        dict: {"success": bool, "message": str}
    """
    try:
        try:
            blueprint_id = resolve_blueprint_id(blueprint_id)
        except Exception as e:
            return {
                "success": False,
                "message": str(e),
                "error": "VALIDATION_ERROR"
            }
        if not node_id or not device_profile_id:
            return {
                "success": False,
                "message": "node_id and device_profile_id are required",
                "error": "VALIDATION_ERROR"
            }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/blueprints/{blueprint_id}/nodes/{node_id}"
        payload = {"device_profile_id": device_profile_id}
        
        response = httpx.patch(url, json=payload, headers=headers, verify=False, timeout=30)
        
        if response.status_code not in [200, 204]:
            return {
                "success": False,
                "message": f"Failed to update node device profile: {response.status_code}",
                "error": "API_ERROR"
            }
        
        return {
            "success": True,
            "message": f"Node device profile updated successfully"
        }
    except Exception as e:
        logger.error(f"Error updating node device profile: {str(e)}")
        return {
            "success": False,
            "message": str(e),
            "error": type(e).__name__
        }


# ============================================================================
# ANOMALIES & HEALTH
# ============================================================================

def get_anomalies(blueprint_id: str) -> dict:
    """
    Get anomalies in a blueprint.
    
    Args:
        blueprint_id: Blueprint ID
        
    Returns:
        dict: {"success": bool, "data": list, "message": str}
    """
    try:
        try:
            blueprint_id = resolve_blueprint_id(blueprint_id)
        except Exception as e:
            return {
                "success": False,
                "data": [],
                "message": str(e),
                "error": "VALIDATION_ERROR"
            }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": [],
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/blueprints/{blueprint_id}/anomalies"
        response = httpx.get(url, headers=headers, verify=False, timeout=30)
        
        if response.status_code != 200:
            return {
                "success": False,
                "data": [],
                "message": f"Failed to retrieve anomalies: {response.status_code}",
                "error": "API_ERROR"
            }
        
        anomalies = response.json().get('items', [])
        return {
            "success": True,
            "data": anomalies,
            "message": f"Retrieved {len(anomalies)} anomalies"
        }
    except Exception as e:
        logger.error(f"Error retrieving anomalies: {str(e)}")
        return {
            "success": False,
            "data": [],
            "message": str(e),
            "error": type(e).__name__
        }


# ============================================================================
# DEPLOYMENT
# ============================================================================

def deploy(blueprint_id: str, description: str, staging_version: int) -> dict:
    """
    Deploy blueprint configuration.
    
    Args:
        blueprint_id: Blueprint ID
        description: Deployment description
        staging_version: Staging version to deploy
        
    Returns:
        dict: {"success": bool, "data": dict, "message": str}
    """
    try:
        try:
            blueprint_id = resolve_blueprint_id(blueprint_id)
        except Exception as e:
            return {
                "success": False,
                "data": {},
                "message": str(e),
                "error": "VALIDATION_ERROR"
            }
        if not description or staging_version is None:
            return {
                "success": False,
                "data": {},
                "message": "description and staging_version are required",
                "error": "VALIDATION_ERROR"
            }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": {},
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/blueprints/{blueprint_id}/deploy"
        payload = {
            "description": description,
            "staging_version": staging_version
        }
        
        response = httpx.post(url, json=payload, headers=headers, verify=False, timeout=60)
        
        if response.status_code not in [200, 201]:
            return {
                "success": False,
                "data": {},
                "message": f"Failed to deploy: {response.status_code}",
                "error": "API_ERROR"
            }
        
        deploy_data = response.json()
        return {
            "success": True,
            "data": deploy_data,
            "message": f"Deployment successful"
        }
    except Exception as e:
        logger.error(f"Error deploying blueprint: {str(e)}")
        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }


# ============================================================================
# SYSTEM AGENT
# ============================================================================

def create_system_agent(
    management_ip: str,
    username: str,
    password: str,
    agent_type: str = "offbox",
    platform: str = "junos",
    install: str = "install"
) -> dict:
    """
    Onboard device as Apstra Offbox System Agent.
    
    Args:
        management_ip: Management IP address
        username: Device username
        password: Device password
        agent_type: Type of agent ('offbox' or 'onbox')
        platform: Platform OS type (e.g., 'junos')
        install: Installation action immediate on creation (e.g., 'install')
        
    Returns:
        dict: {"success": bool, "data": dict, "message": str}
    """
    try:
        if not management_ip or not username or not password:
            return {
                "success": False,
                "data": {},
                "message": "management_ip, username, and password are required",
                "error": "VALIDATION_ERROR"
            }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": {},
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/system-agents"
        payload = {
            "management_ip": management_ip,
            "username": username,
            "password": password,
            "agent_type": agent_type,
            "job_on_create": install,
            "platform": platform
        }
        
        response = httpx.post(url, json=payload, headers=headers, verify=False, timeout=30)
        
        if response.status_code not in [200, 201, 202]:
            return {
                "success": False,
                "data": {},
                "message": f"Failed to create system agent: {response.status_code} - {response.text}",
                "error": "API_ERROR"
            }
        
        agent_data = response.json()
        return {
            "success": True,
            "data": agent_data,
            "message": f"System agent created successfully"
        }
    except Exception as e:
        logger.error(f"Error creating system agent: {str(e)}")
        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }


# ============================================================================
# P2P LINKS
# ============================================================================


def normalize_speed(speed) -> str:
    return (
        str(speed)
        .lower()
        .replace(" ", "")
        .replace("gbps", "g")
        .replace("gbit", "g")
    )


def format_speed(speed) -> str:
    return normalize_speed(speed).upper()


def api_url(target_server, blueprint_id, path):
    return f"https://{target_server}/api/blueprints/{blueprint_id}{path}"


def api_request(method, url, headers, payload=None):
    response = httpx.request(
        method,
        url,
        json=payload,
        headers=headers,
        verify=False,
        timeout=30
    )

    if response.status_code not in [200, 201, 202, 204]:
        raise Exception(f"{response.status_code} - {response.text}")

    return response.json() if response.content else {}


def get_systems(target_server, headers, blueprint_id):
    url = api_url(
        target_server,
        blueprint_id,
        "/experience/web/generic-systems"
    )

    data = api_request("GET", url, headers)
    return data.get("items", [])


def find_system(systems, hostname):
    system = next(
        (s for s in systems if s.get("hostname") == hostname),
        None
    )

    if not system:
        raise ValueError(f"Host not found: {hostname}")

    if not system.get("id"):
        raise ValueError(f"System ID not found for: {hostname}")

    return system


def get_transformation_id(
    target_server,
    headers,
    blueprint_id,
    ifname,
    speed
) -> Optional[str]:
    url = api_url(
        target_server,
        blueprint_id,
        "/experience/web/device-profiles"
    )

    data = api_request("GET", url, headers)
    wanted_speed = normalize_speed(speed)

    for profile in data.get("items", []):
        for port in profile.get("ports", []):
            for tf in port.get("transformations", []):
                for iface in tf.get("interfaces", []):
                    iface_name = iface.get("name")
                    speed_value = iface.get("speed", {}).get("value")

                    iface_speed = (
                        normalize_speed(f"{speed_value}g")
                        if speed_value
                        else ""
                    )

                    if iface_name == ifname and iface_speed == wanted_speed:
                        return tf.get("transformation_id")

    return None

def build_endpoint(
    system_id,
    ifname,
    speed=None,
    transformation_id=None
):
    interface = {
        "if_name": ifname,
        "transformation_id": transformation_id
    }

    if speed:
        interface["speed"] = format_speed(speed)

    endpoint = {
        "system": {
            "id": system_id
        },
        "interface": interface
    }

    if transformation_id:
        endpoint["transformation_id"] = transformation_id

    return endpoint


def resolve_endpoint(
    system,
    target_server,
    headers,
    blueprint_id,
    ifname,
    speed
):
    transformation_id = get_transformation_id(
        target_server=target_server,
        headers=headers,
        blueprint_id=blueprint_id,
        ifname=ifname,
        speed=speed
    )

    return build_endpoint(
        system_id=system["id"],
        ifname=ifname,
        speed=speed,
        transformation_id=transformation_id
    )


def get_link_hostname(endpoint):
    system = endpoint.get("system", {})

    return (
        system.get("hostname")
        or system.get("label")
        or endpoint.get("hostname")
    )


def get_link_ifname(endpoint):
    interface = endpoint.get("interface", {})

    return (
        interface.get("if_name")
        or interface.get("name")
        or endpoint.get("if_name")
    )


def find_link_id(
    target_server,
    headers,
    blueprint_id,
    hostname_a,
    hostname_b,
    ifname_a,
    ifname_b
):
    url = api_url(target_server, blueprint_id, "/links")
    data = api_request("GET", url, headers)

    links = data.get("items", data if isinstance(data, list) else [])

    for link in links:
        endpoints = link.get("endpoints", [])

        match_a = False
        match_b = False

        for endpoint in endpoints:
            hostname = get_link_hostname(endpoint)
            ifname = get_link_ifname(endpoint)

            if hostname == hostname_a and ifname == ifname_a:
                match_a = True

            if hostname == hostname_b and ifname == ifname_b:
                match_b = True

        if match_a and match_b:
            return link.get("id")

    return None


def p2p_link_manager(
    action: Literal["create", "get", "delete"],
    blueprint_id: str,
    hostname_a: Optional[str] = None,
    hostname_b: Optional[str] = None,
    ifname_a: Optional[str] = None,
    ifname_b: Optional[str] = None,
    speed: Optional[str] = None,
    matched_link: Optional[str] = None,
    confirm: bool = False
) -> dict:
    try:
        blueprint_id = resolve_blueprint_id(blueprint_id)

        action = action.lower()

        if action not in ["create", "get", "delete"]:
            raise ValueError("Invalid action. Must be create, get, or delete")

        if action in ["create", "delete"] and not confirm:
            return {
                "success": False,
                "data": {},
                "message": f"Confirmation required for {action}",
                "error": "CONFIRMATION_REQUIRED"
            }

        headers = authenticate()
        if not headers:
            raise Exception("Authentication failed")

        target_server = get_config()["server"]

        if action == "get":
            url = api_url(target_server, blueprint_id, "/links")
            data = api_request("GET", url, headers)

            return {
                "success": True,
                "data": data,
                "message": "P2P links retrieved successfully"
            }

        if action == "create":
            if not all([hostname_a, hostname_b, ifname_a, ifname_b, speed]):
                raise ValueError(
                    "hostname_a, hostname_b, ifname_a, ifname_b, "
                    "and speed are required"
                )

            systems = get_systems(target_server, headers, blueprint_id)

            system_a = find_system(systems, hostname_a)
            system_b = find_system(systems, hostname_b)

            endpoint_a = resolve_endpoint(
                system=system_a,
                target_server=target_server,
                headers=headers,
                blueprint_id=blueprint_id,
                ifname=ifname_a,
                speed=speed
            )

            endpoint_b = resolve_endpoint(
                system=system_b,
                target_server=target_server,
                headers=headers,
                blueprint_id=blueprint_id,
                ifname=ifname_b,
                speed=speed
            )

            payload = {
                "endpoints": [
                    endpoint_a,
                    endpoint_b
                ],
                "label": f"{hostname_a}_to_{hostname_b}",
                "tags": []
            }

            logger.info("P2P payload:\n%s", json.dumps(payload, indent=2))

            url = api_url(
                target_server,
                blueprint_id,
                "/links?allow_unsafe=true"
            )

            data = api_request("POST", url, headers, payload)

            return {
                "success": True,
                "data": data,
                "message": "Link created successfully"
            }

        if action == "delete":
            if not matched_link:
                if all([hostname_a, hostname_b, ifname_a, ifname_b]):
                    matched_link = find_link_id(
                        target_server=target_server,
                        headers=headers,
                        blueprint_id=blueprint_id,
                        hostname_a=hostname_a,
                        hostname_b=hostname_b,
                        ifname_a=ifname_a,
                        ifname_b=ifname_b
                    )

            if not matched_link:
                raise ValueError(
                    "matched_link is required, or provide "
                    "hostname_a, hostname_b, ifname_a, and ifname_b"
                )

            url = api_url(
                target_server,
                blueprint_id,
                f"/links/{matched_link}?allow_unsafe=true"
            )

            data = api_request("DELETE", url, headers)

            return {
                "success": True,
                "data": data,
                "message": f"P2P link {matched_link} deleted successfully"
            }

    except Exception as e:
        logger.error(f"P2P link error: {str(e)}")

        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }


def aggregate_link_manager(
    action: Literal["create", "get", "delete"],
    blueprint_id: str,
    hostname_a: Optional[str] = None,
    hostname_b: Optional[str] = None,
    member_link_ids: Optional[List[str]] = None,
    port_channel_id: int = 1,
    lag_mode: str = "lacp_active",
    aggregate_link_id: Optional[str] = None,
    confirm: bool = False,
    allow_unsafe: bool = True
) -> dict:
    try:
        blueprint_id = resolve_blueprint_id(blueprint_id)

        action = action.lower()

        if action not in ["create", "get", "delete"]:
            raise ValueError("Invalid action. Must be create, get, or delete")

        if action in ["create", "delete"] and not confirm:
            return {
                "success": False,
                "data": {},
                "message": f"Confirmation required for {action}",
                "error": "CONFIRMATION_REQUIRED"
            }

        headers = authenticate()
        if not headers:
            raise Exception("Authentication failed")

        target_server = get_config()["server"]

        if action == "get":
            url = api_url(target_server, blueprint_id, "/aggregate-links")
            data = api_request("GET", url, headers)

            return {
                "success": True,
                "data": data,
                "message": "Aggregate links retrieved successfully"
            }

        if action == "create":
            if not all([hostname_a, hostname_b, member_link_ids]):
                raise ValueError(
                    "hostname_a, hostname_b, and member_link_ids are required"
                )

            if not isinstance(member_link_ids, list):
                raise ValueError("member_link_ids must be list")

            systems = get_systems(target_server, headers, blueprint_id)

            system_a = find_system(systems, hostname_a)
            system_b = find_system(systems, hostname_b)

            endpoints = [
                {
                    "system": {
                        "id": system_a["id"]
                    },
                    "interface": {
                        "if_name": f"ae{port_channel_id}",
                        "port_channel_id": port_channel_id,
                        "lag_mode": lag_mode,
                        "ipv4_addr": None,
                        "ipv6_addr": None,
                        "tags": []
                    },
                    "endpoint_group": 0
                },
                {
                    "system": {
                        "id": system_b["id"]
                    },
                    "interface": {
                        "if_name": f"ae{port_channel_id}",
                        "port_channel_id": port_channel_id,
                        "lag_mode": lag_mode,
                        "ipv4_addr": None,
                        "ipv6_addr": None,
                        "tags": []
                    },
                    "endpoint_group": 1
                }
            ]

            payload = {
                "member_link_ids": member_link_ids,
                "endpoints": endpoints,
                "label": f"{hostname_a}<->{hostname_b}_[{port_channel_id}]",
                "tags": []
            }

            logger.info("Aggregate payload:\n%s", json.dumps(payload, indent=2))

            unsafe = str(allow_unsafe).lower()

            url = api_url(
                target_server,
                blueprint_id,
                f"/aggregate-links?allow_unsafe={unsafe}"
            )

            data = api_request("POST", url, headers, payload)

            return {
                "success": True,
                "data": data,
                "message": "Aggregate link created successfully"
            }

        if action == "delete":
            if not aggregate_link_id:
                raise ValueError("aggregate_link_id is required for delete")

            url = api_url(
                target_server,
                blueprint_id,
                f"/aggregate-links/{aggregate_link_id}"
            )

            data = api_request("DELETE", url, headers)

            return {
                "success": True,
                "data": data,
                "message": (
                    f"Aggregate link {aggregate_link_id} "
                    f"deleted successfully"
                )
            }

    except Exception as e:
        logger.error(f"Aggregate link error: {str(e)}")

        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }
        
# ============================================================================
# RESOURCE POOLS & GROUPS
# ============================================================================

def resource_global_pool(
    action: Literal["get", "create", "delete"],
    resource_type: Literal["asn-pools", "ip-pools", "integer-pools"],
    display_name: Optional[str] = None,
    ranges: Optional[List[Dict]] = None,
    subnets: Optional[List[Dict]] = None,
    tags: Optional[List[str]] = None
) -> dict:
    """
    Manage global resource pools.
    
    Args:
        action: Action to perform
        resource_type: Type of resource pool
        display_name: Pool display name
        ranges: List of ranges
        subnets: List of subnets
        tags: List of tags
        
    Returns:
        dict: {"success": bool, "data": Any, "message": str}
    """
    try:
        if not resource_type:
            return {
                "success": False,
                "data": {},
                "message": "resource_type is required",
                "error": "VALIDATION_ERROR"
            }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": {},
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/resources/{resource_type}"
        
        if action == "get":
            response = httpx.get(url, headers=headers, verify=False, timeout=30)
        elif action == "create":
            payload = {"display_name": display_name}
            if ranges:
                payload["ranges"] = ranges
            if subnets:
                payload["subnets"] = subnets
            if tags:
                payload["tags"] = tags
            response = httpx.post(url, json=payload, headers=headers, verify=False, timeout=30)
        elif action == "delete":
            response = httpx.delete(url, headers=headers, verify=False, timeout=30)
        
        if response.status_code not in [200, 201, 202, 204]:
            return {
                "success": False,
                "data": {},
                "message": f"Failed to {action} resource pool: {response.status_code}",
                "error": "API_ERROR"
            }
        
        data = response.json() if response.content else {}
        return {
            "success": True,
            "data": data,
            "message": f"Resource pool {action} completed successfully"
        }
    except Exception as e:
        logger.error(f"Error managing resource pool: {str(e)}")
        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }

def resource_group(
    blueprint_id: str,
    action: Literal["get", "create", "delete"],
    label: Optional[str] = None,
    group_id: Optional[str] = None,
    parent_label: Optional[str] = None,
    data: Optional[dict] = None,
) -> dict:
    """
    Manage resource groups.

    Args:
        blueprint_id: Blueprint ID
        action: Action to perform
        label: Resource group label
        group_id: Resource group ID
        parent_label: Parent resource group label
        data: Optional resource group data payload

    Returns:
        dict
    """

    try:
        try:
            blueprint_id = resolve_blueprint_id(blueprint_id)
        except Exception as e:
            return {
                "success": False,
                "data": {},
                "message": str(e),
                "error": "VALIDATION_ERROR",
            }

        headers = authenticate()

        if not headers:
            return {
                "success": False,
                "data": {},
                "message": "Authentication failed",
                "error": "AUTH_ERROR",
            }

        config = get_config()

        url = (
            f"https://{config['server']}"
            f"/api/blueprints/{blueprint_id}/ra-groups"
        )

        # ==========================================
        # GET RESOURCE GROUPS
        # ==========================================
        if action == "get":

            response = httpx.get(
                url,
                headers=headers,
                verify=False,
                timeout=30,
            )

        # ==========================================
        # CREATE RESOURCE GROUP
        # ==========================================
        elif action == "create":

            if not label:
                return {
                    "success": False,
                    "data": {},
                    "message": "label is required",
                    "error": "VALIDATION_ERROR",
                }

            group_data = data or {}
            vlan_keys = {"bfd_minimum", "bfd_multiplier", "bgp_irb", "l3", "l3_gw_crb", "mode_style", "peer_asn", "peer_ipv4_loopback", "static_route_irb", "vrf_name"}
            vrf_keys = {"vrf_dci", "local_pref", "vrf_leaking", "vrf_parent"}

            if parent_label == "vlans":
                # Only keep VLAN data payload if the resource group label starts with 'vlan-' (matching VLAN resource naming)
                if label and label.startswith("vlan-"):
                    # Keep VLAN keys, strip VRF keys
                    group_data = {k: v for k, v in group_data.items() if k not in vrf_keys}
                else:
                    # Strip both VLAN and VRF keys
                    group_data = {k: v for k, v in group_data.items() if k not in vlan_keys and k not in vrf_keys}
            elif parent_label == "vrfs":
                # Keep VRF keys, strip VLAN keys
                group_data = {k: v for k, v in group_data.items() if k not in vlan_keys}
            else:
                # Strip both VLAN and VRF keys to prevent API errors
                group_data = {k: v for k, v in group_data.items() if k not in vlan_keys and k not in vrf_keys}

            payload = {
                "label": label,
            }
            if group_data:
                payload["data"] = group_data

            # Fetch existing groups to find exact match or resolve parent
            groups_response = httpx.get(
                url,
                headers=headers,
                verify=False,
                timeout=30,
            )

            if groups_response.status_code != 200:
                return {
                    "success": False,
                    "data": {},
                    "message": (
                        "Failed to retrieve existing resource groups"
                    ),
                    "error": "API_ERROR",
                }

            groups_data = groups_response.json()
            groups = groups_data.get(
                "items",
                groups_data,
            )

            parent_id = None
            if parent_label:
                parent_group = next(
                    (
                        group
                        for group in groups
                        if group.get("label") == parent_label
                    ),
                    None,
                )

                if not parent_group:
                    return {
                        "success": False,
                        "data": {},
                        "message": (
                            f"Parent group '{parent_label}' not found"
                        ),
                        "error": "NOT_FOUND",
                    }

                parent_id = parent_group["id"]
                payload["parent_id"] = parent_id

            # Check if group already exists with exact label and parent_id
            existing_match = next(
                (
                    group
                    for group in groups
                    if group.get("label") == label
                    and group.get("parent_id") == parent_id
                ),
                None,
            )

            if existing_match:
                logger.info(f"Resource group '{label}' already exists with ID '{existing_match['id']}'")
                return {
                    "success": True,
                    "data": existing_match,
                    "message": "Resource group already exists",
                }

            if "data" in payload and payload["data"]:
                payload["data"] = dict(sorted(payload["data"].items()))
            sorted_payload = dict(sorted(payload.items()))

            response = httpx.post(
                url,
                json=sorted_payload,
                headers=headers,
                verify=False,
                timeout=30,
            )

        # ==========================================
        # DELETE RESOURCE GROUP
        # ==========================================
        elif action == "delete":

            if not group_id:
                return {
                    "success": False,
                    "data": {},
                    "message": "group_id is required",
                    "error": "VALIDATION_ERROR",
                }

            delete_url = f"{url}/{group_id}"

            response = httpx.delete(
                delete_url,
                headers=headers,
                verify=False,
                timeout=30,
            )

        else:
            return {
                "success": False,
                "data": {},
                "message": f"Unsupported action: {action}",
                "error": "VALIDATION_ERROR",
            }

        # ==========================================
        # HANDLE RESPONSE
        # ==========================================
        if response.status_code not in [200, 201, 202, 204]:

            return {
                "success": False,
                "data": {},
                "message": (
                    f"Failed to {action} resource group "
                    f"({response.status_code})"
                ),
                "error": "API_ERROR",
            }

        response_data = (
            response.json()
            if response.content
            else {}
        )

        return {
            "success": True,
            "data": response_data,
            "message": (
                f"Resource group {action} completed successfully"
            ),
        }

    except Exception as e:

        logger.error(
            f"Error managing resource group: {str(e)}"
        )

        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__,
        }

def resource_group_allocation(
    action: Literal["create", "get", "delete"],
    blueprint_id: str = "",
    resource_type: Literal["ip", "asn", "integer"] = "integer",
    manual_group_name: str = "",
    pool_ids: Optional[List[str]] = None
) -> dict:
    """
    Manage resource group allocations.
    
    Args:
        action: Action to perform
        blueprint_id: Blueprint ID
        resource_type: Type of resource
        manual_group_name: Group name
        pool_ids: List of pool IDs
        
    Returns:
        dict: {"success": bool, "data": Any, "message": str}
    """
    try:
        if not blueprint_id:
            try:
                blueprint_id = resolve_blueprint_id(blueprint_id)
            except Exception as e:
                return {
                    "success": False,
                    "data": {},
                    "message": str(e),
                    "error": "VALIDATION_ERROR"
                }

        if action != "get":
            if not resource_type or not manual_group_name:
                return {
                    "success": False,
                    "data": {},
                    "message": "resource_type and manual_group_name are required for create/delete",
                    "error": "VALIDATION_ERROR"
                }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": {},
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/blueprints/{blueprint_id}/resource_groups"
        
        if action == "get":
            response = httpx.get(url, headers=headers, verify=False, timeout=30)
        elif action == "create":
            payload = {
                "resource_type": resource_type,
                "group_name": manual_group_name
            }
            if pool_ids:
                payload["pool_ids"] = pool_ids
            create_url = f"{url}/{resource_type}"
            response = httpx.post(create_url, json=payload, headers=headers, verify=False, timeout=30)
        elif action == "delete":
            
            delete_url = f"{url}/{resource_type}/{manual_group_name}"
            response = httpx.delete(delete_url, headers=headers, verify=False, timeout=30)
        
        if response.status_code not in [200, 201, 202, 204]:
            return {
                "success": False,
                "data": {},
                "message": f"Failed to {action} resource allocation: {response.status_code}",
                "error": "API_ERROR"
            }
        
        data = response.json() if response.content else {}
        return {
            "success": True,
            "data": data,
            "message": f"Resource allocation {action} completed successfully"
        }
    except Exception as e:
        logger.error(f"Error managing resource allocation: {str(e)}")
        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }



def resource_generator(
    blueprint_id: str,
    action: Literal["get", "create", "delete"],
    group_label: Optional[str] = None,
    resource_type: Optional[Literal["asn", "loopback", "link"]] = None,
    label: Optional[str] = None,
    allocated_from: Optional[str] = None,
    prefix: Optional[int] = None,
    resource_id: Optional[str] = None,
    link_type: Literal["ethernet", "aggregate_link"] = "ethernet"
) -> dict:
    """
    Manage resource generators.
    
    Args:
        blueprint_id: Blueprint ID
        action: Action to perform
        group_label: Group label
        resource_type: Type of resource
        label: Resource label
        allocated_from: Allocation group name
        prefix: IP prefix
        resource_id: Resource ID
        link_type: Link type
        
    Returns:
        dict: {"success": bool, "data": Any, "message": str}
    """
    try:
        try:
            blueprint_id = resolve_blueprint_id(blueprint_id)
        except Exception as e:
            return {
                "success": False,
                "data": {},
                "message": str(e),
                "error": "VALIDATION_ERROR"
            }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": {},
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/blueprints/{blueprint_id}/ra-resource-generators"
        
        if action == "get":
            response = httpx.get(url, headers=headers, verify=False, timeout=30)
        elif action == "create":
            payload = {
                "group_label": group_label,
                "resource_type": resource_type,
                "label": label
            }
            if allocated_from:
                payload["allocated_from"] = allocated_from
            if prefix:
                payload["prefix"] = prefix
            if link_type:
                payload["link_type"] = link_type
            response = httpx.post(url, json=payload, headers=headers, verify=False, timeout=30)
        elif action == "delete":
            delete_url = f"{url}/{resource_id}" if resource_id else url
            response = httpx.delete(delete_url, headers=headers, verify=False, timeout=30)
        
        if response.status_code not in [200, 201, 202, 204]:
            return {
                "success": False,
                "data": {},
                "message": f"Failed to {action} resource generator: {response.status_code}",
                "error": "API_ERROR"
            }
        
        data = response.json() if response.content else {}
        return {
            "success": True,
            "data": data,
            "message": f"Resource generator {action} completed successfully"
        }
    except Exception as e:
        logger.error(f"Error managing resource generator: {str(e)}")
        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }


# ============================================================================
# CONFIG TEMPLATES
# ============================================================================

def config_template(
    action: Literal["list", "create", "get", "delete", "upload", "upload_bulk", "assign"],
    blueprint_id: str,
    label: Optional[str] = None,
    text: Optional[str] = None,
    tags: Optional[List[str]] = None,
    filepath: Optional[str] = None,
    directory: Optional[str] = None,
    pattern: str = "*.jinja",
    overwrite: bool = False,
    assignments: Optional[Dict[str, str]] = None
) -> dict:
    """
    Manage Apstra config templates (Jinja2).
    
    Args:
        action: Action to perform
        blueprint_id: Blueprint ID
        label: Template label
        text: Template content
        tags: List of tags
        filepath: Path to .jinja file
        directory: Directory containing .jinja files
        pattern: File glob pattern
        overwrite: Overwrite existing template
        
    Returns:
        dict: {"success": bool, "data": Any, "message": str}
    """
    try:
        try:
            blueprint_id = resolve_blueprint_id(blueprint_id)
        except Exception as e:
            return {
                "success": False,
                "data": {},
                "message": str(e),
                "error": "VALIDATION_ERROR"
            }
        
        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": {},
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }
        
        config = get_config()
        url = f"https://{config['server']}/api/blueprints/{blueprint_id}/config-templates"
        
        if action == "list" or (action == "get" and not label): # If label is not provided for get, list all
            response = httpx.get(url, headers=headers, verify=False, timeout=30)
        elif action == "get":
            get_url = f"{url}/{urllib.parse.quote(label)}"
            response = httpx.get(get_url, headers=headers, verify=False, timeout=30)
        elif action == "create":
            payload = {
                "label": label,
                "text": text,
                "tags": tags or ["imported", "jinja2"]
            }
            if overwrite:
                # Attempt to delete existing template first
                delete_url = f"{url}/{urllib.parse.quote(label)}"
                delete_resp = httpx.delete(delete_url, headers=headers, verify=False, timeout=10)
                if delete_resp.status_code not in [200, 204, 404]: # 404 means it didn't exist, which is fine
                    logger.warning(f"Failed to delete existing template '{label}' for overwrite: {delete_resp.status_code} - {delete_resp.text}")

            response = httpx.post(url, json=payload, headers=headers, verify=False, timeout=30)
        elif action == "delete":
            if not label:
                return {
                    "success": False,
                    "data": {},
                    "message": "label is required for delete action",
                    "error": "VALIDATION_ERROR"
                }
            delete_url = f"{url}/{urllib.parse.quote(label)}"
            response = httpx.delete(delete_url, headers=headers, verify=False, timeout=30)
        elif action == "upload":
            # Upload single file
            if filepath and os.path.exists(filepath):
                with open(filepath, 'r') as f:
                    content = f.read()
                payload = {
                    "label": label if label else os.path.basename(filepath).replace(".jinja", ""), # Use provided label or filename
                    "text": content,
                    "tags": tags or ["imported", "jinja2"]
                }
                if overwrite:
                    delete_url = f"{url}/{urllib.parse.quote(payload['label'])}"
                    delete_resp = httpx.delete(delete_url, headers=headers, verify=False, timeout=10)
                    if delete_resp.status_code not in [200, 204, 404]:
                        logger.warning(f"Failed to delete existing template '{payload['label']}' for overwrite: {delete_resp.status_code} - {delete_resp.text}")

                response = httpx.post(url, json=payload, headers=headers, verify=False, timeout=30)
            else:
                return {
                    "success": False,
                    "data": {},
                    "message": f"File not found: {filepath}",
                    "error": "FILE_NOT_FOUND"
                }
        elif action == "upload_bulk":
            # Upload multiple files
            if directory and os.path.isdir(directory):
                import glob
                files = glob.glob(os.path.join(directory, pattern))
                success_uploads = []
                failed_uploads = []
                for file in files:
                    with open(file, 'r') as f:
                        content = f.read()
                    file_label = os.path.basename(file).replace(".jinja", "")
                    payload = {
                        "label": file_label,
                        "text": content,
                        "tags": tags or ["imported", "jinja2"]
                    }
                    if overwrite:
                        delete_url = f"{url}/{urllib.parse.quote(file_label)}"
                        delete_resp = httpx.delete(delete_url, headers=headers, verify=False, timeout=10)
                        if delete_resp.status_code not in [200, 204, 404]:
                            logger.warning(f"Failed to delete existing template '{file_label}' for overwrite: {delete_resp.status_code} - {delete_resp.text}")

                    resp = httpx.post(url, json=payload, headers=headers, verify=False, timeout=30)
                    if resp.status_code in [200, 201]:
                        success_uploads.append(file_label)
                    else:
                        failed_uploads.append({"label": file_label, "error": resp.text})
                return {
                    "success": True,
                    "data": {
                        "success_count": len(success_uploads),
                        "failed_count": len(failed_uploads),
                        "success_templates": success_uploads,
                        "failed_templates": failed_uploads
                    },
                    "message": f"Bulk upload completed. {len(success_uploads)} succeeded, {len(failed_uploads)} failed."
                }
            else:
                return {
                    "success": False,
                    "data": {},
                    "message": f"Directory not found: {directory}",
                    "error": "DIRECTORY_NOT_FOUND"
                }
        elif action == "assign":
            if not assignments:
                return {
                    "success": False,
                    "data": {},
                    "message": "assignments dictionary is required for assign action",
                    "error": "VALIDATION_ERROR"
                }

            sys_res = freefrom_generic_system(blueprint_id, action="get")
            if not sys_res.get("success"):
                return {
                    "success": False,
                    "data": {},
                    "message": f"Failed to retrieve systems for assignment resolution: {sys_res.get('message')}",
                    "error": "API_ERROR"
                }

            systems = sys_res.get("data", {}).get("items", [])
            system_label_to_id = {s.get("label"): s.get("id") for s in systems}
            system_ids = {s.get("id") for s in systems}

            templates_url = f"https://{config['server']}/api/blueprints/{blueprint_id}/config-templates"
            tpl_resp = httpx.get(templates_url, headers=headers, verify=False, timeout=30)
            if tpl_resp.status_code != 200:
                return {
                    "success": False,
                    "data": {},
                    "message": f"Failed to retrieve config templates for assignment resolution: {tpl_resp.status_code}",
                    "error": "API_ERROR"
                }

            templates = tpl_resp.json().get("items", [])
            template_label_to_id = {t.get("label"): t.get("id") for t in templates}
            template_ids = {t.get("id") for t in templates}

            resolved_assignments = {}
            for sys_key, tpl_val in assignments.items():
                sys_id = sys_key
                if sys_key in system_label_to_id:
                    sys_id = system_label_to_id[sys_key]
                elif sys_key not in system_ids:
                    return {
                        "success": False,
                        "data": {},
                        "message": f"System '{sys_key}' could not be resolved to a valid label or ID",
                        "error": "NOT_FOUND"
                    }

                tpl_id = tpl_val
                if tpl_val is None:
                    tpl_id = None
                elif tpl_val in template_label_to_id:
                    tpl_id = template_label_to_id[tpl_val]
                elif tpl_val not in template_ids:
                    return {
                        "success": False,
                        "data": {},
                        "message": f"Template '{tpl_val}' could not be resolved to a valid label or ID",
                        "error": "NOT_FOUND"
                    }

                resolved_assignments[sys_id] = tpl_id

            patch_url = f"https://{config['server']}/api/blueprints/{blueprint_id}/config-templates-assignments"
            patch_payload = {"assignments": resolved_assignments}
            response = httpx.patch(patch_url, json=patch_payload, headers=headers, verify=False, timeout=30)

        
        if response.status_code not in [200, 201, 202, 204]:
            return {
                "success": False,
                "data": {},
                "message": f"Failed to {action} config template: {response.status_code}",
                "error": "API_ERROR"
            }
        
        data = response.json() if response.content else {}
        return {
            "success": True,
            "data": data,
            "message": f"Config template {action} completed successfully"
        }
    except Exception as e:
        logger.error(f"Error managing config template: {str(e)}")
        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }


# ============================================================================
# APSTRA CORE - RA RESOURCES
# ============================================================================
def _to_list(value):
    if not value:
        return []

    if isinstance(value, list):
        return value

    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return parsed
        except Exception:
            pass

        return [value]

    return []


def assign_resource(
    blueprint_id: str,
    resource_id: str,
    targets: Union[str, List[str]],
) -> dict:
    """
    targets examples:
      ["lf-lab-1"] -> device only
      ["lf-lab-1:xe-0/0/3"] -> interface only
      ["lf-lab-1", "lf-lab-1:xe-0/0/3"] -> device + interface
    """
    try:
        if not blueprint_id or not resource_id or not targets:
            return {
                "success": False,
                "data": {},
                "message": "blueprint_id, resource_id, and targets are required",
                "error": "VALIDATION_ERROR"
            }

        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": {},
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }

        config = get_config()
        server = config["server"]

        links_response = httpx.get(
            f"https://{server}/api/blueprints/{blueprint_id}/links",
            headers=headers,
            verify=False,
            timeout=30
        )

        if links_response.status_code != 200:
            return {
                "success": False,
                "data": {},
                "message": f"Failed getting links: {links_response.status_code} - {links_response.text}",
                "error": "API_ERROR"
            }

        links = links_response.json().get("items", [])
        assigned_to = []

        for target in _to_list(targets):
            target = str(target).strip()
            if not target:
                continue

            # Direct check if target is already an interface ID or system ID
            found_system_id = None
            found_interface_id = None

            for link in links:
                for ep in link.get("endpoints", []):
                    system = ep.get("system", {})
                    interface = ep.get("interface", {})
                    if interface.get("id") == target:
                        found_interface_id = target
                        found_system_id = system.get("id")
                        break
                    elif system.get("id") == target:
                        found_system_id = target
                        break
                if found_interface_id or found_system_id:
                    break

            if found_interface_id or found_system_id:
                if found_system_id:
                    assigned_to.append(found_system_id)
                if found_interface_id:
                    assigned_to.append(found_interface_id)
                continue

            if ":" in target:
                system_name, if_name = target.split(":", 1)
                system_name = system_name.strip()
                if_name = if_name.strip()

                found_system_id = None
                found_interface_id = None

                for link in links:
                    for ep in link.get("endpoints", []):
                        system = ep.get("system", {})
                        interface = ep.get("interface", {})

                        if (
                            (
                                system.get("id") == system_name
                                or system.get("label") == system_name
                            )
                            and interface.get("if_name") == if_name
                        ):
                            found_interface_id = interface.get("id")
                            found_system_id = system.get("id")
                            break

                    if found_interface_id:
                        break

                if not found_interface_id:
                    return {
                        "success": False,
                        "data": {},
                        "message": f"Interface target not found: {target}",
                        "error": "NOT_FOUND"
                    }

                if found_system_id:
                    assigned_to.append(found_system_id)
                assigned_to.append(found_interface_id)

            else:
                found_id = None
                for link in links:
                    for ep in link.get("endpoints", []):
                        system = ep.get("system", {})

                        if (
                            system.get("id") == target
                            or system.get("label") == target
                        ):
                            found_id = system.get("id")
                            break

                    if found_id:
                        break

                if not found_id:
                    return {
                        "success": False,
                        "data": {},
                        "message": f"Device target not found: {target}",
                        "error": "NOT_FOUND"
                    }

                assigned_to.append(found_id)

        # Fetch current assignments first to make the assignment additive
        existing_assigned = []
        try:
            get_res = httpx.get(
                f"https://{server}/api/blueprints/{blueprint_id}/ra-resources/{resource_id}/assignments",
                headers=headers,
                verify=False,
                timeout=30
            )
            if get_res.status_code == 200:
                for item in get_res.json().get("assigned_to", []):
                    node_id = item.get("node_id")
                    if node_id:
                        existing_assigned.append(node_id)
        except Exception as e:
            logger.warning(f"Failed to fetch existing assignments: {str(e)}")

        assigned_to = existing_assigned + assigned_to
        assigned_to = list(dict.fromkeys(assigned_to))

        if not assigned_to:
            return {
                "success": False,
                "data": {},
                "message": "No assignment targets resolved",
                "error": "VALIDATION_ERROR"
            }

        response = httpx.put(
            f"https://{server}/api/blueprints/{blueprint_id}/ra-resources/{resource_id}/assignments",
            json={"assigned_to": assigned_to},
            headers=headers,
            verify=False,
            timeout=30
        )

        if response.status_code not in [200, 201, 202, 204]:
            return {
                "success": False,
                "data": {"assigned_to": assigned_to},
                "message": f"Failed to assign resource: {response.status_code} - {response.text}",
                "error": "API_ERROR"
            }

        return {
            "success": True,
            "data": {
                "resource_id": resource_id,
                "assigned_to": assigned_to,
                "response": response.json() if response.content else {}
            },
            "message": f"Resource assigned successfully ({len(assigned_to)} target(s))"
        }

    except Exception as e:
        logger.error(f"Error assigning resource: {str(e)}")
        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }


def ra_resources(
    blueprint_id: str = "",
    group_id: str = "",
    resource_type: Literal["ip", "asn", "integer"] = "integer",
    label: str = "",
    action: Literal["get", "create", "delete"] = "get",
    value: Optional[str] = None,
    resource_id: Optional[str] = None,
    assign_to: Optional[Union[str, List[str]]] = None,
    data: Optional[dict] = None,
    allocated_from: Optional[str] = None,
) -> dict:
    """
    assign_to examples:
      ["lf-lab-1"] -> device only
      ["lf-lab-1:xe-0/0/3"] -> interface only
      ["lf-lab-1", "lf-lab-1:xe-0/0/3"] -> device + interface in one update
      
    data: Optional payload dictionary for the resource (e.g. VLAN configurations)
    """
    try:
        if not blueprint_id:
            try:
                blueprint_id = resolve_blueprint_id(blueprint_id)
            except Exception as e:
                return {
                    "success": False,
                    "data": {},
                    "message": str(e),
                    "error": "VALIDATION_ERROR"
                }

        headers = authenticate()
        if not headers:
            return {
                "success": False,
                "data": {},
                "message": "Authentication failed",
                "error": "AUTH_ERROR"
            }

        config = get_config()
        server = config["server"]
        base_url = f"https://{server}/api/blueprints/{blueprint_id}/ra-resources"

        groups_items = []
        # Resolve group_id label to ID if a label was passed
        if group_id:
            try:
                groups_res = httpx.get(
                    f"https://{server}/api/blueprints/{blueprint_id}/ra-groups",
                    headers=headers,
                    verify=False,
                    timeout=30
                )
                if groups_res.status_code == 200:
                    groups_items = groups_res.json().get("items", [])
                    # First try finding by exact ID matching
                    group_match = next((g for g in groups_items if g["id"] == group_id), None)
                    if not group_match:
                        # Try finding by label matching
                        group_match = next((g for g in groups_items if g.get("label") == group_id), None)
                        if group_match:
                            logger.info(f"Resolved group_id label '{group_id}' to UUID '{group_match['id']}'")
                            group_id = group_match["id"]
                        elif action == "create":
                            # Group does not exist. Auto-create under 'vlans' parent if that exists
                            vlans_group = next((g for g in groups_items if g.get("label") == "vlans"), None)
                            if vlans_group:
                                logger.info(f"Group '{group_id}' not found. Auto-creating under 'vlans' parent.")
                                # Only call/include the VLAN data payload if the group label (group_id) matches the RA Resource label (label)
                                group_data_payload = data if group_id == label else None
                                create_res = resource_group(
                                    blueprint_id=blueprint_id,
                                    action="create",
                                    label=group_id,
                                    parent_label="vlans",
                                    data=group_data_payload,
                                )
                                if create_res.get("success"):
                                    group_id = create_res["data"]["id"]
                                    logger.info(f"Successfully auto-created group '{group_id}' with ID '{group_id}'")
            except Exception as e:
                logger.warning(f"Failed to auto-resolve or create group: {str(e)}")

        if action == "create" and resource_id and assign_to:
            return assign_resource(
                blueprint_id=blueprint_id,
                resource_id=resource_id,
                targets=assign_to
            )

        if action == "get":
            if resource_id:
                response = httpx.get(
                    f"{base_url}/{resource_id}",
                    headers=headers,
                    verify=False,
                    timeout=30
                )
            else:
                params = {"resource_type": resource_type}

                if group_id:
                    params["group_id"] = group_id

                if label:
                    params["label"] = label

                response = httpx.get(
                    base_url,
                    params=params,
                    headers=headers,
                    verify=False,
                    timeout=30
                )

        elif action == "create":
            if not group_id or not label or not resource_type:
                return {
                    "success": False,
                    "data": {},
                    "message": "group_id, label, and resource_type are required for create",
                    "error": "VALIDATION_ERROR"
                }

            # -------------------------------------------------------------
            # Resource Naming Rules Validation (Junjos Jinja Templates)
            # -------------------------------------------------------------
            group_label = None
            parent_label = None
            
            # Find the group being targeted
            target_group = next((g for g in groups_items if g["id"] == group_id or g.get("label") == group_id), None)
            if target_group:
                group_label = target_group.get("label")
                p_id = target_group.get("parent_id")
                if p_id:
                    parent_group = next((g for g in groups_items if g["id"] == p_id), None)
                    if parent_group:
                        parent_label = parent_group.get("label")
            else:
                # If group does not exist yet and it's being auto-created, its label is the group_id passed
                # and its parent group will be "vlans".
                # (Since auto-creation only happens under 'vlans' parent in apstra_core.py)
                group_label = group_id
                parent_label = "vlans"

            # Strict Enforcement of Naming Rules
            is_valid = True
            allowed_list = []
            context = ""
            
            if parent_label == "vlans" or group_label == "vlans":
                # Child of "vlans" (e.g. group vlan-103)
                context = f"VLAN group '{group_label}'"
                # Allowed labels: group label (e.g. 'vlan-103'), 'vni', 'rt', 'network', 'ipv4_address'
                allowed_list = [group_label, "vni", "rt", "network", "ipv4_address"]
                if label not in allowed_list:
                    is_valid = False
            elif parent_label == "vrfs" or group_label == "vrfs":
                # Child of "vrfs" (VRF groups, e.g. group blue)
                context = f"VRF group '{group_label}'"
                allowed_list = ["vrf_vxlan_id", "ipv4-loopback-vrf"]
                if label not in allowed_list:
                    is_valid = False
            elif group_label == "overlay":
                context = "Overlay group"
                allowed_list = ["overlay_asn"]
                if label not in allowed_list:
                    is_valid = False
            elif group_label == "underlay":
                context = "Underlay group"
                allowed_list = ["ipv4_loopback", "underlay_asn", "underlay-link-gen"]
                if label not in allowed_list:
                    is_valid = False

            if not is_valid:
                names_str = ", ".join(f'"{x}"' for x in allowed_list)
                msg = (
                    f"Validation Error: Resource name (label) '{label}' is not allowed in {context} "
                    f"to prevent Jinja template failures. Allowed names are: {names_str}."
                )
                logger.error(msg)
                return {
                    "success": False,
                    "data": {},
                    "message": msg,
                    "error": "VALIDATION_ERROR"
                }

            check_response = httpx.get(
                base_url,
                params={
                    "group_id": group_id,
                    "resource_type": resource_type,
                    "label": label,
                },
                headers=headers,
                verify=False,
                timeout=30
            )

            if check_response.status_code not in [200, 201, 202, 204]:
                return {
                    "success": False,
                    "data": {},
                    "message": f"Failed checking existing resource: {check_response.status_code} - {check_response.text}",
                    "error": "API_ERROR"
                }

            existing_items = check_response.json().get("items", []) if check_response.content else []

            # Filter for exact label match because Apstra API performs substring/fuzzy matching
            exact_match = next((item for item in existing_items if item.get("label") == label), None)

            if exact_match:
                data = exact_match
                target_resource_id = data.get("id")
                created = False
            else:
                payload = {
                    "group_id": group_id,
                    "label": label,
                    "resource_type": resource_type,
                }

                if value is not None:
                    payload["value"] = value

                if allocated_from is not None:
                    payload["allocated_from"] = allocated_from

                # Check if group is under "vlans" to decide on auto-injecting default VLAN payload
                is_vlans_group = False
                in_vlan_hierarchy = False
                try:
                    groups_res = httpx.get(
                        f"https://{server}/api/blueprints/{blueprint_id}/ra-groups",
                        headers=headers,
                        verify=False,
                        timeout=30
                    )
                    if groups_res.status_code == 200:
                        groups_items = groups_res.json().get("items", [])
                        vlans_group_id = next((g["id"] for g in groups_items if g.get("label") == "vlans"), None)
                        if vlans_group_id:
                            target_group = None
                            if group_id == vlans_group_id:
                                group_label = "vlans"
                            else:
                                target_group = next((g for g in groups_items if g["id"] == group_id), None)
                                group_label = target_group.get("label") if target_group else ""

                            if group_id == vlans_group_id or (target_group and target_group.get("parent_id") == vlans_group_id):
                                in_vlan_hierarchy = True
                                # Only call/include the VLAN data payload if the group label matches the RA Resource label
                                if group_label == label:
                                    is_vlans_group = True
                except Exception as e:
                    logger.warning(f"Failed to check group parent hierarchy: {str(e)}")

                if data is not None:
                    sorted_data = dict(sorted(data.items()))
                    if is_vlans_group:
                        payload["data"] = sorted_data
                    elif in_vlan_hierarchy:
                        # If in VLAN hierarchy but resource name != group name, completely omit the data payload
                        pass
                    else:
                        # Strip VLAN-specific keys for non-VLAN groups to avoid API issues
                        vlan_keys = {"bfd_minimum", "bfd_multiplier", "bgp_irb", "l3", "l3_gw_crb", "mode_style", "peer_asn", "peer_ipv4_loopback", "static_route_irb", "vrf_name"}
                        filtered_data = {k: v for k, v in sorted_data.items() if k not in vlan_keys}
                        if filtered_data:
                            payload["data"] = filtered_data

                sorted_payload = dict(sorted(payload.items()))
                response = httpx.post(
                    base_url,
                    json=sorted_payload,
                    headers=headers,
                    verify=False,
                    timeout=30
                )

                if response.status_code not in [200, 201, 202, 204]:
                    return {
                        "success": False,
                        "data": {},
                        "message": f"Failed to create resource: {response.status_code} - {response.text}",
                        "error": "API_ERROR"
                    }

                data = response.json() if response.content else {}
                target_resource_id = data.get("id")
                created = True

            if assign_to:
                if not target_resource_id:
                    return {
                        "success": False,
                        "data": data,
                        "message": "No resource_id found for assignment",
                        "error": "VALIDATION_ERROR"
                    }

                assign_result = assign_resource(
                    blueprint_id=blueprint_id,
                    resource_id=target_resource_id,
                    targets=assign_to
                )

                return {
                    "success": assign_result["success"],
                    "data": {
                        "resource": {
                            "id": target_resource_id,
                            "label": label,
                            "group_id": group_id,
                            "resource_type": resource_type,
                            "value": value,
                            "created": created,
                        },
                        "assignment": assign_result.get("data", {})
                    },
                    "message": assign_result["message"],
                    "error": assign_result.get("error")
                }

            return {
                "success": True,
                "data": data,
                "message": (
                    "Resource create completed successfully"
                    if created else
                    "Resource already exists"
                )
            }

        elif action == "delete":
            if not resource_id:
                return {
                    "success": False,
                    "data": {},
                    "message": "resource_id is required for delete",
                    "error": "VALIDATION_ERROR"
                }

            response = httpx.delete(
                f"{base_url}/{resource_id}",
                headers=headers,
                verify=False,
                timeout=30
            )

        else:
            return {
                "success": False,
                "data": {},
                "message": f"Unsupported action: {action}",
                "error": "VALIDATION_ERROR"
            }

        if response.status_code not in [200, 201, 202, 204]:
            return {
                "success": False,
                "data": {},
                "message": f"Failed to {action} resource: {response.status_code} - {response.text}",
                "error": "API_ERROR"
            }

        data = response.json() if response.content else {}

        return {
            "success": True,
            "data": data,
            "message": f"Resource {action} completed successfully"
        }

    except Exception as e:
        logger.error(f"Error managing RA resource: {str(e)}")
        return {
            "success": False,
            "data": {},
            "message": str(e),
            "error": type(e).__name__
        }