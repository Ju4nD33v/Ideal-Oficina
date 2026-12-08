// Portal do cliente (pensado para o celular): acompanha o carro, vê a inspeção e aprova o orçamento item por item.
import { api, baixarArquivo } from '../api.js';
import { estado } from '../app.js';
import {
  $, $$, badgeCondicao, badgePrioridade, comCarregamento, confirmar, erro, esc, fmt, icone, lerFormulario,
  montarCampos, ativarCampos, modal, toast, vazio,
} from '../ui.js';
import { caixaEnvio, conversaHtml, ligarEnvio } from './mensagens.js';

const primeiroNome = (n) => esc(String(n || '').replace(/\[DEMO\]\s*/, '').split(' ')[0]);
const carroNome = (o) => `${esc(o.marca)} ${esc(o.modelo)}${o.ano_modelo ? ` <small>${esc(o.ano_modelo)}</small>` : ''}`;
const SITUACAO = {
  agendado: 'Aguardando sua chegada', aguardando_avaliacao: 'Na fila para avaliação', em_diagnostico: 'Em diagnóstico',
  aguardando_aprovacao: 'Aguardando sua decisão', em_negociacao: 'Em conversa com a oficina', aguardando_pecas: 'Aguardando peças',
  aguardando_execucao: 'Na fila para execução', em_execucao: 'Em execução', em_revisao: 'Em revisão final', concluido: 'Serviço concluído',
  aguardando_pagamento: 'Aguardando pagamento', pronto_retirada: 'Pronto para retirada', entregue: 'Entregue', cancelado: 'Cancelado',
};
const situacao = (s) => SITUACAO[s] || s;

function marcarBolinha(ativo) {
  const b = $('[data-bolinha]');
  if (b) b.hidden = !ativo;
}

function linhaDoTempo(etapas) {
  return `<ul class="linha-tempo" style="padding:4px 0 0">${etapas.map((e) => `<li class="${e.atual ? 'atual' : e.feito ? 'feito' : 'futuro'}">
    ${esc(e.nome)}${e.em ? `<div class="quando">${fmt.dataHora(e.em)}</div>` : e.atual ? '<div class="quando">agora</div>' : ''}</li>`).join('')}</ul>`;
}

function contatoOficina(of, osId) {
  const tel = String(of.telefone || '').replace(/\D/g, '');
  const wa = tel ? `https://wa.me/${tel.startsWith('55') ? tel : `55${tel}`}` : '';
  return `<div class="portal-card"><span class="rotulo-secao">Falar com a oficina</span>
    <p style="margin:6px 0 14px;color:var(--texto-2)">${esc(of.nome || 'Oficina')}${of.horario_funcionamento ? ` · ${esc(of.horario_funcionamento)}` : ''}</p>
    <div class="flex wrap">
      ${osId ? `<a class="btn btn-primario" href="#/portal/servicos/${osId}?ver=mensagens">${icone('mensagem')} Enviar mensagem</a>` : ''}
      ${wa ? `<a class="btn btn-contorno" href="${wa}" target="_blank" rel="noopener">${icone('whatsapp')} WhatsApp</a>` : ''}
      ${of.telefone ? `<a class="btn btn-secundario" href="tel:${esc(tel)}">${icone('telefone')} Ligar</a>` : ''}
    </div></div>`;
}

