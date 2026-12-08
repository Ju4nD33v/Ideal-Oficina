import { api } from '../api.js';
import { $, badgeDemo, badgeStatus, debounce, esc, fmt, icone, listaPaginada, ORDEM_STATUS, STATUS_NOME } from '../ui.js';

export default async function ordens({ el, query, usuario, ir }) {
  const admin = usuario.perfil === 'admin';
  const mecanicos = admin ? await api.get('/mecanicos/opcoes') : [];
  el.innerHTML = `
    <div class="cabecalho"><div><h1>${admin ? 'Ordens de serviço' : 'Minhas ordens de serviço'}</h1>
      <p>${admin ? 'Todos os atendimentos da oficina, com filtros por OS, placa, cliente, mecânico, status e período.' : 'Ordens atribuídas a você.'}</p></div>
      <div class="cabecalho-acoes"><a class="btn btn-secundario" href="#/kanban">${icone('kanban')} Ver em Kanban</a>
      ${admin ? `<a class="btn btn-primario" href="#/ordens/nova">${icone('mais')} Nova OS</a>` : ''}</div></div>
    <div class="card">
      <div class="barra-filtros">
        <input class="input" data-f="numero" placeholder="Nº da OS" style="width:130px" value="${esc(query.numero || '')}">
        <input class="input" data-f="placa" placeholder="Placa" style="width:120px" value="${esc(query.placa || '')}">
        ${admin ? `<input class="input" data-f="cliente" placeholder="Cliente" style="width:180px">
        <select class="input" data-f="mecanico_id"><option value="">Todos os mecânicos</option>${mecanicos.map((m) => `<option value="${m.id}">${esc(m.nome)}</option>`).join('')}</select>` : ''}
        <select class="input" data-f="status"><option value="">Todos os status</option><option value="abertas">Somente abertas</option>
          ${ORDEM_STATUS.map((s) => `<option value="${s}">${STATUS_NOME[s]}</option>`).join('')}</select>
        <input class="input" type="date" data-f="inicio" title="Entrada a partir de"><input class="input" type="date" data-f="fim" title="Entrada até">
        <label class="checkbox pequeno"><input type="checkbox" data-f="atrasadas"> Atrasadas</label>
        <button class="btn btn-fantasma btn-sm" data-limpar>${icone('x')} Limpar</button>
      </div>
      <div data-lista></div>
    </div>`;
  if (query.status) $('[data-f="status"]', el).value = query.status;
  const filtros = () => Object.fromEntries([...el.querySelectorAll('[data-f]')].map((i) => [i.dataset.f, i.type === 'checkbox' ? i.checked : i.value]));
  const lista = listaPaginada({
    alvo: $('[data-lista]', el), url: '/ordens', filtros,
    colunas: [
      { titulo: 'OS', render: (o) => `<span class="forte">${esc(o.numero)}</span>${badgeDemo(o.demo)}<span class="sub">${fmt.data(o.data_entrada)}</span>` },
      { titulo: 'Veículo', render: (o) => `${fmt.placa(o.placa)}<span class="sub">${esc(o.marca)} ${esc(o.modelo)}</span>` },
      { titulo: 'Cliente', render: (o) => esc(o.cliente_nome) },
      { titulo: 'Mecânico', render: (o) => (o.mecanico_nome ? esc(o.mecanico_nome) : '<span class="badge amarelo">Sem responsável</span>') },
      { titulo: 'Previsão', render: (o) => `${fmt.data(o.previsao_entrega)}${o.atrasada ? ' <span class="badge vermelho">Atrasada</span>' : ''}` },
      { titulo: 'Status', render: (o) => badgeStatus(o.status) },
      ...(admin ? [{ titulo: 'Total', classe: 'num', render: (o) => fmt.moeda(o.valor_total) },
        { titulo: 'Pagamento', render: (o) => (o.status === 'cancelado' ? '—' : Number(o.valor_total) > 0 && Number(o.valor_pago) >= Number(o.valor_total)
          ? '<span class="badge verde">Pago</span>' : Number(o.valor_pago) > 0 ? '<span class="badge amarelo">Parcial</span>' : '<span class="badge cinza">Pendente</span>') }] : []),
    ],
    vazio: { ic: 'os', titulo: 'Nenhuma ordem de serviço encontrada', texto: admin ? 'Abra uma nova OS a partir de um veículo cadastrado.' : 'Nenhuma ordem atribuída a você com esses filtros.',
      acao: admin ? `<a class="btn btn-primario btn-sm" href="#/ordens/nova">${icone('mais')} Nova OS</a>` : '<a class="btn btn-secundario btn-sm" href="#/disponiveis">Ver serviços disponíveis</a>' },
    aoClicar: (o) => ir(`#/ordens/${o.id}`),
  });
  const recarregar = debounce(() => lista.carregar(1), 300);
  el.querySelectorAll('[data-f]').forEach((i) => i.addEventListener(i.tagName === 'INPUT' && i.type !== 'checkbox' && i.type !== 'date' ? 'input' : 'change', recarregar));
  $('[data-limpar]', el).onclick = () => { el.querySelectorAll('[data-f]').forEach((i) => { if (i.type === 'checkbox') i.checked = false; else i.value = ''; }); lista.carregar(1); };
  lista.carregar(1);
}
