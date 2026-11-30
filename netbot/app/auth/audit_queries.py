"""Lectura pública de metadatos de auditoría, sin exportar los detalles."""
from sqlalchemy import String, case, cast

from app.core.audit import audit_projection
from .models import AuthAuditEvent as Event


def audit_queries():
    resources = (
        (Event.action.startswith("ssid.plan.", autoescape=True), "ssid_plan", "plan_id"),
        (Event.action.startswith("wifi.ssid_vlan_change.", autoescape=True), "ssid_vlan_change_plan", "plan_id"),
        (Event.action.startswith("wifi.vlan_batch.", autoescape=True), "ssid_vlan_batch", "batch_id"),
        (Event.action.startswith("device.restart.", autoescape=True), "device_restart_plan", "plan_id"),
        (Event.action.startswith("wifi.scope.", autoescape=True), "wifi_scope", "scope_id"),
        (Event.action.startswith("wifi.fair_closure.", autoescape=True), "wifi_scope", "scope_id"),
        (Event.action.startswith("fair.catalog.", autoescape=True), "wifi_scope", "scope_id"),
        (Event.action.startswith("network.", autoescape=True), "network", "network_id"),
    )
    resource_type = case(*((match, kind) for match, kind, _ in resources), else_="user")
    resource_id = case(
        *((match, cast(Event.details[key].as_string(), String)) for match, _, key in resources),
        else_=cast(Event.target_id, String),
    )
    return [audit_projection("auth", Event.id, Event.created_at, Event.actor_id,
                             Event.action, Event.outcome, resource_type, resource_id)]
