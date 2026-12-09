// Peças e fornecedores: estoque, fornecedores, pedidos de reposição e movimentações.
// O administrador edita tudo; o mecânico consulta, pede reposição e dá baixa pelas ordens de serviço.
import { api } from '../api.js';
import { pode } from '../app.js';
import { $, $$, abas, badgeAtivo, badgeDemo, comCarregamento, confirmar, debounce, erro, esc, fmt, formModal, icone, listaPaginada, tabela, toast } from '../ui.js';
import { formPeca } from './_formularios.js';

const TIPO = { entrada: ['Entrada', 'verde'], saida: ['Saída', 'laranja'], estorno: ['Devolução', 'azul'], ajuste: ['Ajuste', 'roxo'] };
const SIT_PEDIDO = { pendente: ['Pendente', 'amarelo'], recebido: ['Recebido', 'verde'], cancelado: ['Cancelado', 'cinza'] };

export default async function estoque({ el, query, usuario }) {
  const admin = usuario.perfil === 'admin';
  const verCusto = pode('estoque_custo');
  const [categorias, fornecedores] = await Promise.all([api.get('/pecas/categorias'), api.get('/fornecedores', { situacao: 'todos' })]);
  el.innerHTML = `
    <div class="cabecalho entrada"><div><span class="rotulo-secao">estoque</span><h1>${admin ? 'Peças e <em>fornecedores</em>' : 'Estoque de <em>peças</em>'}</h1>
      <p>${admin ? 'Produtos, fornecedores, pedidos de reposição e todas as movimentações.'
        : 'Consulte o que há na prateleira e peça reposição. A baixa das peças acontece na própria OS.'}</p></div>
      <div class="cabecalho-acoes">${admin ? `<button class="btn btn-secundario" data-novo-forn>${icone('caminhao')} Novo fornecedor</button>
        <button class="btn btn-primario" data-novo>${icone('mais')} Nova peça</button>` : ''}</div></div>
    <div class="abas">
      <button class="aba ativa" data-aba="pecas">Peças</button>
      <button class="aba" data-aba="pedidos">Pedidos de reposição</button>
      <button class="aba" data-aba="fornecedores">Fornecedores</button>
      <button class="aba" data-aba="movs">Movimentações</button></div>
    <section data-painel="pecas" class="card">
      <div class="barra-filtros">
        <div class="campo-busca">${icone('busca')}<input class="input" data-q aria-label="Pesquisar peças" placeholder="Pesquisar por código, nome, fabricante ou fornecedor" value="${esc(query.q || '')}"></div>
        <select class="input" data-cat aria-label="Categoria"><option value="">Todas as categorias</option>${categorias.map((c) => `<option>${esc(c)}</option>`).join('')}</select>
        <label class="checkbox pequeno"><input type="checkbox" data-baixo ${query.baixo ? 'checked' : ''}> Somente estoque baixo</label>
      </div><div data-lista></div></section>
    <section data-painel="pedidos" class="card" hidden>
      <div class="barra-filtros"><select class="input" data-sit-ped aria-label="Situação do pedido">
        <option value="pendente">Pendentes</option><option value="recebido">Recebidos</option><option value="cancelado">Cancelados</option><option value="todos">Todos</option></select></div>
      <div data-pedidos></div></section>
    <section data-painel="fornecedores" class="card" hidden><div data-fornecedores></div></section>
    <section data-painel="movs" class="card" hidden>
      <div class="barra-filtros">
        <select class="input" data-tipo aria-label="Tipo"><option value="">Todos os tipos</option>${Object.entries(TIPO).map(([k, [n]]) => `<option value="${k}">${n}</option>`).join('')}</select>
        <input class="input" type="date" data-ini aria-label="De"><input class="input" type="date" data-fim aria-label="Até">
      </div><div data-movs></div></section>`;

  const lista = listaPaginada({
    alvo: $('[data-lista]', el), url: '/pecas',
    filtros: () => ({ q: $('[data-q]', el).value, categoria: $('[data-cat]', el).value, baixo: $('[data-baixo]', el).checked }),
    colunas: [
      { titulo: 'Código', render: (p) => `<span class="mono">${esc(p.sku)}</span>` },
      { titulo: 'Peça', render: (p) => `<span class="forte">${esc(p.nome)}</span>${badgeDemo(p.demo)}<span class="sub">${esc([p.fabricante, p.categoria].filter(Boolean).join(' · '))}</span>` },
      { titulo: 'Fornecedor', render: (p) => esc(p.fornecedor_nome || p.fornecedor || '—') },
      { titulo: 'Local', render: (p) => esc(p.localizacao || '—') },
      { titulo: 'Disponível', classe: 'num', render: (p) => `${p.estoque_baixo ? `<span class="badge vermelho" title="Mínimo ${p.estoque_minimo}">${p.quantidade}</span>` : p.quantidade}<span class="sub">mín. ${p.estoque_minimo}${Number(p.pedido_pendente) ? ` · ${p.pedido_pendente} pedida(s)` : ''}</span>` },
      ...(verCusto ? [{ titulo: 'Custo', classe: 'num', render: (p) => fmt.moeda(p.custo) }] : []),
      { titulo: 'Venda', classe: 'num', render: (p) => fmt.moeda(p.preco_venda) },
      { titulo: '', classe: 'acoes', render: (p) => `${pode('estoque_pedir') && !Number(p.pedido_pendente) ? `<button class="btn btn-secundario btn-sm" data-pedir="${p.id}">${icone('caminhao')} Pedir</button>` : ''}
        ${admin ? `<button class="btn btn-secundario btn-sm" data-mov="${p.id}">${icone('camadas')} Movimentar</button>
        <button class="btn-icone sm" data-editar="${p.id}" title="Editar" aria-label="Editar ${esc(p.nome)}">${icone('editar')}</button>` : ''}` },
    ],
    vazio: { ic: 'caixa', titulo: 'Nenhuma peça encontrada', texto: admin ? 'Cadastre os produtos do estoque para utilizá-los nas ordens de serviço.' : 'Ajuste a pesquisa ou fale com o administrador.' },
  });
  let pagina = [];
  $('[data-lista]', el).addEventListener('carregado', (e) => { pagina = e.detail.items; });
  $('[data-lista]', el).addEventListener('click', (e) => {
    const achar = (b) => pagina.find((p) => String(p.id) === b);
    const ed = e.target.closest('[data-editar]'); const mv = e.target.closest('[data-mov]'); const pd = e.target.closest('[data-pedir]');
    if (ed) formPeca(achar(ed.dataset.editar), () => lista.recarregar());
    if (mv) movimentar(achar(mv.dataset.mov));
    if (pd) pedir(achar(pd.dataset.pedir));
  });

  const pedir = (p) => formModal({
    titulo: 'Pedir reposição', subtitulo: `${p.sku} · ${p.nome} — há ${p.quantidade} un. (mínimo ${p.estoque_minimo})`, botao: 'Enviar pedido',
    campos: [
      { nome: 'quantidade', rotulo: 'Quantidade', tipo: 'number', min: 1, obrigatorio: true, col: 4 },
      { nome: 'fornecedor_id', rotulo: 'Fornecedor', tipo: 'select', col: 8, vazio: 'O administrador escolhe', numerico: true,
        opcoes: fornecedores.filter((f) => f.ativo).map((f) => ({ valor: f.id, texto: f.nome })) },
      { nome: 'observacao', rotulo: 'Observação', vazioComo: null, placeholder: 'Ex.: para a OS 1051, cliente aguardando' },
    ],
    valores: { quantidade: Math.max(1, p.estoque_minimo * 2 - p.quantidade), fornecedor_id: p.fornecedor_id || '' },
    enviar: async (d) => { const r = await api.post('/pedidos-reposicao', { ...d, peca_id: p.id }); lista.recarregar(); carregarPedidos(); return r; },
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

  const carregarPedidos = async () => {
    const itens = await api.get('/pedidos-reposicao', { status: $('[data-sit-ped]', el).value });
    $('[data-pedidos]', el).innerHTML = tabela({ linhas: itens, vazio: { ic: 'caminhao', titulo: 'Nenhum pedido nesta situação', texto: 'Pedidos feitos pela equipe aparecem aqui para o administrador comprar e dar entrada.' },
      colunas: [
        { titulo: 'Pedido em', render: (r) => `${fmt.dataHora(r.solicitado_em)}<span class="sub">por ${esc(r.solicitado_por_nome || '—')}</span>` },
        { titulo: 'Peça', render: (r) => `<span class="forte">${esc(r.peca_nome)}</span><span class="sub mono">${esc(r.sku)} · em estoque: ${r.estoque_atual}</span>` },
        { titulo: 'Qtd.', classe: 'num', render: (r) => r.quantidade },
        { titulo: 'Fornecedor', render: (r) => esc(r.fornecedor_nome || 'a definir') },
        { titulo: 'Observação', render: (r) => esc(r.observacao || '—') },
        { titulo: 'Situação', render: (r) => `<span class="badge ${SIT_PEDIDO[r.status][1]}">${SIT_PEDIDO[r.status][0]}</span>` },
        ...(admin ? [{ titulo: '', classe: 'acoes', render: (r) => (r.status === 'pendente' ? `<button class="btn btn-sucesso btn-sm" data-receber="${r.id}">${icone('entrada')} Dar entrada</button>
          <button class="btn-icone sm perigo" data-cancelar="${r.id}" title="Cancelar pedido" aria-label="Cancelar pedido">${icone('x')}</button>` : '') }] : []),
      ] });
    $$('[data-receber]', el).forEach((b) => b.addEventListener('click', () => {
      const r = itens.find((x) => String(x.id) === b.dataset.receber);
      formModal({ titulo: 'Dar entrada no pedido', subtitulo: `${r.quantidade} un. de ${r.peca_nome}`, botao: 'Registrar entrada',
        campos: [{ nome: 'custo_unitario', rotulo: 'Custo unitário pago (opcional)', tipo: 'moeda', ajuda: 'Se informado, atualiza o custo da peça.' }],
        enviar: async (d) => { const x = await api.post(`/pedidos-reposicao/${r.id}/receber`, d); carregarPedidos(); lista.recarregar(); return x; } });
    }));
    $$('[data-cancelar]', el).forEach((b) => b.addEventListener('click', () => comCarregamento(b, async () => {
      if (!await confirmar({ titulo: 'Cancelar pedido', mensagem: 'O pedido de reposição será cancelado.', botao: 'Cancelar pedido', perigo: true })) return;
      try { toast((await api.post(`/pedidos-reposicao/${b.dataset.cancelar}/cancelar`)).message); carregarPedidos(); } catch (e) { erro(e); }
    })));
  };

  const carregarFornecedores = async () => {
    const itens = await api.get('/fornecedores', { situacao: 'todos' });
    $('[data-fornecedores]', el).innerHTML = tabela({ linhas: itens, vazio: { ic: 'caminhao', titulo: 'Nenhum fornecedor cadastrado', texto: admin ? 'Cadastre os distribuidores para organizar os pedidos de reposição.' : '' },
      colunas: [
        { titulo: 'Fornecedor', render: (f) => `<span class="forte">${esc(f.nome)}</span>${f.cnpj ? `<span class="sub mono">${esc(f.cnpj)}</span>` : ''}` },
        { titulo: 'Contato', render: (f) => `${esc(f.contato || '—')}<span class="sub">${esc([f.telefone, f.email].filter(Boolean).join(' · '))}</span>` },
        { titulo: 'Peças', classe: 'num', render: (f) => f.qtd_pecas },
        { titulo: 'Pedidos pendentes', classe: 'num', render: (f) => f.pedidos_pendentes ?? 0 },
        { titulo: 'Situação', render: (f) => badgeAtivo(f.ativo) },
        ...(admin ? [{ titulo: '', classe: 'acoes', render: (f) => `<button class="btn-icone sm" data-editar-forn="${f.id}" title="Editar" aria-label="Editar ${esc(f.nome)}">${icone('editar')}</button>` }] : []),
      ] });
    $$('[data-editar-forn]', el).forEach((b) => b.addEventListener('click', () => formFornecedor(itens.find((f) => String(f.id) === b.dataset.editarForn))));
  };
  const formFornecedor = (f) => formModal({
    titulo: f ? 'Editar fornecedor' : 'Novo fornecedor', subtitulo: f?.nome || 'Distribuidor ou loja de autopeças.',
    campos: [
      { nome: 'nome', rotulo: 'Nome', obrigatorio: true, col: 8 }, { nome: 'cnpj', rotulo: 'CNPJ', mascara: 'documento', col: 4, vazioComo: null },
      { nome: 'contato', rotulo: 'Pessoa de contato', col: 4, vazioComo: null }, { nome: 'telefone', rotulo: 'Telefone', mascara: 'telefone', col: 4, vazioComo: null },
      { nome: 'email', rotulo: 'E-mail', tipo: 'email', col: 4, vazioComo: null },
      { nome: 'observacoes', rotulo: 'Observações', vazioComo: null, placeholder: 'Ex.: entrega no mesmo dia até 11h' },
      { nome: 'ativo', rotulo: 'Fornecedor ativo', tipo: 'checkbox', padrao: true },
    ],
    valores: f ? { ...f, ativo: !!f.ativo } : {},
    enviar: async (d) => { const r = f ? await api.put(`/fornecedores/${f.id}`, d) : await api.post('/fornecedores', d); carregarFornecedores(); return r; },
  });

  const movs = listaPaginada({
    alvo: $('[data-movs]', el), url: '/pecas/movimentacoes', pageSize: 20,
    filtros: () => ({ tipo: $('[data-tipo]', el).value, inicio: $('[data-ini]', el).value, fim: $('[data-fim]', el).value }),
    colunas: [
      { titulo: 'Data', render: (m) => fmt.dataHora(m.criado_em) },
      { titulo: 'Peça', render: (m) => `${esc(m.peca_nome)}<span class="sub mono">${esc(m.sku)}</span>` },
      { titulo: 'Tipo', render: (m) => `<span class="badge ${TIPO[m.tipo][1]}">${TIPO[m.tipo][0]}</span>` },
      { titulo: 'Qtd.', classe: 'num', render: (m) => `${m.tipo === 'saida' ? '−' : m.tipo === 'ajuste' ? '±' : '+'}${m.quantidade}` },
      { titulo: 'Saldo', classe: 'num', render: (m) => m.saldo_apos },
      { titulo: 'Motivo', render: (m) => `${esc(m.motivo || '—')}${m.os_id ? ` · <a href="#/ordens/${m.os_id}">${esc(m.os_numero)}</a>` : ''}` },
      { titulo: 'Usuário', render: (m) => esc(m.usuario_nome || '—') },
    ],
    vazio: { ic: 'historico', titulo: 'Nenhuma movimentação no período' },
  });

  abas(el, (a) => {
    if (a === 'movs') movs.carregar(1);
    if (a === 'pedidos') carregarPedidos();
    if (a === 'fornecedores') carregarFornecedores();
  });
  if (query.aba) $(`[data-aba="${query.aba}"]`, el)?.click();
  $('[data-novo]', el)?.addEventListener('click', () => formPeca(null, () => lista.carregar(1)));
  $('[data-novo-forn]', el)?.addEventListener('click', () => { $('[data-aba="fornecedores"]', el).click(); formFornecedor(null); });
  $('[data-q]', el).addEventListener('input', debounce(() => lista.carregar(1)));
  $('[data-cat]', el).onchange = () => lista.carregar(1);
  $('[data-baixo]', el).onchange = () => lista.carregar(1);
  $('[data-sit-ped]', el).onchange = carregarPedidos;
  ['[data-tipo]', '[data-ini]', '[data-fim]'].forEach((s) => { $(s, el).onchange = () => movs.carregar(1); });
  lista.carregar(1);
}
