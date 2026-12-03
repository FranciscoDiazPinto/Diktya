"""Encrypted, bounded delivery of credentials for an attributed SSID creation."""

import asyncio
import base64
import json
import smtplib
import ssl
from email.message import EmailMessage

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select, update

from app.auth.audit import record_event
from app.auth.permissions import Permission
from app.auth.service import execution_actor
from app.core.errors import ApplicationError, ServiceUnavailable
from app.networks.support_schemas import WifiCredential
from app.networks.wifi_qr import wifi_qr_data_url

from .csv_service import as_utc, utc_now
from .models import SsidPlan
from .ssid_schemas import SsidDeliveryDetails, SsidProposal


def _cipher(settings):
    key = settings.ssid_delivery_key
    try:
        return Fernet(key.get_secret_value().encode("ascii")) if key else None
    except (TypeError, ValueError):
        return None


def require_delivery_config(settings):
    cipher = _cipher(settings)
    if cipher is None or not settings.smtp_host or not settings.smtp_starttls or not settings.smtp_from:
        raise ServiceUnavailable("El envío de QR requiere SSID_DELIVERY_KEY, SMTP_FROM y SMTP con STARTTLS.")
    return cipher


def seal_delivery(settings, plan_id, details):
    cipher = require_delivery_config(settings)
    return cipher.encrypt(json.dumps({
        "plan_id": plan_id, "recipient": str(details.recipient),
        "passphrase": details.passphrase.get_secret_value(),
    }).encode())


def open_delivery(settings, plan):
    try:
        cipher = _cipher(settings)
        if cipher is None or not plan.delivery_payload:
            raise ValueError()
        envelope = json.loads(cipher.decrypt(plan.delivery_payload))
        if envelope.pop("plan_id") != plan.id:
            raise ValueError()
        return SsidDeliveryDetails.model_validate(envelope)
    except (InvalidToken, ValueError, TypeError, KeyError):
        raise ServiceUnavailable("No se pudieron abrir las credenciales temporales del plan.") from None


class DeliveryUncertain(Exception):
    """SMTP might have accepted the message before disconnecting."""


def send_qr(settings, plan_id, proposal, external_id, site_id, details):
    require_delivery_config(settings)
    credential = WifiCredential(
        site=site_id, external_id=external_id, ssid=proposal.ssid,
        security="wpa2-personal", passphrase=details.passphrase,
    )
    svg = base64.b64decode(wifi_qr_data_url(credential).split(",", 1)[1])
    message = EmailMessage()
    message["From"], message["To"] = settings.smtp_from, str(details.recipient)
    message["Subject"] = f"Acceso Wi-Fi · {proposal.ssid}"
    message["Message-ID"] = f"<ssid-{plan_id}@{settings.smtp_from.rsplit('@', 1)[-1]}>"
    message.set_content(f"Escanea el código QR adjunto para conectarte a {proposal.ssid}.")
    message.add_attachment(svg, maintype="image", subtype="svg+xml", filename="acceso-wifi.svg")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds) as client:
        client.starttls(context=ssl.create_default_context())
        if settings.smtp_username:
            client.login(settings.smtp_username, settings.smtp_password.get_secret_value() if settings.smtp_password else "")
        try:
            client.send_message(message)
        except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused, smtplib.SMTPDataError):
            raise
        except (smtplib.SMTPException, OSError):
            raise DeliveryUncertain() from None


async def deliver_pending(db, service, limit):
    now = utc_now()
    db.execute(update(SsidPlan).where(SsidPlan.delivery_payload.is_not(None), (
        (SsidPlan.delivery_expires_at <= now)
        | ((SsidPlan.status == "preview") & (SsidPlan.expires_at <= now))
        | SsidPlan.status.in_(("cancelled", "expired", "rejected", "failed", "partial"))
    )).values(delivery_payload=None, delivery_status="expired"),
        execution_options={"synchronize_session": False})
    db.commit()
    db.expire_all()
    ids = list(db.scalars(select(SsidPlan.id).where(
        SsidPlan.status == "completed", SsidPlan.delivery_status == "queued",
        SsidPlan.delivery_expires_at > now,
    ).order_by(SsidPlan.created_at).limit(limit)))
    db.rollback()
    for plan_id in ids:
        claim = db.execute(update(SsidPlan).where(
            SsidPlan.id == plan_id, SsidPlan.status == "completed",
            SsidPlan.delivery_status == "queued", SsidPlan.delivery_expires_at > utc_now(),
        ).values(delivery_status="sending"), execution_options={"synchronize_session": False})
        db.commit()
        if claim.rowcount != 1:
            continue
        plan = db.get(SsidPlan, plan_id, populate_existing=True)
        status = "failed"
        try:
            actor = execution_actor(db, plan.owner_id)
            scope = service.scope(actor, plan.scope_id, Permission.CHANGES_EXECUTE)
            details = open_delivery(service.settings, plan)
            row, = [row for row in plan.rows if row["row_number"] in plan.selection]
            proposal = SsidProposal.model_validate(row["proposal"])
            result, = plan.execution_results
            if result["status"] != "verified_configuration" or not scope.accepts_changes:
                raise ServiceUnavailable("Entrega de credenciales no autorizada.")
            site_id, external_id = scope.site_id, result["external_id"]
            db.rollback()
            if not await service.writer.verify(site_id, external_id, proposal):
                raise ServiceUnavailable("La configuración del SSID no se pudo confirmar antes del envío.")
            scope = service.scope(actor, plan.scope_id, Permission.CHANGES_EXECUTE)
            if not scope.accepts_changes or scope.site_id != site_id or as_utc(plan.delivery_expires_at) <= utc_now():
                raise ServiceUnavailable("Cambió el ámbito antes del envío.")
            db.rollback()
            await asyncio.to_thread(send_qr, service.settings, plan_id, proposal, external_id, site_id, details)
            status = "sent"
        except DeliveryUncertain:
            status = "uncertain"
        except (ApplicationError, smtplib.SMTPException, OSError, ValueError, KeyError):
            pass
        values = {"delivery_status": status}
        if status in ("sent", "uncertain"):
            values["delivery_payload"] = None
        persisted = db.execute(update(SsidPlan).where(
            SsidPlan.id == plan_id, SsidPlan.delivery_status == "sending",
        ).values(**values))
        if persisted.rowcount == 1:
            record_event(db, "ssid.delivery.result", source="worker",
                         outcome="success" if status == "sent" else "failure",
                         details={"plan_id": plan_id, "status": status})
        db.commit()
        db.expire_all()
