// Inicialização do site: sessão, navegação por perfil, menu, busca global e notificações.
// Três visualizações: administrador (gestão completa), mecânico (operação do pátio) e cliente (portal no celular).
import { api, definirAoExpirar } from './api.js';
import { $, $$, debounce, esc, fmt, icone, PERFIL_NOME, STATUS_NOME, toast, vazio } from './ui.js';

export const estado = { usuario: null, oficina: 'Ideal Oficina', unidade: '', logo: '', modoDemo: false };

// Itens do menu. "perm" esconde o item quando o mecânico não tem a permissão (o servidor também bloqueia).
const MENU_ADMIN = [
  { titulo: 'Visão geral' },
  { rota: 'painel', nome: 'Visão geral', ic: 'painel' },
  { titulo: 'Operação' },
  { rota: 'patio', nome: 'Pátio', ic: 'patio' },
  { rota: 'ordens', nome: 'Ordens de serviço', ic: 'os' },
  { rota: 'agenda', nome: 'Agenda', ic: 'calendario' },
  { rota: 'clientes', nome: 'Clientes', ic: 'clientes' },
  { rota: 'veiculos', nome: 'Veículos', ic: 'carro' },
  { rota: 'mensagens', nome: 'Mensagens', ic: 'mensagem', contador: 'mensagens' },
  { titulo: 'Gestão' },
  { rota: 'usuarios', nome: 'Usuários e permissões', ic: 'escudo' },
  { rota: 'mecanicos', nome: 'Mecânicos', ic: 'chave' },
  { rota: 'servicos-precos', nome: 'Serviços e preços', ic: 'etiqueta' },
  { rota: 'estoque', nome: 'Peças e fornecedores', ic: 'caixa' },
  { rota: 'financeiro', nome: 'Financeiro', ic: 'carteira' },
  { rota: 'relatorios', nome: 'Relatórios', ic: 'grafico' },
  { rota: 'configuracoes', nome: 'Dados da oficina', ic: 'predio' },
  { rota: 'auditoria', nome: 'Auditoria', ic: 'historico' },
];
const MENU_MECANICO = [
  { titulo: 'Oficina' },
  { rota: 'patio', nome: 'Pátio', ic: 'patio' },
  { rota: 'ordens', nome: 'Ordens de serviço', ic: 'os' },
  { rota: 'agenda', nome: 'Agenda', ic: 'calendario' },
  { rota: 'clientes', nome: 'Clientes e veículos', ic: 'clientes' },
  { rota: 'estoque', nome: 'Estoque de peças', ic: 'caixa' },
  { rota: 'servicos-precos', nome: 'Serviços e preços', ic: 'etiqueta' },
  { rota: 'caixa', nome: 'Caixa do dia', ic: 'dinheiro', perm: ['caixa_dia', 'comissao_propria'] },
  { rota: 'mensagens', nome: 'Mensagens', ic: 'mensagem', contador: 'mensagens' },
  { titulo: 'Meu trabalho' },
  { rota: 'meu-painel', nome: 'Meu painel', ic: 'painel' },
  { rota: 'disponiveis', nome: 'Serviços disponíveis', ic: 'assumir' },
  { rota: 'financeiro', nome: 'Financeiro', ic: 'carteira', perm: ['relatorios'] },
  { rota: 'relatorios', nome: 'Relatórios', ic: 'grafico', perm: ['relatorios'] },
];

