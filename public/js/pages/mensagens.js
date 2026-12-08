// Mensagens: conversas com os clientes, uma por ordem de serviço.
import { api } from '../api.js';
import { atualizarNotificacoes } from '../app.js';
import { $, $$, comCarregamento, erro, esc, fmt, icone, STATUS_NOME, vazio } from '../ui.js';

export function conversaHtml(msgs, lado = 'oficina') {
  if (!msgs.length) return `<p class="muted pequeno" style="text-align:center;margin:30px 0">Nenhuma mensagem ainda. ${lado === 'oficina' ? 'Escreva para o cliente abaixo.' : 'Escreva para a oficina abaixo.'}</p>`;
  return msgs.map((m) => `<div class="bolha ${m.autor}">${esc(m.texto)}<small>${esc((m.usuario_nome || '').replace(/\[DEMO\]\s*/, ''))} · ${fmt.dataHora(m.criado_em)}</small></div>`).join('');
}

// Liga a caixa de envio de mensagem. `enviar(texto)` faz a chamada ao servidor.
export function ligarEnvio(raiz, enviar, depois) {
  const form = $('[data-enviar-msg]', raiz);
  const txt = $('textarea', form);
  const mandar = () => comCarregamento($('button', form), async () => {
    const texto = txt.value.trim();
    if (!texto) { txt.focus(); return; }
    try { await enviar(texto); txt.value = ''; await depois(); } catch (e) { erro(e); }
  });
  form.addEventListener('submit', (e) => { e.preventDefault(); mandar(); });
  txt.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); mandar(); } });
}
export const caixaEnvio = (rotulo = 'Escreva uma mensagem') => `<form class="enviar-msg" data-enviar-msg>
  <textarea class="input" rows="1" maxlength="2000" aria-label="${esc(rotulo)}" placeholder="${esc(rotulo)}"></textarea>
  <button class="btn btn-primario" type="submit" aria-label="Enviar mensagem">${icone('enviar')}</button></form>`;

export default async function mensagens({ el, query, ir }) {
  const conversas = await api.get('/mensagens');
  let atual = query.os || conversas[0]?.os_id;
  el.innerHTML = `
    <div class="cabecalho entrada"><div><span class="rotulo-secao">atendimento</span><h1>Mensagens</h1>
      <p>Conversas com os clientes pelo portal. Para começar uma nova, abra a OS e use a aba "Mensagens".</p></div></div>
    <div class="card">${conversas.length || atual ? `<div class="caixa-entrada">
      <div class="lista-conversas">${conversas.map((c) => `<a class="conversa-item ${String(c.os_id) === String(atual) ? 'ativa' : ''}" href="#/mensagens?os=${c.os_id}">
        <div class="avatar" style="width:36px;height:36px;font-size:12px">${esc(fmt.iniciais(c.cliente_nome))}</div>
        <div class="grow"><div class="flex-entre"><span>${esc(c.cliente_nome)}</span><span class="pequeno muted mono">${fmt.relativo(c.ultima_em)}</span></div>
          <small>${esc(c.numero)} · ${esc(c.placa)} · ${esc(STATUS_NOME[c.status] || c.status)}</small>
          <small>${c.ultimo_autor === 'oficina' ? 'Você: ' : ''}${esc(c.ultima || '')}</small></div>
        ${Number(c.novas) ? `<span class="badge ouro sem-ponto">${c.novas}</span>` : ''}</a>`).join('')}</div>
      <div data-conversa style="display:flex;flex-direction:column;min-width:0"></div></div>`
      : vazio({ ic: 'mensagem', titulo: 'Nenhuma conversa ainda', texto: 'Quando um cliente escrever pelo portal, a conversa aparece aqui.' })}</div>`;
  if (!atual) return;

  const painel = $('[data-conversa]', el);
  const c = conversas.find((x) => String(x.os_id) === String(atual));
  painel.innerHTML = `<div class="card-cab"><div><h3>${esc(c?.cliente_nome || 'Conversa')}</h3><p>${c ? `${esc(c.numero)} · ${esc(c.placa)} ${esc(c.modelo)}` : ''}</p></div>
      <button class="btn btn-secundario btn-sm" data-abrir-os>${icone('os')} Abrir OS</button></div>
    <div class="conversa" data-msgs style="flex:1"></div>${caixaEnvio('Responder ao cliente')}`;
  $('[data-abrir-os]', painel).onclick = () => ir(`#/ordens/${atual}`);
  const carregar = async () => {
    const msgs = await api.get(`/ordens/${atual}/mensagens`);
    const box = $('[data-msgs]', painel);
    box.innerHTML = conversaHtml(msgs);
    box.scrollTop = box.scrollHeight;
    $$('.conversa-item.ativa .badge', el).forEach((b) => b.remove());
    atualizarNotificacoes();
  };
  ligarEnvio(painel, (texto) => api.post(`/ordens/${atual}/mensagens`, { texto }), carregar);
  await carregar();
}
