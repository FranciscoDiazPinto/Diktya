const ENDPOINT = '/api/v1/changes/fair-layouts';

export function createFairLayouts({ document, Option, state, api, onScopeCreated, onOpenCsv, onSelect, onRefresh }) {
  const $ = id => document.querySelector('#' + id);
  const panel = $('fair-layout');
  // The coverage view is mounted with the inventory runtime.
  if (!panel) return { reset() {}, async configure() {}, async openFair() {}, selectedId: () => null };
  const select = $('fair-layout-select');
  const create = $('fair-layout-create');
  const site = $('fair-layout-site');
  const access = $('fair-layout-access');
  const publish = $('fair-layout-publish');
  const status = $('fair-layout-status');
  const accessStatus = $('fair-layout-access-status');
  const createStatus = $('fair-layout-create-status');
  const refresh = $('fair-layout-refresh');
  const openCsv = $('fair-layout-open-csv');
  const reviewAccess = $('fair-layout-review-access');
  const steps = ['create', 'plan', 'access'].map(step => $('fair-layout-step-' + step));
  const groups = ['aps', 'networks', 'profiles', 'users'];
  let fairs = [], selectionVersion = 0, requestVersion = 0, listVersion = 0;

  const selectedId = () => Number(select.value) || null;
  const selectedFair = () => fairs.find(fair => fair.id === selectedId());
  const post = (path, data) => api.authedRequest(ENDPOINT + path, {
    method: 'POST', body: JSON.stringify(data),
  });

  function showStep(index) {
    steps.forEach((step, position) => {
      if (position === index) step.setAttribute('aria-current', 'step');
      else step.removeAttribute?.('aria-current');
    });
  }

  function reset() {
    selectionVersion += 1;
    requestVersion += 1;
    listVersion += 1;
    fairs = [];
    select.disabled = refresh.disabled = false;
    refresh.hidden = openCsv.hidden = reviewAccess.hidden = true;
    reviewAccess.setAttribute('aria-expanded', 'false');
    showStep(0);
    select.replaceChildren(new Option('Planos generales', ''));
    site.replaceChildren();
    create.reset?.();
    $('fair-layout-create-button').disabled = false;
    $('fair-layout-publish-button').disabled = false;
    $('fair-layout-new').open = false;
    panel.hidden = true;
    access.hidden = publish.hidden = true;
    access.open = false;
    status.textContent = accessStatus.textContent = createStatus.textContent = '';
    for (const group of groups) $('fair-layout-' + group).replaceChildren();
  }

  async function configure(canManage) {
    panel.hidden = !canManage;
    if (!canManage) return;
    const session = state.session, version = ++listVersion;
    const current = () => session === state.session && version === listVersion;
    try {
      const result = await api.authedRequest(ENDPOINT);
      if (!current()) return;
      const previous = selectedId();
      fairs = result;
      select.replaceChildren(new Option('Planos generales', ''),
        ...fairs.map(fair => new Option(fair.name, fair.id)));
      if (fairs.some(fair => fair.id === previous)) select.value = String(previous);
    } catch (error) {
      if (current()) status.textContent = error.message;
    }
  }

  function selectFair() {
    selectionVersion += 1;
    const fair = selectedFair();
    refresh.hidden = !fair;
    openCsv.hidden = !fair?.scope_id;
    showStep(fair?.scope_id ? 2 : fair ? 1 : 0);
    access.hidden = reviewAccess.hidden = !fair || Boolean(fair.scope_id);
    access.open = false;
    publish.hidden = true;
    accessStatus.textContent = '';
    for (const group of groups) $('fair-layout-' + group).replaceChildren();
    status.textContent = fair?.scope_id ? 'Feria habilitada en Carga CSV y Excel.'
      : fair ? `${fair.name} · Carga un plano, selecciona un AP y marca su ubicación. Luego habilita la carga CSV y Excel.`
      : 'Estás en Planos generales. Selecciona una feria o crea una para preparar sus planos.';
    return onSelect();
  }

  select.addEventListener('change', selectFair);
  openCsv.addEventListener('click', event => {
    const scopeId = selectedFair()?.scope_id;
    if (!scopeId || !onOpenCsv) return;
    event.preventDefault();
    onOpenCsv(scopeId);
  });
  $('fair-layout-new').addEventListener('toggle', async event => {
    if (!event.target.open) return;
    const session = state.session;
    site.replaceChildren(new Option('Consultando sitios…', ''));
    createStatus.textContent = '';
    try {
      const sites = await api.authedRequest(ENDPOINT + '/sites');
      if (session !== state.session) return;
      site.replaceChildren(new Option(sites.length ? 'Selecciona el sitio' : 'No hay un sitio de monitoreo configurado', ''),
        ...sites.map(item => new Option(item.name, item.id)));
      if (sites.length === 1) site.value = sites[0].id;
    } catch (error) {
      if (session === state.session) {
        site.replaceChildren(new Option('Sitios no disponibles', ''));
        createStatus.textContent = error.message;
      }
    }
  });

  create.addEventListener('submit', async event => {
    event.preventDefault();
    const session = state.session;
    const button = $('fair-layout-create-button');
    if (button.disabled) return;
    button.disabled = true;
    const version = selectionVersion;
    createStatus.textContent = 'Guardando feria…';
    try {
      const fair = await post('', { name: $('fair-layout-name').value.trim(), site_id: site.value });
      if (session !== state.session) return;
      listVersion += 1;
      fairs.unshift(fair);
      select.append(new Option(fair.name, fair.id));
      createStatus.textContent = '';
      create.reset?.();
      $('fair-layout-new').open = false;
      if (selectionVersion !== version) return;
      select.value = String(fair.id);
      const loading = selectFair();
      $('plan-name').focus();
      await loading;
    } catch (error) {
      if (session === state.session) {
        createStatus.textContent = error.message;
        createStatus.focus();
      }
    } finally {
      if (session === state.session) button.disabled = false;
    }
  });

  refresh.addEventListener('click', async () => {
    const id = selectedId(), session = state.session, version = selectionVersion;
    const current = () => session === state.session && version === selectionVersion;
    if (!id || refresh.disabled) return;
    refresh.disabled = true;
    try {
      await post('/' + id + '/refresh', {});
      if (!current()) return;
      await onRefresh();
      if (current()) status.textContent = 'Inventario de AP actualizado para esta feria.';
    } catch (error) {
      if (current()) status.textContent = error.message;
    } finally {
      if (session === state.session) refresh.disabled = false;
    }
  });

  function renderChoices(group, items, label) {
    const host = $('fair-layout-' + group);
    const chosen = new Set(checked(group));
    if (!items.length) {
      const message = document.createElement('p');
      message.textContent = 'Sin opciones disponibles.';
      host.replaceChildren(message);
      return;
    }
    host.replaceChildren(...items.map(item => {
      const option = document.createElement('label');
      const input = document.createElement('input');
      input.type = 'checkbox';
      input.name = group;
      input.value = JSON.stringify(item);
      input.checked = chosen.has(input.value);
      option.append(input, document.createTextNode(' ' + label(item)));
      return option;
    }));
  }

  function checked(group) {
    return Array.from($('fair-layout-' + group).querySelectorAll('input:checked'), input => input.value);
  }

  async function loadOptions() {
    const id = selectedId(), session = state.session, version = selectionVersion;
    if (!id || access.hidden || $('fair-layout-publish-button').disabled) return;
    const request = ++requestVersion;
    const current = () => session === state.session && version === selectionVersion && request === requestVersion;
    publish.hidden = true;
    accessStatus.textContent = 'Consultando inventario y AP ubicados…';
    try {
      const result = await api.authedRequest(ENDPOINT + '/' + id + '/options');
      if (!current()) return;
      renderChoices('aps', result.aps.map(ap => ap.id), id => result.aps.find(ap => ap.id === id).name);
      renderChoices('networks', result.networks, network => `${network.name} · ${network.parent_interface} · VLAN ${network.tag}`);
      renderChoices('profiles', result.security_profiles, name => name);
      renderChoices('users', result.users, user => user.name);
      publish.action = ENDPOINT + '/' + id + '/publish';
      publish.hidden = false;
      const missing = [
        !result.aps.length && 'Ubica al menos un AP del sitio en un plano y vuelve a consultar las opciones.',
        !result.networks.length && 'No hay VLAN que coincidan entre UniFi y OPNsense.',
        !result.security_profiles.length && 'Pide al administrador del servidor configurar un perfil Wi-Fi.',
      ].filter(Boolean);
      accessStatus.textContent = missing.join(' ') || 'Selecciona los recursos que podrán usarse en la carga.';
    } catch (error) {
      if (current()) accessStatus.textContent = error.message.includes('MONITORING_SITE_ID')
        ? 'La feria está guardada. Para habilitar la carga, el administrador del servidor debe vincular el sitio OPNsense (MONITORING_SITE_ID) y configurar un perfil Wi-Fi si aún no existe.'
        : error.message;
    }
  }

  reviewAccess.addEventListener('click', () => {
    if (access.hidden) return;
    access.open = true;
    $('fair-layout-access-summary').focus();
  });
  access.addEventListener('toggle', () => {
    reviewAccess.setAttribute('aria-expanded', String(access.open));
    if (!selectedFair() || access.hidden) return;
    showStep(access.open ? 2 : 1);
    if (access.open) void loadOptions();
  });
  $('fair-layout-options').addEventListener('click', loadOptions);
  publish.addEventListener('submit', async event => {
    event.preventDefault();
    const id = selectedId(), session = state.session, version = selectionVersion;
    const current = () => session === state.session && version === selectionVersion;
    const button = $('fair-layout-publish-button');
    if (button.disabled || !id || publish.hidden) return;
    const selections = Object.fromEntries(groups.map(group => [group, checked(group).map(value => JSON.parse(value))]));
    if (!selections.aps.length || !selections.networks.length || !selections.profiles.length) {
      accessStatus.textContent = 'Selecciona al menos un AP, una VLAN y un perfil de seguridad.';
      accessStatus.focus();
      return;
    }
    button.disabled = select.disabled = true;
    try {
      const scope = await post('/' + id + '/publish', {
        ap_ids: selections.aps,
        networks: selections.networks.map(({ id, tag, parent_interface }) => ({ id, tag, parent_interface })),
        security_profiles: selections.profiles,
        user_ids: selections.users.map(user => user.id),
      });
      if (session !== state.session) return;
      fairs.find(fair => fair.id === id).scope_id = scope.id;
      onScopeCreated?.(scope);
      if (current()) {
        access.hidden = publish.hidden = reviewAccess.hidden = true;
        openCsv.hidden = false;
        openCsv.focus();
        status.textContent = 'Feria habilitada en Carga CSV y Excel.';
      }
    } catch (error) {
      if (current()) accessStatus.textContent = error.message;
    } finally {
      if (session === state.session) button.disabled = select.disabled = false;
    }
  });

  async function openFair(id) {
    const session = state.session;
    await configure(true);
    if (session !== state.session || !fairs.some(fair => fair.id === id)) return;
    select.value = String(id);
    await selectFair();
  }

  return { reset, configure, selectedId, openFair };
}
