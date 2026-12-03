// Inventario persistido: resumen, dispositivos, alertas, SSID/VLAN y planos de cobertura.
// Solo lectura salvo la gestión de planos. El texto externo se inserta con textContent.
import { createVisiblePolling } from './visible-polling.mjs';
import { createFairLayouts } from './fair-layouts.mjs';
import { formatBytes } from './format.mjs';

const PAGE_SIZE = 25;
const POLL_MS = 15000;
const STATE_LABELS = { online: 'En línea', degraded: 'Degradado', offline: 'Fuera de línea', maintenance: 'Mantención', unknown: 'Desconocido' };
const TYPE_LABELS = { ap: 'AP', switch: 'Switch', gateway: 'Gateway', firewall: 'Firewall', unknown: 'Desconocido' };
const STATE_PILL = { online: 'ok', degraded: 'warn', offline: 'block', maintenance: 'off', unknown: 'off' };
const SOURCE_LABELS = { opnsense: 'OPNsense', unifi: 'UniFi', mock: 'Simulador' };

export function createInventory({ document, window, Option, state, api, textNode, onScopeCreated, onOpenCsv }) {
  const $ = (selector) => document.querySelector(selector);
  const MONITORING = '/api/v1/monitoring';
  const local = { offset: 0, canManage: false, plan: null, planUrl: null, selected: null, planToken: 0, hasData: false };
  let wireless = null, wirelessVisible = false, trafficRequest = null;
  let traffic = new Map();
  const wirelessFilters = ['#ssid-state-filter', '#vlan-state-filter', '#vlan-traffic-filter'];
  const NO_DATA = 'Sin datos de las fuentes todavía.';
  const dateTime = (value) => (value ? new Date(value).toLocaleString('es-CL') : '–');

  const cell = (value, className) => textNode('td', value, className);
  const pill = (label, tone) => { const td = document.createElement('td'); td.append(textNode('span', label, `pill ${tone}`)); return td; };
  function row(...cells) { const tr = document.createElement('tr'); tr.append(...cells); return tr; }
  function emptyRow(colspan, message) { const td = textNode('td', message, 'empty-state'); td.colSpan = colspan; return row(td); }

  const fairs = createFairLayouts({
    document, Option, state, api, onScopeCreated, onOpenCsv,
    onRefresh: () => local.plan ? openPlan(local.plan.id) : loadPlans(),
    onSelect: () => {
      clearPlan();
      $('#plan-form').reset?.();
      $('#plan-select').replaceChildren(new Option('Selecciona un plano', ''));
      return loadPlans();
    },
  });

  function clearPlan() {
    local.planToken += 1;
    local.plan = null;
    local.selected = null;
    releaseImage();
    $('#plan-stage').hidden = true;
    $('#plan-delete').hidden = true;
    $('#plan-unplaced').replaceChildren();
    $('#plan-detail').replaceChildren(textNode('p', 'Selecciona un AP.', 'empty-state'));
    $('#plan-status').textContent = '';
  }

  const polling = createVisiblePolling({
    document, window, interval: POLL_MS, read: readInventory,
    onPause: () => { trafficRequest?.abort(); trafficRequest = null; },
  });

  function reset() {
    polling.stop();
    fairs.reset();
    setWirelessVisible(false);
    wireless = null;
    traffic.clear();
    for (const selector of wirelessFilters) $(selector).value = '';
    $('#ssids-body').replaceChildren();
    $('#vlans-body').replaceChildren();
    $('#wireless-results').textContent = '';
    local.offset = 0; local.canManage = false; local.plan = null; local.selected = null; local.planToken += 1; local.hasData = false;
    releaseImage();
    $('#plan-stage').hidden = true;
    $('#plan-markers').replaceChildren();
    $('#plan-unplaced').replaceChildren();
    $('#plan-status').textContent = '';
    $('#plan-upload').disabled = false;
  }

  function configureUser(user) {
    const allowed = Boolean(user.permissions?.includes('monitoring:read'));
    document.querySelectorAll('.nav-item[href="#devices"], .nav-item[href="#alerts"], .nav-item[href="#coverage"]').forEach((element) => { element.hidden = !allowed; });
    local.canManage = Boolean(user.permissions?.includes('networks:manage'));
    $('#plan-form').hidden = !local.canManage;
    $('#plan-delete').hidden = true;
    if (!allowed) { polling.stop(); return Promise.resolve(); }
    return Promise.all([polling.start(), fairs.configure(local.canManage).then(() => loadPlans())]);
  }

  const refresh = () => polling.refresh(true);

  async function readInventory({ signal, current }) {
    const session = state.session;
    if (wirelessVisible) void refreshVlanTraffic();
    const stateFilter = $('#devices-state').value;
    const typeFilter = $('#devices-type').value;
    const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(local.offset) });
    if (stateFilter) params.set('state', stateFilter);
    if (typeFilter) params.set('type', typeFilter);
    try {
      const [summary, devices, alerts, ssids, vlans] = await Promise.all([
        api.authedRequest(`${MONITORING}/summary`, { signal }),
        api.authedRequest(`${MONITORING}/devices?${params}`, { signal }),
        api.authedRequest(`${MONITORING}/alerts?limit=50`, { signal }),
        api.authedRequest(`${MONITORING}/ssids?limit=200`, { signal }),
        api.authedRequest(`${MONITORING}/vlans?limit=200`, { signal }),
      ]);
      if (!current() || session !== state.session) return;
      if (stateFilter !== $('#devices-state').value || typeFilter !== $('#devices-type').value) return;
      local.hasData = summary.last_update_at != null;
      renderSummary(summary);
      renderDevices(devices);
      renderAlerts(alerts);
      wireless = {ssids, vlans};
      renderWireless();
      if (local.plan && !signal.aborted) await openPlan(local.plan.id, false, signal);
    } catch (error) {
      if (!current() || session !== state.session || error.status === 401) return;
      const banner = $('#inventory-stale');
      banner.hidden = false;
      banner.textContent = 'Sin conexión con la API de Netbot. Reintentando automáticamente…';
    }
  }

  function renderSummary(data) {
    const availability = data.availability_percent == null ? 'Sin datos' : `${data.availability_percent.toFixed(2)} %`;
    const hasWifiInventory = data.sources.some(({ source, last_success_at }) =>
      ["unifi", "mock"].includes(source) && last_success_at);
    const items = [
      ['APs en línea', hasWifiInventory ? `${data.access_points_online} / ${data.access_points_total}` : '–'],
      ['APs fuera de línea', hasWifiInventory ? data.access_points_offline : '–'],
      ['VLAN activas', data.vlans_active],
      ['SSID activos', hasWifiInventory ? data.ssids_active : '–'],
      [`Disponibilidad ${data.availability_window_hours} h`, availability],
      ['Alertas activas', data.active_alerts],
    ].map(([label, value]) => [label, local.hasData ? value : '–']); // sin lecturas, cero sería falso
    $('#inventory-kpis').replaceChildren(...items.map(([label, value]) => {
      const box = document.createElement('div');
      box.append(textNode('small', label), textNode('strong', String(value)));
      return box;
    }));
    $('#inventory-updated').textContent = data.last_update_at ? dateTime(data.last_update_at) : 'Sin datos';
    $('#nav-alerts').textContent = String(data.active_alerts);
    const label = (source) => SOURCE_LABELS[source.source] || source.source;
    const never = data.sources.filter((source) => !source.last_success_at).map(label);
    const outdated = data.sources.filter((source) => source.stale && source.last_success_at).map(label);
    const banner = $('#inventory-stale');
    banner.hidden = !never.length && !outdated.length;
    banner.textContent = [
      never.length ? `Sin datos de ${never.join(', ')}.` : '',
      outdated.length ? `Datos desactualizados de ${outdated.join(', ')}: se muestran los últimos conocidos.` : '',
    ].filter(Boolean).join(' ');
    $('#inventory-sources').replaceChildren(...data.sources.map((source) => {
      const detail = source.status === 'ok' ? 'Operativa' : source.status === 'degraded' ? 'Parcial' : 'No disponible';
      const version = source.version ? ` ${source.version}` : '';
      const error = source.last_error_message ? ` · ${source.last_error_message}` : '';
      const read = source.last_success_at ? ` · ${source.stale ? 'Lectura anterior' : 'Lectura'} ${dateTime(source.last_success_at)}` : '';
      return textNode('span', `${SOURCE_LABELS[source.source] || source.source}${version}: ${detail}${read}${error}`, 'source-chip');
    }));
  }

  function deviceTypeCell(type) {
    const knownType = Object.hasOwn(TYPE_LABELS, type) ? type : 'unknown';
    const td = cell('');
    const icon = textNode('span', '', `device-icon device-icon--${knownType}`);
    icon.setAttribute('aria-hidden', 'true');
    td.append(icon, textNode('span', TYPE_LABELS[knownType]));
    return td;
  }

  function renderDevices(page) {
    const body = $('#devices-body');
    body.replaceChildren(...(page.items.length ? page.items.map((device) => row(
      cell(device.name), deviceTypeCell(device.device_type),
      cell(device.ip_address || '–', 'mono'),
      pill(device.stale ? `${STATE_LABELS[device.state]} (desactualizado)` : STATE_LABELS[device.state], STATE_PILL[device.state]),
      cell(dateTime(device.last_online_at), 'mono'),
    )) : [emptyRow(5, local.hasData ? 'Sin dispositivos para este filtro.' : NO_DATA)]));
    const last = Math.min(page.offset + page.items.length, page.total);
    $('#devices-page').textContent = page.total ? `${page.offset + 1}–${last} de ${page.total}` : '0 de 0';
    $('#devices-prev').disabled = page.offset === 0;
    $('#devices-next').disabled = last >= page.total;
  }

  function renderAlerts(page) {
    $('#alerts-body').replaceChildren(...(page.items.length ? page.items.map((alert) => row(
      pill(alert.severity === 'critical' ? 'Crítica' : 'Advertencia', alert.severity === 'critical' ? 'block' : 'warn'),
      cell(alert.device_name || SOURCE_LABELS[alert.source] || alert.source), cell(alert.message),
      cell(dateTime(alert.detected_at), 'mono'),
    )) : [emptyRow(4, local.hasData ? 'Sin alertas activas.' : `${NO_DATA} No se puede evaluar la red.`)]));
  }

  function setWirelessVisible(visible) {
    if (visible === wirelessVisible) return;
    wirelessVisible = visible;
    if (visible) void refreshVlanTraffic();
    else {
      trafficRequest?.abort();
      trafficRequest = null;
      traffic.clear();
      renderWireless();
    }
  }

  async function refreshVlanTraffic() {
    if (trafficRequest || document.visibilityState === 'hidden') return;
    const session = state.session;
    const request = new AbortController();
    trafficRequest = request;
    try {
      const data = await api.authedRequest(`${MONITORING}/vlans/traffic`, {signal: AbortSignal.any([request.signal, AbortSignal.timeout(15000)])});
      if (!request.signal.aborted && session === state.session) {
        traffic = new Map(data.map((item) => [item.interface_key, item]));
      }
    } catch {
      if (!request.signal.aborted && session === state.session) traffic.clear();
    } finally {
      if (trafficRequest === request) {
        trafficRequest = null;
        if (session === state.session) renderWireless();
      }
    }
  }

  function renderWireless() {
    if (!wireless) return;
    const {ssids, vlans} = wireless;
    const [ssidFilter, vlanFilter, trafficFilter] = wirelessFilters.map(selector => $(selector).value);
    const getState = (item, link) => {
      if (item.stale) return {key: 'unknown', label: 'Dato desactualizado'};
      if (item.enabled === true) return {key: 'active', label: 'Activo'};
      if (item.enabled === false) return {key: 'inactive', label: 'Inactivo'};
      if (link === 'up') return {key: 'active', label: 'Enlace activo'};
      if (link === 'down') return {key: 'inactive', label: 'Enlace inactivo'};
      return {key: 'unknown', label: 'Sin datos'};
    };
    const renderState = ({key, label}) => pill(label, key === 'active' ? 'ok' : 'off');
    const filteredSsids = ssids.items
      .map(item => ({item, state: getState(item)}))
      .filter(row => !ssidFilter || row.state.key === ssidFilter);
    const filteredVlans = vlans.items
      .map(item => {
        const metrics = item.stale ? null : traffic.get(item.interface_key);
        return {item, state: getState(item, metrics?.link_status), total: metrics?.total_bytes ?? null};
      })
      .filter(row => !vlanFilter || row.state.key === vlanFilter)
      .filter(({total}) => trafficFilter === 'zero' ? total === 0 : trafficFilter === 'unknown' ? total === null : true);
    if (trafficFilter === 'high' || trafficFilter === 'low') {
      const direction = trafficFilter === 'high' ? -1 : 1;
      filteredVlans.sort((a, b) => a.total === null ? Number(b.total !== null)
        : b.total === null ? -1 : (a.total - b.total) * direction);
    }

    $('#ssids-body').replaceChildren(...(filteredSsids.length ? filteredSsids.map(({item, state}) => row(
      cell(item.name), renderState(state), cell(item.security || '–', 'mono'), cell(item.vlan_tag ?? 'Sin resolver', 'mono'),
    )) : [emptyRow(4, ssids.items.length ? 'Sin SSID para este filtro.' : local.hasData ? 'Sin SSID registrados.' : NO_DATA)]));
    $('#vlans-body').replaceChildren(...(filteredVlans.length ? filteredVlans.map(({item, state, total}) => row(
      cell(item.tag, 'mono'), cell(item.name || '–'), cell(SOURCE_LABELS[item.source] || item.source),
      renderState(state), cell(total === null ? 'Sin datos' : formatBytes(total), 'mono'),
    )) : [emptyRow(5, vlans.items.length ? 'Sin VLAN para estos filtros.' : local.hasData ? 'Sin VLAN registradas.' : NO_DATA)]));
    const results = `${filteredSsids.length} de ${ssids.total} SSID y ${filteredVlans.length} de ${vlans.total} VLAN.`;
    if ($('#wireless-results').textContent !== results) $('#wireless-results').textContent = results;
  }

  // ------------------------------------------------------------------ //
  // Planos
  // ------------------------------------------------------------------ //

  function releaseImage() {
    if (local.planUrl) window.URL.revokeObjectURL(local.planUrl);
    local.planUrl = null;
    $('#plan-image').removeAttribute?.('src');
  }

  async function loadPlans(selectId) {
    const session = state.session, fairId = fairs.selectedId();
    try {
      const plans = await api.authedRequest(`${MONITORING}/plans`);
      if (session !== state.session || fairId !== fairs.selectedId()) return;
      const select = $('#plan-select');
      const available = plans.filter(plan => !local.canManage || (plan.fair_id ?? null) === fairId);
      select.replaceChildren(new Option(available.length ? 'Selecciona un plano' : 'Sin planos cargados', ''),
        ...available.map(plan => new Option(plan.name, String(plan.id))));
      const target = selectId ?? local.plan?.id ?? (fairId !== null ? available[0]?.id : null);
      if (target != null && available.some(plan => plan.id === target)) {
        select.value = String(target);
        await openPlan(target, true);
      } else if (fairId !== null) {
        $('#plan-status').textContent = 'Esta feria aún no tiene planos. Carga una imagen PNG o JPEG para empezar.';
      }
    } catch (error) {
      if (session === state.session && fairId === fairs.selectedId()) $('#plan-status').textContent = error.message;
    }
  }

  async function openPlan(id, reloadImage = false, signal) {
    const session = state.session;
    const token = ++local.planToken;
    try {
      const plan = await api.authedRequest(`${MONITORING}/plans/${id}`, { signal });
      const blob = reloadImage ? await api.authedRequest(`${MONITORING}/plans/${id}/image`, { raw: true }) : null;
      if (signal?.aborted || session !== state.session || token !== local.planToken) return;
      local.plan = plan;
      if (blob) {
        releaseImage();
        local.planUrl = window.URL.createObjectURL(blob);
        $('#plan-image').src = local.planUrl;
      }
      $('#plan-stage').hidden = false;
      $('#plan-delete').hidden = !local.canManage;
      renderPlan();
    } catch (error) {
      if (!signal?.aborted && session === state.session && token === local.planToken) $('#plan-status').textContent = error.message;
    }
  }

  function renderPlan() {
    const { placed, unplaced } = local.plan;
    $('#plan-markers').replaceChildren(...placed.map((ap) => {
      const marker = textNode('button', '', `plan-marker ${ap.state}${local.selected === ap.device_id ? ' selected' : ''}`);
      marker.type = 'button';
      marker.title = `${ap.name} · ${STATE_LABELS[ap.state]}`;
      marker.setAttribute('aria-label', marker.title);
      marker.style.left = `${ap.x * 100}%`;
      marker.style.top = `${ap.y * 100}%`;
      marker.addEventListener('click', (event) => { event.stopPropagation(); selectDevice(ap.device_id); });
      return marker;
    }));
    $('#plan-unplaced').replaceChildren(...(unplaced.length ? unplaced.map((ap) => {
      const button = textNode('button', `${ap.name} · sin ubicar`, local.selected === ap.device_id ? 'selected' : '');
      button.type = 'button';
      button.addEventListener('click', () => selectDevice(ap.device_id));
      return button;
    }) : [textNode('p', placed.length ? 'Todos los AP están ubicados.' : 'Sin AP en el inventario.', 'empty-state')]));
  }

  async function selectDevice(id) {
    const session = state.session, planId = local.plan?.id;
    const current = () => session === state.session && local.plan?.id === planId && local.selected === id;
    local.selected = id;
    renderPlan();
    if (local.canManage) $('#plan-status').textContent = 'Pulsa la imagen para guardar la ubicación del AP seleccionado.';
    try {
      const device = await api.authedRequest(`${MONITORING}/devices/${id}`);
      if (!current()) return;
      const lines = [textNode('p', device.name), textNode('p', `${TYPE_LABELS[device.device_type]} · ${STATE_LABELS[device.state]}`),
        textNode('p', `IP: ${device.ip_address || '–'}`), textNode('p', `Modelo: ${device.model || '–'}`),
        textNode('p', `Visto: ${dateTime(device.last_online_at)}`),
        ...(device.alerts.length ? device.alerts.map((alert) => textNode('p', alert.message)) : [textNode('p', 'Sin alertas activas.')])];
      if (local.canManage) {
        lines.push(textNode('p', 'Pulsa el plano para ubicar este AP.'));
        if (local.plan?.placed.some((ap) => ap.device_id === id)) {
          const remove = textNode('button', 'Quitar del plano');
          remove.type = 'button';
          remove.addEventListener('click', () => removePlacement(id));
          lines.push(remove);
        }
      }
      $('#plan-detail').replaceChildren(...lines);
    } catch (error) {
      if (current()) $('#plan-status').textContent = error.message;
    }
  }

  async function place(x, y) {
    const id = local.selected;
    if (!local.canManage || !id || !local.plan) return;
    const session = state.session, token = local.planToken, planId = local.plan.id;
    const current = () => session === state.session && token === local.planToken;
    const clamp = (value) => Math.min(Math.max(value, 0), 1);
    try {
      await api.authedRequest(`${MONITORING}/plans/${planId}/placements/${id}`, { method: 'PUT', body: JSON.stringify({ x: clamp(x), y: clamp(y) }) });
      if (!current()) return;
      $('#plan-status').textContent = 'Ubicación guardada.';
      await openPlan(planId);

    } catch (error) { if (current()) $('#plan-status').textContent = error.message; }
  }

  async function removePlacement(id) {
    if (!local.plan) return;
    const session = state.session, token = local.planToken, planId = local.plan.id;
    const current = () => session === state.session && token === local.planToken;
    try {
      await api.authedRequest(`${MONITORING}/plans/${planId}/placements/${id}`, { method: 'DELETE' });
      if (!current()) return;
      await openPlan(planId);
      if (session === state.session && local.plan?.id === planId && local.selected === id) await selectDevice(id);
    } catch (error) { if (current()) $('#plan-status').textContent = error.message; }
  }

  $('#plan-stage').addEventListener('click', (event) => {
    const box = $('#plan-stage').getBoundingClientRect();
    if (box.width && box.height) place((event.clientX - box.left) / box.width, (event.clientY - box.top) / box.height);
  });

  $('#plan-select').addEventListener('change', () => {
    const id = $('#plan-select').value;
    clearPlan();
    if (id) openPlan(Number(id), true);
  });

  $('#plan-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const file = $('#plan-file').files?.[0];
    if (!file || !['image/png', 'image/jpeg'].includes(file.type)) { $('#plan-status').textContent = 'Selecciona una imagen PNG o JPEG.'; return; }
    const session = state.session, fairId = fairs.selectedId();
    const name = encodeURIComponent($('#plan-name').value.trim());
    $('#plan-upload').disabled = true;
    try {
      const body = new Uint8Array(await file.arrayBuffer());
      if (session !== state.session || fairId !== fairs.selectedId()) return;
      const group = fairId === null ? '' : `&fair_id=${fairId}`;
      const plan = await api.authedRequest(`${MONITORING}/plans?name=${name}${group}`, { method: 'POST', headers: { 'Content-Type': file.type }, body });
      if (session !== state.session || fairId !== fairs.selectedId()) return;
      clearPlan();
      $('#plan-status').textContent = 'Plano cargado. Selecciona un AP y márcalo en el plano.';
      $('#plan-form').reset?.();
      await loadPlans(plan.id);
    } catch (error) {
      if (session === state.session && fairId === fairs.selectedId()) $('#plan-status').textContent = error.message;
    } finally {
      if (session === state.session) $('#plan-upload').disabled = false;
    }
  });

  $('#plan-delete').addEventListener('click', async () => {
    if (!local.plan) return;
    const session = state.session, token = local.planToken;
    const current = () => session === state.session && token === local.planToken;
    try {
      await api.authedRequest(`${MONITORING}/plans/${local.plan.id}`, { method: 'DELETE' });
      if (current()) {
        clearPlan();
        await loadPlans();
      }
    } catch (error) { if (current()) $('#plan-status').textContent = error.message; }
  });

  for (const selector of wirelessFilters) $(selector).addEventListener('change', renderWireless);

  ['#devices-state', '#devices-type'].forEach((selector) => $(selector).addEventListener('change', () => { local.offset = 0; refresh(); }));
  $('#devices-prev').addEventListener('click', () => { local.offset = Math.max(0, local.offset - PAGE_SIZE); refresh(); });
  $('#devices-next').addEventListener('click', () => { local.offset += PAGE_SIZE; refresh(); });

  return { configureUser, reset, refresh, setWirelessVisible,
    openFair: fairs.openFair, refreshFairs: () => fairs.configure(local.canManage) };
}