// Cada rota carrega o módulo da tela. "perfis" limita quem abre; "perm" exige uma das permissões do mecânico.
const EQUIPE = ['admin', 'mecanico'];
const ROTAS = [
  { padrao: /^login$/, modulo: 'login', publica: true },
  { padrao: /^esqueci-senha$/, modulo: 'login', publica: true, modo: 'esqueci' },
  { padrao: /^redefinir-senha$/, modulo: 'login', publica: true, modo: 'redefinir' },
  { padrao: /^configurar$/, modulo: 'login', publica: true, modo: 'configurar' },
  { padrao: /^painel$/, modulo: 'painel', perfis: ['admin'], menu: 'painel' },
  { padrao: /^meu-painel$/, modulo: 'meu-painel', perfis: ['mecanico'], menu: 'meu-painel' },
  { padrao: /^disponiveis$/, modulo: 'disponiveis', perfis: ['mecanico'], menu: 'disponiveis' },
  { padrao: /^patio$/, modulo: 'patio', perfis: EQUIPE, menu: 'patio' },
  { padrao: /^kanban$/, redirecionar: '#/patio' },
  { padrao: /^agenda$/, modulo: 'agenda', perfis: EQUIPE, menu: 'agenda' },
  { padrao: /^mensagens$/, modulo: 'mensagens', perfis: EQUIPE, menu: 'mensagens' },
  { padrao: /^clientes$/, modulo: 'clientes', perfis: EQUIPE, menu: 'clientes' },
  { padrao: /^clientes\/(\d+)$/, modulo: 'cliente', perfis: EQUIPE, menu: 'clientes' },
  { padrao: /^veiculos$/, modulo: 'veiculos', perfis: EQUIPE, menu: 'veiculos' },
  { padrao: /^veiculos\/(\d+)$/, modulo: 'veiculo', perfis: EQUIPE, menu: 'veiculos' },
  { padrao: /^mecanicos$/, modulo: 'mecanicos', perfis: ['admin'], menu: 'mecanicos' },
  { padrao: /^mecanicos\/(\d+)$/, modulo: 'mecanico', perfis: ['admin'], menu: 'mecanicos' },
  { padrao: /^ordens$/, modulo: 'ordens', perfis: EQUIPE, menu: 'ordens' },
  { padrao: /^ordens\/nova$/, modulo: 'ordem-nova', perfis: EQUIPE, perm: ['os_editar'], menu: 'ordens' },
  { padrao: /^ordens\/(\d+)$/, modulo: 'ordem', perfis: EQUIPE, menu: 'ordens' },
  { padrao: /^estoque$/, modulo: 'estoque', perfis: EQUIPE, menu: 'estoque' },
  { padrao: /^servicos-precos$/, modulo: 'servicos-precos', perfis: EQUIPE, menu: 'servicos-precos' },
  { padrao: /^caixa$/, modulo: 'caixa', perfis: EQUIPE, perm: ['caixa_dia', 'comissao_propria'], menu: 'caixa' },
  { padrao: /^financeiro$/, modulo: 'financeiro', perfis: EQUIPE, perm: ['relatorios'], menu: 'financeiro' },
  { padrao: /^relatorios$/, modulo: 'relatorios', perfis: EQUIPE, perm: ['relatorios'], menu: 'relatorios' },
  { padrao: /^auditoria$/, modulo: 'auditoria', perfis: ['admin'], menu: 'auditoria' },
  { padrao: /^usuarios$/, modulo: 'usuarios', perfis: ['admin'], menu: 'usuarios' },
  { padrao: /^configuracoes$/, modulo: 'configuracoes', perfis: ['admin'], menu: 'configuracoes' },
  { padrao: /^perfil$/, modulo: 'perfil', perfis: EQUIPE },
  // Portal do cliente
  { padrao: /^portal$/, modulo: 'portal', perfis: ['cliente'], portal: 'inicio' },
  { padrao: /^portal\/servicos$/, modulo: 'portal', perfis: ['cliente'], portal: 'servicos' },
  { padrao: /^portal\/servicos\/(\d+)$/, modulo: 'portal', perfis: ['cliente'], portal: 'servico' },
  { padrao: /^portal\/pagamentos$/, modulo: 'portal', perfis: ['cliente'], portal: 'pagamentos' },
  { padrao: /^portal\/perfil$/, modulo: 'portal', perfis: ['cliente'], portal: 'perfil' },
];

export const pode = (chave) => {
  const u = estado.usuario;
  if (!u) return false;
  if (u.perfil === 'admin') return true;
  return Boolean(u.permissoes?.[chave]);
};
const podeAlguma = (lista) => !lista || lista.some(pode);

