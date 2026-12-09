import { api } from '../api.js';
import { barras } from '../charts.js';
import { $, abas, confirmar, erro, esc, fmt, formModal, icone, listaPaginada, toast } from '../ui.js';

export default async function financeiro({ el }) {
  el.innerHTML = `
    <div class="cabecalho"><div><h1>Financeiro</h1><p>Faturamento, recebimentos, valores a receber, despesas e lucro estimado.</p></div>
      <div class="cabecalho-acoes">
        <div class="flex"><input class="input" type="date" data-ini value="${fmt.inicioMes()}" title="Início"><span class="muted">até</span><input class="input" type="date" data-fim value="${fmt.hoje()}" title="Fim"></div>
        <button class="btn btn-primario" data-despesa>${icone('mais')} Registrar despesa</button></div></div>
    <div data-resumo></div>
    <div class="abas"><button class="aba ativa" data-aba="pagamentos">Histórico de pagamentos</button><button class="aba" data-aba="receber">Valores a receber</button>
      <button class="aba" data-aba="despesas">Despesas</button><button class="aba" data-aba="formas">Formas de pagamento</button></div>
    <div class="card" data-tela></div>`;
  const periodo = () => ({ inicio: $('[data-ini]', el).value, fim: $('[data-fim]', el).value });
  let abaAtual = 'pagamentos';

  const carregarResumo = async () => {
    const r = await api.get('/financeiro/resumo', periodo());
    const k = (rot, val, ic, cor, det = '') => `<div class="card kpi"><div class="kpi-ic ${cor}">${icone(ic)}</div><div><div class="rotulo">${rot}</div><div class="valor md">${val}</div>${det ? `<div class="detalhe">${det}</div>` : ''}</div></div>`;
    $('[data-resumo]', el).innerHTML = `
      <div class="grade g-4 mb">
        ${k('Faturamento total', fmt.moeda(r.faturamento), 'grafico', 'navy', `${r.ordens_faturadas} OS concluídas no período`)}
        ${k('Receitas recebidas', fmt.moeda(r.recebido), 'dinheiro', 'verde')}
        ${k('Valores a receber', fmt.moeda(r.a_receber), 'carteira', 'amarelo', `${r.ordens_a_receber} OS com saldo (todas as datas)`)}
        ${k('Lucro estimado', fmt.moeda(r.lucro_estimado), 'check', Number(r.lucro_estimado) >= 0 ? 'verde' : 'vermelho', 'Faturamento − custo das peças − despesas')}
      </div>
      <div class="grade g-4 mb">
        ${k('Mão de obra', fmt.moeda(r.mao_obra), 'chave', 'azul')}
        ${k('Custos com peças', fmt.moeda(r.custo_pecas), 'caixa', 'laranja', `Venda de peças: ${fmt.moeda(r.receita_pecas)}`)}
        ${k('Compras de peças', fmt.moeda(r.compras_pecas), 'entrada', 'navy')}
        ${k('Despesas', fmt.moeda(r.despesas), 'saida', 'vermelho', `Total com compras: ${fmt.moeda(r.despesas_totais)}`)}
      </div>
      <div class="grade g-2-1 mb">
        <div class="card"><div class="card-cab"><div><h3>Recebimentos por dia</h3><p>Pagamentos registrados no período</p></div></div><div class="card-corpo"><div data-g-dia></div></div></div>
        <div class="card"><div class="card-cab"><div><h3>Por forma de pagamento</h3><p>Total recebido no período</p></div></div>
          <div class="card-corpo">${r.por_forma.length ? `<div class="resumo-valores">${r.por_forma.map((f) => `<div><span>${esc(f.forma)} <span class="muted pequeno">(${f.qtd})</span></span><b>${fmt.moeda(f.total)}</b></div>`).join('')}
            <div class="total"><span>Total</span><span>${fmt.moeda(r.recebido)}</span></div></div>` : '<p class="muted">Nenhum pagamento no período.</p>'}</div></div>
      </div>`;
    barras($('[data-g-dia]', el), { dados: r.por_dia.map((x) => ({ rotulo: fmt.data(x.dia).slice(0, 5), valor: x.total })), formato: 'moeda', altura: 200, vazio: 'Nenhum recebimento no período.' });
  };

  const tela = $('[data-tela]', el);
  const telas = {
    pagamentos: () => {
      tela.innerHTML = '<div data-l></div>';
      listaPaginada({ alvo: $('[data-l]', tela), url: '/financeiro/pagamentos', filtros: periodo, colunas: [
        { titulo: 'Data', render: (p) => fmt.data(p.data_pagamento) },
        { titulo: 'OS', render: (p) => `<a href="#/ordens/${p.os_id}">${esc(p.numero)}</a>` },
        { titulo: 'Cliente', render: (p) => esc(p.cliente_nome) },
        { titulo: 'Forma', render: (p) => esc(p.forma) },
        { titulo: 'Registrado por', render: (p) => esc(p.usuario_nome || '—') },
        { titulo: 'Valor', classe: 'num', render: (p) => (p.estornado ? `<s>${fmt.moeda(p.valor)}</s> <span class="badge vermelho">Estornado</span>` : `<b>${fmt.moeda(p.valor)}</b>`) },
      ], vazio: { ic: 'carteira', titulo: 'Nenhum pagamento no período' } }).carregar(1);
    },
    receber: () => {
      tela.innerHTML = '<div data-l></div>';
      listaPaginada({ alvo: $('[data-l]', tela), url: '/financeiro/a-receber', filtros: () => ({}), colunas: [
        { titulo: 'OS', render: (o) => `<a class="forte" href="#/ordens/${o.id}">${esc(o.numero)}</a><span class="sub">${fmt.data(o.data_entrada)}</span>` },
        { titulo: 'Cliente', render: (o) => `${esc(o.cliente_nome)}<span class="sub">${esc(o.cliente_telefone)}</span>` },
        { titulo: 'Placa', render: (o) => fmt.placa(o.placa) },
        { titulo: 'Total', classe: 'num', render: (o) => fmt.moeda(o.valor_total) },
        { titulo: 'Pago', classe: 'num', render: (o) => fmt.moeda(o.valor_pago) },
        { titulo: 'Saldo', classe: 'num', render: (o) => `<b style="color:var(--vermelho)">${fmt.moeda(o.saldo)}</b>` },
      ], vazio: { ic: 'check', titulo: 'Nenhum valor a receber', texto: 'Todas as ordens estão quitadas.' } }).carregar(1);
    },
    despesas: () => {
      tela.innerHTML = '<div data-l></div>';
      const l = listaPaginada({ alvo: $('[data-l]', tela), url: '/financeiro/despesas', filtros: periodo, colunas: [
        { titulo: 'Data', render: (d) => fmt.data(d.data) },
        { titulo: 'Descrição', render: (d) => esc(d.descricao) },
        { titulo: 'Categoria', render: (d) => `<span class="badge navy sem-ponto">${esc(d.categoria)}</span>` },
        { titulo: 'Registrado por', render: (d) => esc(d.usuario_nome || '—') },
        { titulo: 'Valor', classe: 'num', render: (d) => fmt.moeda(d.valor) },
        { titulo: '', classe: 'acoes', render: (d) => `<button class="btn-icone sm perigo" data-del="${d.id}" title="Excluir">${icone('lixo')}</button>` },
      ], vazio: { ic: 'saida', titulo: 'Nenhuma despesa no período', texto: 'Registre aluguel, contas, ferramentas e outras despesas operacionais.' } });
      l.carregar(1);
      tela.onclick = async (e) => {
        const b = e.target.closest('[data-del]');
        if (!b || !await confirmar({ titulo: 'Excluir despesa', mensagem: 'A exclusão ficará registrada na auditoria.', botao: 'Excluir', perigo: true })) return;
        try { toast((await api.del(`/financeiro/despesas/${b.dataset.del}`)).message); l.recarregar(); carregarResumo(); } catch (err) { erro(err); }
      };
    },
    formas: async () => {
      const formas = await api.get('/financeiro/formas', { todas: true });
      tela.onclick = null;
      tela.innerHTML = `<div class="card-cab"><div><h3>Formas de pagamento</h3><p>Configure os meios aceitos pela oficina.</p></div>
        <button class="btn btn-secundario btn-sm" data-nova-forma>${icone('mais')} Nova forma</button></div>
        <ul class="lista-simples">${formas.map((f) => `<li><div class="grow"><b>${esc(f.nome)}</b></div>${f.ativo ? '<span class="badge verde">Ativa</span>' : '<span class="badge cinza">Inativa</span>'}
          <button class="btn btn-fantasma btn-sm" data-alternar="${f.id}">${f.ativo ? 'Desativar' : 'Ativar'}</button></li>`).join('')}</ul>`;
      $('[data-nova-forma]', tela).onclick = () => formModal({ titulo: 'Nova forma de pagamento', campos: [{ nome: 'nome', rotulo: 'Nome', obrigatorio: true, placeholder: 'Ex.: Boleto, Vale' }],
        enviar: async (d) => { const r = await api.post('/financeiro/formas', { ...d, ativo: true }); telas.formas(); return r; } });
      tela.querySelectorAll('[data-alternar]').forEach((b) => b.addEventListener('click', async () => {
        const f = formas.find((x) => String(x.id) === b.dataset.alternar);
        try { toast((await api.put(`/financeiro/formas/${f.id}`, { nome: f.nome, ativo: !f.ativo })).message); telas.formas(); } catch (err) { erro(err); }
      }));
    },
  };
  abas(el, (a) => { abaAtual = a; tela.onclick = null; telas[a](); });
  const atualizar = () => { carregarResumo().catch(erro); telas[abaAtual](); };
  $('[data-ini]', el).onchange = atualizar;
  $('[data-fim]', el).onchange = atualizar;
  $('[data-despesa]', el).onclick = () => formModal({
    titulo: 'Registrar despesa',
    campos: [{ nome: 'descricao', rotulo: 'Descrição', obrigatorio: true },
      { nome: 'categoria', rotulo: 'Categoria', tipo: 'select', obrigatorio: true, col: 6, opcoes: ['Aluguel', 'Contas', 'Salários', 'Equipamentos', 'Impostos', 'Marketing', 'Serviços terceirizados', 'Outros'] },
      { nome: 'valor', rotulo: 'Valor', tipo: 'moeda', obrigatorio: true, col: 6 }, { nome: 'data', rotulo: 'Data', tipo: 'date', obrigatorio: true, col: 6, padrao: fmt.hoje() }],
    enviar: async (d) => { const r = await api.post('/financeiro/despesas', d); atualizar(); return r; },
  });
  await carregarResumo();
  telas.pagamentos();
}
