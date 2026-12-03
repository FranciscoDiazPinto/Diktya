import { isPendingPlan } from './plan-visibility.mjs';

// Propuestas y confirmación por API; ninguna escritura de red desde el LLM.
export function createSsidPlans({document, Option, state, api, textNode, captureChat, isChatCurrent, chatMessages, onOpenPlans = () => {}, onScopeCreated = () => {}, onCatalogApproved = () => {}}) {
  const $ = s => document.querySelector(s), panel = $('#ssid-panel'), scope = $('#ssid-scope');
  const planList = $('#ssid-plan-list');
  const historyLink = $('#change-log-link');
  let historyMode = false;
  const emptyPlans = $('#ssid-plans-empty');
  const planCards = new Map();

  function applyPlanFilter() {
    let visible = false;
    for (const [card, plan] of planCards) {
      card.hidden = historyMode === isPendingPlan(plan);
      visible ||= !card.hidden;
    }
    emptyPlans.hidden = visible;
    emptyPlans.textContent = historyMode ? 'No hay altas de SSID en el registro.' : 'No hay propuestas de SSID pendientes.';
  }
  function setHistoryMode(visible) {
    if (visible === historyMode) return;
    historyMode = visible;
    applyPlanFilter();
    if (visible && !panel.hidden) void refresh();
  }
  let generation = 0, options = null, aps = [], busy = false;
  const capture = () => ({session:state.session,generation});
  const current = c => c.session === state.session && c.generation === generation;
  const request = (path, extra = {}) => api.authedRequest(`/api/v1/changes${path}`,extra);
  const closure = $('#fair-closure');
  const previewButton = $('#fair-closure-preview');
  const confirmButton = $('#fair-closure-confirm');
  const summary = $('#fair-closure-summary');
  const closureStatus = $('#fair-closure-status');
  const successorForm = $('#fair-successor');
  const successorUsers = $('#fair-successor-users');
  let closurePreview = null;
  let closed = false;

  const catalog = $('#fair-catalog');
  const catalogStart = $('#fair-catalog-start');
  const catalogStatus = $('#fair-catalog-status');
  const catalogList = $('#fair-catalog-list');
  const catalogEndpoint = () => `/wifi-scopes/${Number(scope.value)}/catalog`;
  const catalogPost = (payload) => ({method: 'POST', body: JSON.stringify(payload)});

  function clearCatalog() {
    catalog.open = false;
    catalog.hidden = closure.hidden || !scope.value;
    catalogStart.hidden = true;
    catalogStatus.textContent = '';
    catalogList.replaceChildren();
    $('#fair-catalog-end').value = '';
  }

  function showCatalog(data, context) {
    catalogStart.hidden = data.status !== 'not_started' || closed;
    catalogStart.action = `/api/v1/changes${catalogEndpoint()}/start`;
    const labels = {
      active: 'Seguimiento activo.',
      not_started: 'La lectura inicial separa los SSID que ya existían.',
      closed: 'Seguimiento finalizado.',
      scope_changed: 'El sitio o las VLAN del ámbito cambiaron. Seguimiento detenido.',
    };
    catalogStatus.textContent = labels[data.status];
    if (data.status === 'active' && data.ends_at) {
      catalogStatus.textContent += ` Hasta el ${new Date(data.ends_at).toLocaleString('es-CL', {hour12: false})}.`;
    }
    if (data.last_read_at) {
      catalogStatus.textContent += ` Última lectura: ${new Date(data.last_read_at).toLocaleString('es-CL', {hour12: false})}.`;
    }
    catalogList.replaceChildren(...data.candidates.map((candidate) => {
      const status = !candidate.present ? 'Revisar: ausente del inventario o fuera del ámbito'
        : candidate.registered ? 'En Mi red' : 'Pendiente de revisión';
      const item = textNode('li', `${candidate.ssid} · VLAN ${candidate.vlan_tag} · ${status}`);
      if (data.status === 'active' && candidate.present && !candidate.registered) {
        const approve = textNode('button', `Incorporar ${candidate.ssid} a Mi red`);
        approve.type = 'button';
        approve.addEventListener('click', async () => {
          if (!current(context)) return;
          approve.disabled = true;
          await loadCatalog('/approve', catalogPost({
            external_id: candidate.external_id, ssid: candidate.ssid, vlan_tag: candidate.vlan_tag,
          }));
          approve.disabled = false;
        });
        item.append(approve);
      }
      return item;
    }));
  }

  async function loadCatalog(path = '', options) {
    if (catalog.hidden || !scope.value || busy) return;
    const context = capture(), endpoint = catalogEndpoint();
    controls(true);
    try {
      if (path) await request(endpoint + path, options);
      if (!current(context)) return;
      if (path === '/approve') await onCatalogApproved();
      const data = await request(endpoint);
      if (current(context)) {
        showCatalog(data, context);
        if (path) $('#fair-catalog-refresh').focus();
      }
    } catch (error) {
      if (current(context)) catalogStatus.textContent = error.message;
    } finally {
      if (current(context)) controls(false);
    }
  }

  catalog.addEventListener('toggle', () => { if (catalog.open) void loadCatalog(); });
  $('#fair-catalog-refresh').addEventListener('click', () => loadCatalog());
  catalogStart.addEventListener('submit', (event) => {
    event.preventDefault();
    const endsAt = new Date($('#fair-catalog-end').value);
    if (Number.isFinite(endsAt.getTime())) {
      return loadCatalog('/start', catalogPost({ends_at: endsAt.toISOString()}));
    }
  });

  function clearClosure() {
    closurePreview = null;
    summary.replaceChildren();
    summary.hidden = true;
    closureStatus.textContent = '';
    confirmButton.hidden = true;
    successorForm.hidden = true;
    $('#fair-successor-assignees').hidden = true;
    successorUsers.replaceChildren();
    $('#fair-successor-name').value = '';
    $('#fair-successor-event').value = '';
  }

  function showClosure(result) {
    clearClosure();
    closurePreview = result;
    summary.hidden = false;
    closed = !result.accepts_changes;
    summary.append(textNode('p', `${result.event_name} · ${closed ? 'Cambios bloqueados' : 'Acepta cambios'}`));
    const kinds = {ssid: 'Alta de SSID', vlan: 'Cambio de VLAN', vlan_batch: 'Lote de cambios de VLAN', restart: 'Reinicio'};
    const groups = [
      ['Planes que se cancelarán', result.pending.map(plan => `${kinds[plan.kind]} · ${plan.id} · ${plan.status}`)],
      ['Trabajos activos o por conciliar', result.blockers.map(plan => `${kinds[plan.kind]} · ${plan.id} · ${plan.status}`)],
      ['Resultados para revisión', result.review.map(plan => `${kinds[plan.kind]} · ${plan.id} · ${plan.status}`)],
      ['Reservas vinculadas', result.linked_reservations.map(row =>
        `Reserva ${row.id} · ${row.releasable ? 'Se liberará al confirmar' : 'Se conserva'}`)],
    ];
    for (const [label, items] of groups) {
      summary.append(textNode('h4', label));
      if (!items.length) {
        summary.append(textNode('p', 'Ninguno.'));
        continue;
      }
      const list = document.createElement('ul');
      list.append(...items.map(item => textNode('li', item)));
      summary.append(list);
    }
    confirmButton.hidden = closed && !result.linked_reservations.some(row => row.releasable);
    confirmButton.textContent = closed ? 'Confirmar liberación de reservas' : 'Confirmar cierre del ámbito';
    successorForm.hidden = !closed || !confirmButton.hidden || result.pending.length > 0 || result.blockers.length > 0;
    if (!successorForm.hidden) {
      successorForm.action = `/api/v1/changes/wifi-scopes/${Number(scope.value)}/successor`;
    }
  }

  async function loadSuccessorUsers(context, result) {
    if (successorForm.hidden || !state.user?.permissions?.includes('users:read')) return;
    try {
      const users = await api.authedRequest('/admin/users', {});
      if (!current(context) || closurePreview !== result || !Array.isArray(users)) return;
      for (const user of users) {
        if (!user.is_active || !user.permissions?.includes('changes:request')) continue;
        const option = document.createElement('input');
        option.type = 'checkbox';
        option.name = 'user_ids';
        option.value = String(user.id);
        const label = document.createElement('label');
        label.append(option, textNode('span', user.full_name ? `${user.full_name} · ${user.email}` : user.email));
        successorUsers.append(label);
      }
      $('#fair-successor-assignees').hidden = !successorUsers.children.length;
    } catch {
      if (current(context) && closurePreview === result) {
        $('#ssid-status').textContent = 'No se pudo cargar el personal autorizado. Puedes volver a revisar el cierre.';
      }
    }
  }

  successorForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (busy || successorForm.hidden || !closurePreview || !scope.value) return;
    const name = $('#fair-successor-name');
    const eventName = $('#fair-successor-event');
    const invalid = [name, eventName].find(field => !field.value.trim());
    if (invalid) {
      $('#ssid-status').textContent = 'Completa el nombre del ámbito y del evento.';
      invalid.focus();
      return;
    }
    const context = capture();
    const data = {
      name: name.value.trim(), event_name: eventName.value.trim(), revision: closurePreview.revision,
      user_ids: [...successorUsers.querySelectorAll('input:checked')].map(input => Number(input.value)),
    };
    controls(true);
    try {
      const result = await request(`/wifi-scopes/${Number(scope.value)}/successor`, {
        method: 'POST', body: JSON.stringify(data),
      });
      if (!current(context)) return;
      scope.append(new Option(result.name, result.id));
      onScopeCreated(result);
      clearClosure();
      $('#ssid-status').textContent = `Ámbito «${result.name}» creado. Selecciónalo para preparar cambios.`;
      controls(false);
      scope.focus();
    } catch (error) {
      if (current(context)) $('#ssid-status').textContent = error.message;
    } finally {
      if (current(context)) controls(false);
    }
  });

  async function reviewClosure(confirm) {
    if (busy || !scope.value || closure.hidden || (confirm && !closurePreview)) return;
    const context = capture();
    const endpoint = `/wifi-scopes/${Number(scope.value)}/closure-`;
    const approval = confirm ? {method: 'POST', body: JSON.stringify({revision: closurePreview.revision})} : {};
    controls(true);
    closureStatus.textContent = confirm ? 'Confirmando el cierre…' : 'Consultando el cierre del ámbito…';
    try {
      const result = await request(endpoint + (confirm ? 'confirm' : 'preview'), approval);
      if (!current(context)) return;
      const updated = confirm || closurePreview?.revision !== result.revision;
      if (updated) showClosure(result);
      closureStatus.textContent = confirm
        ? result.blockers.length
          ? 'Cambios bloqueados. Quedan trabajos activos o pendientes de conciliación.'
          : 'Cambios bloqueados para esta feria.'
        : result.accepts_changes
          ? 'Vista previa disponible. Revisa los planes y las reservas antes de confirmar.'
          : 'Este ámbito ya está cerrado. Revisa las reservas y los trabajos pendientes.';
      summary.focus();
      if (confirm) { clearCatalog(); await refresh(); }
      if (updated && current(context)) await loadSuccessorUsers(context, result);
    } catch (error) {
      if (current(context)) {
        closurePreview = null;
        confirmButton.hidden = successorForm.hidden = true;
        closureStatus.textContent = `${error.message} Vuelve a revisar el cierre.`;
        closureStatus.focus();
      }
    } finally {
      if (current(context)) controls(false);
    }
  }

  previewButton.addEventListener('click', () => reviewClosure(false));
  confirmButton.addEventListener('click', () => reviewClosure(true));

  function controls(value) {
    busy = value; scope.disabled = value;
    $('#ssid-prepare').disabled = value || !options || closed;
    $('#ssid-upload').disabled = value || !options || closed;
    previewButton.disabled = value || !scope.value;
    confirmButton.disabled = value;
    $('#fair-successor-submit').disabled = value;
    $('#fair-successor-name').disabled = value;
    $('#fair-successor-event').disabled = value;
    $('#fair-catalog-refresh').disabled = value;
    catalogStart.querySelector('button[type=submit]')?.toggleAttribute('disabled', value);
  }
  function reset() {
    generation += 1; options = null; aps = []; panel.hidden = true;
    closed = false; closure.hidden = true; clearClosure();
    scope.replaceChildren(new Option('Selecciona un ámbito',''));
    clearCatalog();
    $('#ssid-network').replaceChildren(new Option('Selecciona una red','')); $('#ssid-profile').replaceChildren(new Option('Selecciona un perfil',''));
    $('#ssid-aps').replaceChildren(); planList.replaceChildren();
    planCards.clear(); historyLink.hidden = true; emptyPlans.hidden = true;
    for (const id of ['ssid-name','ssid-purpose','ssid-csv','ssid-delivery-passphrase','ssid-delivery-recipient']) $(`#${id}`).value = '';
    $('#ssid-source').textContent = ''; $('#ssid-status').textContent = ''; controls(false);
  }
  function showPlan(plan, updateFilter = true) {
    const context = capture(), card = document.createElement('article'); card.className = 'reservation-card';
    card.tabIndex = -1;
    const title = textNode('strong', '');
    function updateTitle(status) {
      title.textContent = `${plan.simulated ? 'SIMULACIÓN · ' : ''}Plan ${plan.id} · ${status}`;
      card.setAttribute('aria-label', title.textContent);
    }
    updateTitle(plan.status);
    card.append(title);
    card.append(textNode('p', `Vence: ${new Date(plan.expires_at).toLocaleString('es-CL')}. La aprobación y la ejecución son etapas separadas.`));
    if (plan.delivery_status) {
      const deliveryMessages = {
        pending: 'El QR se enviará tras verificar el alta de SSID.',
        simulated: 'En simulación no se envía el QR.',
        queued: 'SSID verificado. Correo pendiente de envío.',
        sending: 'Envío en curso. Consulta el estado antes de solicitar otro.',
        sent: 'El servidor de correo aceptó el mensaje con el QR adjunto.',
        failed: 'SSID creado. Falló el envío del QR.',
        uncertain: 'El servidor de correo pudo haber recibido el mensaje. Verifica su entrega.',
        expired: 'Venció el plazo de entrega del QR.',
        not_sent: 'El QR no se envió.',
      };
      const status = textNode('p', deliveryMessages[plan.delivery_status] || '');
      status.setAttribute('role', 'status');
      if (plan.delivery_recipient) card.append(textNode('p', `Enviar QR a ${plan.delivery_recipient}`));
      card.append(status);
      if (plan.delivery_status === 'failed') {
        const retry = textNode('button', 'Reintentar correo');
        retry.type = 'button';
        retry.addEventListener('click', async () => {
          if (!current(context) || retry.disabled) return;
          retry.disabled = true;
          try {
            await request(`/ssid-plans/${plan.id}/delivery/retry`, { method: 'POST' });
            if (current(context)) {
              status.textContent = deliveryMessages.queued;
              retry.hidden = true;
            }
          } catch (error) {
            if (current(context)) {
              status.textContent = error.message;
              retry.disabled = false;
            }
          }
        });
        card.append(retry);
      }
    }
    const selected = new Set();
    const inputs = [];
    const confirm = textNode('button','Confirmar las filas seleccionadas'); confirm.type = 'button'; confirm.disabled = true;
    const valid = isPendingPlan(plan);
    for (const row of plan.rows) {
      const line = document.createElement('label'), check = document.createElement('input'); check.type = 'checkbox';
      check.disabled = !valid || !!row.errors.length || !row.proposal;
      inputs.push(check);
      const p = row.proposal;
      const vlan = row.vlan_tag != null ? `VLAN ${row.vlan_tag}` : p?.network_id;
      line.append(check, textNode('span', ` Fila ${row.row_number}: ${p ? `${p.ssid} → ${vlan} · AP: ${p.ap_ids.join(', ')} · perfil ${p.security_profile}` : 'Sin propuesta'}${row.errors.length ? ' · '+row.errors.join(' ') : ''}`));
      check.addEventListener('change', () => {
        if (!current(context) || check.disabled) return;
        if (check.checked) selected.add(row.row_number); else selected.delete(row.row_number);
        confirm.disabled = selected.size === 0;
      }); card.append(line);
    }
    const feedback = textNode('p','');
    feedback.setAttribute('role', 'status');
    if (valid) {
      confirm.addEventListener('click', async () => {
        if (!current(context) || !selected.size || confirm.disabled) return;
        confirm.disabled = true;
        try {
          const result = await request(`/ssid-plans/${plan.id}/confirm`,{method:'POST',body:JSON.stringify({revision:plan.revision,row_numbers:[...selected].sort((a,b)=>a-b)})});
          if (!current(context)) return;
          planCards.set(card, result);
          updateTitle(result.status);
          for (const input of inputs) input.disabled = true;
          $('#ssid-status').textContent = `${result.selection.length} fila(s) aprobadas. Consulta el Registro de cambios.`;
          applyPlanFilter();
          if (card.hidden) historyLink.focus();
          void refresh();
        } catch (error) { if (current(context)) { feedback.textContent = error.message; confirm.disabled = false; } }
      });
      card.append(confirm);
    }
    if (valid || plan.status === 'confirmed') {
      const cancel = textNode('button','Cancelar propuesta'); cancel.type = 'button';
      cancel.addEventListener('click',async () => {
        if (!current(context) || cancel.disabled) return; cancel.disabled = confirm.disabled = true;
        try {
          const result = await request(`/ssid-plans/${plan.id}/cancel`, {method:'POST'});
          if (!current(context)) return;
          planCards.set(card, result);
          updateTitle(result.status);
          feedback.textContent = 'Propuesta cancelada.';
          $('#ssid-status').textContent = 'Propuesta cancelada. Puedes verla en el Registro de cambios.';
          for (const input of inputs) input.disabled = true;
          applyPlanFilter();
          if (card.hidden) historyLink.focus();
          else void refresh();
        }
        catch(error) { if(current(context)) {feedback.textContent=error.message;cancel.disabled=false;confirm.disabled=!selected.size;} }
      });
      card.append(cancel,feedback);
    }
    if (plan.status === 'confirmed') card.append(textNode('p','Aprobación registrada. Pendiente del ejecutor de cambios; consulta su resultado antes de afirmar que se desplegó.'));
    for (const result of plan.execution_results || []) card.append(textNode('p', `${result.ssid}: ${result.status}${result.external_id ? ' · ID '+result.external_id : ''}`));
    if (plan.status === 'completed') card.append(textNode('p','Configuración releída y verificada en el controlador. No equivale a una prueba de conexión Wi-Fi o Internet.'));
    if (['executing','uncertain'].includes(plan.status)) card.append(textNode('p','El trabajo no se reintenta automáticamente. Un estado incierto requiere conciliación del equipo técnico.'));
    if (!plan.delivery_status && ['partial', 'failed'].includes(plan.status) && plan.execution_results?.length) {
      const retry = textNode('button', 'Retomar filas pendientes');
      retry.type = 'button';
      retry.addEventListener('click', async () => {
        if (!current(context) || retry.disabled) return;
        retry.disabled = true;
        try {
          const resumed = await request(`/ssid-plans/${plan.id}/retry`, {method: 'POST'});
          if (!current(context)) return;
          const previewCard = showPlan(resumed);
          $('#ssid-status').textContent = 'Propuesta preparada con las filas pendientes. Revísala en Cambios de red.';
          if (previewCard.hidden) historyLink.focus();
          else previewCard.focus();
        } catch (error) {
          if (!current(context)) return;
          $('#ssid-status').textContent = error.message;
          retry.disabled = false;
          retry.focus();
        }
      });
      card.append(retry);
    }
    planList.append(card);
    planCards.set(card, plan);
    if (updateFilter) applyPlanFilter();
    return card;
  }
  async function refresh() {
    const context = capture();
    try {
      const plans = await request('/ssid-plans');
      if (!current(context)) return;
      planList.replaceChildren();
      planCards.clear();
      for (const plan of plans) showPlan(plan, false);
      applyPlanFilter();
    }
    catch(error) { if(current(context)) $('#ssid-status').textContent = error.message; }
  }
  async function configureUser(user) {
    if(!user.permissions?.includes('changes:request')) return;
    panel.hidden = false;
    historyLink.hidden = false;
    closure.hidden = !user.permissions.includes('networks:manage');
    $('#ssid-open-fair-layout').hidden = true;
    const context = capture();
    try {
      const scopes = await request('/wifi-scopes'); if(!current(context)) return;
      scope.replaceChildren(new Option('Selecciona un ámbito',''),...scopes.map(s => new Option(s.name,s.id)));
      $('#ssid-open-fair-layout').hidden = Boolean(scopes.length) || closure.hidden;
      $('#ssid-status').textContent = scopes.length ? 'Selecciona un ámbito para consultar AP y VLAN autorizados.' : closure.hidden ? 'Pide a un administrador que te autorice para una feria.' : 'Para habilitar la carga, crea o selecciona una feria en Planos y elige sus recursos.';
      await refresh();
    } catch(error) { if(current(context)) $('#ssid-status').textContent = error.message; }
  }
  async function loadScope() {
    closed = false; clearClosure(); clearCatalog();
    generation += 1; options = null; aps = []; $('#ssid-aps').replaceChildren(); $('#ssid-source').textContent=''; controls(false);
    $('#ssid-network').replaceChildren(new Option('Selecciona una red','')); $('#ssid-profile').replaceChildren(new Option('Selecciona un perfil',''));
    if(!scope.value) return; const context = capture(); controls(true);
    try {
      const result = await request(`/wifi-scopes/${Number(scope.value)}/options`); if(!current(context)) return; options = result;
      closed = result.accepts_changes === false;
      $('#ssid-source').textContent = result.simulated ? 'SIMULACIÓN: inventario de demostración; no es infraestructura real.' : 'Inventario consultado en UniFi y OPNsense.';
      $('#ssid-network').replaceChildren(new Option('Selecciona una red',''),...result.networks.map(n=>new Option(`${n.parent_interface} · VLAN ${n.tag}`,n.id)));
      $('#ssid-profile').replaceChildren(new Option('Selecciona un perfil',''),...result.security_profiles.map(p=>new Option(p,p)));
      for(const ap of result.aps) { const label=document.createElement('label'), check=document.createElement('input');check.type='checkbox';label.append(check,textNode('span',ap.name));$('#ssid-aps').append(label);aps.push({id:ap.id,check}); }
    } catch(error) { if(current(context)) $('#ssid-status').textContent = error.message; }
    finally { if(current(context)) {controls(false);await refresh();} }
  }
  scope.addEventListener('change', loadScope);
  function common() {
    const ap_ids = aps.filter(a=>a.check.checked).map(a=>a.id);
    if(!options || !ap_ids.length || !$('#ssid-profile').value) throw new Error('Selecciona un ámbito, al menos un AP y un perfil de seguridad.');
    return {scope_id:Number(scope.value),ap_ids,security_profile:$('#ssid-profile').value};
  }
  function workbookBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(",", 2)[1]);
      reader.onerror = () => reject(new Error('No se pudo leer el Excel.'));
      reader.readAsDataURL(file);
    });
  }
  async function prepare(upload) {
    if(busy || closed) return; const context=capture();
    try {
      const proposal = common();
      let payload = proposal;
      let path = '/ssid-plans';
      if (upload) {
        const file = $('#ssid-csv').files?.[0];
        const extension = file?.name.split('.').at(-1).toLowerCase();
        if (!file || !['csv', 'xlsx'].includes(extension) || !file.size || file.size > 1048576)
          throw new Error('Selecciona un archivo CSV o XLSX de hasta 1 MiB.');
        controls(true);
        path += '/' + extension;
        if (extension === 'xlsx') payload.xlsx_base64 = await workbookBase64(file);
        else payload.csv_text = await file.text();
        if (!current(context)) return;
      } else {
        Object.assign(payload,{ssid:$('#ssid-name').value.trim(),network_id:$('#ssid-network').value,purpose:$('#ssid-purpose').value.trim()});
        if(!payload.ssid || !payload.network_id || !payload.purpose) throw new Error('Completa SSID, red/VLAN y motivo.');
        const passphrase = $('#ssid-delivery-passphrase').value;
        const recipient = $('#ssid-delivery-recipient').value.trim();
        if (passphrase || recipient) {
          if (!recipient || !/^[ -~]{8,63}$/.test(passphrase))
            throw new Error('Para enviar el QR, completa la clave Wi-Fi y el correo del destinatario.');
          path += '/delivery';
          payload = { proposal, delivery: { passphrase, recipient } };
        }
      }
      controls(true);
      const plan=await request(path,{method:'POST',body:JSON.stringify(payload)});
      if (current(context)) {
        $('#ssid-delivery-passphrase').value = '';
        $('#ssid-delivery-recipient').value = '';
        const card = showPlan(plan);
        $('#ssid-status').textContent = 'Propuesta preparada. Revisa y selecciona las filas para confirmar.';
        card.focus();
      }
    } catch (error) {
      if (current(context)) {
        const status = $('#ssid-status');
        status.textContent = error.status === 422 ? 'Revisa el nombre del SSID, la contraseña Wi-Fi y el correo ingresados.' : error.message;
        status.focus();
      }
    }
    finally {if(current(context)) controls(false);}
  }
  $('#ssid-form').addEventListener('submit',event=>{event.preventDefault();return prepare(false);});
  $('#ssid-upload').addEventListener('click',()=>prepare(true)); $('#ssid-refresh').addEventListener('click',refresh);
  function renderProposal(proposal) {
    const context=captureChat(), card=document.createElement('article');card.className='reservation-card';
    card.append(textNode('p',`Propuesta SSID: ${proposal.ssid}. AP: ${proposal.ap_ids.join(', ')}. VLAN/red: ${proposal.network_id}. Perfil: ${proposal.security_profile}.`));
    const button=textNode('button','Preparar revisión en el panel');button.type='button';
    button.addEventListener('click',async()=>{
      if(!isChatCurrent(context)||button.disabled) return;button.disabled=true;
      try {const plan=await request('/ssid-plans',{method:'POST',body:JSON.stringify(proposal)});if(!isChatCurrent(context)) return;showPlan(plan);onOpenPlans();}
      catch(error) {if(isChatCurrent(context)) {card.append(textNode('p',error.message));button.disabled=false;}}
    });card.append(button);chatMessages.append(card);
  }
  function addScope(newScope) {
    if (panel.hidden || [...scope.options].some(option => option.value === String(newScope.id))) return;
    scope.append(new Option(newScope.name, newScope.id));
    $('#ssid-open-fair-layout').hidden = true;
    if (!scope.value) $('#ssid-status').textContent = 'Selecciona un ámbito para consultar AP y VLAN autorizados.';
  }

  function selectScope(id) {
    const value = String(id);
    if (scope.value === value || ![...scope.options].some(option => option.value === value)) return;
    scope.value = value;
    void loadScope();
  }

  return {reset,configureUser,renderProposal,refresh,addScope,selectScope,setHistoryMode};
}