export const inicio = () => ({ admin: '#/painel', mecanico: '#/patio', cliente: '#/portal' }[estado.usuario?.perfil] || '#/login');
export const ir = (hash) => { if (location.hash === hash) rotear(); else location.hash = hash; };

function lerHash() {
  const bruto = location.hash.replace(/^#\/?/, '');
  const [caminho, qs] = bruto.split('?');
  return { caminho: caminho || '', query: Object.fromEntries(new URLSearchParams(qs || '')) };
}

export const descricaoPerfil = (u) => {
  if (u.perfil === 'admin') return u.cargo ? `Administrador · ${u.cargo}` : 'Administrador';
  if (u.perfil === 'mecanico') return `Mecânico${u.cargo ? ' · ' + u.cargo.toLowerCase() : u.especialidade ? ' · ' + u.especialidade.toLowerCase() : ''}`;
  return PERFIL_NOME[u.perfil] || '';
};
const marcaHtml = () => `<img src="${esc(estado.logo || '/img/logo.svg')}" alt="" style="border-radius:50%;object-fit:cover">
  <div class="marca-texto"><strong>${esc(estado.oficina.replace(/\s+oficina$/i, '')) || 'ideal'}<span> oficina</span></strong><small>gestão automotiva</small></div>`;

// Aviso fixo no site de demonstração.
const faixaDemo = () => (estado.modoDemo ? `<div class="faixa-demo" role="note">${icone('info')}
  <span class="faixa-longa">Você está na demonstração: os dados são fictícios e o acesso é temporário.</span>
  <span class="faixa-curta">Demonstração · dados fictícios</span>
  <button type="button" data-sair-demo>Entrar com outro perfil</button></div>` : '');

// ------------------------------------------------------------------ layout da equipe
function montarLayout() {
  const u = estado.usuario;
  const menu = (u.perfil === 'admin' ? MENU_ADMIN : MENU_MECANICO).filter((m) => m.titulo || podeAlguma(m.perm));
  document.body.classList.remove('modo-portal');
  document.body.dataset.perfil = u.perfil;
  $('#raiz').innerHTML = `
  <div class="app">
    <aside class="sidebar" aria-label="Menu principal">
      <a class="marca" href="${inicio()}">${marcaHtml()}</a>
      ${estado.unidade ? `<div class="unidade" title="Unidade">${esc(estado.unidade)}</div>` : ''}
      <nav class="menu">${menu.map((m) => m.titulo ? `<div class="menu-titulo">${m.titulo}</div>` :
        `<a href="#/${m.rota}" data-menu="${m.rota}" title="${esc(m.nome)}">${icone(m.ic)}<span>${esc(m.nome)}</span>${m.contador ? `<b class="qtd-menu" data-qtd="${m.contador}" hidden></b>` : ''}</a>`).join('')}</nav>
      <div class="sidebar-usuario">
        <a class="avatar ouro" href="#/perfil" title="Meu perfil" style="text-decoration:none">${esc(fmt.iniciais(u.nome))}</a>
        <div class="info"><strong>${esc(u.nome)}</strong><small>${esc(descricaoPerfil(u))}</small></div>
        <button data-sair title="Sair do sistema" aria-label="Sair">${icone('sair')}</button>
      </div>
    </aside>
    <div class="principal">
      ${faixaDemo()}
      <header class="topo">
        <button class="btn-icone so-mobile" data-abrir-menu aria-label="Abrir menu">${icone('menu')}</button>
        <button class="btn-icone so-desktop" data-recolher aria-label="Recolher menu" title="Recolher menu">${icone('recolher')}</button>
        <div class="busca-global">
          ${icone('busca')}
          <input type="search" placeholder="Buscar cliente, placa, OS ou peça..." aria-label="Busca global" data-busca>
          <div class="busca-resultados" data-resultados></div>
        </div>
        <div class="topo-acoes">
          <div class="notificacoes">
            <button class="btn-icone" data-notif aria-label="Notificações">${icone('sino')}<span class="contador" hidden data-contador></span></button>
            <div class="painel-notif" data-painel-notif><header>Notificações</header><div class="lista" data-lista-notif></div></div>
          </div>
          <a class="perfil-topo" href="#/perfil" title="Meu perfil">
            <div class="avatar">${esc(fmt.iniciais(u.nome))}</div>
            <div class="txt"><strong>${esc(u.nome.replace(/\[DEMO\]\s*/, '').split(' ')[0])}</strong><br><small>${esc(PERFIL_NOME[u.perfil])}</small></div>
          </a>
        </div>
      </header>
      <main class="conteudo" id="conteudo"></main>
    </div>
  </div>`;

  if (localStorage.getItem('io_menu_recolhido') === '1') document.body.classList.add('menu-recolhido');
  $('[data-recolher]').onclick = () => {
    document.body.classList.toggle('menu-recolhido');
    localStorage.setItem('io_menu_recolhido', document.body.classList.contains('menu-recolhido') ? '1' : '0');
  };
  $('[data-abrir-menu]').onclick = () => document.body.classList.add('menu-aberto');
  $('[data-sair]').onclick = sair;
  $('[data-sair-demo]')?.addEventListener('click', sair);
  ligarBusca();
  ligarNotificacoes();
}

// ------------------------------------------------------------------ layout do portal do cliente
function montarPortal() {
  document.body.classList.add('modo-portal');
  document.body.classList.remove('menu-recolhido');
  document.body.dataset.perfil = 'cliente';
  $('#raiz').innerHTML = `
  ${faixaDemo()}
  <div class="portal">
    <header class="portal-topo">
      <a class="marca" href="#/portal">${marcaHtml()}</a>
      <button class="btn-icone" data-sair aria-label="Sair" title="Sair">${icone('sair')}</button>
    </header>
    <main id="conteudo-portal"></main>
    <nav class="portal-nav" aria-label="Navegação do portal">
      <a href="#/portal" data-portal="inicio">${icone('casa')}<span>início</span></a>
      <a href="#/portal/servicos" data-portal="servicos">${icone('ferramenta')}<span>serviços</span><i class="bolinha" data-bolinha hidden></i></a>
      <a href="#/portal/pagamentos" data-portal="pagamentos">${icone('carteira')}<span>pagamentos</span></a>
      <a href="#/portal/perfil" data-portal="perfil">${icone('usuario')}<span>perfil</span></a>
    </nav>
  </div>`;
  $('[data-sair]').onclick = sair;
  $('[data-sair-demo]')?.addEventListener('click', sair);
}

async function sair() {
  try { await api.post('/auth/logout'); } catch { /* ignora */ }
  estado.usuario = null;
  clearInterval(estado.timerNotif);
  document.body.classList.remove('modo-portal');
  location.hash = '#/login';
  toast('Você saiu do sistema.', 'info');
}

function ligarBusca() {
  const inp = $('[data-busca]');
  const res = $('[data-resultados]');
  const fechar = () => res.classList.remove('aberto');
  const buscar = debounce(async () => {
    const q = inp.value.trim();
    if (q.length < 2) { fechar(); return; }
    try {
      const r = await api.get('/sistema/busca', { q });
      const grupos = [
        ['Ordens de serviço', r.ordens.map((o) => ({ link: `#/ordens/${o.id}`, ic: 'os', txt: `${o.numero} · ${o.placa}`, sub: STATUS_NOME[o.status] }))],
        ['Clientes', r.clientes.map((c) => ({ link: `#/clientes/${c.id}`, ic: 'clientes', txt: c.nome, sub: c.telefone }))],
        ['Veículos', r.veiculos.map((v) => ({ link: `#/veiculos/${v.id}`, ic: 'carro', txt: `${v.placa} · ${v.marca} ${v.modelo}`, sub: v.cliente_nome }))],
        ['Peças', (r.pecas || []).map((p) => ({ link: `#/estoque?q=${encodeURIComponent(p.sku)}`, ic: 'caixa', txt: p.nome, sub: `${p.quantidade} un.` }))],
      ].filter(([, itens]) => itens.length);
      res.innerHTML = grupos.length ? grupos.map(([t, itens]) => `<div class="busca-grupo">${t}</div>${itens.map((i) =>
        `<a class="busca-item" href="${i.link}">${icone(i.ic)}<span>${esc(i.txt)}</span><small>${esc(i.sub || '')}</small></a>`).join('')}`).join('')
        : `<div class="combo-vazio">Nada encontrado para “${esc(q)}”.</div>`;
      res.classList.add('aberto');
    } catch (e) { res.innerHTML = `<div class="combo-vazio">${esc(e.message)}</div>`; res.classList.add('aberto'); }
  }, 250);
  inp.addEventListener('input', buscar);
  inp.addEventListener('focus', () => { if (inp.value.trim().length >= 2) buscar(); });
  inp.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { fechar(); inp.blur(); }
    if (e.key === 'Enter') { const a = $('.busca-item', res); if (a) { location.hash = a.getAttribute('href'); fechar(); inp.value = ''; } }
  });
  res.addEventListener('click', (e) => { if (e.target.closest('a')) { fechar(); inp.value = ''; } });
}

