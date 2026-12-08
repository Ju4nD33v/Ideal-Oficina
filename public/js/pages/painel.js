import { api } from '../api.js';
import { barras, barrasH, legenda, tabelaDados } from '../charts.js';
import { $, esc, fmt, icone, vazio } from '../ui.js';

const kpi = (rotulo, valor, ic, cor, link, detalhe = '') => `
  <a class="card kpi" href="${link}"><div class="kpi-ic ${cor}">${icone(ic)}</div>
    <div><div class="rotulo">${esc(rotulo)}</div><div class="valor ${String(valor).length > 10 ? 'md' : ''}">${esc(valor)}</div>
    ${detalhe ? `<div class="detalhe">${esc(detalhe)}</div>` : ''}</div></a>`;

function cardGrafico(id, titulo, sub, extra = '') {
  return `<div class="card"><div class="card-cab"><div><h3>${esc(titulo)}</h3><p>${esc(sub)}</p></div>
    <div class="flex">${extra}<button class="btn btn-fantasma btn-sm" data-tabela="${id}">${icone('lista')} Ver dados</button></div></div>
    <div class="card-corpo"><div id="${id}"></div><div id="${id}-tab" hidden></div></div></div>`;
}

const ROT_ALERTA = {
  atrasadas: ['Ordens atrasadas', 'relogio', 'vermelho', (o) => [`${o.numero} · ${o.placa}`, `Previsão ${fmt.data(o.previsao_entrega)}`, `#/ordens/${o.id}`]],
  estoque_baixo: ['Estoque baixo', 'caixa', 'laranja', (p) => [p.nome, `${p.quantidade} un. (mínimo ${p.estoque_minimo})`, `#/estoque?q=${encodeURIComponent(p.sku)}`]],
  aguardando_aprovacao: ['Aguardando aprovação', 'arquivo', 'amarelo', (o) => [`${o.numero} · ${o.placa}`, fmt.moeda(o.valor_total), `#/ordens/${o.id}`]],
  pagamentos_pendentes: ['Pagamentos pendentes', 'carteira', 'azul', (o) => [`${o.numero} · ${o.placa}`, `Saldo ${fmt.moeda(o.saldo)}`, `#/ordens/${o.id}`]],
  prontos_retirada: ['Prontos para retirada', 'carro', 'verde', (o) => [`${o.placa} · ${o.cliente_nome}`, o.numero, `#/ordens/${o.id}`]],
};

