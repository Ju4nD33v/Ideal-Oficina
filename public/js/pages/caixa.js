// Caixa do dia e comissão. O mecânico vê o caixa (se tiver a permissão) e só a própria comissão;
// o administrador vê o caixa e a comissão de todos.
import { api } from '../api.js';
import { pode } from '../app.js';
import { $, esc, fmt, icone, tabela, vazio } from '../ui.js';

export default async function caixa({ el, usuario }) {
  const admin = usuario.perfil === 'admin';
  const verCaixa = pode('caixa_dia');
  const verComissao = admin || pode('comissao_propria');
  el.innerHTML = `
    <div class="cabecalho entrada"><div><span class="rotulo-secao">financeiro do dia</span><h1>Caixa <em>do dia</em></h1>
      <p>Recebimentos do dia por forma de pagamento${verComissao ? ' e a comissão sobre a mão de obra' : ''}.</p></div>
      ${verCaixa ? `<div class="cabecalho-acoes"><input class="input" type="date" data-dia value="${fmt.hoje()}" aria-label="Dia do caixa" style="border-radius:999px"></div>` : ''}</div>
    ${verCaixa ? '<div data-caixa></div>' : ''}
    ${verComissao ? `<div class="divisor"></div>
      <div class="flex-entre wrap mb"><div><span class="rotulo-secao">comissão</span><h2 style="font-weight:300;font-size:24px">${admin ? 'Comissão da equipe' : 'Minha comissão'}</h2></div>
        <div class="flex wrap"><input class="input" type="date" data-ini value="${fmt.inicioMes()}" aria-label="De" style="width:160px;border-radius:999px">
          <input class="input" type="date" data-fim value="${fmt.hoje()}" aria-label="Até" style="width:160px;border-radius:999px"></div></div>
      <div data-comissao></div>` : ''}`;

  const carregarCaixa = async () => {
    const d = await api.get('/financeiro/caixa', { data: $('[data-dia]', el).value });
    $('[data-caixa]', el).innerHTML = `
      <div class="grade g-4 mb">
        <div class="card kpi"><div><div class="rotulo">Recebido no dia</div><div class="valor">${fmt.moeda(d.total)}</div><div class="detalhe">${d.quantidade} pagamento(s)</div></div></div>
        ${d.por_forma.slice(0, 3).map((f) => `<div class="card kpi"><div><div class="rotulo">${esc(f.forma)}</div><div class="valor md">${fmt.moeda(f.total)}</div></div></div>`).join('')}
      </div>
      <div class="grade g-2-1 mb">
        <div class="card"><div class="card-cab"><div><h3>Pagamentos do dia</h3><p>${fmt.data(d.data)}</p></div></div>
          ${tabela({ linhas: d.pagamentos, vazio: { ic: 'dinheiro', titulo: 'Nenhum pagamento neste dia', texto: 'Os pagamentos são registrados na própria OS.' }, colunas: [
            { titulo: 'Hora', render: (p) => `<span class="mono">${fmt.hora(p.criado_em)}</span>` },
            { titulo: 'OS', render: (p) => `<a href="#/ordens/${p.os_id}">${esc(p.numero)}</a><span class="sub">${esc(p.placa)}</span>` },
            { titulo: 'Cliente', render: (p) => esc(p.cliente_nome) },
            { titulo: 'Forma', render: (p) => esc(p.forma) },
            { titulo: 'Valor', classe: 'num', render: (p) => (p.estornado ? `<s class="muted">${fmt.moeda(p.valor)}</s> <span class="badge vermelho">estornado</span>` : fmt.moeda(p.valor)) },
          ] })}</div>
        <div class="card"><div class="card-cab"><div><h3>A receber no balcão</h3><p>Carros prontos com saldo em aberto</p></div></div>
          ${d.a_receber_no_balcao.filter((o) => Number(o.saldo) > 0).length ? `<ul class="lista-simples">${d.a_receber_no_balcao.filter((o) => Number(o.saldo) > 0).map((o) => `
            <li><div class="grow"><a href="#/ordens/${o.id}">${esc(o.numero)}</a> · ${fmt.placa(o.placa)}<small>${esc(o.modelo)} · ${esc(o.cliente_nome)}</small></div>
              <span class="mono ouro">${fmt.moeda(o.saldo)}</span></li>`).join('')}</ul>`
            : vazio({ ic: 'check', titulo: 'Nada a receber', texto: 'Todos os carros prontos estão pagos.' })}</div>
      </div>`;
  };

  const linhaComissao = (c) => `<div class="card mb"><div class="card-cab"><div><h3>${esc(c.mecanico)}</h3>
      <p>${fmt.data(c.inicio)} a ${fmt.data(c.fim)} · ${String(Number(c.percentual)).replace('.', ',')}% sobre a mão de obra</p></div>
      <div class="flex wrap" style="gap:24px"><div><span class="rotulo-secao" style="margin:0">base</span><span class="mono">${fmt.moeda(c.base)}</span></div>
        <div><span class="rotulo-secao" style="margin:0">horas</span><span class="mono">${String(Number(c.horas)).replace('.', ',')} h</span></div>
        <div><span class="rotulo-secao" style="margin:0">comissão</span><span class="mono ouro" style="font-size:20px">${fmt.moeda(c.comissao)}</span></div></div></div>
    ${c.servicos.length ? tabela({ linhas: c.servicos, colunas: [
      { titulo: 'Concluída em', render: (s) => fmt.data(s.data_conclusao) },
      { titulo: 'OS', render: (s) => `<a href="#/ordens/${s.os_id}">${esc(s.numero)}</a> <span class="muted">${esc(s.placa)}</span>` },
      { titulo: 'Serviço', render: (s) => esc(s.descricao) },
      { titulo: 'Horas', classe: 'num', render: (s) => String(Number(s.horas)).replace('.', ',') },
      { titulo: 'Mão de obra', classe: 'num', render: (s) => fmt.moeda(s.valor) },
    ] }) : '<p class="muted pequeno" style="padding:0 24px 20px">Nenhum serviço concluído no período.</p>'}</div>`;

  const carregarComissao = async () => {
    const alvo = $('[data-comissao]', el);
    try {
      const r = await api.get('/financeiro/comissao', { inicio: $('[data-ini]', el).value, fim: $('[data-fim]', el).value });
      const lista = Array.isArray(r) ? r : [r];
      alvo.innerHTML = lista.length ? lista.map(linhaComissao).join('') : vazio({ ic: 'chave', titulo: 'Nenhum mecânico ativo' });
    } catch (e) { alvo.innerHTML = vazio({ ic: 'alerta', titulo: 'Não foi possível calcular a comissão', texto: e.message }); }
  };

  if (verCaixa) { $('[data-dia]', el).addEventListener('change', carregarCaixa); await carregarCaixa(); }
  if (verComissao) {
    $('[data-ini]', el).addEventListener('change', carregarComissao);
    $('[data-fim]', el).addEventListener('change', carregarComissao);
    await carregarComissao();
  }
  if (!verCaixa && !verComissao) el.innerHTML = vazio({ ic: 'cadeado', titulo: 'Sem acesso', texto: 'Peça ao administrador a permissão de caixa ou de comissão.' });
  void icone;
}
