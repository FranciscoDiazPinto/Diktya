from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import AwareDatetime, BaseModel, Field

from app.auth.dependencies import require_permission
from app.auth.models import User
from app.auth.permissions import Permission
from app.core.database import get_db
from app.monitoring.dependencies import MonitoringServiceDep
from app.core.config import Settings, get_settings

from .schemas import AvailableVlan, VlanReservationCreate, VlanReservationRead
from .service import (InventoryUnavailable, ReservationAlreadyReleased, ReservationNotFound, VlanConflict,
                      VlanReservationService)

from .csv_service import CsvImportService
from .fair_closure import confirm_fair_closure, preview_fair_closure
from .fair_catalog import approve_candidate, catalog_status, start_catalog
from .wifi_inventory import WifiInventory
from .csv_schemas import CsvImportRead, CsvImportSummary, CsvConfirm, CsvLimits
from .dependencies import get_csv_service, read_csv_body

router = APIRouter(prefix="/changes", tags=["changes"])


@router.get("/wifi-scopes/{scope_id}/closure-preview")
def fair_closure_preview(
    scope_id: int,
    actor: User = Depends(require_permission(Permission.NETWORKS_MANAGE.value)),
    db: Session = Depends(get_db),
):
    return preview_fair_closure(db, actor, scope_id)


class FairClosureConfirm(BaseModel):
    revision: str = Field(pattern=r"^[0-9a-f]{64}$")


@router.post("/wifi-scopes/{scope_id}/closure-confirm")
def fair_closure_confirm(
    scope_id: int,
    payload: FairClosureConfirm,
    actor: User = Depends(require_permission(Permission.NETWORKS_MANAGE.value)),
    db: Session = Depends(get_db),
):
    return confirm_fair_closure(db, actor, scope_id, payload.revision)


class FairCatalogStart(BaseModel):
    ends_at: AwareDatetime


class FairCatalogApproval(BaseModel):
    external_id: str = Field(min_length=1, max_length=160)
    ssid: str = Field(min_length=1, max_length=64)
    vlan_tag: int = Field(ge=1, le=4094)


@router.get("/wifi-scopes/{scope_id}/catalog")
def read_fair_catalog(
    scope_id: int,
    actor: User = Depends(require_permission(Permission.NETWORKS_MANAGE.value)),
    db: Session = Depends(get_db),
):
    return catalog_status(db, actor, scope_id)


