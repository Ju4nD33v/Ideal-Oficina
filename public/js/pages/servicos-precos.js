// Serviços e preços: catálogo de mão de obra usado ao montar orçamentos.
// Toda a equipe consulta; só quem tem "Alterar tabela de preços" (e o administrador) edita.
import { api } from '../api.js';
import { pode } from '../app.js';
import { $, $$, debounce, esc, fmt, formModal, icone, tabela } from '../ui.js';

const CAMPOS = [
  { nome: 'nome', rotulo: 'Nome do serviço', obrigatorio: true, col: 8 },
  { nome: 'categoria', rotulo: 'Categoria', col: 4, placeholder: 'Ex.: Freios', vazioComo: null },
  { nome: 'descricao', rotulo: 'Descrição para o cliente', vazioComo: null, placeholder: 'Aparece no orçamento do portal' },
  { nome: 'preco', rotulo: 'Preço', tipo: 'moeda', obrigatorio: true, col: 4 },
  { nome: 'horas_padrao', rotulo: 'Tempo padrão (horas)', tipo: 'number', step: '0.25', min: 0, col: 4, padrao: 1 },
  { nome: 'ativo', rotulo: 'Disponível para novos orçamentos', tipo: 'checkbox', padrao: true, col: 4 },
];

export default async function servicosPrecos({ el }) {
  const editar = pode('precos_alterar');
  el.innerHTML = `
    <div class="cabecalho entrada"><div><span class="rotulo-secao">tabela de preços</span><h1>Serviços e <em>preços</em></h1>
      <p>${editar ? 'Catálogo usado ao montar orçamentos. Mudanças de preço ficam registradas na auditoria.'
        : 'Consulta da tabela de preços da oficina. Para alterar valores, fale com o administrador.'}</p></div>
      <div class="cabecalho-acoes">${editar ? `<button class="btn btn-primario" data-novo>${icone('mais')} Novo serviço</button>` : ''}</div></div>
    <div class="card">
      <div class="barra-filtros"><div class="campo-busca">${icone('busca')}<input class="input" data-q placeholder="Buscar por nome ou categoria" aria-label="Buscar serviço"></div>
        <select class="input" data-sit aria-label="Situação"><option value="ativos">Disponíveis</option><option value="inativos">Fora de uso</option><option value="todos">Todos</option></select></div>
      <div data-lista></div></div>`;

  const carregar = async () => {
    const itens = await api.get('/catalogo', { q: $('[data-q]', el).value, situacao: $('[data-sit]', el).value });
    $('[data-lista]', el).innerHTML = tabela({ linhas: itens, vazio: { ic: 'etiqueta', titulo: 'Nenhum serviço no catálogo',
      texto: editar ? 'Cadastre os serviços mais comuns para agilizar os orçamentos.' : 'O administrador ainda não cadastrou a tabela de preços.' },
    colunas: [
      { titulo: 'Serviço', render: (s) => `<span class="forte">${esc(s.nome)}</span>${s.descricao ? `<span class="sub">${esc(s.descricao)}</span>` : ''}` },
      { titulo: 'Categoria', render: (s) => (s.categoria ? `<span class="badge sem-ponto">${esc(s.categoria)}</span>` : '<span class="muted">—</span>') },
      { titulo: 'Tempo', classe: 'num', render: (s) => `${String(Number(s.horas_padrao)).replace('.', ',')} h` },
      { titulo: 'Usado em', classe: 'num', render: (s) => `${s.vezes_usado} OS` },
      { titulo: 'Preço', classe: 'num', render: (s) => `<span class="ouro">${fmt.moeda(s.preco)}</span>` },
      { titulo: 'Situação', render: (s) => (s.ativo ? '<span class="badge verde">Disponível</span>' : '<span class="badge cinza">Fora de uso</span>') },
      ...(editar ? [{ titulo: '', classe: 'acoes', render: (s) => `<button class="btn-icone sm" data-editar="${s.id}" aria-label="Editar ${esc(s.nome)}" title="Editar">${icone('editar')}</button>` }] : []),
    ] });
    $$('[data-editar]', el).forEach((b) => b.addEventListener('click', () => form(itens.find((s) => String(s.id) === b.dataset.editar))));
  };
  const form = (s) => formModal({
    titulo: s ? 'Editar serviço' : 'Novo serviço', subtitulo: s ? s.nome : 'Inclua um serviço na tabela de preços.',
    campos: CAMPOS, valores: s ? { ...s, ativo: !!s.ativo } : {},
    enviar: async (d) => { const r = s ? await api.put(`/catalogo/${s.id}`, d) : await api.post('/catalogo', d); carregar(); return r; },
  });
  $('[data-novo]', el)?.addEventListener('click', () => form(null));
  $('[data-q]', el).addEventListener('input', debounce(carregar, 250));
  $('[data-sit]', el).addEventListener('change', carregar);
  await carregar();
}
