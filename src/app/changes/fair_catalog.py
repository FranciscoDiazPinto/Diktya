"""Read-only UniFi discovery for a fair, with explicit local publication."""
import logging
from datetime import datetime

from sqlalchemy import select

from app.auth.access import require_user_permission
from app.auth.audit import record_event
from app.auth.permissions import Permission
from app.core.errors import Conflict, NotFound, ServiceUnavailable
from app.networks.schemas import NetworkCreate
from app.networks.service import create_network, registered_fair_broadcasts

from .csv_service import utc_now
from .fair_closure import lock_fair_scope, require_open_scope
from .models import WifiScope

logger = logging.getLogger(__name__)


def _scope(db, scope_id):
    scope = db.get(WifiScope, scope_id, populate_existing=True)
    if scope is None:
        raise NotFound('Ámbito de feria no encontrado.')
    return scope


def _boundary(scope):
    return {
        'site': scope.site_id,
        'event': scope.resources['event_name'],
        'vlans': {row['id']: row['tag'] for row in scope.resources['networks']},
    }


async def _read(inventory, boundary):
    remote = await inventory.read(boundary['site'])
    if remote['simulated'] or remote['source'] != 'unifi' or remote['site_id'] != boundary['site']:
        raise ServiceUnavailable('El catálogo requiere un inventario UniFi real del sitio.')
    tags = {row['id']: row['tag'] for row in remote['networks']}
    eligible = {}
    for row in remote['ssids']:
        tag = boundary['vlans'].get(row['network_id'])
        if (tag is not None and tags.get(row['network_id']) == tag
                and 1 <= len(row['id']) <= 160 and 1 <= len(row['ssid']) <= 64):
            eligible[row['id']] = {'ssid': row['ssid'], 'vlan_tag': tag, 'network_id': row['network_id']}
    return [row['id'] for row in remote['ssids']], eligible


def catalog_status(db, actor, scope_id):
    require_user_permission(db, actor, Permission.NETWORKS_MANAGE)
    scope = _scope(db, scope_id)
    sync = scope.catalog_sync
    if sync is None:
        return {'status': 'not_started' if scope.accepts_changes else 'closed', 'candidates': []}
    if not scope.accepts_changes or utc_now() >= datetime.fromisoformat(sync['ends_at']):
        status = 'closed'
    elif _boundary(scope) != sync['boundary']:
        status = 'scope_changed'
    else:
        status = 'active'
    return {
        'status': status,
        'started_at': sync['started_at'],
        'ends_at': sync['ends_at'],
        'last_read_at': sync['last_read_at'],
        'candidates': [
            {'external_id': external_id, **candidate}
            for external_id, candidate in sorted(sync['candidates'].items())
        ],
    }


async def start_catalog(db, actor, scope_id, ends_at, inventory):
    require_user_permission(db, actor, Permission.NETWORKS_MANAGE)
    scope = _scope(db, scope_id)
    if scope.catalog_sync is not None or not scope.accepts_changes or ends_at <= utc_now():
        raise Conflict('La feria debe estar abierta, sin lectura inicial y con fecha de término futura.')
    boundary = _boundary(scope)
    db.rollback()
    baseline, _ = await _read(inventory, boundary)
    require_open_scope(db, scope_id)
    require_user_permission(db, actor, Permission.NETWORKS_MANAGE)
    scope = _scope(db, scope_id)
    now = utc_now()
    if scope.catalog_sync is not None or _boundary(scope) != boundary or ends_at <= now:
        raise Conflict('Cambió el ámbito o terminó el plazo de la feria.')
    scope.catalog_sync = {
        'boundary': boundary, 'baseline': baseline, 'candidates': {},
        'started_at': now.isoformat(), 'last_read_at': now.isoformat(), 'ends_at': ends_at.isoformat(),
    }
    record_event(db, 'fair.catalog.started', actor_id=actor.id, details={'scope_id': scope_id})
    db.commit()
    return catalog_status(db, actor, scope_id)


async def _refresh(db, scope_id, inventory):
    scope = _scope(db, scope_id)
    sync = scope.catalog_sync
    if (sync is None or not scope.accepts_changes or _boundary(scope) != sync['boundary']
            or utc_now() >= datetime.fromisoformat(sync['ends_at'])):
        return
    db.rollback()
    _, observed = await _read(inventory, sync['boundary'])
    now = utc_now()
    scope = _scope(db, scope_id)
    if (not scope.accepts_changes or scope.catalog_sync != sync or _boundary(scope) != sync['boundary']
            or now >= datetime.fromisoformat(sync['ends_at'])):
        return
    lock_fair_scope(db, scope_id)
    scope = _scope(db, scope_id)
    if (not scope.accepts_changes or scope.catalog_sync != sync or _boundary(scope) != sync['boundary']
            or utc_now() >= datetime.fromisoformat(sync['ends_at'])):
        return
    baseline = set(sync['baseline'])
    registered = registered_fair_broadcasts(db, sync['boundary']['site'], sync['boundary']['event'])
    candidates = {
        external_id: {**row, 'present': False, 'registered': external_id in registered}
        for external_id, row in sync['candidates'].items()
    }
    for external_id, row in observed.items():
        if external_id not in baseline or external_id in registered:
            candidates[external_id] = {
                **row, 'present': True,
                'registered': external_id in registered,
            }
    scope.catalog_sync = {**sync, 'candidates': candidates, 'last_read_at': now.isoformat()}
    db.commit()


async def refresh_catalogs(session_factory, inventory):
    with session_factory() as db:
        scope_ids = list(db.scalars(select(WifiScope.id).where(
            WifiScope.accepts_changes.is_(True), WifiScope.catalog_sync.is_not(None),
        )))
    for scope_id in scope_ids:
        with session_factory() as db:
            try:
                await _refresh(db, scope_id, inventory)
            except ServiceUnavailable:
                logger.warning('Lectura de catálogo no disponible para el ámbito %s', scope_id)


async def approve_candidate(db, actor, scope_id, external_id, expected, inventory):
    status = catalog_status(db, actor, scope_id)
    candidate = next((row for row in status['candidates'] if row['external_id'] == external_id), None)
    if status['status'] != 'active' or not candidate or not candidate['present'] or candidate['registered']:
        raise Conflict('El SSID no está disponible para incorporar.')
    if any(candidate[key] != value for key, value in expected.items()):
        raise Conflict('La lectura del SSID cambió. Revisa la lista antes de incorporarlo.')
    sync = _scope(db, scope_id).catalog_sync
    db.rollback()
    _, observed = await _read(inventory, sync['boundary'])
    require_open_scope(db, scope_id)
    scope = _scope(db, scope_id)
    require_user_permission(db, actor, Permission.NETWORKS_MANAGE)
    latest = scope.catalog_sync
    if (latest is None or latest['boundary'] != sync['boundary'] or _boundary(scope) != sync['boundary']
            or utc_now() >= datetime.fromisoformat(latest['ends_at'])
            or latest['candidates'].get(external_id) != sync['candidates'].get(external_id)
            or observed.get(external_id) != {**expected, 'network_id': candidate['network_id']}):
        raise Conflict('La lectura del SSID cambió. Revisa la lista antes de incorporarlo.')
    scope.catalog_sync = {**latest, 'candidates': {
        **latest['candidates'], external_id: {**latest['candidates'][external_id], 'registered': True},
    }}
    db.flush()
    return create_network(NetworkCreate(
        name=expected['ssid'], ssid=expected['ssid'], vlan_tag=expected['vlan_tag'],
        site=scope.site_id, event_name=scope.resources['event_name'], external_id=external_id,
    ), db, actor)
