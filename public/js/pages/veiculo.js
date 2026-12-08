import { api } from '../api.js';
import { $, abas, badgeAtivo, badgeDemo, badgeStatus, confirmar, erro, esc, fmt, icone, tabela, toast } from '../ui.js';
import { formVeiculo } from './_formularios.js';

export default async function veiculo({ el, params, ir }) {
  const id = params[0];
  const recarregar = () => veiculo({ el, params, ir });
  const d = await api.get(`/veiculos/${id}`);
  const v = d.veiculo;
  el.innerHTML = `
    <div class="cabecalho"><div><div class="trilha"><a href="#/veiculos">Veículos</a> ${icone('direita')} <span>${esc(v.placa)}</span></div>
      <h1>${esc(v.marca)} ${esc(v.modelo)} ${fmt.placa(v.placa)}${badgeDemo(v.demo)}</h1>
      <p>Proprietário: <a href="#/clientes/${v.cliente_id}">${esc(v.cliente_nome)}</a> · ${badgeAtivo(v.ativo)}</p></div>
      <div class="cabecalho-acoes">
        ${v.ativo ? `<a class="btn btn-primario" href="#/ordens/nova?veiculo=${v.id}">${icone('mais')} Nova OS</a>` : ''}
        <button class="btn btn-secundario" data-editar>${icone('editar')} Editar</button>
        <button class="btn btn-secundario" data-situacao>${icone(v.ativo ? 'bloqueio' : 'check')} ${v.ativo ? 'Inativar' : 'Reativar'}</button>
        ${!d.ordens.length ? `<button class="btn-icone perigo" data-excluir title="Excluir veículo">${icone('lixo')}</button>` : ''}
      </div></div>
    <div class="grade g-4 mb">
      <div class="card kpi"><div class="kpi-ic navy">${icone('velocimetro')}</div><div><div class="rotulo">Quilometragem</div><div class="valor">${fmt.numero(v.quilometragem)} km</div></div></div>
      <div class="card kpi"><div class="kpi-ic azul">${icone('os')}</div><div><div class="rotulo">Ordens de serviço</div><div class="valor">${d.ordens.length}</div></div></div>
      <div class="card kpi"><div class="kpi-ic laranja">${icone('caixa')}</div><div><div class="rotulo">Peças utilizadas</div><div class="valor">${d.pecas.reduce((s, p) => s + p.quantidade, 0)}</div></div></div>
      <div class="card kpi"><div class="kpi-ic verde">${icone('dinheiro')}</div><div><div class="rotulo">Total investido</div><div class="valor md">${fmt.moeda(d.total_gasto)}</div></div></div>
    </div>
    <div class="grade g-1-2">
      <div class="card"><div class="card-cab"><h3>Ficha do veículo</h3></div><div class="card-corpo"><div class="dl" style="grid-template-columns:1fr 1fr">
        <div><span>Placa</span><strong>${esc(v.placa)}</strong></div><div><span>Cor</span><strong>${esc(v.cor || '—')}</strong></div>
        <div><span>Ano fabricação</span><strong>${esc(v.ano_fabricacao || '—')}</strong></div><div><span>Ano modelo</span><strong>${esc(v.ano_modelo || '—')}</strong></div>
        <div><span>Combustível</span><strong>${esc(v.combustivel || '—')}</strong></div><div><span>Chassi</span><strong>${esc(v.chassi || '—')}</strong></div>
        <div><span>Cadastro</span><strong>${fmt.data(v.criado_em)}</strong></div><div><span>Telefone do dono</span><strong>${esc(v.cliente_telefone)}</strong></div>
        ${v.observacoes ? `<div style="grid-column:span 2"><span>Observações</span><strong class="texto-pre">${esc(v.observacoes)}</strong></div>` : ''}
      </div></div></div>
      <div class="card"><div class="card-corpo" style="padding-bottom:0"><div class="abas">
        <button class="aba ativa" data-aba="historico">Histórico completo</button>
        <button class="aba" data-aba="servicos">Serviços <span class="badge cinza sem-ponto">${d.servicos.length}</span></button>
        <button class="aba" data-aba="pecas">Peças <span class="badge cinza sem-ponto">${d.pecas.length}</span></button>
      </div></div><div data-conteudo></div></div>
    </div>`;
  const telas = {
    historico: () => (d.ordens.length ? `<ul class="linha-tempo">${d.ordens.map((o) => `<li class="status">
      <div class="quando">${fmt.data(o.data_entrada)} · <a href="#/ordens/${o.id}">${esc(o.numero)}</a> · ${fmt.numero(o.km_entrada)} km</div>
      <div><b>Problema relatado:</b> ${esc(o.problema_relatado)}</div>
      ${o.diagnostico ? `<div><b>Diagnóstico:</b> ${esc(o.diagnostico)}</div>` : ''}
      <div class="pequeno muted" style="margin-top:4px">${badgeStatus(o.status)} · ${fmt.moeda(o.valor_total)}${o.mecanico_nome ? ' · ' + esc(o.mecanico_nome) : ''}</div></li>`).join('')}</ul>`
      : tabela({ linhas: [], colunas: [], vazio: { ic: 'historico', titulo: 'Nenhuma manutenção registrada', texto: 'Abra uma ordem de serviço para iniciar o histórico.' } })),
    servicos: () => tabela({ linhas: d.servicos, colunas: [
      { titulo: 'Data', render: (s) => fmt.data(s.data_entrada) }, { titulo: 'OS', render: (s) => `<a href="#/ordens/${s.os_id}">${esc(s.numero)}</a>` },
      { titulo: 'Serviço', render: (s) => esc(s.descricao) }, { titulo: 'Horas', classe: 'num', render: (s) => fmt.numero(s.horas) },
      { titulo: 'Valor', classe: 'num', render: (s) => fmt.moeda(s.valor) }], vazio: { ic: 'chave', titulo: 'Nenhum serviço registrado' } }),
    pecas: () => tabela({ linhas: d.pecas, colunas: [
      { titulo: 'Data', render: (p) => fmt.data(p.data_entrada) }, { titulo: 'OS', render: (p) => `<a href="#/ordens/${p.os_id}">${esc(p.numero)}</a>` },
      { titulo: 'Peça', render: (p) => `${esc(p.nome)}<span class="sub">${esc(p.sku)}</span>` }, { titulo: 'Qtd.', classe: 'num', render: (p) => p.quantidade },
      { titulo: 'Total', classe: 'num', render: (p) => fmt.moeda(p.total) }], vazio: { ic: 'caixa', titulo: 'Nenhuma peça utilizada' } }),
  };
  const mostrar = (a) => { $('[data-conteudo]', el).innerHTML = telas[a](); };
  abas(el, mostrar);
  mostrar('historico');
  $('[data-editar]', el).onclick = () => formVeiculo(v, recarregar);
  $('[data-situacao]', el).onclick = async () => {
    if (v.ativo && !await confirmar({ titulo: 'Inativar veículo', mensagem: 'O veículo não poderá receber novas OS. O histórico será mantido.', botao: 'Inativar' })) return;
    try { toast((await api.post(`/veiculos/${id}/situacao`, {}, { ativo: !v.ativo })).message); recarregar(); } catch (e) { erro(e); }
  };
  $('[data-excluir]', el)?.addEventListener('click', async () => {
    if (!await confirmar({ titulo: 'Excluir veículo', perigo: true, botao: 'Excluir', mensagem: `Excluir o veículo ${v.placa}? Esta ação não pode ser desfeita.` })) return;
    try { toast((await api.del(`/veiculos/${id}`)).message); ir('#/veiculos'); } catch (e) { erro(e); }
  });
}
