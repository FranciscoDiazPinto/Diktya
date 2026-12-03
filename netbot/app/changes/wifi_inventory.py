"""Inventario mínimo UniFi. Solo lectura: este adaptador no aprovisiona equipos."""
from urllib.parse import quote, urlsplit
import httpx
from app.core.config import Settings
from app.core.errors import ServiceUnavailable


def _inventory_error(resource: str, exc: Exception) -> ServiceUnavailable:
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        detail = {
            401: 'UniFi rechazó la autenticación.',
            403: 'La clave UniFi no tiene permiso para consultar este recurso.',
            404: 'Revisa el sitio, la ruta y la versión de UniFi Network.',
            429: 'UniFi limitó temporalmente las consultas.',
        }.get(status, 'UniFi respondió con un estado inesperado.')
        return ServiceUnavailable(f'UniFi · {resource} · HTTP {status}. {detail}')
    if isinstance(exc, httpx.TimeoutException):
        detail = 'Se agotó el tiempo de espera.'
    elif isinstance(exc, httpx.TransportError):
        detail = 'No se pudo establecer la conexión. Revisa conectividad y TLS.'
    else:
        detail = 'La respuesta no coincide con el formato de inventario esperado.'
    return ServiceUnavailable(f'UniFi · {resource}. {detail}')


def _broadcast_network_id(broadcast, network_ids, default_network_id):
    reference = broadcast.get('network')
    if not isinstance(reference, dict):
        return None
    if reference.get('type') == 'NATIVE':
        return default_network_id
    network_id = reference.get('networkId')
    if reference.get('type') == 'SPECIFIC' and isinstance(network_id, str) and network_id in network_ids:
        return network_id
    return None