@router.post("/wifi-scopes/{scope_id}/catalog/start")
async def start_fair_catalog(
    scope_id: int,
    payload: FairCatalogStart,
    actor: User = Depends(require_permission(Permission.NETWORKS_MANAGE.value)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return await start_catalog(db, actor, scope_id, payload.ends_at, WifiInventory(settings))


@router.post("/wifi-scopes/{scope_id}/catalog/approve", status_code=201)
async def approve_fair_catalog_candidate(
    scope_id: int,
    payload: FairCatalogApproval,
    actor: User = Depends(require_permission(Permission.NETWORKS_MANAGE.value)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return await approve_candidate(db, actor, scope_id, payload.external_id,
                                   {'ssid': payload.ssid, 'vlan_tag': payload.vlan_tag}, WifiInventory(settings))


@router.get("/csv-imports/options", response_model=CsvLimits)
def csv_options(_actor: User = Depends(require_permission(Permission.VLAN_RESERVE.value)),
                settings: Settings = Depends(get_settings)):
    return CsvLimits(max_bytes=settings.csv_max_bytes, max_rows=settings.csv_max_rows,
                     ttl_seconds=settings.csv_preview_ttl_seconds)


@router.get("/csv-imports", response_model=list[CsvImportSummary])
def csv_imports(actor: User = Depends(require_permission(Permission.VLAN_RESERVE.value)),
                service: CsvImportService = Depends(get_csv_service),
                limit: int = Query(default=25, ge=1, le=100), offset: int = Query(default=0, ge=0)):
    return service.list_imports(actor, limit, offset)


@router.post("/csv-imports", response_model=CsvImportRead, status_code=201,
             openapi_extra={"requestBody": {"required": True, "content": {"text/csv": {"schema": {"type": "string", "format": "binary"}}}}})
async def upload_csv(actor: User = Depends(require_permission(Permission.VLAN_RESERVE.value)),
                      service: CsvImportService = Depends(get_csv_service),
                      filename: str = Query(default="import.csv", min_length=1, max_length=160),
                      content: bytes = Depends(read_csv_body)):
    return await service.preview(content, filename, actor)


@router.get("/csv-imports/{import_id}", response_model=CsvImportRead)
def csv_import(import_id: UUID, actor: User = Depends(require_permission(Permission.VLAN_RESERVE.value)),
                service: CsvImportService = Depends(get_csv_service)):
    return service.get(str(import_id), actor)


@router.post("/csv-imports/{import_id}/confirm", response_model=CsvImportRead)
async def confirm_csv(import_id: UUID, payload: CsvConfirm,
                       actor: User = Depends(require_permission(Permission.VLAN_RESERVE.value)),
                       service: CsvImportService = Depends(get_csv_service)):
    return await service.confirm(str(import_id), payload, actor)


@router.post("/csv-imports/{import_id}/cancel", response_model=CsvImportRead)
def cancel_csv(import_id: UUID, actor: User = Depends(require_permission(Permission.VLAN_RESERVE.value)),
                service: CsvImportService = Depends(get_csv_service)):
    return service.cancel(str(import_id), actor)


def _service(monitoring: MonitoringServiceDep, db: Session) -> VlanReservationService:
    return VlanReservationService(monitoring, db, get_settings().vlan_reservation_ttl_hours)


@router.get("/vlan-options", response_model=list[AvailableVlan])
async def vlan_options(monitoring: MonitoringServiceDep,
                       _user: User = Depends(require_permission(Permission.MONITORING_READ.value)),
                       db: Session = Depends(get_db)):
    try:
        return await _service(monitoring, db).available_vlans()
    except InventoryUnavailable:
        raise HTTPException(status_code=503, detail="Inventario VLAN no disponible.") from None


@router.get("/vlan-reservations", response_model=list[VlanReservationRead])
def list_reservations(monitoring: MonitoringServiceDep,
                      _user: User = Depends(require_permission(Permission.VLAN_RESERVE.value)),
                      db: Session = Depends(get_db)):
    return _service(monitoring, db).list_active()


@router.get("/vlan-reservations/mine/expired", response_model=list[VlanReservationRead])
def list_my_expired_reservations(
    monitoring: MonitoringServiceDep,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: User = Depends(require_permission(Permission.VLAN_RESERVE.value)),
    db: Session = Depends(get_db),
):
    return _service(monitoring, db).list_my_expired(actor, limit, offset)


@router.post("/vlan-reservations", response_model=VlanReservationRead, status_code=201)
async def create_reservation(payload: VlanReservationCreate, monitoring: MonitoringServiceDep,
                             user: User = Depends(require_permission(Permission.VLAN_RESERVE.value)),
                             db: Session = Depends(get_db)):
    try:
        return await _service(monitoring, db).create(payload, user)
    except InventoryUnavailable:
        raise HTTPException(status_code=503, detail="Inventario VLAN no disponible.") from None
    except VlanConflict as conflict:
        raise HTTPException(status_code=409, detail=conflict.detail) from None


@router.post("/vlan-reservations/{reservation_id}/release", response_model=VlanReservationRead)
def release_reservation(reservation_id: int, monitoring: MonitoringServiceDep,
                        user: User = Depends(require_permission(Permission.VLAN_RESERVE.value)),
                        db: Session = Depends(get_db)):
    try:
        return _service(monitoring, db).release(reservation_id, user)
    except ReservationNotFound:
        raise HTTPException(status_code=404, detail="Reserva activa no encontrada.") from None
    except ReservationAlreadyReleased:
        raise HTTPException(status_code=409, detail="La reserva ya fue liberada.") from None


from .dependencies import get_ssid_service
from .ssid_service import SsidPlanService
from .ssid_schemas import (
    DeviceRestartProposal,
    PlanRevision,
    ScopeWrite,
    FairSuccessor,
    FairLayoutCreate,
    FairLayoutPublish,
    SsidProposal,
    SsidCreateWithDelivery,
    SsidCsv,
    SsidWorkbook,
    SsidConfirm,
    SsidPlanRead,
    SsidVlanChangeProposal,
    SsidVlanBatch,
    SsidVlanChangeConfirm,
)
from .dependencies import get_restart_service
from .restart_service import DeviceRestartService
from .reconciliation import reconcile_plan


require_fair_manage = require_permission(Permission.NETWORKS_MANAGE.value)


@router.get('/fair-layouts')
def fair_layouts(actor: User = Depends(require_fair_manage), service: SsidPlanService = Depends(get_ssid_service)):
    return service.fair_layouts(actor)


@router.get('/fair-layouts/sites')
async def fair_sites(actor: User = Depends(require_fair_manage), service: SsidPlanService = Depends(get_ssid_service)):
    return await service.fair_sites(actor)


@router.post('/fair-layouts', status_code=201)
async def create_fair_layout(payload: FairLayoutCreate, actor: User = Depends(require_fair_manage),
                             service: SsidPlanService = Depends(get_ssid_service)):
    return await service.create_fair_layout(actor, payload)


@router.post('/fair-layouts/{fair_id}/refresh', status_code=204)
async def refresh_fair_layout(fair_id: int, actor: User = Depends(require_fair_manage),
                              service: SsidPlanService = Depends(get_ssid_service)):
    await service.refresh_fair_layout(actor, fair_id)


@router.get('/fair-layouts/{fair_id}/options')
async def fair_layout_options(fair_id: int, actor: User = Depends(require_fair_manage),
                              service: SsidPlanService = Depends(get_ssid_service)):
    return await service.fair_layout_options(actor, fair_id)


@router.post('/fair-layouts/{fair_id}/publish', status_code=201)
async def publish_fair_layout(fair_id: int, payload: FairLayoutPublish, actor: User = Depends(require_fair_manage),
                              service: SsidPlanService = Depends(get_ssid_service)):
    return await service.publish_fair_layout(actor, fair_id, payload)


@router.get('/wifi-scopes')
def wifi_scopes(actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)), service: SsidPlanService = Depends(get_ssid_service)):
    return service.scopes(actor)


@router.post('/wifi-scopes/{scope_id}/successor', status_code=201)
def open_successor_fair(
    scope_id: int,
    payload: FairSuccessor,
    actor: User = Depends(require_permission(Permission.NETWORKS_MANAGE.value)),
    service: SsidPlanService = Depends(get_ssid_service),
):
    return service.open_successor_fair(actor, scope_id, payload)


@router.post('/wifi-scopes', status_code=201)
def create_wifi_scope(payload: ScopeWrite, actor: User = Depends(require_permission(Permission.NETWORKS_MANAGE.value)), service: SsidPlanService = Depends(get_ssid_service)):
    return service.save_scope(actor,payload)


@router.put('/wifi-scopes/{scope_id}')
def update_wifi_scope(scope_id: int, payload: ScopeWrite, actor: User = Depends(require_permission(Permission.NETWORKS_MANAGE.value)), service: SsidPlanService = Depends(get_ssid_service)):
    return service.save_scope(actor,payload,scope_id)


@router.get('/wifi-scopes/{scope_id}/options')
async def wifi_scope_options(scope_id: int, actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)), service: SsidPlanService = Depends(get_ssid_service)):
    options,_,_=await service.options(actor,scope_id)
    return options


