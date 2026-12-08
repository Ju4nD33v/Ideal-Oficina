// Pátio: os carros da oficina em cinco etapas, do agendamento à retirada.
// Arraste o cartão para outra coluna (ou use "Mover") para avançar a etapa — exige a permissão "Mover carro entre etapas".
import { api } from '../api.js';
import { pode } from '../app.js';
import { $, $$, erro, esc, fmt, formModal, icone, modal, toast } from '../ui.js';

function rodapeCartao(o, coluna) {
  if (coluna === 'entrada') {
    const ag = o.agendado_para ? new Date(o.agendado_para) : null;
    if (!ag) return '<span>Agendado</span>';
    const min = Math.round((ag - Date.now()) / 60000);
    const quando = min > 0 && min < 24 * 60 ? ` em ${min < 60 ? `${min} min` : `${Math.round(min / 60)}h`}` : '';
    return `<span class="tempo">Agendado ${fmt.data(ag) === fmt.data(new Date()) ? fmt.hora(ag) : `${fmt.data(ag)} ${fmt.hora(ag)}`}${quando}</span>`;
  }
  if (coluna === 'pronto') {
    const pago = Number(o.valor_pago) >= Number(o.valor_total) && Number(o.valor_total) > 0;
    return pago ? '<span class="badge verde">Pago</span>' : `<span class="badge amarelo">Pagamento pendente</span>`;
  }
  if (o.previsao_entrega && coluna === 'execucao') {
    return `<span class="tempo" ${o.atrasada ? 'style="color:var(--vermelho)"' : ''}>Previsto ${fmt.data(o.previsao_entrega)}</span>`;
  }
  return `<span class="tempo" title="Tempo nesta etapa">${icone('relogio')} ${fmt.duracao(o.status_desde || o.data_entrada)}</span>`;
}