// Cliques fora dos painéis abertos (um único ouvinte para todo o site).
document.addEventListener('click', (e) => {
  if (!e.target.closest('.busca-global')) $('[data-resultados]')?.classList.remove('aberto');
  if (!e.target.closest('.notificacoes')) $('[data-painel-notif]')?.classList.remove('aberto');
  if (document.body.classList.contains('menu-aberto') && !e.target.closest('.sidebar') && !e.target.closest('[data-abrir-menu]')) {
    document.body.classList.remove('menu-aberto');
  }
});
document.addEventListener('keydown', (e) => {
  if (e.key === '/' && $('[data-busca]') && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)) {
    e.preventDefault(); $('[data-busca]').focus();
  }
});

async function atualizarNotificacoes() {
  if (!estado.usuario || estado.usuario.perfil === 'cliente' || !$('[data-lista-notif]')) return;
  try {
    const itens = await api.get('/dashboard/notificacoes');
    const cont = $('[data-contador]');
    cont.hidden = !itens.length;
    cont.textContent = itens.length > 99 ? '99+' : itens.length;
    $('[data-lista-notif]').innerHTML = itens.length ? itens.map((n) => `<a class="notif" href="${n.link}"><span class="ponto ${n.tipo}"></span><span>${esc(n.texto)}</span></a>`).join('')
      : vazio({ ic: 'check', titulo: 'Tudo em dia', texto: 'Nenhuma pendência no momento.' });
    const msgs = itens.filter((n) => n.link.startsWith('#/mensagens')).length;
    $$('[data-qtd="mensagens"]').forEach((b) => { b.hidden = !msgs; b.textContent = msgs; });
  } catch { /* silencioso */ }
}

