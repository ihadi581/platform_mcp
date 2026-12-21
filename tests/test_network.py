from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import create_user, csrf_header, login, logout, setup_super_admin


def test_dashboard_blueprints_devices_topology_and_anomalies(client, fake_apstra):
    setup_super_admin(client)

    dashboard = client.get("/api/network/dashboard")
    assert dashboard.status_code == 200
    data = dashboard.json()
    assert data["configured"] is True
    assert data["stats"]["total_blueprints"] == 2
    assert data["stats"]["active_blueprints"] == 1
    assert data["stats"]["total_devices"] == 6
    assert data["stats"]["anomalies"] == 2

    blueprints = client.get("/api/network/blueprints").json()
    assert {item["id"] for item in blueprints["items"]} == {"bp1", "bp2"}

    detail = client.get("/api/network/blueprints/bp1")
    assert detail.status_code == 200
    assert detail.json()["counts"]["devices"] == 3

    devices = client.get("/api/network/blueprints/bp1/devices").json()
    assert len(devices["items"]) == 3
    assert devices["items"][0]["connected"] is True

    topology = client.get("/api/network/blueprints/bp1/topology").json()
    assert topology["summary"]["nodes"] == 3
    assert topology["summary"]["edges"] == 2
    assert len(topology["unresolved"]) == 0

    anomalies = client.get("/api/network/blueprints/bp1/anomalies", params={"severity": "critical"}).json()
    assert len(anomalies["items"]) == 1
    assert anomalies["items"][0]["device"] == "leaf2"


def test_deployment_workflow_and_history(client, fake_apstra):
    setup_super_admin(client)
    history = client.get("/api/network/blueprints/bp1/deployments").json()
    assert history["pending_changes_supported"] is False

    response = client.post(
        "/api/network/blueprints/bp1/deploy",
        json={"description": "Deploy fabric update", "staging_version": 4, "confirm": True},
        headers=csrf_header(client),
    )
    assert response.status_code == 200, response.text
    assert any(call["tool"] == "deploy" for call in fake_apstra)

    after = client.get("/api/network/blueprints/bp1/deployments").json()
    assert len(after["items"]) >= 1
    assert after["items"][0]["staging_version"] == 4


def test_confirmation_required_for_writes(client, fake_apstra):
    setup_super_admin(client)
    response = client.post(
        "/api/network/blueprints",
        json={"kind": "freeform", "blueprint_name": "New Fabric", "confirm": False},
        headers=csrf_header(client),
    )
    assert response.status_code == 400
    assert "confirmation" in response.json()["detail"].lower()


def test_blueprint_create_and_delete_calls_mcp(client, fake_apstra):
    setup_super_admin(client)
    create = client.post(
        "/api/network/blueprints",
        json={"kind": "freeform", "blueprint_name": "New Fabric", "confirm": True},
        headers=csrf_header(client),
    )
    assert create.status_code == 200
    assert any(call["tool"] == "create_freeform_blueprint" for call in fake_apstra)

    delete = client.request(
        "DELETE",
        "/api/network/blueprints/bp1",
        json={"confirm": True},
        headers=csrf_header(client),
    )
    assert delete.status_code == 200
    assert any(call["tool"] == "delete_blueprint" for call in fake_apstra)


def test_network_write_permissions_and_csrf(client, fake_apstra):
    setup_super_admin(client)
    create_user(client, "viewer_net", "VIEWER")
    create_user(client, "operator_net", "NETWORK_OPERATOR")
    logout(client)

    with TestClient(app) as viewer:
        assert login(viewer, "viewer_net").status_code == 200
        denied = viewer.post(
            "/api/network/blueprints",
            json={"kind": "freeform", "blueprint_name": "Nope", "confirm": True},
            headers=csrf_header(viewer),
        )
        assert denied.status_code == 403
        assert viewer.get("/api/network/blueprints").status_code == 200

    with TestClient(app) as operator:
        assert login(operator, "operator_net").status_code == 200
        allowed = operator.post(
            "/api/configuration/blueprints/bp1/p2p-links",
            json={
                "hostname_a": "spine1",
                "hostname_b": "leaf1",
                "ifname_a": "xe-0/0/0",
                "ifname_b": "xe-0/0/1",
                "speed": "10g",
                "confirm": True,
            },
            headers=csrf_header(operator),
        )
        assert allowed.status_code == 200, allowed.text
        restricted = operator.request(
            "DELETE",
            "/api/network/blueprints/bp1",
            json={"confirm": True},
            headers=csrf_header(operator),
        )
        assert restricted.status_code == 403

    setup_client = TestClient(app)
    with setup_client as super_client:
        assert login(super_client, "rootadmin").status_code == 200
        missing_csrf = super_client.post(
            "/api/network/blueprints/bp1/deploy",
            json={"description": "x", "staging_version": 1, "confirm": True},
        )
        assert missing_csrf.status_code == 403


def test_admin_cannot_deploy(client, fake_apstra):
    setup_super_admin(client)
    create_user(client, "admin_net", "ADMIN")
    logout(client)
    with TestClient(app) as admin:
        assert login(admin, "admin_net").status_code == 200
        response = admin.post(
            "/api/network/blueprints/bp1/deploy",
            json={"description": "x", "staging_version": 1, "confirm": True},
            headers=csrf_header(admin),
        )
        assert response.status_code == 403


def test_configuration_read_endpoints(client, fake_apstra):
    setup_super_admin(client)
    pools = client.get("/api/configuration/resource-pools/asn-pools")
    assert pools.status_code == 200
    assert pools.json()["items"][0]["label"] == "resource-1"
    assert client.get("/api/configuration/resource-pools/not-a-type").status_code == 400

    groups = client.get("/api/configuration/blueprints/bp1/resource-groups")
    assert groups.status_code == 200
    assert groups.json()["items"]

    allocations = client.get("/api/configuration/blueprints/bp1/resource-allocations")
    assert allocations.status_code == 200

    generators = client.get("/api/configuration/blueprints/bp1/resource-generators")
    assert generators.status_code == 200

    templates = client.get("/api/configuration/blueprints/bp1/config-templates")
    assert templates.status_code == 200
    assert templates.json()["items"][0]["label"] == "junos.jinja"

    template = client.get("/api/configuration/blueprints/bp1/config-templates/junos.jinja")
    assert template.status_code == 200
    assert template.json()["template"]["label"] == "junos.jinja"

    resources = client.get("/api/configuration/blueprints/bp1/allocated-resources")
    assert resources.status_code == 200