// ------------------------------------------------------------------ início
async function telaInicio(el) {
  const d = await api.get('/portal/inicio');
  const decisoes = d.ativas.filter((o) => o.precisa_decisao);
  marcarBolinha(decisoes.length > 0 || d.mensagens_novas > 0);
  const principal = d.ativas[0];
  el.innerHTML = `
    <section class="portal-ola entrada"><h1>Olá, <strong>${primeiroNome(d.cliente?.nome)}</strong></h1>
      <p>${esc(d.oficina.mensagem_boas_vindas || (d.ativas.length ? 'Acompanhe aqui o serviço do seu carro.' : 'Nenhum serviço em andamento no momento.'))}</p></section>
    ${decisoes.map((o) => `<a class="portal-card decisao" href="#/portal/servicos/${o.id}" style="display:block;color:inherit">
      <span class="rotulo-secao">Precisa da sua decisão</span>
      <h3>O orçamento do seu ${esc(o.modelo)} está pronto</h3>
      <div class="flex-entre"><span class="mono" style="font-size:22px">${fmt.moeda(o.valor_total)}</span>
      <span class="btn btn-primario">Ver e aprovar ${icone('direita')}</span></div></a>`).join('')}
    ${d.ativas.map((o) => `<a class="portal-card" href="#/portal/servicos/${o.id}" style="display:block;color:inherit">
      <div class="portal-carro"><div><h3>${carroNome(o)}</h3><small class="mono">${esc(o.numero)}</small></div>${fmt.placa(o.placa)}</div>
      <div class="divisor"></div>
      <div class="flex-entre"><span>${esc(situacao(o.status))}</span>
        <span class="muted pequeno">${o.previsao_entrega ? `Previsão ${fmt.data(o.previsao_entrega)}` : o.agendado_para ? `Agendado ${fmt.dataHora(o.agendado_para)}` : ''}</span></div></a>`).join('')}
    ${!d.ativas.length ? `${d.veiculos.map((v) => `<div class="portal-card"><div class="portal-carro"><div><h3>${carroNome(v)}</h3>
      <small>${fmt.numero(v.quilometragem)} km registrados</small></div>${fmt.placa(v.placa)}</div></div>`).join('')}` : ''}
    ${principal ? `<div class="portal-card"><span class="rotulo-secao">Andamento do serviço</span>${linhaDoTempo(principal.linha_do_tempo)}</div>` : ''}
    ${Number(d.saldo_pendente) > 0 ? `<a class="portal-card" href="#/portal/pagamentos" style="display:block;color:inherit"><div class="flex-entre">
      <div><span class="rotulo-secao">Pagamento pendente</span><div class="mono" style="font-size:20px;margin-top:4px">${fmt.moeda(d.saldo_pendente)}</div></div>${icone('direita')}</div></a>` : ''}
    ${contatoOficina(d.oficina, principal?.id)}`;
}

// ------------------------------------------------------------------ lista de serviços
async function telaServicos(el) {
  const lista = await api.get('/portal/ordens');
  el.innerHTML = `<h2>Seus serviços</h2>
    ${lista.length ? lista.map((o) => `<a class="portal-card" href="#/portal/servicos/${o.id}" style="display:block;color:inherit">
      <div class="portal-carro"><div><h3>${carroNome(o)}</h3><small><span class="mono">${esc(o.numero)}</span> · ${fmt.data(o.data_entrada)}</small></div>${fmt.placa(o.placa)}</div>
      <div class="divisor"></div>
      <div class="flex-entre"><span>${o.orcamento_status === 'pendente' && !['entregue', 'cancelado'].includes(o.status) ? '<span class="badge amarelo">Precisa da sua decisão</span>' : esc(situacao(o.status))}</span>
        <span class="mono">${fmt.moeda(o.valor_total)}</span></div></a>`).join('')
      : vazio({ ic: 'ferramenta', titulo: 'Nenhum serviço ainda', texto: 'Quando a oficina abrir uma ordem de serviço para o seu carro, ela aparece aqui.' })}`;
}

