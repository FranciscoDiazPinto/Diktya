import json
import asyncio
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock
import httpx
import pytest
from sqlalchemy import select, func
from app.main import app
from app.core.config import Settings, get_settings
from app.auth.models import User, Role
from app.auth.security import hash_password
from app.changes.models import SsidPlan, VlanReservation, WifiScopeGrant
from app.changes.wifi_inventory import WifiInventory
from app.changes.dependencies import get_ssid_service
from app.changes.csv_service import utc_now
from app.chat.tools import invoke_tool, ChatToolPermissionError, openrouter_tool_definitions
from app.auth.roles import effective_permissions


@pytest.fixture()
def ssid_setup(client,db_session,admin_user,login):
    tech_role=db_session.scalar(select(Role).where(Role.name=='tecnico'))
    tech=User(email='tech@example.com',hashed_password=hash_password('test-password'),roles=[tech_role])
    db_session.add(tech);db_session.commit()
    settings=Settings(_env_file=None,unifi_inventory_mode='mock')
    app.dependency_overrides[get_settings]=lambda:settings
    _,admin=login('admin@example.com','admin-password')
    _,headers=login('tech@example.com','test-password')
    data={'name':'Feria','site_id':'demo-site','event_name':'Feria','ap_ids':['demo-ap-1'],
          'networks':[{'id':'demo-network-20','parent_interface':'igc1','tag':20}],
          'security_profiles':['perfil-clientes'],'user_ids':[tech.id]}
    response=client.post('/api/v1/changes/wifi-scopes',headers=admin,json=data)
    assert response.status_code==201,response.text
    scope=response.json()['id']
    proposal={'scope_id':scope,'ssid':'Clientes-Feria','ap_ids':['demo-ap-1'],
              'network_id':'demo-network-20','security_profile':'perfil-clientes','purpose':'Atender cliente'}
    return SimpleNamespace(admin=admin,headers=headers,scope=scope,proposal=proposal,data=data,tech=tech,settings=settings)


def test_technician_plan_confirm_and_recovery_are_private_durable_and_do_not_execute(client,db_session,ssid_setup):
    x=ssid_setup
    result=client.post('/api/v1/changes/ssid-plans',headers=x.headers,json=x.proposal)
    assert result.status_code==201,result.text
    plan=result.json(); assert plan['simulated'] is True
    assert client.get(f"/api/v1/changes/ssid-plans/{plan['id']}",headers=x.admin).status_code==404
    payload={'revision':plan['revision'],'row_numbers':[1]}
    response=client.post(f"/api/v1/changes/ssid-plans/{plan['id']}/confirm",headers=x.headers,json=payload)
    assert response.status_code==200,response.text
    assert response.json()['execution_status']=='awaiting_executor'
    assert response.json()['status']=='confirmed'
    assert client.post(f"/api/v1/changes/ssid-plans/{plan['id']}/confirm",headers=x.headers,json=payload).json()==response.json()
    assert client.get('/api/v1/changes/ssid-plans',headers=x.headers).json()[0]['id']==plan['id']
    assert db_session.scalar(select(func.count()).select_from(SsidPlan))==1


def test_expired_ssid_approval_is_not_reported_as_waiting_for_executor(client, db_session, ssid_setup):
    from app.changes.queue import expire_approvals

    x = ssid_setup
    prepared = client.post('/api/v1/changes/ssid-plans', headers=x.headers, json=x.proposal).json()
    path = f"/api/v1/changes/ssid-plans/{prepared['id']}"
    assert client.post(path + '/confirm', headers=x.headers,
                       json={'revision': prepared['revision'], 'row_numbers': [1]}).status_code == 200
    plan = db_session.get(SsidPlan, prepared['id'])
    plan.expires_at = utc_now() - timedelta(seconds=1)
    plan.delivery_status = 'pending'
    plan.delivery_payload = b'synthetic-encrypted-credential'
    db_session.commit()

    result = client.get(path, headers=x.headers).json()
    assert result['status'] == result['execution_status'] == result['delivery_status'] == 'expired'
    assert expire_approvals(db_session, utc_now()) == 1
    db_session.commit()
    db_session.refresh(plan)
    assert plan.status == plan.delivery_status == 'expired'
    assert plan.delivery_payload is None


def test_technician_cannot_configure_scopes_or_use_unassigned_scope(client,db_session,ssid_setup):
    x=ssid_setup
    assert client.post('/api/v1/changes/wifi-scopes',headers=x.headers,json=x.data).status_code==403
    db_session.delete(db_session.get(WifiScopeGrant,(x.scope,x.tech.id)));db_session.commit()
    assert client.get('/api/v1/changes/wifi-scopes',headers=x.headers).json()==[]
    assert client.post('/api/v1/changes/ssid-plans',headers=x.headers,json=x.proposal).status_code==404
    assert client.post('/api/v1/changes/ssid-plans',json=x.proposal).status_code==401


@pytest.mark.parametrize('field,value',[('ap_ids',['foreign-ap']),('network_id','foreign-network'),('security_profile','foreign-profile')])
def test_scope_resources_are_revalidated_on_api(client,ssid_setup,field,value):
    x=ssid_setup
    response=client.post('/api/v1/changes/ssid-plans',headers=x.headers,json={**x.proposal,field:value})
    assert response.status_code==409


