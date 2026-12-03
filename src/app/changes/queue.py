"""Cola durable de trabajos: contrato público para el agente de cambios.

Los planes confirmados viven en las tablas de este módulo; el worker solo recibe
identificadores y nunca consulta estas tablas directamente.
"""
from datetime import datetime, timezone

from sqlalchemy import case, delete, select, update
from sqlalchemy.orm import Session, aliased

from app.auth.audit import record_event

from .models import DeviceRestartPlan, SsidPlan, SsidVlanChangePlan, WifiWriteLease

KINDS = {"ssid": SsidPlan, "vlan": SsidVlanChangePlan, "restart": DeviceRestartPlan}


def confirmed_ids(db: Session, kind: str, limit: int = 20) -> list[str]:
    """Aprobaciones pendientes de ejecución, la más antigua primero."""
    model = KINDS[kind]
    statement = select(model.id).where(
        model.status == "confirmed", model.expires_at > datetime.now(timezone.utc),
    )
    if kind == 'vlan':
        predecessor = aliased(SsidVlanChangePlan)
        completed = select(predecessor.id).where(
            predecessor.id == model.predecessor_id, predecessor.status == 'completed',
        ).exists()
        statement = statement.where(model.predecessor_id.is_(None) | completed)
    return list(db.scalars(statement.order_by(model.confirmed_at).limit(limit)))



def interrupted_ids(db: Session, kind: str, before: datetime, limit: int = 20) -> list[str]:
    """Trabajos que quedaron `executing` tras una interrupción del worker."""
    model = KINDS[kind]
    return list(db.scalars(select(model.id).where(model.status == "executing", model.execution_started_at < before)
                           .limit(limit)))


def release_finished_batch_leases(db: Session) -> int:
    """Una VLAN del lote sigue reservada hasta resolver todas sus filas."""
    db.flush()
    unfinished = select(SsidVlanChangePlan.id).where(
        SsidVlanChangePlan.batch_id == WifiWriteLease.vlan_batch_id,
        SsidVlanChangePlan.status.in_(('confirmed', 'executing', 'uncertain', 'rollback_failed')),
    ).exists()
    result = db.execute(delete(WifiWriteLease).where(
        WifiWriteLease.vlan_batch_id.is_not(None), ~unfinished,
    ), execution_options={'synchronize_session': False})
    return result.rowcount or 0


def release_pending_plan_leases(db: Session, kind: str, plan_ids: list[str]) -> None:
    column = {'ssid': WifiWriteLease.plan_id, 'vlan': WifiWriteLease.vlan_plan_id}.get(kind)
    if column is not None and plan_ids:
        db.execute(delete(WifiWriteLease).where(column.in_(plan_ids)))
        if kind == 'vlan':
            release_finished_batch_leases(db)


def expire_approvals(db: Session, now: datetime) -> int:
    """Retira aprobaciones vencidas de la cola, sin tocar trabajos ya iniciados."""
    count = 0
    for kind, model in KINDS.items():
        values = {'status': 'expired'}
        if kind == 'ssid':
            values.update(delivery_payload=None, delivery_status=case(
                (model.delivery_status == 'pending', 'expired'), else_=model.delivery_status,
            ))
        rows = db.execute(update(model).where(model.status == 'confirmed', model.expires_at <= now)
                          .values(**values).returning(model.id, model.owner_id),
                          execution_options={'synchronize_session': False}).all()
        release_pending_plan_leases(db, kind, [plan_id for plan_id, _ in rows])
        for plan_id, owner in rows:
            record_event(db, 'change.approval.expired', actor_id=owner, source='worker',
                         details={'kind': kind, 'plan_id': plan_id})
        count += len(rows)
    return count


def reject_approval(db: Session, kind: str, plan_id: str, reason: str) -> None:
    """Solo un rechazo definitivo y previo a ejecutar invalida la aprobación."""
    model = KINDS[kind]
    owner = db.scalar(update(model).where(model.id == plan_id, model.status == 'confirmed')
                      .values(status='rejected').returning(model.owner_id),
                      execution_options={'synchronize_session': False})
    if owner is not None:
        release_pending_plan_leases(db, kind, [plan_id])
        record_event(db, 'change.approval.rejected', actor_id=owner, source='worker', outcome='denied',
                     details={'kind': kind, 'plan_id': plan_id, 'reason': reason})
