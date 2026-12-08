import { $, badgeAtivo, badgeDemo, debounce, esc, fmt, icone, listaPaginada } from '../ui.js';
import { formCliente } from './_formularios.js';

export default async function clientes({ el, query, ir }) {
  el.innerHTML = `
    <div class="cabecalho"><div><h1>Clientes</h1><p>Cadastro de clientes, veículos vinculados e histórico de atendimentos.</p></div>
      <div class="cabecalho-acoes"><button class="btn btn-primario" data-novo>${icone('mais')} Novo cliente</button></div></div>
    <div class="card">
      <div class="barra-filtros">
        <div class="campo-busca">${icone('busca')}<input class="input" data-q placeholder="Pesquisar por nome, telefone, e-mail ou CPF/CNPJ" value="${esc(query.q || '')}"></div>
        <select class="input" data-situacao><option value="ativos">Ativos</option><option value="inativos">Inativos</option><option value="todos">Todos</option></select>
      </div>
      <div data-lista></div>
    </div>`;
  const lista = listaPaginada({
    alvo: $('[data-lista]', el), url: '/clientes',
    filtros: () => ({ q: $('[data-q]', el).value, situacao: $('[data-situacao]', el).value }),
    colunas: [
      { titulo: 'ID', render: (c) => `<span class="muted">#${c.id}</span>` },
      { titulo: 'Nome', render: (c) => `<span class="forte">${esc(c.nome)}</span>${badgeDemo(c.demo)}${c.cpf_cnpj ? `<span class="sub">${esc(c.cpf_cnpj)}</span>` : ''}` },
      { titulo: 'Telefone', render: (c) => esc(c.telefone) },
      { titulo: 'E-mail', render: (c) => (c.email ? esc(c.email) : '<span class="muted">—</span>') },
      { titulo: 'Veículos', classe: 'num', render: (c) => fmt.numero(c.qtd_veiculos) },
      { titulo: 'Cadastro', render: (c) => fmt.data(c.criado_em) },
      { titulo: 'Situação', render: (c) => badgeAtivo(c.ativo) },
      { titulo: '', classe: 'acoes', render: (c) => `<a class="btn btn-secundario btn-sm" href="#/clientes/${c.id}">${icone('olho')} Detalhes</a>` },
    ],
    vazio: { ic: 'clientes', titulo: 'Nenhum cliente encontrado', texto: 'Cadastre o primeiro cliente ou ajuste os filtros de pesquisa.',
      acao: `<button class="btn btn-primario btn-sm" data-novo2>${icone('mais')} Cadastrar cliente</button>` },
    aoClicar: (c) => ir(`#/clientes/${c.id}`),
  });
  const novo = () => formCliente(null, (r) => ir(`#/clientes/${r.id}`));
  $('[data-novo]', el).onclick = novo;
  el.addEventListener('click', (e) => { if (e.target.closest('[data-novo2]')) novo(); });
  $('[data-q]', el).addEventListener('input', debounce(() => lista.carregar(1)));
  $('[data-situacao]', el).onchange = () => lista.carregar(1);
  lista.carregar(1);
}