def test_csv_uses_same_scope_validation_and_confirms_only_selected_rows(client,ssid_setup):
    x=ssid_setup
    csv='parent_interface,tag,event_name,purpose,ssid\nigc1,20,Feria,Prueba,Clientes-A\nigc1,30,Feria,Prueba,Clientes-B\n'
    payload={k:x.proposal[k] for k in ['scope_id','ap_ids','security_profile']};payload['csv_text']=csv
    response=client.post('/api/v1/changes/ssid-plans/csv',headers=x.headers,json=payload)
    assert response.status_code==201,response.text
    plan=response.json();assert not plan['rows'][0]['errors'];assert plan['rows'][1]['errors']
    path=f"/api/v1/changes/ssid-plans/{plan['id']}/confirm"
    assert client.post(path,headers=x.headers,json={'revision':plan['revision'],'row_numbers':[3]}).status_code==409
    result=client.post(path,headers=x.headers,json={'revision':plan['revision'],'row_numbers':[2]})
    assert result.status_code==200,result.text
    assert result.json()['selection']==[2]


def test_expiry_tampering_and_revocation_block_confirmation(client,db_session,ssid_setup):
    x=ssid_setup
    plan=client.post('/api/v1/changes/ssid-plans',headers=x.headers,json=x.proposal).json()
    path=f"/api/v1/changes/ssid-plans/{plan['id']}/confirm"
    assert client.post(path,headers=x.headers,json={'revision':'0'*64,'row_numbers':[1]}).status_code==409
    db_session.delete(db_session.get(WifiScopeGrant,(x.scope,x.tech.id)));db_session.commit()
    assert client.post(path,headers=x.headers,json={'revision':plan['revision'],'row_numbers':[1]}).status_code==404
    db_session.add(WifiScopeGrant(scope_id=x.scope,user_id=x.tech.id));db_session.commit()
    row=db_session.get(SsidPlan,plan['id']);row.expires_at=utc_now()-timedelta(seconds=1);db_session.commit()
    assert client.post(path,headers=x.headers,json={'revision':plan['revision'],'row_numbers':[1]}).status_code==409


def test_changed_scope_invalidates_preview_and_cancel_does_not_approve(client,ssid_setup):
    x=ssid_setup
    plan=client.post('/api/v1/changes/ssid-plans',headers=x.headers,json=x.proposal).json()
    client.put(f'/api/v1/changes/wifi-scopes/{x.scope}',headers=x.admin,json={**x.data,'name':'Feria revisada'})
    path=f"/api/v1/changes/ssid-plans/{plan['id']}"
    assert client.post(path+'/confirm',headers=x.headers,json={'revision':plan['revision'],'row_numbers':[1]}).status_code==409
    assert client.post(path+'/cancel',headers=x.headers).json()['status']=='cancelled'


def test_chat_tool_prepares_without_persisting_and_has_no_execution_tool(client,db_session,ssid_setup):
    from app.changes.ssid_service import SsidPlanService
    from app.changes.ssid_schemas import SsidProposal
    from app.monitoring.factory import build_monitoring_service
    x=ssid_setup
    monitoring=build_monitoring_service(x.settings)
    service=SsidPlanService(db_session,x.settings,monitoring)
    async def run():
        result=await invoke_tool('prepare_ssid_creation',x.proposal,monitoring,effective_permissions(x.tech),ssid_context=(service,x.tech))
        assert result['status']=='awaiting_confirmation'
        with pytest.raises(ChatToolPermissionError):
            await invoke_tool('prepare_ssid_creation',x.proposal,monitoring,frozenset(),ssid_context=(service,x.tech))
        await monitoring.aclose()
    asyncio.run(run())
    assert db_session.scalar(select(func.count()).select_from(SsidPlan))==0
    names={t['function']['name'] for t in openrouter_tool_definitions(effective_permissions(x.tech))}
    assert 'prepare_ssid_creation' in names and not any('execute' in n or 'apply' in n for n in names)


def test_official_inventory_paginates_and_never_returns_security_configuration():
    paths=[]
    def respond(request):
        paths.append(request.url.path)
        assert request.headers['X-API-Key']=='test-only-key'
        if request.url.path.endswith('/info'): return httpx.Response(200,json={'applicationVersion':'10.6.106'})
        if request.url.path.endswith('/devices'): rows=[{'id':'ap1','name':'AP','features':['accessPoint']}]
        elif request.url.path.endswith('/networks'):
            rows = [{'id': 'net1', 'name': 'Red', 'vlanId': 20},
                    {'id': 'default', 'name': 'Nativa', 'vlanId': 1, 'default': True}]
        else:
            rows = [
                {'id': 'ssid1', 'name': 'SSID', 'network': {'type': 'SPECIFIC', 'networkId': 'net1'},
                 'securityConfiguration': {'passphrase': 'must-not-leave'}},
                {'id': 'ssid2', 'name': 'SSID nativo', 'network': {'type': 'NATIVE'}},
                {'id': 'ssid3', 'name': 'SSID sin red'},
            ]
        return httpx.Response(200,json={'data':rows,'totalCount':len(rows)})
    settings=Settings(_env_file=None,unifi_inventory_mode='api',unifi_api_base_url='https://controller.example.test/proxy/network/integration/v1',unifi_api_key='test-only-key')
    result=asyncio.run(WifiInventory(settings,httpx.MockTransport(respond)).read('site1'))
    assert len(paths)==4 and 'securityConfiguration' not in json.dumps(result)
    assert result['networks'][0]['tag']==20
    assert [ssid['network_id'] for ssid in result['ssids']] == ['net1', 'default', None]


