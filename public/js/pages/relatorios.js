import { api, baixarArquivo } from '../api.js';
import { $, $$, comCarregamento, erro, esc, fmt, icone, tabela } from '../ui.js';

const RELATORIOS = [
  ['faturamento', 'Faturamento por período', 'grafico'], ['servicos', 'Serviços realizados', 'chave'],
  ['ordens', 'Ordens abertas e concluídas', 'os'], ['mecanicos', 'Serviços por mecânico', 'usuario'],
  ['clientes', 'Clientes com mais atendimentos', 'clientes'], ['veiculos', 'Veículos com mais manutenções', 'carro'],
  ['pecas', 'Peças mais utilizadas', 'caixa'], ['estoque-baixo', 'Produtos com estoque baixo', 'alerta'],
  ['receitas-despesas', 'Despesas e receitas', 'carteira'],
];

function formatar(v, tipo) {
  if (v === null || v === undefined) return '—';
  if (tipo === 'moeda') return fmt.moeda(v);
  if (tipo === 'data') return fmt.data(v);
  if (tipo === 'numero') return fmt.numero(v);
  return esc(v);
}

export default async function relatorios({ el, query }) {
  let atual = query.tipo || 'faturamento';
  el.innerHTML = `
    <div class="cabecalho"><div><h1>Relatórios</h1><p>Consulte e exporte relatórios gerenciais em PDF ou Excel.</p></div></div>
    <div class="grade g-1-2" style="grid-template-columns:minmax(0,280px) minmax(0,1fr)">
      <div class="card" style="align-self:start"><ul class="lista-simples">${RELATORIOS.map(([k, n, ic]) => `<li style="padding:0"><a class="busca-item" style="width:100%;padding:12px 16px" href="javascript:void 0" data-rel="${k}">${icone(ic)}<span>${n}</span></a></li>`).join('')}</ul></div>
      <div class="card">
        <div class="card-cab"><div><h3 data-titulo></h3><p data-periodo></p></div>
          <div class="flex wrap"><input class="input" type="date" data-ini value="${fmt.inicioMes()}" style="width:150px"><input class="input" type="date" data-fim value="${fmt.hoje()}" style="width:150px">
          <button class="btn btn-secundario btn-sm" data-exp="pdf">${icone('arquivo')} PDF</button><button class="btn btn-secundario btn-sm" data-exp="xlsx">${icone('baixar')} Excel</button></div></div>
        <div data-resumo></div><div data-tabela></div>
      </div>
    </div>`;
  const params = () => ({ inicio: $('[data-ini]', el).value, fim: $('[data-fim]', el).value });
  const carregar = async () => {
    $$('[data-rel]', el).forEach((a) => a.classList.toggle('foco', a.dataset.rel === atual));
    $('[data-tabela]', el).innerHTML = '<div class="carregando-bloco"><div class="spinner"></div></div>';
    try {
      const r = await api.get(`/relatorios/${atual}`, params());
      $('[data-titulo]', el).textContent = r.titulo;
      $('[data-periodo]', el).textContent = r.periodo;
      $('[data-resumo]', el).innerHTML = r.resumo.length ? `<div class="flex wrap" style="padding:14px 20px;gap:24px;border-bottom:1px solid var(--borda)">${r.resumo.map(([k, v]) => `<div><div class="muted pequeno">${esc(k)}</div><b style="font-size:16px">${esc(v)}</b></div>`).join('')}</div>` : '';
      $('[data-tabela]', el).innerHTML = tabela({ linhas: r.linhas, colunas: r.colunas.map((c) => ({ titulo: c.titulo, classe: ['moeda', 'numero'].includes(c.tipo) ? 'num' : '', render: (l) => formatar(l[c.campo], c.tipo) })),
        vazio: { ic: 'grafico', titulo: 'Nenhum registro no período', texto: 'Altere as datas para ampliar a consulta.' } });
      $('[data-ini]', el).disabled = $('[data-fim]', el).disabled = r.sem_periodo;
    } catch (e) { $('[data-tabela]', el).innerHTML = ''; erro(e); }
  };
  $$('[data-rel]', el).forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); atual = a.dataset.rel; carregar(); }));
  $('[data-ini]', el).onchange = carregar;
  $('[data-fim]', el).onchange = carregar;
  $$('[data-exp]', el).forEach((b) => b.addEventListener('click', () => comCarregamento(b, () =>
    baixarArquivo(`/relatorios/${atual}`, { ...params(), formato: b.dataset.exp }).catch(erro))));
  await carregar();
}
