import { $, badgeAtivo, badgeDemo, debounce, esc, fmt, icone, listaPaginada } from '../ui.js';
import { formMecanico } from './_formularios.js';

export default async function mecanicos({ el, ir }) {
  el.innerHTML = `
    <div class="cabecalho"><div><h1>Mecânicos</h1><p>Equipe técnica, especialidades e acesso ao sistema.</p></div>
      <div class="cabecalho-acoes"><button class="btn btn-primario" data-novo>${icone('mais')} Novo mecânico</button></div></div>
    <div class="card">
      <div class="barra-filtros"><div class="campo-busca">${icone('busca')}<input class="input" data-q placeholder="Pesquisar por nome, e-mail ou especialidade"></div>
        <select class="input" data-situacao><option value="ativos">Ativos</option><option value="inativos">Inativos</option><option value="todos">Todos</option></select></div>
      <div data-lista></div>
    </div>`;
  const lista = listaPaginada({
    alvo: $('[data-lista]', el), url: '/mecanicos',
    filtros: () => ({ q: $('[data-q]', el).value, situacao: $('[data-situacao]', el).value }),
    colunas: [
      { titulo: 'ID', render: (m) => `<span class="muted">#${m.id}</span>` },
      { titulo: 'Mecânico', render: (m) => `<div class="flex"><div class="avatar">${esc(fmt.iniciais(m.nome))}</div><div><span class="forte">${esc(m.nome)}</span>${badgeDemo(m.demo)}<span class="sub">${esc(m.email || '')}</span></div></div>` },
      { titulo: 'Especialidade', render: (m) => `<span class="badge navy sem-ponto">${esc(m.especialidade)}</span>` },
      { titulo: 'Telefone', render: (m) => esc(m.telefone || '—') },
      { titulo: 'Em andamento', classe: 'num', render: (m) => m.em_andamento },
      { titulo: 'Concluídas', classe: 'num', render: (m) => m.concluidas },
      { titulo: 'Acesso', render: (m) => (m.usuario_id ? (m.acesso_ativo ? '<span class="badge verde">Com acesso</span>' : '<span class="badge cinza">Bloqueado</span>') : '<span class="badge cinza sem-ponto">Sem acesso</span>') },
      { titulo: 'Situação', render: (m) => badgeAtivo(m.ativo) },
      { titulo: '', classe: 'acoes', render: (m) => `<a class="btn btn-secundario btn-sm" href="#/mecanicos/${m.id}">${icone('olho')} Detalhes</a>` },
    ],
    vazio: { ic: 'chave', titulo: 'Nenhum mecânico encontrado', texto: 'Cadastre os profissionais da equipe para atribuir serviços.' },
    aoClicar: (m) => ir(`#/mecanicos/${m.id}`),
  });
  $('[data-novo]', el).onclick = () => formMecanico(null, (r) => ir(`#/mecanicos/${r.id}`));
  $('[data-q]', el).addEventListener('input', debounce(() => lista.carregar(1)));
  $('[data-situacao]', el).onchange = () => lista.carregar(1);
  lista.carregar(1);
}
