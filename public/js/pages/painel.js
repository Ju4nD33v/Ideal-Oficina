// Visão geral da oficina (administrador): indicadores do mês, faturamento por semana, configuração,
// equipe, auditoria recente, alertas e gráficos detalhados.
import { api } from '../api.js';
import { barras, barrasH, legenda, tabelaDados } from '../charts.js';
import { $, esc, fmt, icone, PERFIL_NOME, vazio } from '../ui.js';

const MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];

const sinal = (n, txt) => `<span class="${n >= 0 ? 'sobe' : 'desce'}">${n >= 0 ? '▲ +' : '▼ −'}${txt}</span>`;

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
  const v = d.visao;
  const g = d.graficos;
  const hoje = new Date();
  const feitos = v.checklist.filter((c) => c.feito).length;
  const maxSemana = Math.max(1, ...v.semanas.map((s) => Number(s.valor)));
  const taxa = v.taxa_aprovacao;
  const fv = v.faturamento_variacao;
  const td = v.ticket_diferenca === null ? null : Number(v.ticket_diferenca);

  el.innerHTML = `
    <div class="cabecalho entrada"><div>
      <span class="rotulo-secao">${esc(MESES[hoje.getMonth()])} de ${hoje.getFullYear()}${v.unidade ? ' · ' + esc(v.unidade) : ''}</span>
      <h1>Visão geral <em>da oficina</em></h1>
      <p>Olá, ${esc(usuario.nome.replace(/\[DEMO\]\s*/, '').split(' ')[0])}. Este é o resumo da operação.</p></div>
      <div class="cabecalho-acoes">
        <button class="btn btn-contorno" data-convidar>${icone('convite')} Convidar membro da equipe</button>
        <a class="btn btn-primario" href="#/ordens/nova">${icone('mais')} Nova ordem de serviço</a></div></div>
    ${d.totais.registros_demo ? `<div class="alerta info">${icone('info')}<div>O sistema contém <b>dados de demonstração</b> (marcados como DEMO). Você pode removê-los em <a href="#/configuracoes">Dados da oficina</a>.</div></div>` : ''}

    <div class="grade g-4 mb">
      <a class="card kpi entrada" style="--atraso:60ms" href="#/financeiro"><div style="min-width:0">
        <div class="rotulo">Faturamento do mês</div><div class="valor">${fmt.moeda(v.faturamento)}</div>
        <div class="detalhe">${fv === null ? 'sem base no mês anterior' : `${sinal(fv, fmt.percentual(Math.abs(fv)))} vs mês anterior`}</div></div></a>
      <a class="card kpi entrada" style="--atraso:120ms" href="#/patio"><div>
        <div class="rotulo">OS em andamento</div><div class="valor">${fmt.numero(v.os_andamento)}</div>
        <div class="detalhe">${v.os_aguardando_aprovacao ? `<span class="ouro">${v.os_aguardando_aprovacao} aguardando aprovação</span>` : 'nenhuma aguardando aprovação'}</div></div></a>
      <a class="card kpi entrada" style="--atraso:180ms" href="#/relatorios"><div>
        <div class="rotulo">Ticket médio</div><div class="valor">${fmt.moeda(v.ticket_medio)}</div>
        <div class="detalhe">${td === null ? 'sem base no mês anterior' : `${sinal(td, fmt.moeda(Math.abs(td)))} vs mês anterior`}</div></div></a>
      <a class="card kpi entrada" style="--atraso:240ms" href="#/ordens?status=aguardando_aprovacao"><div style="width:100%">
        <div class="rotulo">Orçamentos aprovados</div><div class="valor">${taxa === null ? '—' : fmt.percentual(taxa)}</div>
        <div class="detalhe">meta ${v.meta_aprovacao}% · últimos 90 dias</div>
        <div class="meta-barra" title="Meta de ${v.meta_aprovacao}%"><div style="width:${Math.min(100, taxa || 0)}%"></div><i style="left:${v.meta_aprovacao}%"></i></div></div></a>
    </div>

    <div class="grade g-2-1 mb">
      <div class="card"><div class="card-cab"><div><h3>Faturamento por semana</h3><p>Pagamentos recebidos nas últimas 8 semanas</p></div>
        <button class="btn btn-fantasma btn-sm" data-tabela-semanas>${icone('lista')} Ver dados</button></div>
        <div class="card-corpo"><div class="semanas" data-semanas role="img" aria-label="Faturamento das últimas 8 semanas; a última barra, em destaque, é a semana atual">
          ${v.semanas.map((s, i) => `<div class="semana ${i === v.semanas.length - 1 ? 'atual' : ''}" title="${esc(s.rotulo)}: ${fmt.moeda(s.valor)}">
            <div class="barra-s" style="height:${Math.max(2, (Number(s.valor) / maxSemana) * 100)}%"><span class="val">${fmt.moeda(s.valor)}</span></div>
            <small>${esc(s.rotulo === 'Esta semana' ? 'hoje' : s.rotulo)}</small></div>`).join('')}
        </div><div data-semanas-tab hidden>${tabelaDados(v.semanas.map((s) => ({ rotulo: s.rotulo, valor: s.valor })), [{ campo: 'valor', nome: 'Recebido' }], 'moeda')}</div></div></div>
      <div class="card"><div class="card-cab"><div><h3>Configuração da oficina</h3><p>${feitos} de ${v.checklist.length} etapas concluídas</p></div>
        <span class="badge ${feitos === v.checklist.length ? 'verde' : 'ouro'} sem-ponto">${Math.round((feitos / v.checklist.length) * 100)}%</span></div>
        <div style="padding:0 24px"><div class="progresso" style="margin:14px 0 4px"><div style="width:${(feitos / v.checklist.length) * 100}%"></div></div></div>
        <ul class="checklist">${v.checklist.map((c) => `<li class="${c.feito ? 'feito' : ''}"><a href="${c.link}">
          <span class="marca-ok">${c.feito ? icone('check') : ''}</span><span class="txt">${esc(c.nome)}</span>
          <span style="margin-left:auto" class="muted">${icone('direita')}</span></a></li>`).join('')}</ul></div>
    </div>

    <div class="grade g-3 mb">
      <div class="card"><div class="card-cab"><div><h3>Equipe e perfis</h3><p>Quem tem acesso ao sistema</p></div>
        <a class="btn btn-fantasma btn-sm" href="#/usuarios">Gerenciar ${icone('direita')}</a></div>
        <ul class="lista-simples">${v.equipe.length ? v.equipe.map((u) => `<li>
          <div class="avatar" style="width:34px;height:34px;font-size:12px">${esc(fmt.iniciais(u.nome))}</div>
          <div class="grow"><div>${esc(u.nome)}</div><small>${esc(u.cargo || u.especialidade || '')}</small></div>
          <span class="badge ${u.perfil === 'admin' ? 'ouro' : 'azul'} sem-ponto">${esc(PERFIL_NOME[u.perfil])}</span></li>`).join('')
          : '<li class="muted">Ninguém cadastrado além de você.</li>'}</ul></div>
      <div class="card"><div class="card-cab"><div><h3>Auditoria recente</h3><p>Últimas ações registradas</p></div>
        <a class="btn btn-fantasma btn-sm" href="#/auditoria">Ver tudo ${icone('direita')}</a></div>
        <ul class="lista-simples">${v.auditoria.length ? v.auditoria.map((a) => `<li style="align-items:flex-start">
          <span class="mono ouro" style="font-size:12px;min-width:44px;padding-top:2px">${fmt.hora(a.criado_em)}</span>
          <div class="grow"><div>${esc(a.descricao)}</div><small>${esc(a.usuario_nome || 'Sistema')} · ${fmt.relativo(a.criado_em)}</small></div></li>`).join('')
          : '<li class="muted">Nenhuma ação registrada ainda.</li>'}</ul></div>
      <div class="card" id="alertas"><div class="card-cab"><div><h3>Alertas</h3><p>Itens que precisam de atenção</p></div></div>
        <div data-alertas style="max-height:420px;overflow:auto"></div></div>
    </div>

    <div class="divisor"></div>
    <span class="rotulo-secao">análise detalhada</span>
    <div class="grade g-2 mb">
      ${cardGrafico('g-desemp', 'Desempenho financeiro', 'Receitas recebidas x despesas (inclui compras de peças)', legenda([{ nome: 'Receitas' }, { nome: 'Despesas' }]))}
      ${cardGrafico('g-fat', 'Faturamento mensal', 'Valores recebidos nos últimos 12 meses')}
    </div>
    <div class="grade g-2 mb">
      ${cardGrafico('g-status', 'Ordens por status', 'Distribuição atual de todas as ordens')}
      ${cardGrafico('g-mec', 'Serviços concluídos por mecânico', 'Ordens concluídas por responsável')}
    </div>`;

  barras($('#g-fat', el), { dados: g.faturamento_mensal, formato: 'moeda', vazio: 'Nenhum pagamento registrado nos últimos 12 meses.' });
  const serFin = [{ campo: 'receitas', nome: 'Receitas' }, { campo: 'despesas', nome: 'Despesas' }];
  barras($('#g-desemp', el), { dados: g.desempenho, series: serFin, formato: 'moeda', vazio: 'Sem receitas ou despesas registradas.' });
  barrasH($('#g-status', el), { dados: g.por_status.filter((s) => s.valor > 0), vazio: 'Nenhuma ordem de serviço cadastrada.' });
  barrasH($('#g-mec', el), { dados: g.por_mecanico, vazio: 'Nenhum serviço concluído ainda.' });

  const tabelas = {
    'g-fat': () => tabelaDados(g.faturamento_mensal, [{ campo: 'valor', nome: 'Recebido' }], 'moeda'),
    'g-desemp': () => tabelaDados(g.desempenho, serFin, 'moeda'),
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
  $('[data-tabela-semanas]', el).onclick = (e) => {
    const tab = $('[data-semanas-tab]', el);
    const mostrar = tab.hidden;
    tab.hidden = !mostrar;
    $('[data-semanas]', el).hidden = mostrar;
    e.currentTarget.innerHTML = mostrar ? `${icone('grafico')} Ver gráfico` : `${icone('lista')} Ver dados`;
  };

  const alertasHtml = Object.entries(ROT_ALERTA).map(([chave, [titulo, ic, cor, fn]]) => {
    const itens = d.alertas[chave];
    if (!itens.length) return '';
    return `<div class="busca-grupo" style="padding:14px 24px 4px">${esc(titulo)} · ${itens.length}</div>` +
      itens.slice(0, 5).map((i) => { const [a, b, link] = fn(i); return `<a class="alerta-item" href="${link}"><span class="ic-alerta ${cor}">${icone(ic)}</span><div class="grow"><div>${esc(a)}</div><small>${esc(b)}</small></div>${icone('direita')}</a>`; }).join('');
  }).join('');
  $('[data-alertas]', el).innerHTML = alertasHtml || vazio({ ic: 'check', titulo: 'Nenhum alerta', texto: 'Ordens, estoque e pagamentos estão em dia.' });

  $('[data-convidar]', el).onclick = async () => {
    const { abrirConvite } = await import('./usuarios.js');
    abrirConvite();
  };
}
