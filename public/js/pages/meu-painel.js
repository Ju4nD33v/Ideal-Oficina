import { api } from '../api.js';
import { $, abas, esc, icone } from '../ui.js';
import { atividades, kpisMecanico, tabelaOrdens } from './_mecanico_detalhe.js';

export default async function meuPainel({ el, usuario }) {
  if (!usuario.mecanico_id) {
    el.innerHTML = `<div class="card"><div class="vazio"><div class="vazio-ic">${icone('info')}</div><h4>Cadastro de mecânico não vinculado</h4>
      <p>Seu usuário ainda não está vinculado a um cadastro de mecânico. Solicite ao administrador da oficina.</p></div></div>`;
    return;
  }
  const d = await api.get('/dashboard/mecanico');
  const m = d.mecanico;
  el.innerHTML = `
    <div class="cabecalho"><div><h1>Olá, ${esc(usuario.nome.split(' ')[0])}</h1><p>Especialidade: <span class="badge navy sem-ponto">${esc(m.especialidade)}</span></p></div>
      <div class="cabecalho-acoes"><a class="btn btn-secundario" href="#/kanban">${icone('kanban')} Meu quadro</a>
      <a class="btn btn-primario" href="#/disponiveis">${icone('assumir')} Serviços disponíveis ${d.disponiveis ? `<span class="badge sem-ponto" style="background:rgba(0,0,0,.15);color:#1a1408;border-color:transparent">${d.disponiveis}</span>` : ''}</a></div></div>
    ${kpisMecanico(d, `<a class="card kpi" href="#/disponiveis"><div class="kpi-ic laranja">${icone('assumir')}</div><div><div class="rotulo">Disponíveis para assumir</div><div class="valor">${d.disponiveis}</div></div></a>`)}
    <div class="card"><div class="card-corpo" style="padding-bottom:0"><div class="abas">
      <button class="aba ativa" data-aba="andamento">Meus serviços em andamento <span class="badge cinza sem-ponto">${d.em_andamento.length}</span></button>
      <button class="aba" data-aba="concluidas">Concluídos <span class="badge cinza sem-ponto">${d.concluidas.length}</span></button>
      <button class="aba" data-aba="atividades">Minhas atividades</button></div></div>
      <div data-conteudo></div></div>`;
  const telas = {
    andamento: () => tabelaOrdens(d.em_andamento, 'Você não tem serviços em andamento'),
    concluidas: () => tabelaOrdens(d.concluidas, 'Nenhum serviço concluído ainda'),
    atividades: () => atividades(d.atividades),
  };
  const mostrar = (a) => { $('[data-conteudo]', el).innerHTML = telas[a](); };
  abas(el, mostrar);
  mostrar('andamento');
}