def test_inventory_error_identifies_resource_without_exposing_response():
    from app.core.errors import ServiceUnavailable

    def respond(request):
        if request.url.path.endswith('/info'):
            return httpx.Response(200, json={'applicationVersion': '10.6.106'})
        if request.url.path.endswith('/networks'):
            return httpx.Response(403, text='sensitive-controller-response')
        return httpx.Response(200, json={'data': [], 'totalCount': 0})

    settings = Settings(_env_file=None, unifi_inventory_mode='api',
                        unifi_api_base_url='https://controller.example.test/v1',
                        unifi_api_key='test-only-key')
    with pytest.raises(ServiceUnavailable, match='redes y VLAN · HTTP 403') as error:
        asyncio.run(WifiInventory(settings, httpx.MockTransport(respond)).read('site1'))
    assert 'sensitive-controller-response' not in str(error.value)
    assert 'controller.example.test' not in str(error.value)


def execution_service(db_session, x, writer):
    from app.changes.ssid_service import SsidPlanService
    from pydantic import SecretStr
    settings=Settings(_env_file=None,unifi_inventory_mode='api',unifi_write_enabled=True,unifi_api_contract='10.6.106',
        monitoring_provider='opnsense',opnsense_base_url='https://firewall.example.test',opnsense_api_key='test',opnsense_api_secret='test',
        monitoring_site_id='lab',ssid_security_profiles_json=json.dumps({'perfil-clientes':{'type':'WPA2_PERSONAL','passphrase':'test-only-password','bands':[2.4,5]}}))
    response=SimpleNamespace(stale=False,status=SimpleNamespace(value='ok'),source='opnsense',collected_at=utc_now(),
        data=[SimpleNamespace(parent_interface='igc1',tag=20)])
    monitoring=SimpleNamespace(get_vlan_inventory=AsyncMock(return_value=response))
    inventory=SimpleNamespace(read=AsyncMock(return_value={'source':'unifi','simulated':False,'application_version':'10.6.106',
        'aps':[{'id':'demo-ap-1','name':'Lab AP','state':'ONLINE'}],'networks':[{'id':'demo-network-20','tag':20}],'ssids':[]}))
    service=SsidPlanService(db_session,settings,monitoring,inventory=inventory,writer=writer)
    service.save_scope(x.tech if False else db_session.query(User).filter_by(email='admin@example.com').one(),
        __import__('app.changes.ssid_schemas',fromlist=['ScopeWrite']).ScopeWrite(**{**x.data,'monitoring_site_id':'lab'}),x.scope)
    return service


def test_worker_claims_approval_reauthorizes_and_verifies_without_duplicate_execution(client,db_session,ssid_setup):
    from app.changes.ssid_schemas import SsidProposal,SsidConfirm
    from app.core.errors import Conflict
    x=ssid_setup
    async def create(site,proposal,authorize): authorize();return 'created-by-plan'
    writer=SimpleNamespace(profile=lambda _: {},create=AsyncMock(side_effect=create),verify=AsyncMock(return_value=True))
    service=execution_service(db_session,x,writer)
    async def run():
        plan=await service.prepare(x.tech,SsidProposal(**x.proposal))
        await service.confirm(x.tech,plan.id,SsidConfirm(revision=plan.revision,row_numbers=[1]))
        result=await service.execute(plan.id)
        assert result.status=='completed'
        assert result.execution_results==[{'ssid':x.proposal['ssid'],'external_id':'created-by-plan','status':'verified_configuration'}]
        catalog = client.get('/api/v1/networks', headers=x.admin)
        assert catalog.status_code == 200
        assert [(row['external_id'], row['ssid']) for row in catalog.json()] == [
            ('created-by-plan', x.proposal['ssid']),
        ]
        with pytest.raises(Conflict): await service.execute(plan.id)
    asyncio.run(run());assert writer.create.await_count==1


@pytest.mark.parametrize('replace_reservation', [False, True])
def test_confirmed_reservation_is_bound_to_the_selected_row(db_session, ssid_setup, replace_reservation):
    from app.changes.models import VlanReservation
    from app.changes.ssid_schemas import SsidConfirm, SsidProposal

    x = ssid_setup
    writer = SimpleNamespace(profile=lambda _: {}, create=AsyncMock(return_value='created'),
                             verify=AsyncMock(return_value=True))
    service = execution_service(db_session, x, writer)

    def reserve():
        reservation = VlanReservation(
            parent_interface='igc1', tag=20, interface_name='vlan20', event_name='Feria',
            purpose='Atender cliente', ssid=x.proposal['ssid'], requested_by_id=x.tech.id,
            status='reserved', created_at=utc_now(),
        )
        db_session.add(reservation)
        db_session.commit()
        return reservation

    async def run():
        original = reserve()
        plan = await service.prepare(x.tech, SsidProposal(**x.proposal))
        confirmation = SsidConfirm(revision=plan.revision, row_numbers=[1])
        result = await service.confirm(x.tech, plan.id, confirmation)
        assert result.rows[0]['reservation_id'] == original.id
        if replace_reservation:
            original.status = 'released'
            db_session.commit()
            replacement = reserve()
            repeated = await service.confirm(x.tech, plan.id, confirmation)
            assert repeated.rows[0]['reservation_id'] == original.id
            assert (await service.execute(plan.id)).status == 'failed'
            writer.create.assert_not_awaited()
            assert replacement.status == 'reserved'
        else:
            assert (await service.execute(plan.id)).status == 'completed'
            assert original.status == 'assigned'

    asyncio.run(run())


