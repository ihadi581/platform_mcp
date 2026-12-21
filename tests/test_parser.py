import json

from app.services.mcp_result import (
    is_active_blueprint,
    normalize_anomaly,
    normalize_device,
    normalize_link,
    parse_mcp_output,
)


def test_parse_success_json():
    result = parse_mcp_output(f"✅ Retrieved 1 system\n\n{json.dumps({'items': [{'id': 's1'}]})}")
    assert result.ok
    assert result.message == "Retrieved 1 system"
    assert result.data["items"][0]["id"] == "s1"


def test_parse_success_markdown_table():
    result = parse_mcp_output(
        "✅ Retrieved 2 blueprints\n\n| ID | Label | Status |\n|---|---|---|\n| bp1 | Fabric A | active |\n| bp2 | Fabric B | staging |"
    )
    assert result.ok
    assert result.data == [
        {"id": "bp1", "label": "Fabric A", "status": "active"},
        {"id": "bp2", "label": "Fabric B", "status": "staging"},
    ]


def test_parse_error_and_info():
    error = parse_mcp_output("❌ AUTH_ERROR: Authentication failed")
    assert not error.ok
    assert error.error_type == "AUTH_ERROR"
    assert error.message == "Authentication failed"

    info = parse_mcp_output("ℹ️ No systems found in blueprint")
    assert info.ok
    assert info.data is None


def test_normalize_device_link_and_anomaly():
    device = normalize_device(
        {
            "id": "s1",
            "hostname": "spine1",
            "management_ip": "10.0.0.1",
            "status": "connected",
            "role": "spine",
            "device_profile": {"label": "Juniper_vQFX"},
        }
    )
    assert device["hostname"] == "spine1"
    assert device["connected"] is True
    assert device["model"] == "Juniper_vQFX"

    link = normalize_link(
        {
            "id": "l1",
            "label": "spine1_to_leaf1",
            "status": "up",
            "endpoints": [
                {"system": {"id": "s1", "hostname": "spine1"}, "interface": {"if_name": "xe-0/0/0"}},
                {"system": {"id": "s2", "hostname": "leaf1"}, "interface": {"if_name": "xe-0/0/1"}},
            ],
        },
        "p2p",
    )
    assert link["type"] == "p2p"
    assert link["endpoints"][0]["ifname"] == "xe-0/0/0"

    anomaly = normalize_anomaly(
        {"id": "a1", "severity": "CRITICAL", "description": "BGP down", "system": {"hostname": "leaf2"}}
    )
    assert anomaly["severity"] == "critical"
    assert anomaly["device"] == "leaf2"


def test_active_blueprint_helper():
    assert is_active_blueprint("active")
    assert is_active_blueprint("Deployed")
    assert not is_active_blueprint("staging")


def test_parse_json_encoded_markdown_table():
    # apstra_mcp.get_bp wraps the markdown table with json.dumps, which
    # produces a quoted string with escaped newlines.
    raw = "✅ Retrieved 1 blueprints\n\n" + json.dumps(
        "| ID | Label | Status |\n|---|---|---|\n| bp1 | test | created |\n"
    )
    result = parse_mcp_output(raw)
    assert result.ok
    assert result.data == [{"id": "bp1", "label": "test", "status": "created"}]