export default async function painel({ el, usuario }) {
  const d = await api.get('/dashboard');
  const t = d.totais;
  const f = d.financeiro_mes;
  const g = d.graficos;
  const totalAlertas = Object.values(d.alertas).reduce((s, l) => s + l.length, 0);
  const hora = new Date().getHours();
  const saud = hora < 12 ? 'Bom dia' : hora < 18 ? 'Boa tarde' : 'Boa noite';

  el.innerHTML = `
    <div class="cabecalho"><div><h1>${saud}, ${esc(usuario.nome.split(' ')[0])}</h1>
      <p>Resumo da oficina em ${new Date().toLocaleDateString('pt-BR', { weekday: 'long', day: 'numeric', month: 'long' })}.</p></div>
      <div class="cabecalho-acoes"><a class="btn btn-secundario" href="#/kanban">${icone('kanban')} Quadro</a>
      <a class="btn btn-primario" href="#/ordens/nova">${icone('mais')} Nova ordem de serviço</a></div></div>
    ${t.registros_demo ? `<div class="alerta info">${icone('info')}<div>O sistema contém <b>dados de demonstração</b> (marcados como DEMO). Você pode removê-los em <a href="#/configuracoes">Configurações</a>.</div></div>` : ''}
    <div class="grade g-4 mb">
      ${kpi('Ordens abertas', fmt.numero(t.ordens_abertas), 'os', 'navy', '#/ordens?status=abertas')}
      ${kpi('Serviços em andamento', fmt.numero(t.em_andamento), 'chave', 'azul', '#/kanban')}
      ${kpi('Aguardando peças', fmt.numero(t.aguardando_pecas), 'caixa', 'laranja', '#/ordens?status=aguardando_pecas')}
      ${kpi('Prontos para retirada', fmt.numero(t.prontos), 'carro', 'verde', '#/ordens?status=pronto_retirada')}
    </div>
    <div class="grade g-4 mb">
      ${kpi('Faturamento do mês', fmt.moeda(f.faturamento), 'grafico', 'navy', '#/financeiro', `${f.ordens_faturadas} OS concluídas`)}
      ${kpi('Recebido no mês', fmt.moeda(f.recebido), 'dinheiro', 'verde', '#/financeiro')}
      ${kpi('Pagamentos pendentes', fmt.moeda(f.a_receber), 'carteira', 'amarelo', '#/financeiro', `${t.pagamentos_pendentes} ordem(ns) com saldo`)}
      ${kpi('Despesas com peças (mês)', fmt.moeda(f.compras_pecas), 'saida', 'vermelho', '#/financeiro', `Custo das peças usadas: ${fmt.moeda(f.custo_pecas)}`)}
    </div>
    <div class="grade g-4 mb">
      ${kpi('Clientes ativos', fmt.numero(t.clientes), 'clientes', 'azul', '#/clientes')}
      ${kpi('Veículos cadastrados', fmt.numero(t.veiculos), 'carro', 'navy', '#/veiculos')}
      ${kpi('Mecânicos ativos', fmt.numero(t.mecanicos), 'chave', 'laranja', '#/mecanicos')}
      ${kpi('Alertas', fmt.numero(totalAlertas), 'alerta', totalAlertas ? 'vermelho' : 'verde', '#alertas')}
    </div>
    <div class="grade g-2-1 mb">
      ${cardGrafico('g-fat', 'Faturamento mensal', 'Valores recebidos nos últimos 12 meses')}
      <div class="card" id="alertas"><div class="card-cab"><div><h3>Alertas</h3><p>Itens que precisam de atenção</p></div></div>
        <div data-alertas style="max-height:340px;overflow:auto"></div></div>
    </div>
    <div class="grade g-2 mb">
      ${cardGrafico('g-desemp', 'Desempenho financeiro', 'Receitas recebidas x despesas (inclui compras de peças)', legenda([{ nome: 'Receitas' }, { nome: 'Despesas' }]))}
      ${cardGrafico('g-os', 'Ordens de serviço por mês', 'Quantidade de OS abertas por mês')}
    </div>
    <div class="grade g-2-1 mb">
      ${cardGrafico('g-status', 'Serviços por status', 'Distribuição atual de todas as ordens')}
      ${cardGrafico('g-mec', 'Serviços realizados por mecânico', 'Ordens concluídas')}
    </div>
    <div class="card"><div class="card-cab"><div><h3>Atividades recentes</h3><p>Últimas movimentações registradas no sistema</p></div>
      <a class="btn btn-fantasma btn-sm" href="#/auditoria">Ver auditoria completa ${icone('direita')}</a></div>
      <div data-atividades></div></div>`;

  barras($('#g-fat', el), { dados: g.faturamento_mensal, formato: 'moeda', vazio: 'Nenhum pagamento registrado nos últimos 12 meses.' });
  const serFin = [{ campo: 'receitas', nome: 'Receitas' }, { campo: 'despesas', nome: 'Despesas' }];
  barras($('#g-desemp', el), { dados: g.desempenho, series: serFin, formato: 'moeda', vazio: 'Sem receitas ou despesas registradas.' });
  barras($('#g-os', el), { dados: g.ordens_mes, vazio: 'Nenhuma ordem de serviço nos últimos 12 meses.' });
  const status = g.por_status.filter((s) => s.valor > 0);
  barrasH($('#g-status', el), { dados: status, vazio: 'Nenhuma ordem de serviço cadastrada.' });
  barrasH($('#g-mec', el), { dados: g.por_mecanico, vazio: 'Nenhum serviço concluído ainda.' });

  const tabelas = {
    'g-fat': () => tabelaDados(g.faturamento_mensal, [{ campo: 'valor', nome: 'Recebido' }], 'moeda'),
    'g-desemp': () => tabelaDados(g.desempenho, serFin, 'moeda'),
    'g-os': () => tabelaDados(g.ordens_mes, [{ campo: 'valor', nome: 'Ordens' }], 'numero'),
    'g-status': () => tabelaDados(g.por_status, [{ campo: 'valor', nome: 'Ordens' }], 'numero'),
    'g-mec': () => tabelaDados(g.por_mecanico, [{ campo: 'valor', nome: 'Concluídas' }], 'numero'),
  };
  el.querySelectorAll('[data-tabela]').forEach((b) => b.addEventListener('click', () => {
    const id = b.dataset.tabela;
    const tab = $(`#${id}-tab`, el);
    const mostrar = tab.hidden;
    if (mostrar) tab.innerHTML = tabelas[id]();
    tab.hidden = !mostrar;
    $(`#${id}`, el).hidden = mostrar;
    b.innerHTML = mostrar ? `${icone('grafico')} Ver gráfico` : `${icone('lista')} Ver dados`;
  }));

  const alertasHtml = Object.entries(ROT_ALERTA).map(([chave, [titulo, ic, cor, fn]]) => {
    const itens = d.alertas[chave];
    if (!itens.length) return '';
    return `<div class="busca-grupo" style="padding:12px 20px 4px">${esc(titulo)} <span class="badge ${cor} sem-ponto">${itens.length}</span></div>` +
      itens.slice(0, 5).map((i) => { const [a, b, link] = fn(i); return `<a class="alerta-item" href="${link}"><span class="ic-alerta ${cor}">${icone(ic)}</span><div class="grow"><div>${esc(a)}</div><small>${esc(b)}</small></div>${icone('direita')}</a>`; }).join('');
  }).join('');
  $('[data-alertas]', el).innerHTML = alertasHtml || vazio({ ic: 'check', titulo: 'Nenhum alerta', texto: 'Ordens, estoque e pagamentos estão em dia.' });

  $('[data-atividades]', el).innerHTML = d.atividades.length ? `<ul class="lista-simples">${d.atividades.map((a) => `
    <li><div class="avatar" style="width:32px;height:32px;font-size:11px">${esc(fmt.iniciais(a.usuario_nome))}</div>
      <div class="grow">${esc(a.descricao)}<small>${esc(a.usuario_nome || 'Sistema')} · ${fmt.relativo(a.criado_em)}</small></div></li>`).join('')}</ul>`
    : vazio({ ic: 'historico', titulo: 'Nenhuma atividade ainda', texto: 'As ações realizadas no sistema aparecerão aqui.',
      acao: '<a class="btn btn-primario btn-sm" href="#/clientes">Cadastrar primeiro cliente</a>' });
}