def test_uncertain_write_is_durable_keeps_lease_and_is_never_retried(client,db_session,ssid_setup):
    from app.changes.ssid_schemas import SsidProposal,SsidConfirm
    from app.changes.models import WifiWriteLease
    from app.core.errors import Conflict
    from app.changes.ssid_executor import WriteUncertain
    x=ssid_setup
    writer=SimpleNamespace(profile=lambda _: {},create=AsyncMock(side_effect=WriteUncertain()),verify=AsyncMock())
    service=execution_service(db_session,x,writer)
    async def run():
        plan=await service.prepare(x.tech,SsidProposal(**x.proposal))
        await service.confirm(x.tech,plan.id,SsidConfirm(revision=plan.revision,row_numbers=[1]))
        assert (await service.execute(plan.id)).status=='uncertain'
        with pytest.raises(Conflict): await service.execute(plan.id)
        second=await service.prepare(x.tech,SsidProposal(**{**x.proposal, 'ssid': 'Otro SSID'}))
        with pytest.raises(Conflict, match='reservada por otro cambio'):
            await service.confirm(x.tech,second.id,SsidConfirm(revision=second.revision,row_numbers=[1]))
    asyncio.run(run())
    assert writer.create.await_count==1 and db_session.scalar(select(func.count()).select_from(WifiWriteLease))==2


@pytest.mark.parametrize('contract', ['10.6.106', '11.0.104'])
def test_writer_uses_official_create_contract_and_rejects_other_version(contract):
    from app.changes.ssid_executor import UniFiSsidWriter
    from app.changes.ssid_schemas import SsidProposal
    from app.core.errors import ServiceUnavailable
    posted=[];version=[contract];authorizations=[]
    def respond(request):
        if request.url.path.endswith('/info'): return httpx.Response(200,json={'applicationVersion':version[0]})
        assert request.method=='POST'
        body=json.loads(request.content);posted.append(body)
        return httpx.Response(201,json={'id':'new-broadcast'})
    settings=Settings(_env_file=None,unifi_inventory_mode='api',unifi_api_base_url='https://controller.example.test/proxy/network/integration/v1',
        unifi_api_key='test-only-key',unifi_write_api_key='test-worker-key',
        unifi_write_enabled=True,unifi_api_contract=contract,
        ssid_security_profiles_json=json.dumps({'p':{'type':'WPA2_PERSONAL','passphrase':'test-only-psk','bands':[2.4,5]}}))
    writer=UniFiSsidWriter(settings,httpx.MockTransport(respond))
    proposal=SsidProposal(scope_id=1,ssid='New SSID',network_id='network1',ap_ids=['ap1'],security_profile='p',purpose='Test')
    assert asyncio.run(writer.create('site1',proposal,lambda:authorizations.append(True)))=='new-broadcast'
    body=posted[0]
    assert body['broadcastingDeviceFilter']=={'type':'DEVICES','deviceIds':['ap1']}
    assert body['network']=={'type':'SPECIFIC','networkId':'network1'}
    assert body['securityConfiguration']['type']=='WPA2_PERSONAL'
    assert body['securityConfiguration']['passphrase']=='test-only-psk'
    required={'channel2gLockedTo6','clientIsolationEnabled','dtimPeriod2gLockedTo3','enabled','hideName',
        'multicastToUnicastConversionEnabled','name','securityConfiguration','type','uapsdEnabled','advertiseDeviceName',
        'arpProxyEnabled','broadcastingFrequenciesGHz','bssTransitionEnabled'}
    assert required<=body.keys() and authorizations==[True]
    version[0]='other-version'
    with pytest.raises(ServiceUnavailable): asyncio.run(writer.create('site1',proposal,lambda:None))
    assert len(posted)==1


def test_v11_removes_only_the_ssid_created_by_the_plan():
    from app.changes.ssid_executor import UniFiSsidWriter

    settings = Settings(_env_file=None, unifi_inventory_mode='api',
                        unifi_api_base_url='https://controller.example.test/proxy/network/integration/v1',
                        unifi_write_api_key='test-worker-key', unifi_write_enabled=True,
                        unifi_api_contract='11.0.104')
    state = {'detail': {'id': 'other-broadcast', 'name': 'SSID-Lab'}, 'version': '11.0.104'}
    deletes = []

    def respond(request):
        assert request.headers['x-api-key'] == 'test-worker-key'
        if request.url.path.endswith('/info'):
            return httpx.Response(200, json={'applicationVersion': state['version']})
        if request.method == 'DELETE':
            deletes.append(request.url.path)
            state['detail'] = None
            return httpx.Response(200)
        return httpx.Response(200, json=state['detail']) if state['detail'] else httpx.Response(404)

    writer = UniFiSsidWriter(settings, httpx.MockTransport(respond))
    assert not asyncio.run(writer.delete_created('site1', 'new-broadcast', 'SSID-Lab'))
    state['detail']['id'] = 'new-broadcast'
    state['version'] = 'other-version'
    assert not asyncio.run(writer.delete_created('site1', 'new-broadcast', 'SSID-Lab'))
    assert not deletes
    state['version'] = '11.0.104'
    assert asyncio.run(writer.delete_created('site1', 'new-broadcast', 'SSID-Lab'))
    assert len(deletes) == 1


def test_worker_rejects_ssid_creation_if_an_approved_ap_goes_offline(db_session, ssid_setup):
    from app.changes.ssid_schemas import SsidConfirm, SsidProposal
    from app.core.errors import Conflict

    actor = ssid_setup.tech
    writer = SimpleNamespace(profile=lambda _: {}, create=AsyncMock())
    service = execution_service(db_session, ssid_setup, writer)

    async def run():
        proposal = SsidProposal(**ssid_setup.proposal)
        plan = await service.prepare(actor, proposal)
        await service.confirm(actor, plan.id, SsidConfirm(revision=plan.revision, row_numbers=[1]))
        service.inventory.read.return_value['aps'][0]['state'] = 'OFFLINE'
        with pytest.raises(Conflict):
            await service.execute(plan.id)
        writer.create.assert_not_awaited()

    asyncio.run(run())


