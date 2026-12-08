import { api } from '../api.js';
import { $, $$, erro, esc, fmt, icone, STATUS_COR, toast } from '../ui.js';

export default async function kanban({ el, usuario, ir }) {
  const admin = usuario.perfil === 'admin';
  const mecanicos = admin ? await api.get('/mecanicos/opcoes') : [];
  el.innerHTML = `
    <div class="cabecalho"><div><h1>${admin ? 'Quadro Kanban' : 'Meu quadro'}</h1><p>Arraste os cartões entre as colunas para atualizar o andamento. Entregues e cancelados aparecem por 15 dias.</p></div>
      <div class="cabecalho-acoes">
        ${admin ? `<select class="input" data-mec style="width:220px"><option value="">Todos os mecânicos</option>${mecanicos.map((m) => `<option value="${m.id}">${esc(m.nome)}</option>`).join('')}</select>` : ''}
        <a class="btn btn-secundario" href="#/ordens">${icone('lista')} Ver em tabela</a>
        ${admin ? `<a class="btn btn-primario" href="#/ordens/nova">${icone('mais')} Nova OS</a>` : ''}</div></div>
    <div class="kanban" data-quadro></div>`;
  const quadro = $('[data-quadro]', el);
  const carregar = async () => {
    const d = await api.get('/ordens/kanban', { mecanico_id: $('[data-mec]', el)?.value });
    quadro.innerHTML = d.colunas.map((c) => `
      <section class="kanban-col" data-status="${c.codigo}"><header><span class="flex"><span class="badge ${STATUS_COR[c.codigo]} sem-ponto" style="width:10px;height:10px;padding:0"></span>${esc(c.nome)}</span><span class="qtd">${c.itens.length}</span></header>
        <div class="cards">${c.itens.map((o) => `
          <article class="kanban-card ${o.atrasada ? 'atrasada' : ''}" draggable="true" data-id="${o.id}" tabindex="0">
            <div class="linha1"><span class="os">${esc(o.numero)}</span>${fmt.placa(o.placa)}</div>
            <div class="modelo">${esc(o.marca)} ${esc(o.modelo)}</div><div class="cliente">${esc(o.cliente_nome)}</div>
            <div class="rodape"><span class="flex" style="gap:5px">${icone('usuario')}${esc(o.mecanico_nome || 'Sem responsável')}</span>
              <span title="Previsão de entrega" style="${o.atrasada ? 'color:var(--vermelho);font-weight:600' : ''}">${fmt.data(o.previsao_entrega)}</span></div>
          </article>`).join('')}</div></section>`).join('');
    ligar();
  };
  let arrastado = null;
  const ligar = () => {
    $$('.kanban-card', quadro).forEach((c) => {
      c.addEventListener('dragstart', (e) => { arrastado = c; c.classList.add('arrastando'); e.dataTransfer.effectAllowed = 'move'; });
      c.addEventListener('dragend', () => { c.classList.remove('arrastando'); $$('.kanban-col', quadro).forEach((x) => x.classList.remove('alvo')); });
      c.addEventListener('click', () => ir(`#/ordens/${c.dataset.id}`));
      c.addEventListener('keydown', (e) => { if (e.key === 'Enter') ir(`#/ordens/${c.dataset.id}`); });
    });
    $$('.kanban-col', quadro).forEach((col) => {
      col.addEventListener('dragover', (e) => { e.preventDefault(); col.classList.add('alvo'); });
      col.addEventListener('dragleave', (e) => { if (!col.contains(e.relatedTarget)) col.classList.remove('alvo'); });
      col.addEventListener('drop', async (e) => {
        e.preventDefault();
        col.classList.remove('alvo');
        if (!arrastado || arrastado.closest('.kanban-col') === col) return;
        const status = col.dataset.status;
        if (status === 'cancelado') { toast('Para cancelar, abra a OS e use a opção "Cancelar OS".', 'info'); return; }
        try {
          const r = await api.post(`/ordens/${arrastado.dataset.id}/status`, { status });
          toast(r.message);
        } catch (err) { erro(err); }
        carregar();
      });
    });
  };
  $('[data-mec]', el)?.addEventListener('change', carregar);
  await carregar();
}