class WifiInventory:
    def __init__(self, settings: Settings, transport=None):
        self.settings, self.transport = settings, transport

    def _client(self):
        s = self.settings
        if s.unifi_inventory_mode != 'api' or not s.unifi_api_base_url or not s.unifi_api_key:
            raise ServiceUnavailable('Configura el inventario UniFi o habilita explícitamente el modo mock.')
        url = urlsplit(s.unifi_api_base_url)
        if url.scheme != 'https' or url.username or url.password or url.query or url.fragment:
            raise ServiceUnavailable('La URL base UniFi debe usar HTTPS y no contener credenciales ni parámetros.')
        return httpx.AsyncClient(base_url=s.unifi_api_base_url.rstrip('/')+'/',
                    headers={'X-API-Key':s.unifi_api_key.get_secret_value()}, verify=s.unifi_ca_bundle or True,
                    timeout=s.unifi_timeout_seconds, follow_redirects=False, transport=self.transport)

    @staticmethod
    async def _pages(client, resource):
        items = []
        for _ in range(50):
            response = await client.get(resource, params={'offset':len(items),'limit':200})
            response.raise_for_status()
            data = response.json()
            rows = data['data']
            if not isinstance(rows,list) or not isinstance(data['totalCount'],int) or data['totalCount'] < 0:
                raise ValueError()
            items.extend(rows)
            if len(items) > data['totalCount'] or len({r['id'] for r in items}) != len(items):
                raise ValueError()
            if not rows or len(items) >= data['totalCount']:
                if len(items) < data['totalCount']: raise ValueError()
                return items
        raise ValueError()

    async def sites(self) -> list[dict]:
        if self.settings.unifi_inventory_mode == 'mock':
            return [{'id': 'demo-site', 'name': 'Sitio de demostración'}]
        try:
            async with self._client() as client:
                rows = await self._pages(client, 'sites')
            return [{'id': row['id'], 'name': row.get('name') or row['id'],
                     'reference': row.get('internalReference')} for row in rows]
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            raise _inventory_error('sitios', exc) from None

    async def read(self, site_id: str) -> dict:
        s = self.settings
        if s.unifi_inventory_mode == 'mock':
            if site_id != 'demo-site':
                raise ServiceUnavailable('El inventario simulado solo contiene demo-site.')
            return {'source':'mock', 'simulated':True, 'site_id':site_id,
                    'aps':[{'id':'demo-ap-1','name':'AP de demostración','state':'ONLINE'},
                           {'id':'ap-hall','name':'AP Hall','state':'ONLINE'},
                           {'id':'ap-norte','name':'AP Sala Norte','state':'ONLINE'}],
                    'networks':[{'id':'demo-network-20','name':'VLAN demo 20','tag':20}], 'ssids':[]}
        resource = 'versión de Network'
        try:
            async with self._client() as client:
                info = await client.get('info')
                info.raise_for_status()
                version = info.json()['applicationVersion']
                if not isinstance(version, str) or not version:
                    raise ValueError()
                base = f'sites/{quote(site_id, safe="")}'
                resource = 'dispositivos'
                devices = await self._pages(client, f'{base}/devices')
                aps = [{'id': d['id'], 'name': d['name'], 'state': d.get('state')}
                       for d in devices if 'accessPoint' in d.get('features', [])]
                resource = 'redes y VLAN'
                networks = await self._pages(client, f'{base}/networks')
                mapped_networks = [{'id': n['id'], 'name': n['name'], 'tag': n['vlanId']} for n in networks]
                default_ids = [n['id'] for n in networks if n.get('default') is True]
                default_id = default_ids[0] if len(default_ids) == 1 else None
                network_ids = {n['id'] for n in networks}
                resource = 'SSID'
                broadcasts = await self._pages(client, f'{base}/wifi/broadcasts')
                return {'source':'unifi', 'simulated':False, 'site_id':site_id, 'application_version':version,
                        'aps':aps, 'networks':mapped_networks,
                        'ssids':[{'id':b['id'], 'ssid':b['name'],
                                  'network_id':_broadcast_network_id(b, network_ids, default_id)}
                                 for b in broadcasts]}
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            # Los mensajes públicos se construyen sin URL, cabeceras ni cuerpo.
            raise _inventory_error(resource, exc) from None



    async def read_broadcast(self, site_id: str, broadcast_id: str) -> dict:
        """Consulta la configuración de un SSID existente sin modificarla."""
        s = self.settings

        if s.unifi_inventory_mode != 'api':
            raise ServiceUnavailable(
                'La consulta detallada de SSID requiere el inventario UniFi en modo API.'
            )

        if not s.unifi_api_base_url or not s.unifi_api_key:
            raise ServiceUnavailable('La conexión UniFi no está configurada.')

        url = urlsplit(s.unifi_api_base_url)
        if (
            url.scheme != 'https'
            or url.username
            or url.password
            or url.query
            or url.fragment
        ):
            raise ServiceUnavailable('La URL base UniFi no es válida.')

        if not site_id or not broadcast_id:
            raise ServiceUnavailable('El sitio y el SSID son obligatorios.')

        path = (
            f'sites/{quote(site_id, safe="")}/wifi/broadcasts/'
            f'{quote(broadcast_id, safe="")}'
        )

        try:
            async with httpx.AsyncClient(
                base_url=s.unifi_api_base_url.rstrip('/') + '/',
                headers={'X-API-Key': s.unifi_api_key.get_secret_value()},
                verify=s.unifi_ca_bundle or True,
                timeout=s.unifi_timeout_seconds,
                follow_redirects=False,
                transport=self.transport,
            ) as client:
                response = await client.get(path)
                response.raise_for_status()
                data = response.json()

                if not isinstance(data, dict):
                    raise ValueError('Respuesta inválida.')

                if data.get('id') != broadcast_id:
                    raise ValueError('El identificador del SSID no coincide.')

                network = data.get('network')

                if not isinstance(network, dict):
                    raise ValueError('El SSID no tiene información de red válida.')

                if network.get('type') != 'SPECIFIC':
                    raise ValueError('El SSID no utiliza una red específica.')

                network_id = network.get('networkId')

                if not isinstance(network_id, str) or not network_id:
                    raise ValueError('La red actual no tiene identificador válido.')

                device_filter = data.get('broadcastingDeviceFilter')
                ap_ids = None
                if isinstance(device_filter, dict) and device_filter.get('type') == 'DEVICES':
                    ap_ids = device_filter.get('deviceIds')
                    if not isinstance(ap_ids, list) or not ap_ids or not all(
                        isinstance(ap_id, str) and ap_id for ap_id in ap_ids
                    ):
                        raise ValueError('Selección de AP inválida.')
                    ap_ids = sorted(set(ap_ids))

                return {
                    'ap_ids': ap_ids,
                    'id': broadcast_id,
                    'ssid': data.get('name'),
                    'network_id': network_id,
                    'network_type': network['type'],
                    'source': 'unifi',
                    'simulated': False,
                }

        except (httpx.HTTPError, ValueError, TypeError, KeyError):
            raise ServiceUnavailable(
                'No se pudo consultar la configuración del SSID en UniFi.'
            ) from None