def test_event_excel_allocates_first_free_vlans(client, db_session, ssid_setup, monkeypatch):
    from base64 import b64encode
    from io import BytesIO
    from zipfile import ZipFile

    spreadsheet = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    document = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    package = 'http://schemas.openxmlformats.org/package/2006/relationships'
    setup = ssid_setup
    second = {'id': 'demo-network-30', 'parent_interface': 'igc1', 'tag': 30}
    scope = {**setup.data, 'networks': [second, *setup.data['networks']]}
    assert client.put(f'/api/v1/changes/wifi-scopes/{setup.scope}', headers=setup.admin, json=scope).status_code == 200
    read = WifiInventory.read
    broadcast = {'id': 'ssid-existente', 'ssid': 'Wi-Fi existente', 'network_id': 'otra-red'}

    async def inventory_with_two_networks(self, site_id):
        inventory = await read(self, site_id)
        inventory['networks'].insert(0, second)
        inventory['ssids'].append(broadcast.copy())
        return inventory

    monkeypatch.setattr(WifiInventory, 'read', inventory_with_two_networks)

    def row(number, event, ssid, vlan, key=''):
        text_cells = {'A': event, 'B': ssid, 'D': key}
        cells = ''.join(
            f'<c r="{column}{number}" t="inlineStr"><is><t>{value}</t></is></c>'
            for column, value in text_cells.items()
        )
        return f'<row r="{number}">{cells}<c r="C{number}"><v>{vlan}</v></c></row>'

    rows = row(1, 'Evento', 'WiFi / SSID', 'N° Vlan', 'Clave')
    rows += row(3, 'Feria', 'Clientes-A', '99', 'secret-workbook-value')
    rows += row(4, 'Feria', '', '30')  # Fila de cableado.
    rows += row(5, 'Feria', 'Clientes-B', '')
    rows += row(6, 'Otro evento', 'Clientes-C', '20')
    rows += row(7, 'Feria', 'Clientes-D', '20')
    buffer = BytesIO()
    with ZipFile(buffer, 'w') as archive:
        archive.writestr('xl/workbook.xml', f'<workbook xmlns="{spreadsheet}" xmlns:r="{document}">'
                         '<sheets><sheet name="Histórico" r:id="history"/></sheets></workbook>')
        archive.writestr('xl/_rels/workbook.xml.rels', f'<Relationships xmlns="{package}">'
                         f'<Relationship Id="history" Type="{document}/worksheet" Target="worksheets/sheet2.xml"/>'
                         '</Relationships>')
        archive.writestr('xl/worksheets/sheet2.xml', f'<worksheet xmlns="{spreadsheet}">'
                         f'<sheetData>{rows}</sheetData></worksheet>')

    payload = {key: setup.proposal[key] for key in ('scope_id', 'security_profile', 'ap_ids')}
    payload['xlsx_base64'] = b64encode(buffer.getvalue()).decode('ascii')
    path = '/api/v1/changes/ssid-plans/xlsx'
    assert client.post(path, json=payload).status_code == 401
    response = client.post(path, headers=setup.headers, json=payload)
    assert response.status_code == 201, response.text
    plan = response.json()
    assert plan['status'] == 'preview' and not plan['selection']
    assert [row['row_number'] for row in plan['rows']] == [3, 5, 6, 7]
    valid, next_valid, *invalid = plan['rows']
    assert [valid['vlan_tag'], next_valid['vlan_tag']] == [20, 30]
    assert valid['proposal']['network_id'] == 'demo-network-20'
    assert valid['proposal']['ap_ids'] == ['demo-ap-1']
    assert all(row['errors'] and row['proposal'] is None for row in invalid)
    assert 'No quedan VLAN libres' in invalid[1]['errors'][0]
    assert 'secret-workbook-value' not in response.text
    assert 'secret-workbook-value' not in str(db_session.scalars(select(SsidPlan)).one().rows)
    confirm = f"/api/v1/changes/ssid-plans/{plan['id']}/confirm"
    assert client.post(confirm, headers=setup.headers,
                       json={'revision': plan['revision'], 'row_numbers': [7]}).status_code == 409
    other = client.post(path, headers=setup.headers, json=payload).json()
    assert client.post(f"/api/v1/changes/ssid-plans/{other['id']}/confirm", headers=setup.headers,
                       json={'revision': other['revision'], 'row_numbers': [3]}).status_code == 200
    conflict = client.post(confirm, headers=setup.headers,
                           json={'revision': plan['revision'], 'row_numbers': [3, 5]})
    assert conflict.status_code == 409
    assert 'ya no está libre' in conflict.json()['detail']
    refreshed = client.post(path, headers=setup.headers, json=payload).json()
    assert refreshed['rows'][0]['vlan_tag'] == 30
    assert refreshed['rows'][1]['proposal'] is None
    broadcast['network_id'] = 'demo-network-30'
    assert client.post(path, headers=setup.headers, json=payload).json()['rows'][0]['proposal'] is None
    assert client.post(confirm, headers=setup.headers,
                       json={'revision': plan['revision'], 'row_numbers': [5]}).status_code == 409
    broadcast['network_id'] = 'otra-red'
    reserved = VlanReservation(parent_interface='igc1', tag=30, interface_name='vlan02', event_name='Otro evento',
                               purpose='Reserva de prueba', ssid='Otro SSID', requested_by_id=setup.tech.id,
                               created_at=utc_now(), status='assigned')
    db_session.add(reserved)
    db_session.commit()
    assert client.post(path, headers=setup.headers, json=payload).json()['rows'][0]['proposal'] is None
    reserved.status = 'released'
    db_session.commit()
    assert client.post(confirm, headers=setup.headers,
                       json={'revision': plan['revision'], 'row_numbers': [5]}).status_code == 200