// ------------------------------------------------------------------ detalhe de um serviço
async function telaServico(el, id, query) {
  const d = await api.get(`/portal/ordens/${id}`);
  const o = d.ordem;
  const orc = d.orcamento;
  const encerrada = ['entregue', 'cancelado'].includes(o.status);
  const decidir = orc && orc.status === 'pendente' && !encerrada;
  const escolhas = {};
  const chave = (i) => `${i.tipo}-${i.id}`;
  if (decidir) orc.itens.forEach((i) => { escolhas[chave(i)] = i.prioridade === 'urgente' ? true : null; });
  const fotoDe = (i) => d.midias.find((m) => m.tipo === 'foto' && m.legenda && i.descricao && m.legenda.toLowerCase().includes(i.descricao.split(' ')[0].toLowerCase()));

  el.innerHTML = `
    <a href="#/portal/servicos" class="muted pequeno" style="display:inline-flex;gap:6px;align-items:center;margin-top:4px">${icone('esquerda')} Seus serviços</a>
    <div class="portal-carro" style="margin:14px 0 18px"><div><h2 style="margin:0">${carroNome(o)}</h2>
      <small class="muted"><span class="mono">${esc(o.numero)}</span> · ${esc(situacao(o.status))}</small></div>${fmt.placa(o.placa)}</div>

    ${decidir ? `<section class="portal-card decisao"><span class="rotulo-secao">Precisa da sua decisão</span>
      <h3>Orçamento ${orc.versao > 1 ? `revisado (versão ${orc.versao})` : ''} — escolha o que fazer agora</h3>
      <p class="pequeno" style="margin:-6px 0 0;color:var(--texto-2)">Itens urgentes já vêm marcados. Você pode aprovar só parte do serviço.</p></section>
      ${orc.diagnostico ? `<div class="portal-card"><span class="rotulo-secao">O que encontramos</span><p style="margin:6px 0 0">${esc(orc.diagnostico)}</p></div>` : ''}
      <div class="grade" style="gap:12px">${orc.itens.map((i) => {
        const f = fotoDe(i);
        return `<article class="item-orc" data-item="${chave(i)}">
          <div class="foto">${f ? `<img src="/api/portal/midias/${f.id}" alt="${esc(f.legenda)}">` : icone(i.tipo === 'peca' ? 'caixa' : 'chave')}</div>
          <div>${badgePrioridade(i.prioridade)}<h4>${esc(i.descricao)}</h4><small class="muted">${esc(i.detalhe)}</small>
            <div class="preco">${fmt.moeda(i.valor)}</div></div>
          <div class="botoes"><button type="button" class="btn btn-secundario sim" data-escolha="sim">${icone('check')} Aprovar</button>
            <button type="button" class="btn btn-secundario nao" data-escolha="nao">Agora não</button></div></article>`;
      }).join('')}</div>
      <div class="rodape-aprovacao"><div class="flex-entre"><div><small class="muted">Aprovado até agora</small><div class="total" data-total>R$ 0,00</div></div>
        <button class="btn btn-primario" data-confirmar>Confirmar aprovação</button></div>
        <p class="pequeno muted" style="margin:8px 0 0" data-faltam></p></div>` : ''}

    ${orc && !decidir ? `<div class="portal-card"><div class="flex-entre"><span class="rotulo-secao">Orçamento</span>
      <span class="badge ${{ aprovado: 'verde', recusado: 'vermelho' }[orc.status] || 'cinza'}">${{ aprovado: 'Aprovado', recusado: 'Não aprovado', pendente: 'Pendente' }[orc.status] || esc(orc.status)}</span></div>
      <div class="resumo-valores" style="margin-top:12px">
        <div><span>Valor do orçamento</span><span>${fmt.moeda(orc.valor_total)}</span></div>
        ${orc.valor_aprovado != null && orc.status === 'aprovado' ? `<div><span>Aprovado por você</span><span>${fmt.moeda(orc.valor_aprovado)}</span></div>` : ''}
      </div></div>` : ''}

    <div class="portal-card"><span class="rotulo-secao">Andamento do serviço</span>${linhaDoTempo(d.linha_do_tempo)}</div>

    ${d.inspecao.length || d.midias.length ? `<div class="portal-card sem-pad"><div style="padding:20px 20px 4px"><span class="rotulo-secao">Inspeção do veículo</span></div>
      ${d.inspecao.length ? `<ul class="inspecao">${d.inspecao.map((i) => `<li style="padding:12px 20px"><span class="cond ${esc(i.condicao)}" aria-hidden="true"></span>
        <div class="grow">${esc(i.item)}${i.observacao ? `<small>${esc(i.observacao)}</small>` : ''}</div>${badgeCondicao(i.condicao)}</li>`).join('')}</ul>` : ''}
      ${d.midias.length ? `<div class="midias" style="padding:14px 20px 20px">${d.midias.map((m) => `<figure class="midia" style="margin:0" data-ver="${m.id}">
        ${m.tipo === 'video' ? `<video src="/api/portal/midias/${m.id}" preload="metadata" muted></video><span class="tipo-video">Vídeo</span>`
          : `<img src="/api/portal/midias/${m.id}" alt="${esc(m.legenda || 'Foto da inspeção')}" loading="lazy">`}
        ${m.legenda ? `<figcaption class="legenda-midia">${esc(m.legenda)}</figcaption>` : ''}</figure>`).join('')}</div>` : ''}</div>` : ''}

    ${!decidir && (d.servicos.length || d.pecas.length) ? `<div class="portal-card"><span class="rotulo-secao">O que está sendo feito</span>
      <ul class="lista-simples" style="margin-top:8px">${d.servicos.map((s) => `<li style="padding:10px 0"><div class="grow">${esc(s.descricao)}
        <small>${s.executado ? 'Concluído' : 'A fazer'}</small></div><span class="mono">${fmt.moeda(s.valor)}</span></li>`).join('')}
        ${d.pecas.map((p) => `<li style="padding:10px 0"><div class="grow">${esc(p.nome)}<small>${p.quantidade} un.</small></div><span class="mono">${fmt.moeda(p.total)}</span></li>`).join('')}</ul>
      <div class="resumo-valores" style="margin-top:10px"><div class="total"><span>Total</span><span>${fmt.moeda(o.valor_total)}</span></div>
        ${Number(o.valor_pago) > 0 ? `<div><span>Pago</span><span>${fmt.moeda(o.valor_pago)}</span></div>` : ''}
        ${Number(o.saldo) > 0 && !decidir ? `<div><span>A pagar</span><span class="saldo">${fmt.moeda(o.saldo)}</span></div>` : ''}</div></div>` : ''}

    <div class="portal-card sem-pad" id="mensagens"><div style="padding:20px 20px 0" class="flex-entre"><span class="rotulo-secao">Mensagens com a oficina</span>
      ${d.mensagens_novas ? `<span class="badge amarelo">${d.mensagens_novas} nova(s)</span>` : ''}</div>
      <div class="conversa" data-conversa style="max-height:360px"><p class="muted pequeno">Carregando...</p></div>
      <div style="padding:0 20px 20px">${caixaEnvio('Escreva para a oficina')}</div></div>

    ${orc ? `<button class="btn btn-secundario" style="width:100%" data-pdf>${icone('arquivo')} Baixar orçamento em PDF</button>` : ''}`;

  // mensagens
  const conv = $('[data-conversa]', el);
  const carregarMsgs = async () => {
    const msgs = await api.get(`/portal/ordens/${id}/mensagens`);
    conv.innerHTML = conversaHtml(msgs, 'cliente');
    conv.scrollTop = conv.scrollHeight;
  };
  await carregarMsgs();
  ligarEnvio(el, (texto) => api.post(`/portal/ordens/${id}/mensagens`, { texto }), carregarMsgs);
  if (query.ver === 'mensagens') $('#mensagens', el).scrollIntoView({ behavior: 'smooth' });

  // visualizador de fotos e vídeos
  $$('[data-ver]', el).forEach((f) => f.addEventListener('click', () => {
    const m = d.midias.find((x) => String(x.id) === f.dataset.ver);
    modal({ titulo: m.legenda || 'Inspeção', tamanho: 'lg',
      corpo: `<div class="visualizador">${m.tipo === 'video' ? `<video src="/api/portal/midias/${m.id}" controls autoplay playsinline></video>` : `<img src="/api/portal/midias/${m.id}" alt="${esc(m.legenda || 'Foto da inspeção')}">`}</div>` });
  }));

  $('[data-pdf]', el)?.addEventListener('click', (e) => comCarregamento(e.currentTarget, () =>
    baixarArquivo(`/portal/ordens/${id}/pdf`, { tipo: 'orcamento' }, true).catch(erro)));

  if (!decidir) return;

  // aprovação item por item
  const atualizar = () => {
    let total = 0;
    let faltam = 0;
    orc.itens.forEach((i) => {
      const v = escolhas[chave(i)];
      const card = $(`[data-item="${chave(i)}"]`, el);
      card.classList.toggle('aprovado', v === true);
      card.classList.toggle('recusado', v === false);
      $('[data-escolha=sim]', card).setAttribute('aria-pressed', String(v === true));
      $('[data-escolha=nao]', card).setAttribute('aria-pressed', String(v === false));
      if (v === true) total += Number(i.valor);
      if (v === null) faltam += 1;
    });
    $('[data-total]', el).textContent = fmt.moeda(total);
    $('[data-faltam]', el).textContent = faltam ? `Falta decidir ${faltam} ${faltam === 1 ? 'item' : 'itens'}.` : 'Tudo decidido. Confira e confirme.';
    $('[data-confirmar]', el).disabled = faltam > 0;
  };
  $$('[data-item]', el).forEach((card) => $$('[data-escolha]', card).forEach((b) => b.addEventListener('click', () => {
    escolhas[card.dataset.item] = b.dataset.escolha === 'sim';
    atualizar();
  })));
  atualizar();
  $('[data-confirmar]', el).addEventListener('click', async (e) => {
    const aprovados = orc.itens.filter((i) => escolhas[chave(i)] === true);
    const total = aprovados.reduce((s, i) => s + Number(i.valor), 0);
    const ok = await confirmar({
      titulo: aprovados.length ? 'Confirmar aprovação' : 'Não aprovar agora',
      mensagem: aprovados.length
        ? `Você aprova ${aprovados.length} de ${orc.itens.length} itens, no total de ${fmt.moeda(total)}. A oficina será avisada na hora.`
        : 'Nenhum item foi aprovado. A oficina vai entrar em contato para conversar com você.',
      botao: aprovados.length ? 'Aprovar' : 'Confirmar',
    });
    if (!ok) return;
    await comCarregamento(e.currentTarget, async () => {
      try {
        const r = await api.post(`/portal/ordens/${id}/orcamento/${orc.id}/decisao`, {
          aprovado: aprovados.length > 0, itens: aprovados.map((i) => ({ tipo: i.tipo, id: i.id })),
        });
        toast(r.message);
        await telaServico(el, id, {});
        window.scrollTo({ top: 0, behavior: 'smooth' });
      } catch (err) { erro(err); }
    });
  });
}

