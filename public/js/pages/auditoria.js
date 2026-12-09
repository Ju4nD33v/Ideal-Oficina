import { $, debounce, esc, fmt, icone, listaPaginada } from '../ui.js';

const ENTIDADES = { ordem: 'Ordens de serviço', cliente: 'Clientes', veiculo: 'Veículos', mecanico: 'Mecânicos', peca: 'Estoque',
  usuario: 'Usuários', despesa: 'Despesas', configuracao: 'Configurações', sistema: 'Sistema' };
const LINK = { ordem: 'ordens', cliente: 'clientes', veiculo: 'veiculos', mecanico: 'mecanicos' };

export default async function auditoria({ el }) {
  el.innerHTML = `
    <div class="cabecalho"><div><h1>Auditoria</h1><p>Registro permanente das ações realizadas no sistema: quem fez, quando e o quê.</p></div></div>
    <div class="card">
      <div class="barra-filtros">
        <div class="campo-busca">${icone('busca')}<input class="input" data-q placeholder="Pesquisar na descrição ou nome do usuário"></div>
        <select class="input" data-ent><option value="">Todos os módulos</option>${Object.entries(ENTIDADES).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select>
        <input class="input" type="date" data-ini><input class="input" type="date" data-fim>
      </div><div data-lista></div></div>`;
  const lista = listaPaginada({
    alvo: $('[data-lista]', el), url: '/sistema/auditoria', pageSize: 25,
    filtros: () => ({ q: $('[data-q]', el).value, entidade: $('[data-ent]', el).value, inicio: $('[data-ini]', el).value, fim: $('[data-fim]', el).value }),
    colunas: [
      { titulo: 'Data e hora', render: (a) => `<span style="white-space:nowrap">${fmt.dataHora(a.criado_em)}</span>` },
      { titulo: 'Usuário', render: (a) => `<span class="forte">${esc(a.usuario_nome || 'Sistema')}</span>${a.ip ? `<span class="sub">IP ${esc(a.ip)}</span>` : ''}` },
      { titulo: 'Módulo', render: (a) => `<span class="badge navy sem-ponto">${esc(ENTIDADES[a.entidade] || a.entidade)}</span>` },
      { titulo: 'Descrição', render: (a) => `${esc(a.descricao)}${LINK[a.entidade] && a.entidade_id ? ` <a href="#/${LINK[a.entidade]}/${a.entidade_id}">abrir</a>` : ''}` },
    ],
    vazio: { ic: 'historico', titulo: 'Nenhum registro encontrado' },
  });
  $('[data-q]', el).addEventListener('input', debounce(() => lista.carregar(1)));
  ['[data-ent]', '[data-ini]', '[data-fim]'].forEach((s) => { $(s, el).onchange = () => lista.carregar(1); });
  lista.carregar(1);
}
