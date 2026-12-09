import { api } from '../api.js';
import { estado, pode } from '../app.js';
import { $, abas, badgeAtivo, badgeDemo, badgeStatus, confirmar, erro, esc, fmt, formModal, icone, tabela, toast } from '../ui.js';
import { mostrarLink } from './usuarios.js';
import { formCliente, formVeiculo } from './_formularios.js';

export default async function cliente({ el, params, ir }) {
  const id = params[0];
  const recarregar = () => cliente({ el, params, ir });
  const d = await api.get(`/clientes/${id}`);
  const c = d.cliente;
  const r = d.resumo;
  const historicoManut = d.ordens.filter((o) => o.diagnostico || o.status !== 'cancelado');

  el.innerHTML = `
    <div class="cabecalho"><div><div class="trilha"><a href="#/clientes">Clientes</a> ${icone('direita')} <span>#${c.id}</span></div>
      <h1>${esc(c.nome)}${badgeDemo(c.demo)}</h1><p>Cliente desde ${fmt.data(c.criado_em)} · ${badgeAtivo(c.ativo)}${c.anonimizado ? ' <span class="badge cinza">Anonimizado (LGPD)</span>' : ''}</p></div>
      <div class="cabecalho-acoes">
        ${c.ativo ? `<a class="btn btn-primario" href="#/ordens/nova?cliente=${c.id}">${icone('mais')} Nova OS</a>` : ''}
        ${!c.anonimizado ? `<button class="btn btn-secundario" data-editar>${icone('editar')} Editar</button>` : ''}
        ${c.ativo ? `<button class="btn btn-secundario" data-inativar>${icone('bloqueio')} Inativar</button>`
          : `<button class="btn btn-secundario" data-reativar>${icone('check')} Reativar</button>${!c.anonimizado ? `<button class="btn btn-secundario" data-anonimizar>${icone('escudo')} Anonimizar (LGPD)</button>` : ''}`}
        ${!d.ordens.length ? `<button class="btn btn-icone perigo" data-excluir title="Excluir cliente">${icone('lixo')}</button>` : ''}
      </div></div>
    <div class="grade g-4 mb">
      <div class="card kpi"><div class="kpi-ic navy">${icone('os')}</div><div><div class="rotulo">Ordens de serviço</div><div class="valor">${r.qtd_ordens}</div></div></div>
      <div class="card kpi"><div class="kpi-ic azul">${icone('grafico')}</div><div><div class="rotulo">Valor total gasto</div><div class="valor md">${fmt.moeda(r.total_gasto)}</div></div></div>
      <div class="card kpi"><div class="kpi-ic verde">${icone('dinheiro')}</div><div><div class="rotulo">Total pago</div><div class="valor md">${fmt.moeda(r.total_pago)}</div></div></div>
      <div class="card kpi"><div class="kpi-ic ${Number(r.total_pendente) > 0 ? 'vermelho' : 'verde'}">${icone('carteira')}</div><div><div class="rotulo">Pendente</div><div class="valor md">${fmt.moeda(r.total_pendente)}</div></div></div>
    </div>
    <div class="grade g-1-2">
      <div class="card"><div class="card-cab"><h3>Dados pessoais</h3></div><div class="card-corpo"><div class="dl" style="grid-template-columns:1fr">
        <div><span>Telefone</span><strong>${esc(c.telefone)}</strong></div>
        <div><span>E-mail</span><strong>${esc(c.email || '—')}</strong></div>
        <div><span>CPF/CNPJ</span><strong>${esc(c.cpf_cnpj || '—')}</strong></div>
        <div><span>Endereço</span><strong>${esc(c.endereco || '—')}</strong></div>
        ${c.observacoes ? `<div><span>Observações</span><strong class="texto-pre">${esc(c.observacoes)}</strong></div>` : ''}
      </div></div>
      <div class="card-corpo" style="border-top:1px solid var(--borda)">
        <div class="flex-entre" style="margin-bottom:8px"><span class="rotulo-secao">Portal do cliente</span>
          ${d.acesso_portal ? (d.acesso_portal.ativo ? '<span class="badge verde">Com acesso</span>' : '<span class="badge cinza">Acesso suspenso</span>') : '<span class="badge cinza">Sem acesso</span>'}</div>
        ${d.acesso_portal ? `<p class="pequeno muted" style="margin:0 0 12px">Entra com <b>${esc(d.acesso_portal.email)}</b> · último acesso ${d.acesso_portal.ultimo_login ? fmt.dataHora(d.acesso_portal.ultimo_login) : 'ainda não entrou'}</p>`
          : '<p class="pequeno muted" style="margin:0 0 12px">Com o acesso, o cliente acompanha o serviço pelo celular, vê as fotos da inspeção e aprova o orçamento item por item.</p>'}
        <div class="flex wrap">
          ${c.ativo && !c.anonimizado && pode('os_editar') ? `<button class="btn btn-contorno btn-sm" data-dar-acesso>${icone('convite')} ${d.acesso_portal ? 'Reenviar convite' : 'Dar acesso ao portal'}</button>` : ''}
          ${d.acesso_portal?.ativo && estado.usuario?.perfil === 'admin' ? `<button class="btn btn-fantasma btn-sm" data-revogar-acesso>${icone('bloqueio')} Revogar acesso</button>` : ''}
        </div></div></div>
      <div class="card"><div class="card-corpo" style="padding-bottom:0">
        <div class="abas">
          <button class="aba ativa" data-aba="veiculos">Veículos <span class="badge cinza sem-ponto">${d.veiculos.length}</span></button>
          <button class="aba" data-aba="ordens">Ordens de serviço <span class="badge cinza sem-ponto">${d.ordens.length}</span></button>
          <button class="aba" data-aba="manutencoes">Histórico de manutenções</button>
          <button class="aba" data-aba="pagamentos">Pagamentos <span class="badge cinza sem-ponto">${d.pagamentos.length}</span></button>
        </div></div>
        <div data-conteudo></div></div>
    </div>`;

  const telas = {
    veiculos: () => `<div class="flex-entre" style="padding:0 20px 12px"><span class="muted pequeno">Um cliente pode possuir vários veículos.</span>
      ${c.ativo ? `<button class="btn btn-secundario btn-sm" data-novo-veiculo>${icone('mais')} Adicionar veículo</button>` : ''}</div>` +
      tabela({ linhas: d.veiculos, colunas: [
        { titulo: 'Placa', render: (v) => fmt.placa(v.placa) },
        { titulo: 'Veículo', render: (v) => `<span class="forte">${esc(v.marca)} ${esc(v.modelo)}</span><span class="sub">${esc(v.ano_fabricacao || '')}${v.ano_modelo ? '/' + v.ano_modelo : ''} · ${esc(v.cor || '')}</span>` },
        { titulo: 'KM', classe: 'num', render: (v) => fmt.numero(v.quilometragem) },
        { titulo: 'OS', classe: 'num', render: (v) => v.qtd_ordens },
        { titulo: '', classe: 'acoes', render: (v) => `<a class="btn btn-secundario btn-sm" href="#/veiculos/${v.id}">Histórico</a>` },
      ], vazio: { ic: 'carro', titulo: 'Nenhum veículo vinculado', texto: 'Adicione o veículo do cliente para abrir ordens de serviço.' } }),
    ordens: () => tabela({ linhas: d.ordens, colunas: [
      { titulo: 'OS', render: (o) => `<a class="forte" href="#/ordens/${o.id}">${esc(o.numero)}</a>` },
      { titulo: 'Entrada', render: (o) => fmt.data(o.data_entrada) },
      { titulo: 'Veículo', render: (o) => `${fmt.placa(o.placa)} <span class="sub">${esc(o.modelo)}</span>` },
      { titulo: 'Status', render: (o) => badgeStatus(o.status) },
      { titulo: 'Total', classe: 'num', render: (o) => fmt.moeda(o.valor_total) },
      { titulo: 'Saldo', classe: 'num', render: (o) => (o.status === 'cancelado' ? '—' : fmt.moeda(o.valor_total - o.valor_pago)) },
    ], vazio: { ic: 'os', titulo: 'Nenhuma ordem de serviço', texto: 'As ordens abertas para este cliente aparecerão aqui.' } }),
    manutencoes: () => (historicoManut.length ? `<ul class="linha-tempo">${historicoManut.map((o) => `<li class="status">
      <div class="quando">${fmt.data(o.data_entrada)} · <a href="#/ordens/${o.id}">${esc(o.numero)}</a> · ${esc(o.placa)} ${esc(o.modelo)}</div>
      <div><b>Problema:</b> ${esc(o.problema_relatado)}</div>${o.diagnostico ? `<div><b>Diagnóstico:</b> ${esc(o.diagnostico)}</div>` : ''}
      <div class="muted pequeno">${badgeStatus(o.status)} · ${fmt.moeda(o.valor_total)}${o.mecanico_nome ? ' · ' + esc(o.mecanico_nome) : ''}</div></li>`).join('')}</ul>`
      : tabela({ linhas: [], colunas: [], vazio: { ic: 'historico', titulo: 'Sem histórico de manutenções' } })),
    pagamentos: () => tabela({ linhas: d.pagamentos, colunas: [
      { titulo: 'Data', render: (p) => fmt.data(p.data_pagamento) },
      { titulo: 'OS', render: (p) => `<a href="#/ordens/${p.os_id}">${esc(p.numero)}</a>` },
      { titulo: 'Forma', render: (p) => esc(p.forma) },
      { titulo: 'Valor', classe: 'num', render: (p) => (p.estornado ? `<s>${fmt.moeda(p.valor)}</s> <span class="badge vermelho">Estornado</span>` : fmt.moeda(p.valor)) },
    ], vazio: { ic: 'carteira', titulo: 'Nenhum pagamento registrado' } }) +
      (Number(r.total_pendente) > 0 ? `<div class="alerta aviso" style="margin:12px 20px">${icone('alerta')}<div>Saldo pendente de <b>${fmt.moeda(r.total_pendente)}</b> em ordens deste cliente.</div></div>` : ''),
  };
  const mostrar = (aba) => {
    $('[data-conteudo]', el).innerHTML = telas[aba]();
    $('[data-novo-veiculo]', el)?.addEventListener('click', () => formVeiculo(null, recarregar, c));
  };
  abas(el, mostrar);
  mostrar('veiculos');

  $('[data-editar]', el)?.addEventListener('click', () => formCliente(c, recarregar));
  $('[data-dar-acesso]', el)?.addEventListener('click', () => formModal({
    titulo: d.acesso_portal ? 'Reenviar convite do portal' : 'Dar acesso ao portal do cliente',
    subtitulo: 'O cliente recebe um link para criar a própria senha (válido por 7 dias).',
    campos: [{ nome: 'email', rotulo: 'E-mail de acesso do cliente', tipo: 'email', obrigatorio: true }],
    valores: { email: d.acesso_portal?.email || c.email || '' }, botao: 'Gerar convite',
    enviar: async (dados) => {
      const r = await api.post(`/clientes/${id}/acesso`, dados);
      recarregar();
      mostrarLink('Convite para o portal', r);
      return r;
    },
  }));
  $('[data-revogar-acesso]', el)?.addEventListener('click', async () => {
    if (!await confirmar({ titulo: 'Revogar acesso ao portal', perigo: true, botao: 'Revogar',
      mensagem: `${c.nome} não conseguirá mais entrar no portal. O histórico de serviços continua salvo.` })) return;
    try { toast((await api.del(`/clientes/${id}/acesso`)).message); recarregar(); } catch (e) { erro(e); }
  });
  const situacao = async (ativo) => {
    if (!ativo && !await confirmar({ titulo: 'Inativar cliente', mensagem: 'O cliente não poderá receber novas ordens de serviço. O histórico será preservado.', botao: 'Inativar' })) return;
    try { toast((await api.post(`/clientes/${id}/situacao`, {}, { ativo })).message); recarregar(); } catch (e) { erro(e); }
  };
  $('[data-inativar]', el)?.addEventListener('click', () => situacao(false));
  $('[data-reativar]', el)?.addEventListener('click', () => situacao(true));
  $('[data-anonimizar]', el)?.addEventListener('click', async () => {
    if (!await confirmar({ titulo: 'Anonimizar dados pessoais', perigo: true, botao: 'Anonimizar',
      mensagem: 'Nome, telefone, e-mail, documento e endereço serão apagados de forma definitiva (direito de eliminação da LGPD). O histórico de serviços e valores será mantido.' })) return;
    try { toast((await api.post(`/clientes/${id}/anonimizar`)).message); recarregar(); } catch (e) { erro(e); }
  });
  $('[data-excluir]', el)?.addEventListener('click', async () => {
    if (!await confirmar({ titulo: 'Excluir cliente', perigo: true, botao: 'Excluir definitivamente',
      mensagem: `Excluir ${c.nome} e os veículos vinculados? Esta ação não pode ser desfeita.` })) return;
    try { toast((await api.del(`/clientes/${id}`)).message); ir('#/clientes'); } catch (e) { erro(e); }
  });
}
