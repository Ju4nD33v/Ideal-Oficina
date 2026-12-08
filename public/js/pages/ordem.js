import { api, baixarArquivo } from '../api.js';
import { atualizarNotificacoes } from '../app.js';
import {
  $, $$, abas, badgeDemo, badgeStatus, comCarregamento, confirmar, erro, esc, fmt, formModal, icone,
  ORDEM_STATUS, STATUS_NOME, tabela, toast, vazio,
} from '../ui.js';

const STATUS_MECANICO = ['em_diagnostico', 'aguardando_pecas', 'aguardando_execucao', 'em_execucao', 'em_revisao', 'concluido'];
const ORC_BADGE = { pendente: 'amarelo', aprovado: 'verde', recusado: 'vermelho', substituido: 'cinza' };
const ORC_NOME = { pendente: 'Aguardando decisão', aprovado: 'Aprovado', recusado: 'Recusado', substituido: 'Substituído', nao_gerado: 'Não gerado' };

export default async function ordem({ el, params, usuario, ir }) {
  const id = params[0];
  const admin = usuario.perfil === 'admin';
  let abaAtual = sessionStorage.getItem(`io_aba_os_${id}`) || 'geral';
  const recarregar = () => ordem({ el, params, usuario, ir }).then(() => atualizarNotificacoes());
  const d = await api.get(`/ordens/${id}`);
  const o = d.ordem;
  const finalizada = ['entregue', 'cancelado'].includes(o.status);
  const editavel = d.pode_editar && !finalizada;
  const saldo = Number(o.saldo);
  const idxStatus = ORDEM_STATUS.indexOf(o.status);
  const etapas = ORDEM_STATUS.filter((s) => s !== 'cancelado');

  el.innerHTML = `
    <div class="cabecalho"><div>
      <div class="trilha"><a href="#/ordens">Ordens de serviço</a> ${icone('direita')} <span>${esc(o.numero)}</span></div>
      <h1>${esc(o.numero)} ${badgeStatus(o.status)}${badgeDemo(o.demo)}</h1>
      <p>${fmt.placa(o.placa)} ${esc(o.marca)} ${esc(o.modelo)} · ${admin ? `<a href="#/clientes/${o.cliente_id}">${esc(o.cliente_nome)}</a>` : esc(o.cliente_nome)}
        · Entrada ${fmt.dataHora(o.data_entrada)}</p></div>
      <div class="cabecalho-acoes">
        ${editavel ? `<button class="btn btn-primario" data-status>${icone('atualizar')} Atualizar andamento</button>` : ''}
        ${admin && !finalizada ? `<button class="btn btn-secundario" data-atribuir>${icone('usuario')} ${o.mecanico_id ? 'Trocar mecânico' : 'Atribuir mecânico'}</button>` : ''}
        <button class="btn btn-secundario" data-pdf>${icone('arquivo')} PDF da OS</button>
        ${admin && !finalizada ? `<button class="btn btn-secundario" data-cancelar title="Cancelar OS">${icone('bloqueio')} Cancelar</button>` : ''}
      </div></div>
    <div class="etapas" title="Andamento">${etapas.map((s, i) => `<div class="${o.status === 'cancelado' ? 'cancelado' : i <= idxStatus ? 'feito' : ''}" title="${STATUS_NOME[s]}"></div>`).join('')}</div>
    ${o.status === 'cancelado' ? `<div class="alerta erro">${icone('bloqueio')}<div><b>OS cancelada.</b> Motivo: ${esc(o.motivo_cancelamento || '—')}</div></div>` : ''}
    ${o.requer_aprovacao && o.orcamento_status !== 'aprovado' && !finalizada ? `<div class="alerta aviso">${icone('alerta')}<div>Os serviços desta OS dependem da <b>aprovação do orçamento</b> pelo cliente.
      Situação do orçamento: <b>${ORC_NOME[o.orcamento_status] || o.orcamento_status}</b>.</div></div>` : ''}
    ${!o.mecanico_id && !finalizada ? `<div class="alerta info">${icone('info')}<div>Esta OS ainda não tem mecânico responsável${!admin ? '. Assuma o serviço em "Serviços disponíveis".' : ' e está visível para a equipe em "Serviços disponíveis".'}</div></div>` : ''}
    <div class="grade g-2-1">
      <div class="card"><div class="card-corpo" style="padding-bottom:0"><div class="abas">
        <button class="aba" data-aba="geral">Informações gerais</button>
        <button class="aba" data-aba="diagnostico">Diagnóstico</button>
        <button class="aba" data-aba="servicos">Serviços <span class="badge cinza sem-ponto">${d.servicos.length}</span></button>
        <button class="aba" data-aba="pecas">Peças <span class="badge cinza sem-ponto">${d.pecas.length}</span></button>
        ${admin ? `<button class="aba" data-aba="orcamento">Orçamento <span class="badge ${ORC_BADGE[o.orcamento_status] || 'cinza'} sem-ponto">${d.orcamentos.length}</span></button>
        <button class="aba" data-aba="valores">Valores e pagamentos</button>` : ''}
        <button class="aba" data-aba="historico">Histórico</button>
      </div></div><div data-conteudo style="padding-bottom:8px"></div></div>
      <div class="grade" style="align-content:start">
        <div class="card"><div class="card-cab"><h3>Valores</h3>${admin && !finalizada ? `<button class="btn btn-fantasma btn-sm" data-ir-valores>${icone('carteira')} Pagamentos</button>` : ''}</div>
          <div class="card-corpo"><div class="resumo-valores">
            <div><span>Mão de obra</span><span>${fmt.moeda(o.valor_mao_obra)}</span></div>
            <div><span>Peças</span><span>${fmt.moeda(o.valor_pecas)}</span></div>
            <div><span>Outros serviços</span><span>${fmt.moeda(o.valor_outros)}</span></div>
            <div><span>Descontos</span><span>− ${fmt.moeda(o.desconto)}</span></div>
            <div class="total"><span>Total</span><span>${fmt.moeda(o.valor_total)}</span></div>
            ${admin ? `<div><span>Pago</span><span>${fmt.moeda(o.valor_pago)}</span></div>
            <div><span>Saldo</span><span class="${saldo > 0 ? 'saldo' : 'quitado'}">${saldo > 0 ? fmt.moeda(saldo) : 'Quitado'}</span></div>
            ${Number(o.valor_total) > 0 ? `<div class="progresso" title="Percentual pago"><div style="width:${Math.min(100, (o.valor_pago / o.valor_total) * 100)}%"></div></div>` : ''}` : ''}
          </div></div></div>
        <div class="card"><div class="card-cab"><h3>Atendimento</h3></div><div class="card-corpo"><div class="dl" style="grid-template-columns:1fr 1fr">
          <div><span>Mecânico</span><strong>${esc(o.mecanico_nome || 'Não atribuído')}</strong></div>
          <div><span>Previsão</span><strong>${fmt.data(o.previsao_entrega)}</strong></div>
          <div><span>KM de entrada</span><strong>${fmt.numero(o.km_entrada)}</strong></div>
          <div><span>Orçamento</span><strong>${ORC_NOME[o.orcamento_status] || '—'}</strong></div>
          ${o.data_conclusao ? `<div><span>Conclusão</span><strong>${fmt.data(o.data_conclusao)}</strong></div>` : ''}
          ${o.data_entrega ? `<div><span>Entrega</span><strong>${fmt.data(o.data_entrega)}</strong></div>` : ''}
        </div></div></div>
      </div>
    </div>`;

  // ------------------------------------------------------------ abas
  const conteudo = $('[data-conteudo]', el);
  const telas = {
    geral: () => {
      conteudo.innerHTML = `<div class="card-corpo">
        <div class="flex-entre" style="margin-bottom:14px"><h3 style="font-size:15px">Dados do atendimento</h3>
          ${admin && !finalizada ? `<button class="btn btn-secundario btn-sm" data-editar>${icone('editar')} Editar</button>` : ''}</div>
        <div class="dl">
          <div><span>Número da OS</span><strong>${esc(o.numero)}</strong></div>
          <div><span>Cliente</span><strong>${esc(o.cliente_nome)}</strong></div>
          <div><span>Telefone</span><strong>${esc(o.cliente_telefone || '—')}</strong></div>
          ${admin ? `<div><span>E-mail</span><strong>${esc(o.cliente_email || '—')}</strong></div>` : ''}
          <div><span>Veículo</span><strong>${esc(o.marca)} ${esc(o.modelo)} ${esc(o.cor || '')}</strong></div>
          <div><span>Placa</span><strong>${esc(o.placa)}</strong></div>
          <div><span>Ano</span><strong>${esc(o.ano_fabricacao || '—')}/${esc(o.ano_modelo || '—')}</strong></div>
          <div><span>Combustível</span><strong>${esc(o.combustivel || '—')}</strong></div>
          <div><span>Data de entrada</span><strong>${fmt.dataHora(o.data_entrada)}</strong></div>
          <div><span>Previsão de entrega</span><strong>${fmt.data(o.previsao_entrega)}</strong></div>
          <div><span>Especialidade requerida</span><strong>${esc(o.especialidade_requerida || 'Qualquer')}</strong></div>
          <div><span>Exige aprovação</span><strong>${o.requer_aprovacao ? 'Sim' : 'Não'}</strong></div>
          <div><span>Aberta por</span><strong>${esc(o.criado_por_nome || '—')}</strong></div>
        </div>
        <h4 style="margin:20px 0 6px;font-size:13px">Problema relatado pelo cliente</h4><p class="texto-pre" style="margin:0">${esc(o.problema_relatado)}</p>
        ${o.observacoes ? `<h4 style="margin:18px 0 6px;font-size:13px">Observações</h4><p class="texto-pre" style="margin:0">${esc(o.observacoes)}</p>` : ''}
        <h4 style="margin:22px 0 8px;font-size:13px">Atendimentos anteriores deste veículo</h4>
        ${d.historico_veiculo.length ? `<ul class="linha-tempo" style="padding:0">${d.historico_veiculo.map((h) => `<li><div class="quando">${fmt.data(h.data_entrada)} · <a href="#/ordens/${h.id}">${esc(h.numero)}</a> · ${fmt.numero(h.km_entrada)} km · ${STATUS_NOME[h.status]}</div>
          ${esc(h.problema_relatado)}${h.diagnostico ? `<div class="muted pequeno">Diagnóstico: ${esc(h.diagnostico)}</div>` : ''}</li>`).join('')}</ul>` : '<p class="muted pequeno">Primeiro atendimento deste veículo.</p>'}
      </div>`;
      $('[data-editar]', conteudo)?.addEventListener('click', editarGeral);
    },
    diagnostico: () => {
      conteudo.innerHTML = `<div class="card-corpo">
        <p class="muted pequeno" style="margin-top:0">Problema relatado: <b>${esc(o.problema_relatado)}</b></p>
        ${editavel ? `<form data-diag><div class="campo"><label for="diag">Diagnóstico técnico</label>
          <textarea class="input" id="diag" name="diagnostico" rows="8" placeholder="Descreva as verificações realizadas, a causa identificada e a solução recomendada.">${esc(o.diagnostico || '')}</textarea></div>
          <div class="form-acoes"><button class="btn btn-primario" type="submit">${icone('check')} Salvar diagnóstico</button></div></form>`
          : `<p class="texto-pre">${esc(o.diagnostico || 'Nenhum diagnóstico registrado.')}</p>`}
      </div>`;
      $('[data-diag]', conteudo)?.addEventListener('submit', async (e) => {
        e.preventDefault();
        const texto = e.target.diagnostico.value.trim();
        if (texto.length < 3) { toast('Descreva o diagnóstico (mínimo de 3 caracteres).', 'erro'); return; }
        await comCarregamento($('button', e.target), async () => {
          try { toast((await api.put(`/ordens/${id}/diagnostico`, { diagnostico: texto })).message); abaAtual = 'diagnostico'; recarregar(); } catch (err) { erro(err); }
        });
      });
    },
    servicos: () => {
      const horas = d.servicos.reduce((s, x) => s + Number(x.horas), 0);
      conteudo.innerHTML = `<div class="flex-entre" style="padding:0 20px 12px"><span class="muted pequeno">${fmt.numero(horas)} h registradas · mão de obra ${fmt.moeda(o.valor_mao_obra)} · outros ${fmt.moeda(o.valor_outros)}</span>
        ${editavel ? `<button class="btn btn-primario btn-sm" data-add-servico>${icone('mais')} Adicionar serviço</button>` : ''}</div>` +
        tabela({ linhas: d.servicos, colunas: [
          { titulo: 'Executado', render: (s) => `<input type="checkbox" ${s.executado ? 'checked' : ''} ${editavel ? '' : 'disabled'} data-exec="${s.id}" aria-label="Executado" style="width:18px;height:18px;accent-color:var(--verde)">` },
          { titulo: 'Serviço', render: (s) => `<span class="forte">${esc(s.descricao)}</span><span class="sub">${s.tipo === 'mao_obra' ? 'Mão de obra' : 'Outro serviço'}${s.mecanico_nome ? ' · ' + esc(s.mecanico_nome) : ''}</span>` },
          { titulo: 'Horas', classe: 'num', render: (s) => fmt.numero(s.horas) },
          { titulo: 'Valor', classe: 'num', render: (s) => fmt.moeda(s.valor) },
          { titulo: '', classe: 'acoes', render: (s) => (editavel ? `<button class="btn-icone sm" data-edit-servico="${s.id}" title="Editar">${icone('editar')}</button><button class="btn-icone sm perigo" data-del-servico="${s.id}" title="Remover">${icone('lixo')}</button>` : '') },
        ], vazio: { ic: 'chave', titulo: 'Nenhum serviço registrado', texto: 'Adicione a mão de obra e outros serviços executados nesta OS.' } });
      $('[data-add-servico]', conteudo)?.addEventListener('click', () => formServico());
      $$('[data-exec]', conteudo).forEach((c) => c.addEventListener('change', async () => {
        try { await api.patch(`/ordens/${id}/servicos/${c.dataset.exec}`, { executado: c.checked }); toast(c.checked ? 'Serviço marcado como executado.' : 'Serviço marcado como pendente.'); abaAtual = 'servicos'; recarregar(); }
        catch (err) { erro(err); c.checked = !c.checked; }
      }));
      $$('[data-edit-servico]', conteudo).forEach((b) => b.addEventListener('click', () => formServico(d.servicos.find((s) => String(s.id) === b.dataset.editServico))));
      $$('[data-del-servico]', conteudo).forEach((b) => b.addEventListener('click', async () => {
        const s = d.servicos.find((x) => String(x.id) === b.dataset.delServico);
        if (!await confirmar({ titulo: 'Remover serviço', mensagem: `Remover "${s.descricao}" desta OS? O valor total será recalculado.`, botao: 'Remover', perigo: true })) return;
        try { toast((await api.del(`/ordens/${id}/servicos/${s.id}`)).message); abaAtual = 'servicos'; recarregar(); } catch (err) { erro(err); }
      }));
    },
    pecas: () => {
      conteudo.innerHTML = `<div class="flex-entre" style="padding:0 20px 12px"><span class="muted pequeno">As peças adicionadas são baixadas do estoque automaticamente e vinculadas a esta OS.</span>
        ${editavel ? `<button class="btn btn-primario btn-sm" data-add-peca>${icone('mais')} Adicionar peça</button>` : ''}</div>` +
        tabela({ linhas: d.pecas, colunas: [
          { titulo: 'Código', render: (p) => `<span class="muted">${esc(p.sku)}</span>` },
          { titulo: 'Peça', render: (p) => `<span class="forte">${esc(p.nome)}</span>` },
          { titulo: 'Qtd.', classe: 'num', render: (p) => p.quantidade },
          { titulo: 'Unitário', classe: 'num', render: (p) => fmt.moeda(p.preco_unitario) },
          { titulo: 'Total', classe: 'num', render: (p) => fmt.moeda(p.total) },
          { titulo: '', classe: 'acoes', render: (p) => (editavel ? `<button class="btn-icone sm perigo" data-del-peca="${p.id}" title="Remover e devolver ao estoque">${icone('lixo')}</button>` : '') },
        ], vazio: { ic: 'caixa', titulo: 'Nenhuma peça utilizada', texto: 'Adicione as peças aplicadas ou previstas para este serviço.' },
        rodape: d.pecas.length ? `<tfoot><tr><td colspan="4">Total em peças</td><td class="num">${fmt.moeda(o.valor_pecas)}</td><td></td></tr></tfoot>` : '' });
      $('[data-add-peca]', conteudo)?.addEventListener('click', formPeca);
      $$('[data-del-peca]', conteudo).forEach((b) => b.addEventListener('click', async () => {
        const p = d.pecas.find((x) => String(x.id) === b.dataset.delPeca);
        if (!await confirmar({ titulo: 'Remover peça', mensagem: `Remover ${p.quantidade}x ${p.nome}? A quantidade volta para o estoque.`, botao: 'Remover', perigo: true })) return;
        try { toast((await api.del(`/ordens/${id}/pecas/${p.id}`)).message); abaAtual = 'pecas'; recarregar(); } catch (err) { erro(err); }
      }));
    },
    orcamento: () => {
      conteudo.innerHTML = `<div class="flex-entre" style="padding:0 20px 12px"><span class="muted pequeno">O orçamento registra os serviços e peças atuais da OS. Revisões geram uma nova versão e mantêm o histórico.</span>
        ${!finalizada ? `<button class="btn btn-primario btn-sm" data-gerar-orc>${icone('arquivo')} ${d.orcamentos.length ? 'Gerar revisão' : 'Gerar orçamento'}</button>` : ''}</div>` +
        (d.orcamentos.length ? `<ul class="lista-simples">${d.orcamentos.map((orc) => `<li>
          <div class="ic-alerta ${ORC_BADGE[orc.status] === 'cinza' ? 'azul' : ORC_BADGE[orc.status]}">${icone('arquivo')}</div>
          <div class="grow"><strong>Versão ${orc.versao} · ${fmt.moeda(orc.valor_total)}</strong> <span class="badge ${ORC_BADGE[orc.status]}">${ORC_NOME[orc.status]}</span>
            <small>Gerado em ${fmt.dataHora(orc.criado_em)}${orc.criado_por_nome ? ' por ' + esc(orc.criado_por_nome) : ''}
            ${orc.decidido_em ? ` · Decisão em ${fmt.data(orc.decidido_em)}` : ''}${orc.decisao_obs ? ` · “${esc(orc.decisao_obs)}”` : ''}</small></div>
          <div class="flex">${orc.status === 'pendente' && !finalizada ? `<button class="btn btn-sucesso btn-sm" data-decidir="${orc.id}" data-aprovar="1">${icone('check')} Aprovado</button>
            <button class="btn btn-secundario btn-sm" data-decidir="${orc.id}" data-aprovar="0">${icone('x')} Recusado</button>` : ''}
            <button class="btn-icone sm" data-pdf-orc="${orc.id}" title="PDF do orçamento">${icone('baixar')}</button></div></li>`).join('')}</ul>`
          : vazio({ ic: 'arquivo', titulo: 'Nenhum orçamento gerado', texto: 'Registre o diagnóstico, adicione serviços e peças e gere o orçamento para aprovação do cliente.' }));
      $('[data-gerar-orc]', conteudo)?.addEventListener('click', () => formModal({
        titulo: d.orcamentos.length ? 'Gerar revisão do orçamento' : 'Gerar orçamento', subtitulo: `Valor atual da OS: ${fmt.moeda(o.valor_total)}`,
        campos: [{ nome: 'observacoes', rotulo: 'Observações para o cliente (opcional)', tipo: 'textarea', linhas: 3 }], botao: 'Gerar orçamento',
        enviar: async (dados) => { const r = await api.post(`/ordens/${id}/orcamentos`, dados); abaAtual = 'orcamento'; recarregar(); return r; },
      }));
      $$('[data-decidir]', conteudo).forEach((b) => b.addEventListener('click', () => {
        const aprovado = b.dataset.aprovar === '1';
        formModal({
          titulo: aprovado ? 'Registrar aprovação do cliente' : 'Registrar recusa do cliente',
          subtitulo: aprovado ? 'Após a aprovação, a OS segue para "Aguardando execução".' : 'A OS seguirá para "Em negociação".',
          campos: [{ nome: 'data_decisao', rotulo: 'Data da decisão', tipo: 'date', obrigatorio: true, padrao: fmt.hoje(), col: 6 },
            { nome: 'observacoes', rotulo: 'Observações da decisão', tipo: 'textarea', linhas: 3, placeholder: 'Ex.: aprovado por telefone com o cliente' }],
          botao: aprovado ? 'Confirmar aprovação' : 'Confirmar recusa',
          enviar: async (dados) => { const r = await api.post(`/ordens/${id}/orcamentos/${b.dataset.decidir}/decisao`, { ...dados, aprovado }); abaAtual = 'orcamento'; recarregar(); return r; },
        });
      }));
      $$('[data-pdf-orc]', conteudo).forEach((b) => b.addEventListener('click', () => comCarregamento(b, () =>
        baixarArquivo(`/ordens/${id}/pdf`, { tipo: 'orcamento', orcamento_id: b.dataset.pdfOrc }, true).catch(erro))));
    },
    valores: () => {
      const pags = d.pagamentos;
      conteudo.innerHTML = `<div class="card-corpo" style="padding-top:0">
        <div class="flex wrap" style="margin-bottom:16px">
          ${!finalizada && saldo > 0 && o.status !== 'cancelado' ? `<button class="btn btn-primario btn-sm" data-pagar>${icone('dinheiro')} Registrar pagamento</button>` : ''}
          ${!finalizada ? `<button class="btn btn-secundario btn-sm" data-desconto>${icone('editar')} Aplicar desconto</button>` : ''}
        </div>
        <p class="muted pequeno" style="margin-top:0">Fórmula: valor total = mão de obra + peças + outros serviços − descontos. A OS só é considerada paga quando o saldo é zero.</p>
      </div>` + tabela({ linhas: pags, colunas: [
        { titulo: 'Data', render: (p) => fmt.data(p.data_pagamento) },
        { titulo: 'Forma', render: (p) => esc(p.forma) },
        { titulo: 'Observação', render: (p) => esc(p.observacao || '—') },
        { titulo: 'Registrado por', render: (p) => esc(p.usuario_nome || '—') },
        { titulo: 'Valor', classe: 'num', render: (p) => (p.estornado ? `<s>${fmt.moeda(p.valor)}</s> <span class="badge vermelho">Estornado</span>` : fmt.moeda(p.valor)) },
        { titulo: '', classe: 'acoes', render: (p) => (!p.estornado && o.status !== 'entregue' ? `<button class="btn btn-fantasma btn-sm" data-estornar="${p.id}">Estornar</button>` : '') },
      ], vazio: { ic: 'carteira', titulo: 'Nenhum pagamento registrado', texto: 'Pagamentos parciais são permitidos; o saldo restante fica pendente.' } });
      $('[data-pagar]', conteudo)?.addEventListener('click', formPagamento);
      $('[data-desconto]', conteudo)?.addEventListener('click', () => formModal({
        titulo: 'Aplicar desconto', subtitulo: `Subtotal: ${fmt.moeda(Number(o.valor_mao_obra) + Number(o.valor_pecas) + Number(o.valor_outros))}`,
        campos: [{ nome: 'desconto', rotulo: 'Valor do desconto', tipo: 'moeda', obrigatorio: true, col: 6 }, { nome: 'motivo', rotulo: 'Motivo', col: 12 }],
        valores: { desconto: o.desconto }, botao: 'Aplicar',
        enviar: async (dados) => { const r = await api.post(`/ordens/${id}/desconto`, dados); abaAtual = 'valores'; recarregar(); return r; },
      }));
      $$('[data-estornar]', conteudo).forEach((b) => b.addEventListener('click', async () => {
        if (!await confirmar({ titulo: 'Estornar pagamento', mensagem: 'O valor deixará de contar como recebido e voltará ao saldo da OS.', botao: 'Estornar', perigo: true })) return;
        try { toast((await api.post(`/ordens/${id}/pagamentos/${b.dataset.estornar}/estornar`)).message); abaAtual = 'valores'; recarregar(); } catch (err) { erro(err); }
      }));
    },
    historico: () => {
      conteudo.innerHTML = d.historico.length ? `<ul class="linha-tempo">${d.historico.map((h) => `<li class="${esc(h.tipo)}">
        <div class="quando">${fmt.dataHora(h.criado_em)} · ${esc(h.usuario_nome || 'Sistema')}</div>${esc(h.descricao)}</li>`).join('')}</ul>`
        : vazio({ ic: 'historico', titulo: 'Sem histórico' });
    },
  };
  const mostrar = (aba) => {
    if (!telas[aba]) aba = 'geral';
    abaAtual = aba;
    sessionStorage.setItem(`io_aba_os_${id}`, aba);
    $$('.aba', el).forEach((b) => { b.classList.toggle('ativa', b.dataset.aba === aba); b.setAttribute('aria-selected', String(b.dataset.aba === aba)); });
    telas[aba]();
  };
  abas(el, mostrar);
  mostrar(abaAtual);
  $('[data-ir-valores]', el)?.addEventListener('click', () => mostrar('valores'));

  // ------------------------------------------------------------ ações
  async function formServico(servico) {
    const mecs = admin ? await api.get('/mecanicos/opcoes') : [];
    const campos = [
      { nome: 'descricao', rotulo: 'Descrição do serviço', obrigatorio: true, desabilitado: !!servico && !admin },
      ...(admin && !servico ? [{ nome: 'tipo', rotulo: 'Tipo', tipo: 'select', vazio: false, col: 6, opcoes: [{ valor: 'mao_obra', texto: 'Mão de obra' }, { valor: 'outro', texto: 'Outro serviço (terceirizado, etc.)' }] },
        { nome: 'mecanico_id', rotulo: 'Mecânico', tipo: 'select', col: 6, vazio: 'Responsável pela OS', opcoes: mecs.map((m) => ({ valor: m.id, texto: m.nome })) }] : []),
      { nome: 'horas', rotulo: 'Horas trabalhadas', tipo: 'number', step: '0.25', min: 0, col: 6, vazioComo: 0 },
      ...(admin ? [{ nome: 'valor', rotulo: 'Valor', tipo: 'moeda', col: 6, vazioComo: 0, ajuda: 'Deixe 0 para calcular pelas horas × valor da hora do mecânico.' }] : []),
      ...(!servico ? [{ nome: 'executado', rotulo: 'Serviço já executado', tipo: 'checkbox' }] : []),
    ];
    formModal({
      titulo: servico ? 'Editar serviço' : 'Adicionar serviço', subtitulo: admin ? '' : 'O valor da mão de obra é calculado pelas horas informadas.',
      campos, valores: servico ? { ...servico } : { tipo: 'mao_obra', horas: 1 }, botao: servico ? 'Salvar' : 'Adicionar',
      enviar: async (dados) => {
        if (dados.mecanico_id) dados.mecanico_id = Number(dados.mecanico_id);
        if (!admin) dados.valor = 0;
        const r = servico ? await api.patch(`/ordens/${id}/servicos/${servico.id}`, admin ? dados : { horas: dados.horas })
          : await api.post(`/ordens/${id}/servicos`, dados);
        abaAtual = 'servicos'; recarregar(); return r;
      },
    });
  }

  function formPeca() {
    const campos = [
      { nome: 'peca_id', rotulo: 'Peça', tipo: 'busca', busca: 'pecas', obrigatorio: true, placeholder: 'Pesquise pelo nome ou código' },
      { nome: 'quantidade', rotulo: 'Quantidade', tipo: 'number', min: 1, obrigatorio: true, col: 4, padrao: 1 },
      ...(admin ? [{ nome: 'preco_unitario', rotulo: 'Preço unitário', tipo: 'moeda', col: 4, ajuda: 'Preenchido com o preço de venda.' }] : []),
    ];
    let peca = null;
    formModal({
      titulo: 'Adicionar peça', subtitulo: 'A saída será registrada no estoque e vinculada a esta OS.', campos, botao: 'Adicionar peça',
      aoMontar: (form) => {
        const info = document.createElement('div');
        info.className = 'alerta info';
        info.hidden = true;
        form.querySelector('.form-secao').appendChild(info);
        const atualizar = () => {
          if (!peca) { info.hidden = true; return; }
          const qtd = Number(form.elements.quantidade.value || 0);
          const preco = admin && form.elements.preco_unitario.value !== '' ? Number(form.elements.preco_unitario.value) : Number(peca.preco_venda);
          info.hidden = false;
          info.className = `alerta ${qtd > peca.quantidade ? 'erro' : 'info'}`;
          info.innerHTML = `${icone('caixa')}<div>Disponível em estoque: <b>${peca.quantidade}</b>${peca.localizacao ? ` · ${esc(peca.localizacao)}` : ''}<br>
            Preço unitário: <b>${fmt.moeda(preco)}</b> · Total: <b>${fmt.moeda(preco * qtd)}</b>${qtd > peca.quantidade ? '<br>Quantidade maior que o estoque disponível.' : ''}</div>`;
        };
        form.addEventListener('selecionado', (e) => { peca = e.detail; if (admin) form.elements.preco_unitario.value = peca.preco_venda; atualizar(); });
        form.addEventListener('input', atualizar);
      },
      enviar: async (dados) => {
        dados.peca_id = Number(dados.peca_id);
        if (dados.preco_unitario === null) delete dados.preco_unitario;
        const r = await api.post(`/ordens/${id}/pecas`, dados);
        abaAtual = 'pecas'; recarregar(); return r;
      },
    });
  }

  async function formPagamento() {
    const formas = await api.get('/financeiro/formas');
    formModal({
      titulo: 'Registrar pagamento', subtitulo: `Saldo restante: ${fmt.moeda(saldo)}`,
      campos: [
        { nome: 'valor', rotulo: 'Valor recebido', tipo: 'moeda', obrigatorio: true, col: 6 },
        { nome: 'forma', rotulo: 'Forma de pagamento', tipo: 'select', obrigatorio: true, col: 6, opcoes: formas.map((f) => f.nome) },
        { nome: 'data_pagamento', rotulo: 'Data do pagamento', tipo: 'date', col: 6, padrao: fmt.hoje() },
        { nome: 'observacao', rotulo: 'Observação', col: 6, placeholder: 'Ex.: 1ª parcela, NSU...' },
      ],
      valores: { valor: saldo.toFixed(2) }, botao: 'Registrar pagamento',
      enviar: async (dados) => { const r = await api.post(`/ordens/${id}/pagamentos`, dados); abaAtual = 'valores'; recarregar(); return r; },
    });
  }

  async function editarGeral() {
    const especialidades = await api.get('/mecanicos/especialidades');
    formModal({
      titulo: 'Editar dados da OS', subtitulo: o.numero, tamanho: 'lg',
      campos: [
        { nome: 'km_entrada', rotulo: 'KM de entrada', tipo: 'number', min: 0, col: 4, obrigatorio: true },
        { nome: 'previsao_entrega', rotulo: 'Previsão de entrega', tipo: 'date', col: 4 },
        { nome: 'especialidade_requerida', rotulo: 'Especialidade requerida', tipo: 'select', col: 4, vazio: 'Qualquer', opcoes: especialidades },
        { nome: 'problema_relatado', rotulo: 'Problema relatado', tipo: 'textarea', obrigatorio: true },
        { nome: 'observacoes', rotulo: 'Observações', tipo: 'textarea', linhas: 2 },
        { nome: 'requer_aprovacao', rotulo: 'Exigir aprovação do orçamento antes da execução', tipo: 'checkbox' },
      ],
      valores: { ...o, previsao_entrega: o.previsao_entrega ? String(o.previsao_entrega).slice(0, 10) : '' },
      enviar: async (dados) => { const r = await api.put(`/ordens/${id}`, dados); recarregar(); return r; },
    });
  }

  $('[data-status]', el)?.addEventListener('click', () => {
    const opcoes = ORDEM_STATUS.filter((s) => s !== 'cancelado' && s !== o.status && (admin || STATUS_MECANICO.includes(s)));
    formModal({
      titulo: 'Atualizar andamento', subtitulo: `Status atual: ${STATUS_NOME[o.status]}`,
      campos: [
        { nome: 'status', rotulo: 'Novo status', tipo: 'select', obrigatorio: true, opcoes: opcoes.map((s) => ({ valor: s, texto: STATUS_NOME[s] })) },
        { nome: 'observacao', rotulo: 'Observação (opcional)', tipo: 'textarea', linhas: 2 },
      ],
      botao: 'Atualizar status',
      enviar: async (dados) => { const r = await api.post(`/ordens/${id}/status`, dados); recarregar(); return r; },
    });
  });

  $('[data-atribuir]', el)?.addEventListener('click', async () => {
    const mecs = await api.get('/mecanicos/opcoes');
    formModal({
      titulo: 'Mecânico responsável', subtitulo: o.especialidade_requerida ? `Especialidade requerida: ${o.especialidade_requerida}` : '',
      campos: [{ nome: 'mecanico_id', rotulo: 'Mecânico', tipo: 'select', vazio: 'Nenhum (disponível para a equipe assumir)',
        opcoes: mecs.map((m) => ({ valor: m.id, texto: `${m.nome} — ${m.especialidade}` })) }],
      valores: { mecanico_id: o.mecanico_id || '' }, botao: 'Salvar',
      enviar: async (dados) => { const r = await api.post(`/ordens/${id}/atribuir`, { mecanico_id: dados.mecanico_id ? Number(dados.mecanico_id) : null }); recarregar(); return r; },
    });
  });

  $('[data-pdf]', el).addEventListener('click', (e) => comCarregamento(e.currentTarget, () => baixarArquivo(`/ordens/${id}/pdf`, { tipo: 'os' }, true).catch(erro)));

  $('[data-cancelar]', el)?.addEventListener('click', async () => {
    const motivo = await confirmar({ titulo: `Cancelar ${o.numero}`, perigo: true, botao: 'Cancelar OS', campoMotivo: 'Motivo do cancelamento',
      mensagem: 'As peças vinculadas serão devolvidas ao estoque e a OS não poderá mais ser alterada.' });
    if (!motivo) return;
    try { toast((await api.post(`/ordens/${id}/cancelar`, { motivo })).message); recarregar(); } catch (err) { erro(err); }
  });
}