def test_event_excel_rejects_dtd_before_preparing_a_plan(client, db_session, ssid_setup):
    from base64 import b64encode
    from io import BytesIO
    from zipfile import ZipFile

    buffer = BytesIO()
    with ZipFile(buffer, 'w') as archive:
        archive.writestr('xl/workbook.xml', '<!DOCTYPE workbook><workbook/>')

    payload = {key: ssid_setup.proposal[key] for key in ('scope_id', 'security_profile', 'ap_ids')}
    payload['xlsx_base64'] = b64encode(buffer.getvalue()).decode('ascii')
    response = client.post('/api/v1/changes/ssid-plans/xlsx', headers=ssid_setup.headers, json=payload)

    assert response.status_code == 400
    assert response.json()['detail'] == 'El Excel contiene XML no admitido.'
    assert db_session.scalars(select(SsidPlan)).first() is None


def test_fair_closure_preview_is_admin_only_and_scoped(client, db_session, ssid_setup):
    from app.changes.models import WifiScope
    from uuid import uuid4

    x = ssid_setup
    endpoint = f'/api/v1/changes/wifi-scopes/{x.scope}/closure-preview'
    prepared = client.post('/api/v1/changes/ssid-plans', headers=x.headers, json=x.proposal).json()
    pending = db_session.get(SsidPlan, prepared['id'])
    other_scope = WifiScope(name='Otra feria', site_id='demo-site', resources={'event_name': 'Otra feria'})
    db_session.add(other_scope)
    db_session.flush()
    for scope_id, status in ((x.scope, 'uncertain'), (x.scope, 'partial'), (other_scope.id, 'confirmed')):
        db_session.add(SsidPlan(
            id=str(uuid4()), owner_id=pending.owner_id, scope_id=scope_id,
            source=pending.source, status=status, fingerprint=pending.fingerprint,
            revision=pending.revision, rows=[], created_at=pending.created_at,
            expires_at=pending.expires_at,
        ))
    db_session.commit()

    assert client.get(endpoint, headers=x.headers).status_code == 403
    response = client.get(endpoint, headers=x.admin)
    assert response.status_code == 200
    body = response.json()
    assert body['pending'] == [{'kind': 'ssid', 'id': prepared['id'], 'status': 'preview'}]
    assert [entry['status'] for entry in body['blockers']] == ['uncertain']
    assert [entry['status'] for entry in body['review']] == ['partial']
    assert db_session.get(SsidPlan, prepared['id'], populate_existing=True).status == 'preview'


def test_confirm_fair_closure_cancels_pending_plans_and_blocks_new_work(client, db_session, ssid_setup):
    from app.changes.models import VlanReservation

    x = ssid_setup
    reservation = VlanReservation(
        parent_interface='igc1', tag=20, interface_name='vlan20', event_name='Feria',
        purpose='Atender cliente', ssid=x.proposal['ssid'], requested_by_id=x.tech.id,
        status='reserved', created_at=utc_now(),
    )
    db_session.add(reservation)
    db_session.commit()
    base = f'/api/v1/changes/wifi-scopes/{x.scope}'
    plans = '/api/v1/changes/ssid-plans'
    original = client.get(f'{base}/closure-preview', headers=x.admin).json()
    plan = client.post(plans, headers=x.headers, json=x.proposal).json()
    approval = {'revision': plan['revision'], 'row_numbers': [1]}
    assert client.post(f"{plans}/{plan['id']}/confirm", headers=x.headers, json=approval).status_code == 200

    stale = client.post(f'{base}/closure-confirm', headers=x.admin, json={'revision': original['revision']})
    assert stale.status_code == 409
    preview = client.get(f'{base}/closure-preview', headers=x.admin).json()
    assert preview['linked_reservations'] == [
        {'id': reservation.id, 'status': 'reserved', 'releasable': True}
    ]
    payload = {'revision': preview['revision']}
    assert client.post(f'{base}/closure-confirm', headers=x.headers, json=payload).status_code == 403
    closed = client.post(f'{base}/closure-confirm', headers=x.admin, json=payload)
    assert closed.status_code == 200
    assert closed.json()['accepts_changes'] is False
    assert closed.json()['pending'] == []
    assert db_session.get(VlanReservation, reservation.id, populate_existing=True).status == 'released'
    assert client.get(f"{plans}/{plan['id']}", headers=x.headers).json()['status'] == 'cancelled'
    assert client.post(f"{plans}/{plan['id']}/confirm", headers=x.headers, json=approval).status_code == 409
    assert client.post(plans, headers=x.headers, json=x.proposal).status_code == 409