@router.get('/ssid-plans', response_model=list[SsidPlanRead])
def ssid_plans(actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)), service: SsidPlanService = Depends(get_ssid_service)):
    return service.list(actor)


@router.post('/ssid-plans', response_model=SsidPlanRead, status_code=201)
async def prepare_ssid_plan(payload: SsidProposal, actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)), service: SsidPlanService = Depends(get_ssid_service)):
    return await service.prepare(actor,payload)


@router.post('/ssid-plans/delivery', response_model=SsidPlanRead, status_code=201)
async def prepare_ssid_delivery(payload: SsidCreateWithDelivery,
                                actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
                                service: SsidPlanService = Depends(get_ssid_service)):
    return await service.prepare(actor, payload.proposal, delivery=payload.delivery)


@router.post('/ssid-plans/{plan_id}/delivery/retry', response_model=SsidPlanRead)
def retry_ssid_delivery(plan_id: UUID, actor: User = Depends(require_permission(Permission.CHANGES_APPROVE.value)),
                        service: SsidPlanService = Depends(get_ssid_service)):
    return service.retry_delivery(actor, str(plan_id))


@router.post('/ssid-plans/csv', response_model=SsidPlanRead, status_code=201)
async def prepare_ssid_csv(payload: SsidCsv, actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)), service: SsidPlanService = Depends(get_ssid_service)):
    return await service.csv(actor,payload)