function ligarNotificacoes() {
  const painel = $('[data-painel-notif]');
  $('[data-notif]').onclick = (e) => { e.stopPropagation(); painel.classList.toggle('aberto'); };
  painel.addEventListener('click', (e) => { if (e.target.closest('a')) painel.classList.remove('aberto'); });
  atualizarNotificacoes();
  clearInterval(estado.timerNotif);
  estado.timerNotif = setInterval(atualizarNotificacoes, 60000);
}
export { atualizarNotificacoes };

// ------------------------------------------------------------------ roteador
let navegacao = 0;
export async function rotear() {
  const minha = ++navegacao;
  const { caminho, query } = lerHash();
  const rota = ROTAS.find((r) => r.padrao.test(caminho));
  if (!rota) { location.hash = estado.usuario ? inicio() : '#/login'; return; }
  if (rota.redirecionar) { location.hash = rota.redirecionar; return; }

  if (rota.publica) {
    if (estado.usuario && rota.modo !== 'redefinir') { location.hash = inicio(); return; }
    document.body.classList.remove('menu-aberto', 'modo-portal');
    const mod = await import(`./pages/${rota.modulo}.js`);
    if (minha !== navegacao) return;
    await mod.default({ el: $('#raiz'), query, modo: rota.modo });
    return;
  }
  const u = estado.usuario;
  if (!u) { location.hash = '#/login'; return; }
  if ((rota.perfis && !rota.perfis.includes(u.perfil)) || (u.perfil === 'mecanico' && !podeAlguma(rota.perm))) {
    location.hash = inicio();
    toast('Você não tem permissão para acessar esta página.', 'erro');
    return;
  }

  let el;
  if (rota.portal) {
    if (!$('#conteudo-portal')) montarPortal();
    el = $('#conteudo-portal');
    $$('[data-portal]').forEach((a) => a.classList.toggle('ativo', a.dataset.portal === (rota.portal === 'servico' ? 'servicos' : rota.portal)));
  } else {
    if (!$('#conteudo')) montarLayout();
    document.body.classList.remove('menu-aberto');
    $$('[data-menu]').forEach((a) => a.classList.toggle('ativo', a.dataset.menu === rota.menu));
    el = $('#conteudo');
  }
  // Cada navegação ganha um contêiner novo: se uma tela anterior terminar de carregar
  // depois que o usuário já mudou de página, ela escreve num elemento desconectado.
  const tela = document.createElement('div');
  tela.className = 'tela';
  tela.innerHTML = '<div class="carregando-bloco" style="padding:80px"><div class="spinner"></div></div>';
  el.replaceChildren(tela);
  el = tela;
  window.scrollTo(0, 0);
  try {
    const mod = await import(`./pages/${rota.modulo}.js`);
    if (minha !== navegacao) return;
    const params = caminho.match(rota.padrao).slice(1);
    await mod.default({ el, params, query, usuario: u, ir, tela: rota.portal });
    const titulo = $('h1', el)?.textContent?.trim();
    document.title = titulo ? `${titulo} · ${estado.oficina}` : estado.oficina;
  } catch (e) {
    if (minha !== navegacao) return;
    console.error(e);
    el.innerHTML = vazio({ ic: 'alerta', titulo: 'Não foi possível abrir esta página', texto: e.message,
      acao: `<a class="btn btn-secundario" href="${inicio()}">Voltar ao início</a>` });
  }
}