// ------------------------------------------------------------------ pagamentos
async function telaPagamentos(el) {
  const d = await api.get('/portal/pagamentos');
  el.innerHTML = `<h2>Pagamentos</h2>
    <div class="grade g-2" style="gap:12px;margin-bottom:16px">
      <div class="portal-card" style="margin:0"><span class="rotulo-secao">Em aberto</span><div class="mono" style="font-size:22px;margin-top:6px;color:${Number(d.total_aberto) > 0 ? 'var(--ouro)' : 'inherit'}">${fmt.moeda(d.total_aberto)}</div></div>
      <div class="portal-card" style="margin:0"><span class="rotulo-secao">Já pago</span><div class="mono" style="font-size:22px;margin-top:6px">${fmt.moeda(d.total_pago)}</div></div>
    </div>
    ${d.em_aberto.length ? `<div class="portal-card"><span class="rotulo-secao">A pagar</span><ul class="lista-simples" style="margin-top:8px">${d.em_aberto.map((a) => `<li style="padding:12px 0">
      <div class="grow"><a href="#/portal/servicos/${a.os_id}">${esc(a.modelo)} · <span class="mono">${esc(a.numero)}</span></a>
      <small>Total ${fmt.moeda(a.valor_total)} · pago ${fmt.moeda(a.valor_pago)}</small></div><span class="mono" style="color:var(--ouro)">${fmt.moeda(a.saldo)}</span></li>`).join('')}</ul>
      <p class="pequeno muted" style="margin:10px 0 0">O pagamento é feito na oficina (Pix, cartão ou dinheiro). Pagamentos parciais são aceitos.</p></div>` : ''}
    <div class="portal-card"><span class="rotulo-secao">Histórico</span>
      ${d.pagamentos.length ? `<ul class="lista-simples" style="margin-top:8px">${d.pagamentos.map((p) => `<li style="padding:12px 0">
        <div class="grow">${esc(p.forma)} · ${fmt.data(p.data_pagamento)}<small>${esc(p.modelo)} · <span class="mono">${esc(p.numero)}</span></small></div>
        <span class="mono">${fmt.moeda(p.valor)}</span></li>`).join('')}</ul>` : '<p class="muted pequeno" style="margin:8px 0 0">Nenhum pagamento registrado ainda.</p>'}</div>`;
}

