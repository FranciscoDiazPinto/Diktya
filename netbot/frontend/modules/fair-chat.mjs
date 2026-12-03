const ENDPOINT = '/api/v1/changes/fair-layouts';

export function createFairChat({ document, state, api, chatMessages, textNode, captureChat, isChatCurrent, onSaved, onOpenFair }) {
  function renderProposal(proposal) {
    if (!state.user?.permissions?.includes('networks:manage')) return;
    const context = captureChat();
    const card = document.createElement('article');
    card.className = 'reservation-card';
    const creating = proposal.action === 'create';
    const publishing = proposal.action === 'publish';
    const fairName = creating ? proposal.name : proposal.fair_name;
    const action = creating ? 'Crear feria' : publishing ? 'Habilitar carga' : 'Actualizar inventario de AP';
    card.append(textNode('p', creating ? `${action} · ${fairName} · ${proposal.site_name}` : `${action} · ${fairName}`));
    if (publishing) {
      const resources = document.createElement('ul');
      resources.append(...proposal.resource_labels.map(label => textNode('li', label)));
      card.append(resources);
    }

    const status = textNode('p', '');
    status.setAttribute('role', 'status');
    const confirm = textNode('button', action);
    confirm.type = 'button';
    const open = textNode('button', 'Abrir feria en Planos');
    open.type = 'button';
    open.hidden = creating;
    let fairId = proposal.fair_id;
    open.addEventListener('click', () => {
      if (isChatCurrent(context)) onOpenFair(fairId);
    });
    confirm.addEventListener('click', async () => {
      if (!isChatCurrent(context) || confirm.disabled) return;
      confirm.disabled = true;
      status.textContent = 'Guardando…';
      const path = creating ? '' : '/' + fairId + (publishing ? '/publish' : '/refresh');
      const body = creating ? { name: proposal.name, site_id: proposal.site_id }
        : publishing ? {
          ap_ids: proposal.ap_ids, networks: proposal.networks,
          security_profiles: proposal.security_profiles, user_ids: proposal.user_ids,
        } : {};
      let result;
      try {
        result = await api.authedRequest(ENDPOINT + path, { method: 'POST', body: JSON.stringify(body) });
      } catch (error) {
        if (isChatCurrent(context)) {
          status.textContent = error.message;
          confirm.disabled = false;
        }
        return;
      }
      if (context.session !== state.session) return;
      if (creating) fairId = result.id;
      onSaved(publishing ? result : null);
      if (!isChatCurrent(context)) return;
      status.textContent = creating ? 'Feria guardada. Abre Planos para cargar imágenes y ubicar AP.'
        : publishing ? 'Ámbito habilitado en Carga CSV y Excel.' : 'Inventario actualizado para la feria.';
      open.hidden = false;
      open.focus();
    });
    card.append(confirm, open, status);
    chatMessages.append(card);
  }

  return { renderProposal };
}
