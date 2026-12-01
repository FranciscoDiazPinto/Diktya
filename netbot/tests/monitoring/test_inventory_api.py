"""API de inventario y planos: permisos, paginación y validación de imágenes."""

import struct

from app.auth.models import Role, User
from app.auth.security import hash_password
from app.monitoring.inventory import persist_snapshot
from app.monitoring.models import MonitoredDevice
from app.monitoring.plans import sniff_image
from app.monitoring.schemas import DeviceState, DeviceType, InventoryDevice, InventorySnapshot
from datetime import datetime, timezone

import pytest

from app.core.errors import InvalidInput

BASE = "/api/v1/monitoring"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR" + struct.pack(">II", 800, 600) + b"\x08\x06\x00\x00\x00"
JPEG = b"\xff\xd8\xff\xe0\x00\x04\x00\x00\xff\xc0\x00\x11\x08" + struct.pack(">HH", 300, 400) + b"\x03" + b"\x00" * 9


@pytest.fixture()
def admin(client, admin_user, login):
    return login("admin@example.com", "admin-password")[1]


@pytest.fixture()
def viewer(client, viewer_user, login):
    return login("viewer@example.com", "viewer-password")[1]


def seed(db):
    persist_snapshot(db, "mock", InventorySnapshot(devices=[
        InventoryDevice(external_id="ap1", name="AP Hall", device_type=DeviceType.ACCESS_POINT, state=DeviceState.ONLINE),
        InventoryDevice(external_id="ap2", name="AP Sur", device_type=DeviceType.ACCESS_POINT, state=DeviceState.OFFLINE),
        InventoryDevice(external_id="sw", name="Switch", device_type=DeviceType.SWITCH, state=DeviceState.ONLINE),
    ]), datetime.now(timezone.utc), 30)
    db.commit()
    return {d.external_id: d.id for d in db.query(MonitoredDevice)}


def upload(client, headers, content=PNG, content_type="image/png", name="Hall"):
    return client.post(f"{BASE}/plans", params={"name": name}, content=content,
                       headers={**headers, "Content-Type": content_type})


def test_inventory_requires_monitoring_permission(client, db_session, login):
    assert client.get(f"{BASE}/devices").status_code == 401
    role = db_session.query(Role).filter_by(name="cliente").one()
    db_session.add(User(email="c@example.com", hashed_password=hash_password("cliente-pass"), roles=[role]))
    db_session.commit()
    headers = login("c@example.com", "cliente-pass")[1]
    for path in ("/devices", "/summary", "/alerts", "/health", "/plans"):
        assert client.get(BASE + path, headers=headers).status_code == 403


def test_viewer_reads_paginated_filtered_devices_and_summary(client, db_session, viewer):
    seed(db_session)
    page = client.get(f"{BASE}/devices", params={"limit": 2}, headers=viewer).json()
    assert (page["total"], len(page["items"]), page["items"][0]["name"]) == (3, 2, "AP Sur")
    only = client.get(f"{BASE}/devices", params={"type": "switch"}, headers=viewer).json()
    assert [d["name"] for d in only["items"]] == ["Switch"]
    assert client.get(f"{BASE}/devices", params={"limit": 999}, headers=viewer).status_code == 422
    summary = client.get(f"{BASE}/summary", headers=viewer).json()
    assert (summary["access_points_online"], summary["access_points_offline"]) == (1, 1)


def test_health_never_exposes_credentials(client, viewer):
    rows = client.get(f"{BASE}/health", headers=viewer).json()
    assert [r["source"] for r in rows] == ["mock"]
    assert rows[0]["status"] == "unavailable"


def test_plan_upload_placement_and_unplaced_listing(client, db_session, admin, viewer):
    ids = seed(db_session)
    created = upload(client, admin)
    assert created.status_code == 201
    plan = created.json()
    assert (plan["width"], plan["height"], plan["content_type"]) == (800, 600, "image/png")

    detail = client.get(f"{BASE}/plans/{plan['id']}", headers=viewer).json()
    assert {a["name"] for a in detail["unplaced"]} == {"AP Hall", "AP Sur"}  # sin ubicar, no omitidos

    url = f"{BASE}/plans/{plan['id']}/placements/{ids['ap2']}"
    assert client.put(url, json={"x": 0.25, "y": 0.5}, headers=admin).status_code == 204
    detail = client.get(f"{BASE}/plans/{plan['id']}", headers=viewer).json()
    assert detail["placed"][0]["state"] == "offline" and detail["placed"][0]["x"] == 0.25
    assert [a["name"] for a in detail["unplaced"]] == ["AP Hall"]

    image = client.get(f"{BASE}/plans/{plan['id']}/image", headers=viewer)
    assert image.content == PNG and image.headers["x-content-type-options"] == "nosniff"

    assert client.delete(url, headers=admin).status_code == 204
    assert client.delete(f"{BASE}/plans/{plan['id']}", headers=admin).status_code == 204
    assert client.get(f"{BASE}/plans/{plan['id']}", headers=viewer).status_code == 404


