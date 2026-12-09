// Conteúdo compartilhado entre a página do mecânico (admin) e "Meu painel" (mecânico).
import { badgeStatus, esc, fmt, icone, tabela } from '../ui.js';

export function kpisMecanico(d, extra = '') {
  return `<div class="grade g-4 mb">
    <div class="card kpi"><div class="kpi-ic azul">${icone('chave')}</div><div><div class="rotulo">Em andamento</div><div class="valor">${d.em_andamento.length}</div></div></div>
    <div class="card kpi"><div class="kpi-ic verde">${icone('check')}</div><div><div class="rotulo">Concluídos</div><div class="valor">${d.concluidas.length}</div></div></div>
    <div class="card kpi"><div class="kpi-ic laranja">${icone('relogio')}</div><div><div class="rotulo">Horas trabalhadas</div><div class="valor">${fmt.numero(d.horas_trabalhadas)} h</div></div></div>
    ${extra || `<div class="card kpi"><div class="kpi-ic navy">${icone('dinheiro')}</div><div><div class="rotulo">Mão de obra registrada</div><div class="valor md">${fmt.moeda(d.valor_mao_obra)}</div></div></div>`}
  </div>`;
}

export function tabelaOrdens(linhas, vazioTitulo) {
  return tabela({ linhas, colunas: [
    { titulo: 'OS', render: (o) => `<a class="forte" href="#/ordens/${o.id}">${esc(o.numero)}</a>` },
    { titulo: 'Veículo', render: (o) => `${fmt.placa(o.placa)}<span class="sub">${esc(o.marca)} ${esc(o.modelo)}</span>` },
    { titulo: 'Problema', render: (o) => esc((o.problema_relatado || '').slice(0, 70)) },
    { titulo: 'Entrada', render: (o) => fmt.data(o.data_entrada) },
    { titulo: 'Previsão', render: (o) => fmt.data(o.previsao_entrega) },
    { titulo: 'Status', render: (o) => badgeStatus(o.status) },
  ], vazio: { ic: 'os', titulo: vazioTitulo } });
}

export function atividades(lista) {
  return lista.length ? `<ul class="linha-tempo">${lista.map((a) => `<li class="${esc(a.tipo)}"><div class="quando">${fmt.dataHora(a.criado_em)} · <a href="#/ordens/${a.os_id}">${esc(a.numero)}</a></div>${esc(a.descricao)}</li>`).join('')}</ul>`
    : tabela({ linhas: [], colunas: [], vazio: { ic: 'historico', titulo: 'Nenhuma atividade registrada' } });
}