export async function entrar(usuario) {
  estado.usuario = usuario;
  $('#raiz').innerHTML = '';
  location.hash = inicio();
  if (lerHash().caminho === inicio().slice(2)) rotear();
}

// Recarrega os dados do usuário (por exemplo, depois de o administrador mudar permissões).
export async function recarregarUsuario() {
  const { usuario } = await api.get('/auth/eu');
  estado.usuario = usuario;
}

async function iniciar() {
  definirAoExpirar(() => {
    if (!estado.usuario) return;
    estado.usuario = null;
    toast(estado.modoDemo ? 'Seu acesso à demonstração terminou. Escolha um perfil para entrar de novo.'
      : 'Sua sessão expirou. Faça login novamente.', 'erro');
    location.hash = '#/login';
  });
  try {
    const info = await api.get('/auth/estado');
    estado.oficina = info.oficina_nome || 'Ideal Oficina';
    estado.unidade = info.oficina_unidade || '';
    estado.logo = info.oficina_logo || '';
    estado.modoDemo = !!info.modo_demo;
  } catch { /* usa os valores padrão */ }
  try {
    const { usuario } = await api.get('/auth/eu');
    estado.usuario = usuario;
  } catch (e) {
    estado.usuario = null;
    if (e.status !== 401) {
      $('#raiz').innerHTML = `<div class="tela-carregando">${vazio({ ic: 'alerta', titulo: 'Sistema indisponível', texto: e.message,
        acao: '<button class="btn btn-primario" onclick="location.reload()">Tentar novamente</button>' })}</div>`;
      return;
    }
  }
  window.addEventListener('hashchange', () => {
    if (!estado.usuario && ($('#conteudo') || $('#conteudo-portal'))) $('#raiz').innerHTML = '';
    rotear();
  });
  if (!location.hash || location.hash === '#/' || location.hash === '#') location.hash = estado.usuario ? inicio() : '#/login';
  else rotear();
}

iniciar();