def test_only_managers_change_plans(client, db_session, admin, viewer):
    ids = seed(db_session)
    assert upload(client, viewer).status_code == 403
    plan = upload(client, admin).json()
    url = f"{BASE}/plans/{plan['id']}/placements/{ids['ap1']}"
    assert client.put(url, json={"x": 0.1, "y": 0.1}, headers=viewer).status_code == 403
    assert client.delete(f"{BASE}/plans/{plan['id']}", headers=viewer).status_code == 403


def test_placement_validation(client, db_session, admin):
    ids = seed(db_session)
    plan = upload(client, admin).json()
    base = f"{BASE}/plans/{plan['id']}/placements"
    assert client.put(f"{base}/{ids['ap1']}", json={"x": 1.5, "y": 0}, headers=admin).status_code == 422
    assert client.put(f"{base}/{ids['sw']}", json={"x": 0, "y": 0}, headers=admin).status_code == 400
    assert client.put(f"{base}/99999", json={"x": 0, "y": 0}, headers=admin).status_code == 404


def test_plan_upload_validates_format_and_size(client, admin):
    assert upload(client, admin, b"<svg xmlns='http://www.w3.org/2000/svg'/>").status_code == 400
    assert upload(client, admin, b"<svg/>", "image/svg+xml").status_code == 400
    assert upload(client, admin, PNG + b"\x00" * 5_242_880).status_code == 413


def test_sniff_reads_real_dimensions():
    assert sniff_image(PNG) == ("image/png", 800, 600)
    assert sniff_image(JPEG) == ("image/jpeg", 400, 300)
    with pytest.raises(InvalidInput):
        sniff_image(b"\xff\xd8\xff")


def test_fair_layout_publishes_only_placed_aps_and_existing_vlans(client, db_session, admin, viewer, monkeypatch):
    from pydantic import SecretStr
    from app.core.config import settings

    monkeypatch.setattr(settings, "unifi_inventory_mode", "mock")
    monkeypatch.setattr(settings, "ssid_security_profiles_json", SecretStr(
        '{"lab":{"type":"WPA2_PERSONAL","passphrase":"test-only-passphrase","bands":[5]}}'
    ))
    persist_snapshot(db_session, "mock", InventorySnapshot(devices=[
        InventoryDevice(external_id="ap-hall", name="AP Hall", device_type=DeviceType.ACCESS_POINT,
                        state=DeviceState.ONLINE),
        InventoryDevice(external_id="ap-norte", name="AP Norte", device_type=DeviceType.ACCESS_POINT,
                        state=DeviceState.ONLINE),
    ]), datetime.now(timezone.utc), 30)
    db_session.commit()
    ap_id = db_session.query(MonitoredDevice).filter_by(external_id="ap-hall").one().id
    prefix = "/api/v1/changes"
    payload = {"name": "Feria de prueba", "site_id": "demo-site"}
    assert client.post(f"{prefix}/fair-layouts", json=payload, headers=viewer).status_code == 403
    assert client.get(f"{prefix}/fair-layouts/sites", headers=admin).json()[0]["id"] == "demo-site"
    response = client.post(f"{prefix}/fair-layouts", json=payload, headers=admin)
    assert response.status_code == 201, response.text
    fair_id = response.json()["id"]
    assert client.get(f"{prefix}/wifi-scopes", headers=admin).json() == []
    general_id = upload(client, admin).json()["id"]
    plan = client.post(f"{BASE}/plans", params={"name": "Pabellón", "fair_id": fair_id}, content=PNG,
                       headers={**admin, "Content-Type": "image/png"}).json()
    assert plan["fair_id"] == fair_id
    for plan_id in (general_id, plan["id"]):
        assert client.put(f"{BASE}/plans/{plan_id}/placements/{ap_id}", headers=admin,
                          json={"x": 0.4, "y": 0.6}).status_code == 204
    assert len(client.get(f"{BASE}/plans/{general_id}", headers=viewer).json()["placed"]) == 1

    fair_path = f"{prefix}/fair-layouts/{fair_id}"
    options = client.get(f"{fair_path}/options", headers=admin)
    assert options.status_code == 200, options.text
    resources = options.json()
    assert [ap["id"] for ap in resources["aps"]] == ["ap-hall"]
    network = {key: resources["networks"][0][key] for key in ("id", "tag", "parent_interface")}
    publish = {"ap_ids": ["ap-hall"], "networks": [network], "security_profiles": ["lab"]}
    assert client.post(f"{fair_path}/publish", json={**publish, "ap_ids": ["ap-norte"]},
                       headers=admin).status_code == 400
    assert client.post(f"{fair_path}/publish", json={**publish, "networks": [{**network, "tag": 999}]},
                       headers=admin).status_code == 400
    response = client.post(f"{fair_path}/publish", json=publish, headers=admin)
    assert response.status_code == 201, response.text
    scope_id = response.json()["id"]
    assert client.get(f"{prefix}/wifi-scopes", headers=admin).json()[0]["id"] == scope_id
    assert client.get(f"{prefix}/fair-layouts", headers=admin).json()[0]["scope_id"] == scope_id
    assert client.post(f"{fair_path}/publish", json=publish, headers=admin).status_code == 409