def test_retry_keeps_verified_rows_and_requires_new_confirmation(client, db_session, ssid_setup):
    x = ssid_setup
    base = '/api/v1/changes/ssid-plans'
    original = client.post(base, headers=x.headers, json=x.proposal).json()
    plan = db_session.get(SsidPlan, original['id'])
    proposal = original['rows'][0]['proposal']
    names = ['Verificado', 'Pendiente-2', 'Pendiente-3', 'Sin-aprobar']
    plan.rows = [
        {'row_number': index, 'proposal': {**proposal, 'ssid': name}, 'errors': []}
        for index, name in enumerate(names, 1)
    ]
    plan.selection = [1, 2, 3]
    plan.execution_results = [
        {'ssid': name, 'status': status}
        for name, status in zip(names, ['verified_configuration', 'rolled_back', 'not_started'])
    ]
    plan.status = 'uncertain'
    db_session.commit()
    retry = f"{base}/{original['id']}/retry"
    assert client.post(retry, headers=x.admin).status_code == 404
    assert client.post(retry, headers=x.headers).status_code == 409

    plan.status = 'partial'
    db_session.commit()
    result = client.post(retry, headers=x.headers)
    assert result.status_code == 201, result.text
    resumed = result.json()
    assert resumed['id'] != original['id']
    assert resumed['status'] == 'preview'
    assert resumed['selection'] == []
    assert [row['row_number'] for row in resumed['rows']] == [2, 3]
    assert [row['proposal']['ssid'] for row in resumed['rows']] == names[1:3]
    assert db_session.get(SsidPlan, original['id'], populate_existing=True).status == 'partial'


def test_open_successor_fair_requires_review_and_keeps_a_separate_scope(client, ssid_setup):
    x = ssid_setup
    base = '/api/v1/changes/wifi-scopes'
    source = f'{base}/{x.scope}'
    preview = client.get(f'{source}/closure-preview', headers=x.admin).json()
    payload = {'name': 'Feria siguiente', 'event_name': 'Feria siguiente', 'revision': preview['revision']}
    assert client.post(f'{source}/successor', headers=x.headers, json=payload).status_code == 403
    assert client.post(f'{source}/successor', headers=x.admin, json=payload).status_code == 409
    closure = client.post(f'{source}/closure-confirm', headers=x.admin, json={'revision': preview['revision']})
    assert closure.status_code == 200, closure.text
    assert client.post(f'{source}/successor', headers=x.admin, json=payload).status_code == 409
    payload['revision'] = closure.json()['revision']
    opened = client.post(f'{source}/successor', headers=x.admin, json=payload)
    assert opened.status_code == 201, opened.text
    result = opened.json()
    assert result['id'] != x.scope
    assert result['networks'] == x.data['networks']
    assert result['user_ids'] == []
    successor = client.get(f"{base}/{result['id']}/closure-preview", headers=x.admin).json()
    assert successor['accepts_changes'] is True
    assert successor['pending'] == successor['linked_reservations'] == []
    assert client.post(f'{source}/successor', headers=x.admin, json=payload).status_code == 409


def test_fair_catalog_baselines_and_reviews_external_ssids(client, db_session, ssid_setup, monkeypatch):
    from datetime import timedelta
    from app.changes.fair_catalog import _refresh
    from app.changes.wifi_inventory import WifiInventory

    x = ssid_setup
    original = {'id': 'old', 'ssid': 'Red anterior', 'network_id': 'demo-network-20'}
    new = {'id': 'new', 'ssid': 'Red de feria', 'network_id': 'demo-network-20'}
    foreign = {'id': 'other', 'ssid': 'Otra red', 'network_id': 'other-network'}
    broadcasts = [original]

    async def read(_self, site):
        return {
            'source': 'unifi', 'simulated': False, 'site_id': site, 'ssids': list(broadcasts),
            'networks': [{'id': 'demo-network-20', 'tag': 20}, {'id': 'other-network', 'tag': 20}],
        }

    monkeypatch.setattr(WifiInventory, 'read', read)
    url = f'/api/v1/changes/wifi-scopes/{x.scope}/catalog'
    window = {'ends_at': (utc_now() + timedelta(days=1)).isoformat()}
    assert client.post(f'{url}/start', headers=x.headers, json=window).status_code == 403
    started = client.post(f'{url}/start', headers=x.admin, json=window)
    assert started.status_code == 200, started.text
    assert started.json()['candidates'] == []
    assert client.post(f'{url}/start', headers=x.admin, json=window).status_code == 409

    broadcasts.extend([new, foreign])
    asyncio.run(_refresh(db_session, x.scope, WifiInventory(x.settings)))
    candidates = client.get(url, headers=x.admin).json()['candidates']
    assert [row['external_id'] for row in candidates] == ['new']
    assert client.get('/api/v1/networks', headers=x.admin).json() == []
    approval = {k: candidates[0][k] for k in ('external_id', 'ssid', 'vlan_tag')}
    assert client.post(f'{url}/approve', headers=x.admin, json={**approval, 'ssid': 'Cambió'}).status_code == 409
    approved = client.post(f'{url}/approve', headers=x.admin, json=approval)
    assert approved.status_code == 201, approved.text
    assert approved.json()['ssid'] == 'Red de feria'
    assert client.get('/api/v1/networks', headers=x.headers).json() == []

    broadcasts.remove(new)
    asyncio.run(_refresh(db_session, x.scope, WifiInventory(x.settings)))
    candidate = client.get(url, headers=x.admin).json()['candidates'][0]
    assert candidate['registered'] and not candidate['present']
    assert len(client.get('/api/v1/networks', headers=x.admin).json()) == 1


    closure_url = url.removesuffix('/catalog')
    preview = client.get(f'{closure_url}/closure-preview', headers=x.admin).json()
    closed = client.post(f'{closure_url}/closure-confirm', headers=x.admin, json={'revision': preview['revision']})
    assert closed.status_code == 200
    broadcasts.append(new)
    asyncio.run(_refresh(db_session, x.scope, WifiInventory(x.settings)))
    status = client.get(url, headers=x.admin).json()
    assert status['status'] == 'closed'
    assert status['candidates'] == [candidate]


