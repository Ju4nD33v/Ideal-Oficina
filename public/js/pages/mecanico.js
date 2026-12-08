import { api } from '../api.js';
import { $, abas, badgeAtivo, badgeDemo, esc, fmt, icone } from '../ui.js';
import { formMecanico } from './_formularios.js';
import { atividades, kpisMecanico, tabelaOrdens } from './_mecanico_detalhe.js';

export default async function mecanico({ el, params, ir }) {
  const d = await api.get(`/mecanicos/${params[0]}`);
  const m = d.mecanico;
  const recarregar = () => mecanico({ el, params, ir });
  el.innerHTML = `
    <div class="cabecalho"><div><div class="trilha"><a href="#/mecanicos">Mecânicos</a> ${icone('direita')} <span>#${m.id}</span></div>
      <h1>${esc(m.nome)}${badgeDemo(m.demo)}</h1><p><span class="badge navy sem-ponto">${esc(m.especialidade)}</span> ${badgeAtivo(m.ativo)}
      ${m.usuario_id ? (m.acesso_ativo ? '<span class="badge verde">Acesso ao sistema</span>' : '<span class="badge cinza">Acesso bloqueado</span>') : '<span class="badge cinza sem-ponto">Sem acesso ao sistema</span>'}</p></div>
      <div class="cabecalho-acoes"><button class="btn btn-secundario" data-editar>${icone('editar')} Editar</button></div></div>
    ${kpisMecanico(d)}
    <div class="grade g-1-2">
      <div class="card"><div class="card-cab"><h3>Dados</h3></div><div class="card-corpo"><div class="dl" style="grid-template-columns:1fr">
        <div><span>E-mail</span><strong>${esc(m.email || '—')}</strong></div><div><span>Telefone</span><strong>${esc(m.telefone || '—')}</strong></div>
        <div><span>Contratação</span><strong>${fmt.data(m.data_contratacao)}</strong></div><div><span>Valor da hora</span><strong>${fmt.moeda(m.valor_hora)}</strong></div>
        <div><span>Último acesso</span><strong>${m.ultimo_login ? fmt.dataHora(m.ultimo_login) : '—'}</strong></div>
      </div></div></div>
      <div class="card"><div class="card-corpo" style="padding-bottom:0"><div class="abas">
        <button class="aba ativa" data-aba="andamento">Em andamento <span class="badge cinza sem-ponto">${d.em_andamento.length}</span></button>
        <button class="aba" data-aba="concluidas">Concluídos <span class="badge cinza sem-ponto">${d.concluidas.length}</span></button>
        <button class="aba" data-aba="todas">Todos atribuídos <span class="badge cinza sem-ponto">${d.todas.length}</span></button>
        <button class="aba" data-aba="atividades">Histórico de atividades</button></div></div>
        <div data-conteudo></div></div>
    </div>`;
  const telas = {
    andamento: () => tabelaOrdens(d.em_andamento, 'Nenhum serviço em andamento'),
    concluidas: () => tabelaOrdens(d.concluidas, 'Nenhum serviço concluído'),
    todas: () => tabelaOrdens(d.todas, 'Nenhum serviço atribuído'),
    atividades: () => atividades(d.atividades),
  };
  const mostrar = (a) => { $('[data-conteudo]', el).innerHTML = telas[a](); };
  abas(el, mostrar);
  mostrar('andamento');
  $('[data-editar]', el).onclick = () => formMecanico(m, recarregar);
}