// ------------------------------------------------------------------ perfil
async function telaPerfil(el) {
  const p = await api.get('/portal/perfil');
  const camposDados = [
    { nome: 'telefone', rotulo: 'Telefone (WhatsApp)', obrigatorio: true, mascara: 'telefone', col: 12 },
    { nome: 'endereco', rotulo: 'Endereço', col: 12 },
  ];
  const camposSenha = [
    { nome: 'senha_atual', rotulo: 'Senha atual', tipo: 'senha', obrigatorio: true },
    { nome: 'nova_senha', rotulo: 'Nova senha (mínimo 8 caracteres)', tipo: 'senha', obrigatorio: true },
  ];
  el.innerHTML = `<h2>Seu perfil</h2>
    <div class="portal-card"><div class="flex" style="gap:14px"><div class="avatar grande">${esc(fmt.iniciais(p.nome))}</div>
      <div><strong style="font-weight:400;font-size:18px">${esc(p.nome)}</strong><br><small class="muted">${esc(p.email || estado.usuario?.email || '')}</small></div></div></div>
    <div class="portal-card"><span class="rotulo-secao">Contato</span>
      <form data-dados novalidate>${montarCampos(camposDados, p)}<button class="btn btn-primario" type="submit" style="width:100%">${icone('check')} Salvar contato</button></form></div>
    <div class="portal-card"><span class="rotulo-secao">Trocar senha</span>
      <form data-senha novalidate>${montarCampos(camposSenha)}<button class="btn btn-secundario" type="submit" style="width:100%">${icone('cadeado')} Trocar senha</button></form></div>
    <p class="pequeno muted" style="text-align:center">Nome, e-mail e CPF só podem ser alterados pela oficina.<br>Seus dados são tratados conforme a LGPD.</p>
    <button class="btn btn-fantasma" style="width:100%;margin-top:6px" data-sair-perfil>${icone('sair')} Sair</button>`;
  const fDados = $('[data-dados]', el);
  const fSenha = $('[data-senha]', el);
  ativarCampos(fDados);
  ativarCampos(fSenha);
  fDados.addEventListener('submit', async (e) => {
    e.preventDefault();
    let dados;
    try { dados = lerFormulario(fDados, camposDados); } catch (err) { erro(err); return; }
    await comCarregamento($('button[type=submit]', fDados), async () => {
      try { toast((await api.put('/portal/perfil', dados)).message); } catch (err) { erro(err); }
    });
  });
  fSenha.addEventListener('submit', async (e) => {
    e.preventDefault();
    let dados;
    try { dados = lerFormulario(fSenha, camposSenha); } catch (err) { erro(err); return; }
    await comCarregamento($('button[type=submit]', fSenha), async () => {
      try { toast((await api.post('/auth/trocar-senha', dados)).message); fSenha.reset(); } catch (err) { erro(err); }
    });
  });
  $('[data-sair-perfil]', el).addEventListener('click', () => $('[data-sair]')?.click());
}

export default async function portal({ el, tela, params, query }) {
  const telas = {
    inicio: () => telaInicio(el),
    servicos: () => telaServicos(el),
    servico: () => telaServico(el, params[0], query || {}),
    pagamentos: () => telaPagamentos(el),
    perfil: () => telaPerfil(el),
  };
  await (telas[tela] || telas.inicio)();
}