@pytest.mark.parametrize(('method', 'suffix', 'body'), [
    ('GET', 'closure-preview', None),
    ('POST', 'closure-confirm', {'revision': '1' * 64}),
    ('POST', 'successor', {'revision': '1' * 64, 'name': 'Siguiente', 'event_name': 'Otro evento'}),
    ('GET', 'catalog', None),
    ('POST', 'catalog/start', {'ends_at': '2030-01-02T00:00:00Z'}),
    ('POST', 'catalog/approve', {'external_id': 'ssid-1', 'ssid': 'Prueba', 'vlan_tag': 20}),
])
def test_fair_admin_routes_reject_unauthenticated_and_technical_accounts(client, ssid_setup, method, suffix, body):
    url = f'/api/v1/changes/wifi-scopes/{ssid_setup.scope}/{suffix}'
    assert client.request(method, url, json=body).status_code == 401
    assert client.request(method, url, headers=ssid_setup.headers, json=body).status_code == 403


@pytest.mark.parametrize(('method', 'suffix', 'body'), [
    ('GET', '?scope_id=1', None),
    ('POST', '/preview', {'scope_id': 1, 'rows': [
        {'broadcast_id': 'ssid-1', 'network_id': 'network-1', 'purpose': 'Prueba'},
    ]}),
    ('GET', '/00000000-0000-0000-0000-000000000001', None),
    ('POST', '/00000000-0000-0000-0000-000000000001/confirm',
     {'revision': '1' * 64, 'row_numbers': [1]}),
    ('POST', '/00000000-0000-0000-0000-000000000001/retry', None),
])
def test_vlan_batch_routes_reject_accounts_without_change_permissions(client, viewer_user, login, method, suffix, body):
    _, headers = login(viewer_user.email, 'viewer-password')
    url = f'/api/v1/changes/ssid-vlan-batches{suffix}'
    assert client.request(method, url, json=body).status_code == 401
    assert client.request(method, url, headers=headers, json=body).status_code == 403


def test_individual_delivery_stores_encrypted_password_and_sends_qr_only_after_verification(db_session, ssid_setup, monkeypatch):
    from cryptography.fernet import Fernet
    from pydantic import SecretStr
    from app.changes import ssid_delivery
    from app.changes.ssid_schemas import SsidConfirm, SsidDeliveryDetails, SsidProposal

    smtp = []
    client = SimpleNamespace(starttls=lambda **kwargs: None, send_message=lambda message: smtp.append(message))
    class Smtp:
        def __enter__(self):
            return client
        def __exit__(self, *args):
            pass
    monkeypatch.setattr(ssid_delivery.smtplib, 'SMTP', lambda *args, **kwargs: Smtp())

    writer = SimpleNamespace(profile=lambda _: {}, verify=AsyncMock(return_value=True))
    password = 'private-demo-wifi'
    def with_passphrase(secret):
        assert secret.get_secret_value() == password
        return writer
    writer.with_passphrase = with_passphrase
    async def create(site, proposal, authorize):
        authorize()
        return 'created-delivery'
    writer.create = AsyncMock(side_effect=create)
    x = ssid_setup
    service = execution_service(db_session, x, writer)
    service.settings.ssid_delivery_key = SecretStr(Fernet.generate_key().decode())
    service.settings.smtp_host = 'smtp.example.test'
    service.settings.smtp_from = 'netbot@example.test'

    async def run():
        plan = await service.prepare(x.tech, SsidProposal(**x.proposal), delivery=SsidDeliveryDetails(
            recipient='recipient@example.com', passphrase=password,
        ))
        assert plan.delivery_recipient == 'recipient@example.com'
        assert password not in plan.model_dump_json()
        stored = db_session.get(SsidPlan, plan.id)
        assert password.encode() not in stored.delivery_payload
        assert b'recipient@example.com' not in stored.delivery_payload
        await ssid_delivery.deliver_pending(db_session, service, 10)
        assert not smtp
        await service.confirm(x.tech, plan.id, SsidConfirm(revision=plan.revision, row_numbers=[1]))
        result = await service.execute(plan.id)
        assert result.status == 'completed' and result.delivery_status == 'queued'
        await ssid_delivery.deliver_pending(db_session, service, 10)
        await ssid_delivery.deliver_pending(db_session, service, 10)
        assert len(smtp) == 1
        assert smtp[0]['To'] == 'recipient@example.com'
        attachment, = smtp[0].iter_attachments()
        assert attachment.get_filename() == 'acceso-wifi.svg'
        assert b'<svg' in attachment.get_payload(decode=True)
        assert db_session.get(SsidPlan, plan.id).delivery_status == 'sent'
        assert db_session.get(SsidPlan, plan.id).delivery_payload is None
        writer.create.assert_awaited_once()
    asyncio.run(run())


def test_delivery_validation_never_echoes_the_submitted_password(client, ssid_setup):
    invalid_secret = 'passphrase-should-not-appear-' * 4
    response = client.post('/api/v1/changes/ssid-plans/delivery', headers=ssid_setup.headers, json={
        'proposal': ssid_setup.proposal,
        'delivery': {'recipient': 'recipient@example.com', 'passphrase': invalid_secret},
    })
    assert response.status_code == 422
    assert invalid_secret not in response.text
