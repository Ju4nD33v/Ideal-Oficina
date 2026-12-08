import { api } from '../api.js';
import { atualizarNotificacoes } from '../app.js';
import { $$, badgeStatus, comCarregamento, confirmar, erro, esc, fmt, icone, toast, vazio } from '../ui.js';

export default async function disponiveis({ el, usuario, ir }) {
  const carregar = async () => {
    const itens = await api.get('/ordens/disponiveis');
    el.innerHTML = `
      <div class="cabecalho"><div><h1>Serviços disponíveis</h1>
        <p>Ordens sem mecânico responsável. Você pode assumir as compatíveis com a sua especialidade (${esc(usuario.especialidade || '—')}).</p></div>
        <div class="cabecalho-acoes"><button class="btn btn-secundario" data-atualizar>${icone('atualizar')} Atualizar</button></div></div>
      ${itens.length ? `<div class="grade g-3">${itens.map((o) => `
        <div class="card"><div class="card-corpo">
          <div class="flex-entre"><span class="forte">${esc(o.numero)}</span>${badgeStatus(o.status)}</div>
          <h3 style="margin:12px 0 4px;font-size:16px">${esc(o.marca)} ${esc(o.modelo)}</h3>
          <div class="flex wrap">${fmt.placa(o.placa)}<span class="muted pequeno">Entrada ${fmt.data(o.data_entrada)}</span>
            ${o.atrasada ? '<span class="badge vermelho">Atrasada</span>' : ''}</div>
          <p style="margin:12px 0" class="texto-pre">${esc(o.problema_relatado)}</p>
          <div class="flex-entre"><span class="pequeno">${o.especialidade_requerida ? `Requer: <b>${esc(o.especialidade_requerida)}</b>` : '<span class="muted">Qualquer especialidade</span>'}</span>
          ${o.compativel ? `<button class="btn btn-primario btn-sm" data-assumir="${o.id}" data-numero="${esc(o.numero)}">${icone('assumir')} Assumir</button>`
            : '<span class="badge cinza">Especialidade diferente</span>'}</div>
        </div></div>`).join('')}</div>`
        : `<div class="card">${vazio({ ic: 'check', titulo: 'Nenhum serviço disponível', texto: 'Todas as ordens já têm mecânico responsável. Volte mais tarde.' })}</div>`}`;
    el.querySelector('[data-atualizar]').onclick = carregar;
    $$('[data-assumir]', el).forEach((b) => b.addEventListener('click', async () => {
      if (!await confirmar({ titulo: 'Assumir serviço', mensagem: `Deseja assumir a ${b.dataset.numero}? Você passará a ser o mecânico responsável.`, botao: 'Assumir serviço' })) return;
      await comCarregamento(b, async () => {
        try {
          const r = await api.post(`/ordens/${b.dataset.assumir}/assumir`);
          toast(r.message);
          atualizarNotificacoes();
          ir(`#/ordens/${b.dataset.assumir}`);
        } catch (e) { erro(e); carregar(); }
      });
    }));
  };
  await carregar();
}