@router.post('/ssid-plans/xlsx', response_model=SsidPlanRead, status_code=201)
async def prepare_ssid_workbook(
    payload: SsidWorkbook,
    actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
    service: SsidPlanService = Depends(get_ssid_service),
):
    return await service.workbook(actor, payload)


@router.get('/ssid-plans/{plan_id}', response_model=SsidPlanRead)
def get_ssid_plan(plan_id: UUID, actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)), service: SsidPlanService = Depends(get_ssid_service)):
    return service.get(actor,str(plan_id))


@router.post('/ssid-plans/{plan_id}/confirm', response_model=SsidPlanRead)
async def confirm_ssid_plan(plan_id: UUID, payload: SsidConfirm, actor: User = Depends(require_permission(Permission.CHANGES_APPROVE.value)), service: SsidPlanService = Depends(get_ssid_service)):
    return await service.confirm(actor,str(plan_id),payload)


@router.post('/ssid-plans/{plan_id}/retry', response_model=SsidPlanRead, status_code=201)
async def retry_ssid_plan(
    plan_id: UUID,
    actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
    service: SsidPlanService = Depends(get_ssid_service),
):
    return await service.retry(actor, str(plan_id))


@router.post('/ssid-plans/{plan_id}/cancel', response_model=SsidPlanRead)
def cancel_ssid_plan(plan_id: UUID, actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)), service: SsidPlanService = Depends(get_ssid_service)):
    return service.cancel(actor,str(plan_id))


@router.post('/ssid-vlan-batches/preview')
async def preview_ssid_vlan_batch(
    payload: SsidVlanBatch,
    actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
    service: SsidPlanService = Depends(get_ssid_service),
):
    return await service.preview_vlan_batch(actor, payload)


@router.get('/ssid-vlan-batches')
def list_ssid_vlan_batches(
    scope_id: int = Query(gt=0),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
    service: SsidPlanService = Depends(get_ssid_service),
):
    return service.list_vlan_batches(actor, scope_id, limit, offset)


@router.get('/ssid-vlan-batches/{batch_id}')
def get_ssid_vlan_batch(
    batch_id: UUID,
    actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
    service: SsidPlanService = Depends(get_ssid_service),
):
    return service.get_vlan_batch(actor, str(batch_id))


@router.post('/ssid-vlan-batches/{batch_id}/confirm')
async def confirm_ssid_vlan_batch(
    batch_id: UUID,
    payload: SsidConfirm,
    actor: User = Depends(require_permission(Permission.CHANGES_APPROVE.value)),
    service: SsidPlanService = Depends(get_ssid_service),
):
    return await service.confirm_vlan_batch(actor, str(batch_id), payload)


