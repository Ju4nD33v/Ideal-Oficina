// Usuários e permissões (administrador): perfis com permissões configuráveis, equipe, clientes com acesso
// ao portal, convites e links de redefinição de senha.
import { api } from '../api.js';
import { recarregarUsuario } from '../app.js';
import {
  $, $$, abas, badgeAtivo, chaveLiga, comCarregamento, confirmar, copiarTexto, erro, esc, fmt, formModal, icone, modal,
  PERFIL_NOME, tabela, toast, vazio,
} from '../ui.js';

const PERFIS = [
  { chave: 'admin', nome: 'Administrador', ic: 'escudo', entra: 'computador', texto: 'Gestão completa: dados da oficina, usuários, preços, estoque, financeiro e auditoria.' },
  { chave: 'mecanico', nome: 'Mecânico', ic: 'chave', entra: 'computador ou tablet', texto: 'Opera o pátio: cria e move OS, faz a inspeção, monta o orçamento e dá baixa em peças.' },
  { chave: 'cliente', nome: 'Cliente', ic: 'telefone', entra: 'celular', texto: 'Acompanha o carro, vê fotos da inspeção, aprova o orçamento item a item e vê os pagamentos.' },
];

const CLIENTE_VE = [
  ['Ordens de serviço', 'Somente as suas, para leitura, com o andamento passo a passo'],
  ['Inspeção', 'Vê as fotos e vídeos e responde por mensagem'],
  ['Orçamento', 'Aprova ou recusa cada item'],
  ['Preços', 'Somente o que foi orçado para o seu carro'],
  ['Pagamentos', 'Somente os seus'],
  ['Veículos e dados', 'Somente os seus; pode atualizar telefone e endereço'],
];

export function mostrarLink(titulo, r) {
  const m = modal({
    titulo, subtitulo: r.message, tamanho: 'sm',
    corpo: `<div class="campo"><label for="link-gerado">Link de acesso</label><input class="input mono" id="link-gerado" readonly value="${esc(r.link)}"></div>
      <p class="pequeno muted" style="margin:12px 0 0">Envie o link pelo canal que preferir. Ele é de uso único e expira automaticamente.</p>`,
    rodape: `${r.whatsapp ? `<a class="btn btn-secundario" href="${esc(r.whatsapp)}" target="_blank" rel="noopener">${icone('whatsapp')} Enviar no WhatsApp</a>` : ''}
      <button class="btn btn-primario" data-copiar>${icone('copiar')} Copiar link</button>`,
  });
  $('[data-copiar]', m.el).onclick = () => copiarTexto(r.link);
}

export function abrirConvite(aoConcluir) {
  return formModal({
    titulo: 'Convidar membro da equipe',
    subtitulo: 'A pessoa recebe um link para criar a própria senha (válido por 7 dias).',
    campos: [
      { nome: 'nome', rotulo: 'Nome completo', obrigatorio: true, col: 6 },
      { nome: 'email', rotulo: 'E-mail', tipo: 'email', obrigatorio: true, col: 6 },
      { nome: 'perfil', rotulo: 'Perfil', tipo: 'select', vazio: false, col: 6, opcoes: [{ valor: 'mecanico', texto: 'Mecânico' }, { valor: 'admin', texto: 'Administrador' }] },
      { nome: 'cargo', rotulo: 'Cargo', col: 6, placeholder: 'Ex.: chefe de oficina, recepção', vazioComo: null },
      { nome: 'especialidade', rotulo: 'Especialidade (mecânicos)', col: 12, placeholder: 'Ex.: Freios, Injeção eletrônica', vazioComo: null },
    ],
    valores: { perfil: 'mecanico' },
    botao: 'Gerar convite',
    enviar: async (dados) => {
      const r = await api.post('/usuarios/convite', dados);
      setTimeout(() => { mostrarLink('Convite criado', r); aoConcluir?.(); }, 50);
      return { message: 'Convite criado.' };
    },
  });
}