export default async function patio({ el, ir, usuario }) {
  const mecanicos = await api.get('/mecanicos/opcoes');
  el.innerHTML = `
    <div class="cabecalho entrada"><div><span class="rotulo-secao">operação</span><h1>Pátio</h1>
      <p>Cada carro na etapa em que está. ${pode('os_mover') ? 'Arraste o cartão para mudar de etapa.' : 'Você pode consultar o andamento; mover carros depende de permissão.'}</p></div>
      <div class="cabecalho-acoes">
        <select class="input" data-mec style="width:220px;border-radius:999px" aria-label="Filtrar por mecânico">
          <option value="">Todos os mecânicos</option>
          ${usuario.mecanico_id ? `<option value="${usuario.mecanico_id}">Somente os meus</option>` : ''}
          ${mecanicos.filter((m) => m.id !== usuario.mecanico_id).map((m) => `<option value="${m.id}">${esc(m.nome)}</option>`).join('')}</select>
        <a class="btn btn-secundario" href="#/ordens">${icone('lista')} Lista</a>
        ${pode('os_editar') ? `<a class="btn btn-primario" href="#/ordens/nova">${icone('mais')} Nova ordem de serviço</a>` : ''}</div></div>
    <div class="patio" data-quadro></div>`;
  const quadro = $('[data-quadro]', el);
  let dados = null;

  const mover = async (id, destino) => {
    const ordem = dados.colunas.flatMap((c) => c.itens).find((o) => String(o.id) === String(id));
    const col = dados.colunas.find((c) => c.codigo === destino);
    if (!ordem || !col || col.status.includes(ordem.status)) return;
    if (ordem.status === 'agendado') {
      if (destino !== 'diagnostico') { toast('Primeiro registre a entrada do veículo (coluna "Em diagnóstico").', 'info'); return; }
      receber(ordem); return;
    }
    if (destino === 'entrada') { toast('Um carro que já entrou não volta para "Aguardando entrada".', 'info'); return; }
    try { toast((await api.post(`/ordens/${id}/status`, { status: col.status_destino })).message); }
    catch (e) { erro(e); }
    carregar();
  };

  const receber = (o) => formModal({
    titulo: `Receber ${o.numero}`, subtitulo: `${o.marca} ${o.modelo} · ${o.placa}`, botao: 'Registrar entrada',
    campos: [{ nome: 'km_entrada', rotulo: 'Quilometragem na chegada', tipo: 'number', min: 1, obrigatorio: true },
      { nome: 'observacao', rotulo: 'Observação (opcional)', vazioComo: null }],
    enviar: async (d) => { const r = await api.post(`/ordens/${o.id}/receber`, d); carregar(); return r; },
  });

  const escolherDestino = (id) => {
    const ordem = dados.colunas.flatMap((c) => c.itens).find((o) => String(o.id) === String(id));
    const m = modal({
      titulo: `Mover ${ordem.numero}`, subtitulo: 'Escolha a nova etapa do carro.', tamanho: 'sm',
      corpo: `<div class="grade" style="gap:8px">${dados.colunas.map((c) => `<button class="btn btn-secundario" data-destino="${c.codigo}"
        ${c.status.includes(ordem.status) ? 'disabled' : ''} style="justify-content:space-between">${esc(c.nome)} ${icone('direita')}</button>`).join('')}</div>`,
    });
    $$('[data-destino]', m.el).forEach((b) => b.addEventListener('click', () => { m.fechar(); mover(id, b.dataset.destino); }));
  };

  const carregar = async () => {
    dados = await api.get('/ordens/patio', { mecanico_id: $('[data-mec]', el).value });
    const podeMover = dados.pode_mover;
    quadro.innerHTML = dados.colunas.map((c) => `
      <section class="kanban-col" data-coluna="${c.codigo}" aria-label="${esc(c.nome)}">
        <header><strong>${esc(c.nome)}</strong><span class="qtd">${c.itens.length}</span></header>
        <div class="cards">${c.itens.map((o) => `
          <article class="kanban-card ${o.atrasada ? 'atrasada' : ''}" ${podeMover ? 'draggable="true"' : ''} data-id="${o.id}" tabindex="0"
            aria-label="${esc(o.numero)}, ${esc(o.marca)} ${esc(o.modelo)}, placa ${esc(o.placa)}">
            <div class="linha1">${fmt.placa(o.placa)}<span class="os">${esc(o.numero)}</span></div>
            <div class="modelo">${esc(o.marca)} ${esc(o.modelo)}${o.ano_modelo ? ` <span class="muted">${o.ano_modelo}</span>` : ''}${o.demo ? ' <span class="badge demo sem-ponto">DEMO</span>' : ''}</div>
            <div class="problema">${esc(o.problema_relatado)}</div>
            <div class="rodape"><span class="flex" style="gap:6px;min-width:0">${icone('usuario')}<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc((o.mecanico_nome || 'Sem responsável').replace(/\[DEMO\]\s*/, ''))}</span></span>
              <span class="flex" style="gap:8px">${o.mensagens_novas ? `<span class="msg-nova" title="Mensagem nova do cliente">${icone('mensagem')}${o.mensagens_novas}</span>` : ''}${rodapeCartao(o, c.codigo)}
              ${podeMover ? `<button class="btn-icone sm" data-mover="${o.id}" title="Mover para outra etapa" aria-label="Mover ${esc(o.numero)} para outra etapa">${icone('direita')}</button>` : ''}</span></div>
          </article>`).join('') || '<p class="muted pequeno" style="text-align:center;margin:18px 0">Nenhum carro</p>'}</div></section>`).join('');
    ligar(podeMover);
  };

  let arrastado = null;
  const ligar = (podeMover) => {
    $$('.kanban-card', quadro).forEach((c) => {
      c.addEventListener('click', (e) => { if (!e.target.closest('[data-mover]')) ir(`#/ordens/${c.dataset.id}`); });
      c.addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target === c) ir(`#/ordens/${c.dataset.id}`); });
      if (!podeMover) return;
      c.addEventListener('dragstart', (e) => { arrastado = c; c.classList.add('arrastando'); e.dataTransfer.effectAllowed = 'move'; });
      c.addEventListener('dragend', () => { c.classList.remove('arrastando'); $$('.kanban-col', quadro).forEach((x) => x.classList.remove('alvo')); });
    });
    $$('[data-mover]', quadro).forEach((b) => b.addEventListener('click', (e) => { e.stopPropagation(); escolherDestino(b.dataset.mover); }));
    if (!podeMover) return;
    $$('.kanban-col', quadro).forEach((col) => {
      col.addEventListener('dragover', (e) => { e.preventDefault(); col.classList.add('alvo'); });
      col.addEventListener('dragleave', (e) => { if (!col.contains(e.relatedTarget)) col.classList.remove('alvo'); });
      col.addEventListener('drop', (e) => {
        e.preventDefault();
        col.classList.remove('alvo');
        if (arrastado && arrastado.closest('.kanban-col') !== col) mover(arrastado.dataset.id, col.dataset.coluna);
      });
    });
  };
  $('[data-mec]', el).addEventListener('change', carregar);
  await carregar();
}