@router.post('/ssid-vlan-batches/{batch_id}/retry', status_code=201)
async def retry_ssid_vlan_batch(
    batch_id: UUID,
    actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
    service: SsidPlanService = Depends(get_ssid_service),
):
    return await service.retry_vlan_batch(actor, str(batch_id))


@router.post('/ssid-vlan-change-plans', status_code=201)
async def prepare_ssid_vlan_change(
    payload: SsidVlanChangeProposal,
    actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
    service: SsidPlanService = Depends(get_ssid_service),
):
    """H10: prepara y guarda una propuesta; no modifica UniFi."""
    return await service.propose_vlan_change(actor, payload)


@router.post('/ssid-vlan-change-plans/{plan_id}/confirm')
async def confirm_ssid_vlan_change(
    plan_id: UUID,
    payload: SsidVlanChangeConfirm,
    actor: User = Depends(require_permission(Permission.CHANGES_APPROVE.value)),
    service: SsidPlanService = Depends(get_ssid_service),
):
    """H10: confirma el plan tras revalidar inventario; no modifica UniFi."""
    return await service.confirm_vlan_change(actor, str(plan_id), payload)


@router.get('/ssid-vlan-change-plans')
def ssid_vlan_changes(actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
                      service: SsidPlanService = Depends(get_ssid_service)):
    return service.list_vlan_changes(actor)


@router.get('/ssid-vlan-change-plans/{plan_id}')
def ssid_vlan_change(plan_id: UUID, actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
                     service: SsidPlanService = Depends(get_ssid_service)):
    return service.get_vlan_change(actor, str(plan_id))


@router.post('/ssid-vlan-change-plans/{plan_id}/cancel')
def cancel_ssid_vlan_change(plan_id: UUID,
                            actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
                            service: SsidPlanService = Depends(get_ssid_service)):
    return service.cancel_vlan_change(actor, str(plan_id))


@router.get('/wifi-scopes/{scope_id}/ssids')
async def wifi_scope_ssids(scope_id: int, actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
                           service: SsidPlanService = Depends(get_ssid_service)):
    return await service.scope_ssids(actor, scope_id)


@router.get('/device-restart-plans')
def device_restarts(actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
                    service: DeviceRestartService = Depends(get_restart_service)):
    return service.list(actor)


@router.post('/device-restart-plans', status_code=201)
async def prepare_device_restart(payload: DeviceRestartProposal,
                                 actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
                                 service: DeviceRestartService = Depends(get_restart_service)):
    """HU011: prepara la propuesta con su impacto; no reinicia nada."""
    return await service.propose(actor, payload)


@router.get('/device-restart-plans/{plan_id}')
def device_restart(plan_id: UUID, actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
                   service: DeviceRestartService = Depends(get_restart_service)):
    return service.get(actor, str(plan_id))


@router.post('/device-restart-plans/{plan_id}/confirm')
def confirm_device_restart(plan_id: UUID, payload: PlanRevision,
                           actor: User = Depends(require_permission(Permission.CHANGES_APPROVE.value)),
                           service: DeviceRestartService = Depends(get_restart_service)):
    """HU011: registra la aprobación. El reinicio lo ejecuta el worker, no esta solicitud."""
    return service.confirm(actor, str(plan_id), payload)


@router.post('/device-restart-plans/{plan_id}/cancel')
def cancel_device_restart(plan_id: UUID, actor: User = Depends(require_permission(Permission.CHANGES_REQUEST.value)),
                          service: DeviceRestartService = Depends(get_restart_service)):
    return service.cancel(actor, str(plan_id))


@router.post('/reconcile/{kind}/{plan_id}')
async def reconcile(kind: str, plan_id: UUID,
                    actor: User = Depends(require_permission(Permission.NETWORKS_MANAGE.value)),
                    plans: SsidPlanService = Depends(get_ssid_service),
                    restarts: DeviceRestartService = Depends(get_restart_service)):
    """Conciliación administrativa de un trabajo detenido: solo lee el controlador."""
    return await reconcile_plan(actor, kind, str(plan_id), plans, restarts)