export default async function usuarios({ el, usuario, query }) {
  let aba = query.aba || 'perfis';
  let perfilAberto = 'mecanico';

  const carregar = async () => {
    const [d, perms] = await Promise.all([api.get('/usuarios'), api.get('/usuarios/permissoes')]);
    el.innerHTML = `
      <div class="cabecalho entrada"><div><span class="rotulo-secao">administração</span><h1>Usuários e <em>permissões</em></h1>
        <p>Defina o que cada perfil pode fazer. As regras valem no servidor, para todas as telas.</p></div>
        <div class="cabecalho-acoes"><button class="btn btn-primario" data-convidar>${icone('convite')} Convidar membro da equipe</button></div></div>
      ${d.solicitacoes_senha.length ? `<div class="card mb destaque"><div class="card-cab"><div><h3>Pedidos de redefinição de senha</h3>
        <p>Sem e-mail configurado, gere o link e envie à pessoa (WhatsApp, e-mail etc.).</p></div></div>
        <ul class="lista-simples">${d.solicitacoes_senha.map((s) => `<li><div class="grow">${esc(s.nome)}<small>${esc(s.email)} · solicitado ${fmt.relativo(s.criado_em)}</small></div>
          <button class="btn btn-secundario btn-sm" data-link="${s.usuario_id}">${icone('link')} Gerar link</button></li>`).join('')}</ul></div>` : ''}
      <div class="abas" role="tablist">
        <button class="aba" data-aba="perfis">Perfis</button>
        <button class="aba" data-aba="equipe">Usuários <span class="badge sem-ponto">${d.contagem.admin + d.contagem.mecanico}</span></button>
        <button class="aba" data-aba="clientes">Clientes com acesso <span class="badge sem-ponto">${d.contagem.cliente}</span></button>
      </div>
      <section data-painel="perfis">
        <div class="grade g-3 mb">${PERFIS.map((p) => `
          <button class="perfil-card" data-perfil="${p.chave}" aria-pressed="false">
            <div class="flex-entre"><span class="ic-alerta amarelo">${icone(p.ic)}</span>
              <span class="badge sem-ponto">${p.chave === 'admin' ? d.contagem.admin : p.chave === 'mecanico' ? d.contagem.mecanico : d.contagem.cliente} pessoa(s)</span></div>
            <h4>${p.nome}</h4><p>${p.texto}</p>
            <p style="margin-top:12px" class="pequeno">Entra por: <span class="ouro">${p.entra}</span></p></button>`).join('')}</div>
        <div class="card" data-editor></div>
      </section>
      <section data-painel="equipe"><div class="card">${tabela({ linhas: d.usuarios, colunas: [
        { titulo: 'Pessoa', render: (u) => `<div class="flex"><div class="avatar">${esc(fmt.iniciais(u.nome))}</div><div><span class="forte">${esc(u.nome)}</span>${u.id === usuario.id ? ' <span class="badge ouro sem-ponto">você</span>' : ''}<span class="sub">${esc(u.email)}</span></div></div>` },
        { titulo: 'Perfil', render: (u) => `<span class="badge ${u.perfil === 'admin' ? 'ouro' : 'azul'} sem-ponto">${PERFIL_NOME[u.perfil]}</span>${u.cargo ? `<span class="sub">${esc(u.cargo)}</span>` : ''}` },
        { titulo: 'Cadastro', render: (u) => (u.perfil === 'mecanico' ? (u.mecanico_id ? `<a href="#/mecanicos/${u.mecanico_id}">ficha do mecânico</a>` : '<span class="badge amarelo">sem ficha</span>') : '<span class="muted">—</span>') },
        { titulo: 'Último acesso', render: (u) => (u.ultimo_login ? fmt.dataHora(u.ultimo_login) : '<span class="muted">Nunca</span>') },
        { titulo: 'Situação', render: (u) => badgeAtivo(u.ativo) },
        { titulo: '', classe: 'acoes', render: (u) => `<button class="btn-icone sm" data-link="${u.id}" title="Gerar link de redefinição de senha" aria-label="Gerar link de senha para ${esc(u.nome)}">${icone('link')}</button><button class="btn-icone sm" data-editar="${u.id}" title="Editar" aria-label="Editar ${esc(u.nome)}">${icone('editar')}</button>` },
      ] })}<div class="card-corpo" style="border-top:1px solid var(--borda)"><button class="btn btn-secundario btn-sm" data-novo>${icone('mais')} Criar usuário com senha inicial</button></div></div></section>
      <section data-painel="clientes"><div class="card">${d.clientes.length ? tabela({ linhas: d.clientes, colunas: [
        { titulo: 'Cliente', render: (c) => `<a class="forte" href="#/clientes/${c.cliente_id}">${esc(c.nome)}</a><span class="sub">${esc(c.email)}</span>` },
        { titulo: 'Telefone', render: (c) => esc(c.telefone || '—') },
        { titulo: 'Veículos', classe: 'num', render: (c) => c.qtd_veiculos },
        { titulo: 'Último acesso', render: (c) => (c.ultimo_login ? fmt.dataHora(c.ultimo_login) : '<span class="muted">Ainda não entrou</span>') },
        { titulo: 'Situação', render: (c) => badgeAtivo(c.ativo) },
        { titulo: '', classe: 'acoes', render: (c) => `<button class="btn-icone sm" data-link="${c.id}" title="Gerar novo link de acesso" aria-label="Gerar link para ${esc(c.nome)}">${icone('link')}</button>${c.ativo ? `<button class="btn-icone sm perigo" data-revogar="${c.cliente_id}" title="Revogar acesso" aria-label="Revogar acesso de ${esc(c.nome)}">${icone('bloqueio')}</button>` : ''}` },
      ] }) : vazio({ ic: 'telefone', titulo: 'Nenhum cliente com acesso ao portal', texto: 'Abra a ficha de um cliente e use "Dar acesso ao portal" para enviar o convite.', acao: '<a class="btn btn-primario btn-sm" href="#/clientes">Ir para clientes</a>' })}</div></section>`;

    abas(el, (nova) => { aba = nova; });
    $(`[data-aba="${aba}"]`, el)?.click();
    $('[data-convidar]', el).onclick = () => abrirConvite(carregar);
    $('[data-novo]', el).onclick = () => form(null);
    $$('[data-editar]', el).forEach((b) => b.addEventListener('click', () => form(d.usuarios.find((u) => String(u.id) === b.dataset.editar))));
    $$('[data-link]', el).forEach((b) => b.addEventListener('click', () => comCarregamento(b, async () => {
      try { mostrarLink('Link para criar ou redefinir a senha', await api.post(`/usuarios/${b.dataset.link}/link-senha`)); carregar(); } catch (e) { erro(e); }
    })));
    $$('[data-revogar]', el).forEach((b) => b.addEventListener('click', async () => {
      if (!await confirmar({ titulo: 'Revogar acesso ao portal', perigo: true, botao: 'Revogar', mensagem: 'O cliente deixa de entrar no portal imediatamente. O histórico continua salvo.' })) return;
      try { toast((await api.del(`/clientes/${b.dataset.revogar}/acesso`)).message); carregar(); } catch (e) { erro(e); }
    }));
    $$('[data-perfil]', el).forEach((b) => b.addEventListener('click', () => { perfilAberto = b.dataset.perfil; editor(perms); }));
    editor(perms);
  };

  // Editor do perfil escolhido. Só o perfil Mecânico tem permissões configuráveis.
  const editor = (perms) => {
    $$('[data-perfil]', el).forEach((b) => {
      const ativo = b.dataset.perfil === perfilAberto;
      b.classList.toggle('ativo', ativo); b.setAttribute('aria-pressed', String(ativo));
    });
    const caixa = $('[data-editor]', el);
    if (perfilAberto === 'admin') {
      caixa.innerHTML = `<div class="card-cab"><div><h3>Perfil Administrador</h3><p>Acesso completo. Não é possível restringir o administrador.</p></div></div>
        <div class="card-corpo"><p class="muted" style="margin:0">O administrador edita dados da oficina, usuários e permissões, preços, estoque e fornecedores,
          vê o financeiro completo e a auditoria. Para criar outro administrador, use "Convidar membro da equipe".</p></div>`;
      return;
    }
    if (perfilAberto === 'cliente') {
      caixa.innerHTML = `<div class="card-cab"><div><h3>Perfil Cliente</h3><p>O cliente nunca vê dados de outros clientes, custos ou margens.</p></div></div>
        <ul class="lista-simples">${CLIENTE_VE.map(([a, b]) => `<li><span class="marca-ok" style="color:var(--ouro)">${icone('check')}</span><div class="grow">${a}<small>${b}</small></div></li>`).join('')}</ul>`;
      return;
    }
    caixa.innerHTML = `<div class="card-cab"><div><span class="rotulo-secao" style="margin:0 0 4px">editando perfil</span><h3>Mecânico · gestão</h3>
        <p>Valem para todos os mecânicos. O mecânico responsável por uma OS sempre pode trabalhar nela.</p></div></div>
      <form data-perms>${perms.map((g) => `<div class="perm-grupo"><h5>${esc(g.grupo)}</h5>${g.itens.map((i) => `
        <label class="perm-linha"><span>${esc(i.rotulo)}${i.valor !== i.padrao ? ' <span class="badge ouro sem-ponto" title="Diferente do padrão">alterado</span>' : ''}</span>
          ${chaveLiga({ nome: i.chave, marcado: i.valor, rotulo: i.rotulo })}</label>`).join('')}</div>`).join('')}
        <div class="modal-rodape" style="border-radius:0 0 20px 20px">
          <button type="button" class="btn btn-fantasma" data-padrao>Restaurar padrão</button>
          <span style="flex:1"></span>
          <button type="button" class="btn btn-secundario" data-cancelar>Cancelar</button>
          <button type="submit" class="btn btn-primario">${icone('check')} Salvar permissões</button></div></form>`;
    const f = $('[data-perms]', caixa);
    $('[data-cancelar]', f).onclick = () => editor(perms);
    $('[data-padrao]', f).onclick = () => perms.forEach((g) => g.itens.forEach((i) => { f.elements[i.chave].checked = i.padrao; }));
    f.addEventListener('submit', (e) => {
      e.preventDefault();
      const valores = {};
      perms.forEach((g) => g.itens.forEach((i) => { valores[i.chave] = f.elements[i.chave].checked; }));
      comCarregamento($('button[type=submit]', f), async () => {
        try { toast((await api.put('/usuarios/permissoes', { permissoes: valores })).message); await recarregarUsuario(); carregar(); } catch (err) { erro(err); }
      });
    });
  };

  const form = (u) => formModal({
    titulo: u ? 'Editar usuário' : 'Novo usuário', subtitulo: u?.email || 'Crie um acesso com senha inicial (a pessoa pode trocá-la depois).',
    campos: [
      { nome: 'nome', rotulo: 'Nome', obrigatorio: true, col: 6 }, { nome: 'email', rotulo: 'E-mail', tipo: 'email', obrigatorio: true, col: 6 },
      { nome: 'perfil', rotulo: 'Perfil de acesso', tipo: 'select', vazio: false, col: 6, opcoes: [{ valor: 'admin', texto: 'Administrador' }, { valor: 'mecanico', texto: 'Mecânico' }] },
      { nome: 'cargo', rotulo: 'Cargo', col: 6, vazioComo: null },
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
