import { api } from '../api.js';
import { $, abas, badgeDemo, debounce, esc, fmt, formModal, icone, listaPaginada } from '../ui.js';
import { formPeca } from './_formularios.js';

const TIPO = { entrada: ['Entrada', 'verde'], saida: ['Saída', 'laranja'], estorno: ['Devolução', 'azul'], ajuste: ['Ajuste', 'roxo'] };

export default async function estoque({ el, query }) {
  const categorias = await api.get('/pecas/categorias');
  el.innerHTML = `
    <div class="cabecalho"><div><h1>Peças e estoque</h1><p>Cadastro de produtos, entradas, saídas e alertas de estoque mínimo.</p></div>
      <div class="cabecalho-acoes"><button class="btn btn-primario" data-novo>${icone('mais')} Nova peça</button></div></div>
    <div class="abas"><button class="aba ativa" data-aba="pecas">${icone('caixa')} Produtos</button><button class="aba" data-aba="movs">${icone('historico')} Movimentações</button></div>
    <div data-tela-pecas class="card">
      <div class="barra-filtros">
        <div class="campo-busca">${icone('busca')}<input class="input" data-q placeholder="Pesquisar por código, nome, fabricante ou fornecedor" value="${esc(query.q || '')}"></div>
        <select class="input" data-cat><option value="">Todas as categorias</option>${categorias.map((c) => `<option>${esc(c)}</option>`).join('')}</select>
        <label class="checkbox pequeno"><input type="checkbox" data-baixo ${query.baixo ? 'checked' : ''}> Somente estoque baixo</label>
      </div><div data-lista></div></div>
    <div data-tela-movs class="card" hidden>
      <div class="barra-filtros">
        <select class="input" data-tipo><option value="">Todos os tipos</option>${Object.entries(TIPO).map(([k, [n]]) => `<option value="${k}">${n}</option>`).join('')}</select>
        <input class="input" type="date" data-ini title="De"><input class="input" type="date" data-fim title="Até">
      </div><div data-movs></div></div>`;

  const lista = listaPaginada({
    alvo: $('[data-lista]', el), url: '/pecas',
    filtros: () => ({ q: $('[data-q]', el).value, categoria: $('[data-cat]', el).value, baixo: $('[data-baixo]', el).checked }),
    colunas: [
      { titulo: 'Código', render: (p) => `<span class="forte">${esc(p.sku)}</span>` },
      { titulo: 'Peça', render: (p) => `${esc(p.nome)}${badgeDemo(p.demo)}<span class="sub">${esc([p.fabricante, p.categoria].filter(Boolean).join(' · '))}</span>` },
      { titulo: 'Fornecedor', render: (p) => esc(p.fornecedor || '—') },
      { titulo: 'Local', render: (p) => esc(p.localizacao || '—') },
      { titulo: 'Disponível', classe: 'num', render: (p) => `${p.estoque_baixo ? `<span class="badge vermelho" title="Mínimo ${p.estoque_minimo}">${p.quantidade}</span>` : `<b>${p.quantidade}</b>`}<span class="sub">mín. ${p.estoque_minimo}</span>` },
      { titulo: 'Custo', classe: 'num', render: (p) => fmt.moeda(p.custo) },
      { titulo: 'Venda', classe: 'num', render: (p) => fmt.moeda(p.preco_venda) },
      { titulo: '', classe: 'acoes', render: (p) => `<button class="btn btn-secundario btn-sm" data-mov="${p.id}" title="Entrada, saída ou ajuste">${icone('camadas')} Movimentar</button>
        <button class="btn-icone sm" data-editar="${p.id}" title="Editar">${icone('editar')}</button>` },
    ],
    vazio: { ic: 'caixa', titulo: 'Nenhuma peça encontrada', texto: 'Cadastre os produtos do estoque para utilizá-los nas ordens de serviço.' },
  });
  let pagina = [];
  $('[data-lista]', el).addEventListener('carregado', (e) => { pagina = e.detail.items; });
  $('[data-lista]', el).addEventListener('click', async (e) => {
    const ed = e.target.closest('[data-editar]');
    const mv = e.target.closest('[data-mov]');
    if (ed) formPeca(pagina.find((p) => String(p.id) === ed.dataset.editar), () => lista.recarregar());
    if (mv) movimentar(pagina.find((p) => String(p.id) === mv.dataset.mov));
  });
  const movimentar = (p) => formModal({
    titulo: 'Movimentar estoque', subtitulo: `${p.sku} · ${p.nome} — saldo atual: ${p.quantidade}`,
    campos: [
      { nome: 'tipo', rotulo: 'Tipo de movimentação', tipo: 'select', vazio: false, col: 6, opcoes: [
        { valor: 'entrada', texto: 'Entrada (compra / recebimento)' }, { valor: 'saida', texto: 'Saída avulsa (perda, uso interno)' }, { valor: 'ajuste', texto: 'Ajuste de inventário (definir saldo)' }] },
      { nome: 'quantidade', rotulo: 'Quantidade', tipo: 'number', min: 1, obrigatorio: true, col: 6, ajuda: 'No ajuste, informe o novo saldo contado.' },
      { nome: 'custo_unitario', rotulo: 'Custo unitário (entrada)', tipo: 'moeda', col: 6, ajuda: 'Atualiza o custo de aquisição.' },
      { nome: 'motivo', rotulo: 'Motivo / documento', obrigatorio: true, col: 6, placeholder: 'Ex.: NF 1234 — Distribuidora X' },
    ],
    valores: { tipo: 'entrada', custo_unitario: p.custo }, botao: 'Registrar',
    aoMontar: (form) => {
      const c = form.querySelector('[data-campo="custo_unitario"]');
      const att = () => { c.hidden = form.elements.tipo.value !== 'entrada'; };
      form.elements.tipo.addEventListener('change', att); att();
    },
    enviar: async (dados) => {
      if (dados.tipo !== 'entrada') delete dados.custo_unitario;
      const r = await api.post(`/pecas/${p.id}/movimentos`, dados);
      lista.recarregar(); movs.recarregar();
      return r;
    },
  });
  const movs = listaPaginada({
    alvo: $('[data-movs]', el), url: '/pecas/movimentacoes', pageSize: 20,
    filtros: () => ({ tipo: $('[data-tipo]', el).value, inicio: $('[data-ini]', el).value, fim: $('[data-fim]', el).value }),
    colunas: [
      { titulo: 'Data', render: (m) => fmt.dataHora(m.criado_em) },
      { titulo: 'Peça', render: (m) => `${esc(m.peca_nome)}<span class="sub">${esc(m.sku)}</span>` },
      { titulo: 'Tipo', render: (m) => `<span class="badge ${TIPO[m.tipo][1]}">${TIPO[m.tipo][0]}</span>` },
      { titulo: 'Qtd.', classe: 'num', render: (m) => `${['saida'].includes(m.tipo) ? '−' : m.tipo === 'ajuste' ? '±' : '+'}${m.quantidade}` },
      { titulo: 'Saldo', classe: 'num', render: (m) => m.saldo_apos },
      { titulo: 'Motivo', render: (m) => `${esc(m.motivo || '—')}${m.os_id ? ` · <a href="#/ordens/${m.os_id}">${esc(m.os_numero)}</a>` : ''}` },
      { titulo: 'Usuário', render: (m) => esc(m.usuario_nome || '—') },
    ],
    vazio: { ic: 'historico', titulo: 'Nenhuma movimentação no período' },
  });
  abas(el, (a) => {
    $('[data-tela-pecas]', el).hidden = a !== 'pecas';
    $('[data-tela-movs]', el).hidden = a !== 'movs';
    if (a === 'movs') movs.carregar(1);
  });
  $('[data-novo]', el).onclick = () => formPeca(null, () => lista.carregar(1));
  $('[data-q]', el).addEventListener('input', debounce(() => lista.carregar(1)));
  $('[data-cat]', el).onchange = () => lista.carregar(1);
  $('[data-baixo]', el).onchange = () => lista.carregar(1);
  ['[data-tipo]', '[data-ini]', '[data-fim]'].forEach((s) => { $(s, el).onchange = () => movs.carregar(1); });
  lista.carregar(1);
}
