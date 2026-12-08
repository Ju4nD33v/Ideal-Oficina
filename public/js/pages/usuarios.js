import { api } from '../api.js';
import { $, $$, badgeAtivo, comCarregamento, erro, esc, fmt, formModal, icone, modal, tabela } from '../ui.js';

export default async function usuarios({ el, usuario }) {
  const carregar = async () => {
    const d = await api.get('/usuarios');
    el.innerHTML = `
      <div class="cabecalho"><div><h1>Usuários e acessos</h1><p>Contas de acesso, perfis e permissões. Mecânicos também podem ganhar acesso pela tela de Mecânicos.</p></div>
        <div class="cabecalho-acoes"><button class="btn btn-primario" data-novo>${icone('mais')} Novo usuário</button></div></div>
      ${d.solicitacoes_senha.length ? `<div class="card mb"><div class="card-cab"><div><h3>Solicitações de redefinição de senha</h3><p>Gere o link e envie ao usuário (WhatsApp, e-mail, etc.).</p></div></div>
        <ul class="lista-simples">${d.solicitacoes_senha.map((s) => `<li><div class="grow"><b>${esc(s.nome)}</b><small>${esc(s.email)} · solicitado ${fmt.relativo(s.criado_em)}</small></div>
          <button class="btn btn-secundario btn-sm" data-link="${s.usuario_id}">${icone('link')} Gerar link</button></li>`).join('')}</ul></div>` : ''}
      <div class="grade g-2 mb">
        <div class="card"><div class="card-corpo"><div class="flex"><span class="ic-alerta azul">${icone('escudo')}</span><div><b>Administrador</b><div class="muted pequeno">Acesso completo: cadastros, ordens, estoque, financeiro, relatórios, usuários e configurações.</div></div></div></div></div>
        <div class="card"><div class="card-corpo"><div class="flex"><span class="ic-alerta laranja">${icone('chave')}</span><div><b>Mecânico</b><div class="muted pequeno">Painel próprio, ordens atribuídas, assumir serviços, diagnóstico, serviços, peças, horas e andamento.</div></div></div></div></div>
      </div>
      <div class="card">${tabela({ linhas: d.usuarios, colunas: [
        { titulo: 'Usuário', render: (u) => `<div class="flex"><div class="avatar">${esc(fmt.iniciais(u.nome))}</div><div><span class="forte">${esc(u.nome)}</span>${u.id === usuario.id ? ' <span class="badge azul sem-ponto">Você</span>' : ''}<span class="sub">${esc(u.email)}</span></div></div>` },
        { titulo: 'Perfil', render: (u) => (u.perfil === 'admin' ? '<span class="badge navy sem-ponto">Administrador</span>' : `<span class="badge laranja sem-ponto">Mecânico</span>${u.mecanico_id ? ` <a class="pequeno" href="#/mecanicos/${u.mecanico_id}">cadastro</a>` : ' <span class="badge amarelo">Sem cadastro de mecânico</span>'}`) },
        { titulo: 'Último acesso', render: (u) => (u.ultimo_login ? fmt.dataHora(u.ultimo_login) : '<span class="muted">Nunca</span>') },
        { titulo: 'Situação', render: (u) => badgeAtivo(u.ativo) },
        { titulo: '', classe: 'acoes', render: (u) => `<button class="btn-icone sm" data-link="${u.id}" title="Gerar link de redefinição de senha">${icone('link')}</button><button class="btn-icone sm" data-editar="${u.id}" title="Editar">${icone('editar')}</button>` },
      ] })}</div>`;
    $('[data-novo]', el).onclick = () => form(null);
    $$('[data-editar]', el).forEach((b) => b.addEventListener('click', () => form(d.usuarios.find((u) => String(u.id) === b.dataset.editar))));
    $$('[data-link]', el).forEach((b) => b.addEventListener('click', () => comCarregamento(b, async () => {
      try {
        const r = await api.post(`/usuarios/${b.dataset.link}/link-senha`);
        const m = modal({ titulo: 'Link de redefinição de senha', subtitulo: r.message, tamanho: 'sm',
          corpo: `<div class="campo"><input class="input" readonly value="${esc(r.link)}" data-link-txt></div>`,
          rodape: `<button class="btn btn-primario" data-copiar>${icone('check')} Copiar link</button>` });
        $('[data-copiar]', m.el).onclick = async () => {
          const inp = $('[data-link-txt]', m.el); inp.select();
          try { await navigator.clipboard.writeText(inp.value); } catch { document.execCommand('copy'); }
          $('[data-copiar]', m.el).innerHTML = `${icone('check')} Copiado!`;
        };
        carregar();
      } catch (e) { erro(e); }
    })));
  };
  const form = (u) => formModal({
    titulo: u ? 'Editar usuário' : 'Novo usuário', subtitulo: u?.email || 'Crie um acesso individual ao sistema.',
    campos: [
      { nome: 'nome', rotulo: 'Nome', obrigatorio: true, col: 6 }, { nome: 'email', rotulo: 'E-mail', tipo: 'email', obrigatorio: true, col: 6 },
      { nome: 'perfil', rotulo: 'Perfil de acesso', tipo: 'select', vazio: false, col: 6, opcoes: [{ valor: 'admin', texto: 'Administrador' }, { valor: 'mecanico', texto: 'Mecânico' }] },
      { nome: 'ativo', rotulo: 'Usuário ativo', tipo: 'checkbox', col: 6, padrao: true },
      { nome: 'senha', rotulo: u ? 'Nova senha (opcional)' : 'Senha inicial', tipo: 'senha', obrigatorio: !u, ajuda: 'Mínimo de 8 caracteres, com letras e números.' },
    ],
    valores: u ? { ...u, ativo: !!u.ativo } : { perfil: 'mecanico', ativo: true },
    enviar: async (dados) => {
      if (!dados.senha) delete dados.senha;
      const r = u ? await api.put(`/usuarios/${u.id}`, dados) : await api.post('/usuarios', dados);
      carregar(); return r;
    },
  });
  await carregar();
}
