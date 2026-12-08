import { api } from '../api.js';
import { $, $$, abas, ativarCampos, comCarregamento, esc, fmt, icone, lerFormulario, montarCampos, toast } from '../ui.js';
import { formCliente, formVeiculo } from './_formularios.js';

export default async function ordemNova({ el, query, ir }) {
  const [mecanicos, especialidades] = await Promise.all([api.get('/mecanicos/opcoes'), api.get('/mecanicos/especialidades')]);
  let veiculoInicial = null;
  if (query.veiculo) {
    try { const v = (await api.get(`/veiculos/${query.veiculo}`)).veiculo; veiculoInicial = { ...v }; } catch { /* ignora */ }
  }
  const amanha = new Date(Date.now() + 2 * 86400000).toISOString().slice(0, 10);
  const campos = [
    { nome: 'veiculo_id', rotulo: 'Veículo (placa)', tipo: 'busca', busca: 'veiculos', obrigatorio: true, secao: 'Veículo e cliente', col: 8,
      textoInicial: veiculoInicial ? `${veiculoInicial.placa} — ${veiculoInicial.marca} ${veiculoInicial.modelo}` : '', placeholder: 'Digite a placa, modelo ou nome do cliente' },
    { nome: 'km_entrada', rotulo: 'Quilometragem de entrada', tipo: 'number', min: 0, obrigatorio: true, col: 4, secao: 'Veículo e cliente' },
    { nome: 'agendado_para', rotulo: 'Data e hora da entrada', tipo: 'datetime-local', obrigatorio: true, col: 4, secao: 'Veículo e cliente', padrao: `${amanha}T08:00` },
    { nome: 'problema_relatado', rotulo: 'Problema relatado pelo cliente', tipo: 'textarea', obrigatorio: true, linhas: 4, secao: 'Atendimento',
      placeholder: 'Descreva os sintomas informados pelo cliente (ex.: barulho ao frear, luz da injeção acesa...)' },
    { nome: 'previsao_entrega', rotulo: 'Previsão de entrega', tipo: 'date', col: 4, secao: 'Atendimento', padrao: amanha },
    { nome: 'mecanico_id', rotulo: 'Mecânico responsável', tipo: 'select', col: 4, secao: 'Atendimento', vazio: 'Deixar disponível para a equipe',
      opcoes: mecanicos.map((m) => ({ valor: m.id, texto: `${m.nome} (${m.especialidade})` })) },
    { nome: 'especialidade_requerida', rotulo: 'Especialidade requerida', tipo: 'select', col: 4, secao: 'Atendimento', vazio: 'Qualquer especialidade', opcoes: especialidades,
      ajuda: 'Restringe quais mecânicos podem assumir o serviço.' },
    { nome: 'requer_aprovacao', rotulo: 'Exigir aprovação do orçamento pelo cliente antes de executar os serviços', tipo: 'checkbox', padrao: true, secao: 'Atendimento' },
    { nome: 'observacoes', rotulo: 'Observações internas', tipo: 'textarea', linhas: 2, secao: 'Atendimento', placeholder: 'Itens deixados no veículo, avarias, combinados com o cliente...' },
  ];
  el.innerHTML = `
    <div class="cabecalho"><div><div class="trilha"><a href="#/ordens">Ordens de serviço</a> ${icone('direita')} <span>Nova</span></div>
      <h1>Abrir ordem de serviço</h1><p>O número da OS é gerado automaticamente ao salvar.</p></div></div>
    <div class="abas" style="margin-bottom:18px" aria-label="Tipo de entrada">
      <button class="aba" data-aba="agora">${icone('carro')} Veículo na oficina agora</button>
      <button class="aba" data-aba="agendar">${icone('calendario')} Agendar entrada</button></div>
    <div class="grade g-2-1">
      <div class="card"><div class="card-corpo"><form novalidate data-form>${montarCampos(campos, { veiculo_id: veiculoInicial?.id || '', km_entrada: veiculoInicial?.quilometragem ?? '' })}
        <div class="alerta erro" role="alert" hidden data-erro></div>
        <div class="form-acoes"><a class="btn btn-secundario" href="#/ordens">Cancelar</a><button class="btn btn-primario" type="submit">${icone('check')} Abrir OS</button></div></form></div></div>
      <div class="grade" style="align-content:start">
        <div class="card"><div class="card-cab"><h3>Veículo selecionado</h3></div><div class="card-corpo" data-resumo><p class="muted">Selecione um veículo para ver os dados do proprietário.</p></div></div>
        <div class="card"><div class="card-corpo"><h3 style="font-size:14px;margin-bottom:6px">Cliente ou veículo novo?</h3>
          <p class="muted pequeno" style="margin:0 0 12px">Cadastre sem sair desta tela.</p>
          <div class="flex wrap"><button class="btn btn-secundario btn-sm" data-novo-cliente>${icone('clientes')} Novo cliente</button>
          <button class="btn btn-secundario btn-sm" data-novo-veiculo>${icone('carro')} Novo veículo</button></div></div></div>
      </div>
    </div>`;
  const form = $('[data-form]', el);
  ativarCampos(form);
  let agendar = query.agendar === '1';
  const aplicarModo = () => {
    $$('.aba', el).forEach((b) => {
      const ativa = b.dataset.aba === (agendar ? 'agendar' : 'agora');
      b.classList.toggle('ativa', ativa);
      b.setAttribute('aria-selected', String(ativa));
    });
    $('[data-campo=km_entrada]', form).hidden = agendar;
    $('[data-campo=agendado_para]', form).hidden = !agendar;
    $('button[type=submit]', form).innerHTML = `${icone(agendar ? 'calendario' : 'check')} ${agendar ? 'Agendar entrada' : 'Abrir OS'}`;
  };
  abas(el, (aba) => { agendar = aba === 'agendar'; aplicarModo(); });
  aplicarModo();
  const resumo = (v) => {
    $('[data-resumo]', el).innerHTML = `<div class="flex" style="margin-bottom:10px">${fmt.placa(v.placa)}<strong>${esc(v.marca)} ${esc(v.modelo)}</strong></div>
      <div class="dl" style="grid-template-columns:1fr 1fr"><div><span>Proprietário</span><strong>${esc(v.cliente_nome)}</strong></div>
      <div><span>KM registrado</span><strong>${fmt.numero(v.quilometragem)}</strong></div></div>`;
    if (!form.elements.km_entrada.value) form.elements.km_entrada.value = v.quilometragem || 0;
  };
  if (veiculoInicial) resumo(veiculoInicial);
  form.addEventListener('selecionado', (e) => { if (e.target.dataset.combo === 'veiculos') { form.elements.km_entrada.value = e.detail.quilometragem || 0; resumo(e.detail); } });
  $('[data-novo-cliente]', el).onclick = () => formCliente(null, () => {});
  $('[data-novo-veiculo]', el).onclick = () => formVeiculo(null, async (r) => {
    const v = (await api.get(`/veiculos/${r.id}`)).veiculo;
    form.elements.veiculo_id.value = v.id;
    form.querySelector('[data-combo] input[type=text]').value = `${v.placa} — ${v.marca} ${v.modelo}`;
    form.elements.km_entrada.value = v.quilometragem || 0;
    resumo(v);
  });
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const caixa = $('[data-erro]', form);
    caixa.hidden = true;
    let dados;
    const ativos = campos.filter((c) => c.nome !== (agendar ? 'km_entrada' : 'agendado_para'));
    try { dados = lerFormulario(form, ativos); } catch (err) { caixa.textContent = err.message; caixa.hidden = false; return; }
    dados.veiculo_id = Number(dados.veiculo_id);
    dados.mecanico_id = dados.mecanico_id ? Number(dados.mecanico_id) : null;
    if (agendar) {
      if (new Date(dados.agendado_para) < new Date(Date.now() - 3600000)) {
        caixa.textContent = 'Escolha uma data de agendamento a partir de agora.'; caixa.hidden = false; return;
      }
      dados.km_entrada = 0;
    } else {
      dados.agendado_para = null;
    }
    await comCarregamento($('button[type=submit]', form), async () => {
      try { const r = await api.post('/ordens', dados); toast(r.message); ir(`#/ordens/${r.id}`); }
      catch (err) { caixa.textContent = err.message; caixa.hidden = false; }
    });
  });
  if (query.cliente && !veiculoInicial) {
    const input = form.querySelector('[data-combo] input[type=text]');
    try { const c = (await api.get(`/clientes/${query.cliente}`)).cliente; input.value = c.nome; input.focus(); } catch { /* ignora */ }
  }
}
