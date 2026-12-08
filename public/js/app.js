// Inicialização do site: sessão, navegação, menu, busca global e notificações.
import { api, definirAoExpirar } from './api.js';
import { $, $$, debounce, esc, fmt, html, icone, STATUS_NOME, toast, vazio } from './ui.js';

export const estado = { usuario: null, oficina: 'Ideal Oficina' };

const MENU_ADMIN = [
  { titulo: 'Visão geral' },
  { rota: 'painel', nome: 'Painel', ic: 'painel' },
  { titulo: 'Operação' },
  { rota: 'ordens', nome: 'Ordens de serviço', ic: 'os' },
  { rota: 'kanban', nome: 'Quadro Kanban', ic: 'kanban' },
  { rota: 'clientes', nome: 'Clientes', ic: 'clientes' },
  { rota: 'veiculos', nome: 'Veículos', ic: 'carro' },
  { rota: 'mecanicos', nome: 'Mecânicos', ic: 'chave' },
  { rota: 'estoque', nome: 'Peças e estoque', ic: 'caixa' },
  { titulo: 'Gestão' },
  { rota: 'financeiro', nome: 'Financeiro', ic: 'carteira' },
  { rota: 'relatorios', nome: 'Relatórios', ic: 'grafico' },
  { rota: 'auditoria', nome: 'Auditoria', ic: 'historico' },
  { titulo: 'Administração' },
  { rota: 'usuarios', nome: 'Usuários e acessos', ic: 'escudo' },
  { rota: 'configuracoes', nome: 'Configurações', ic: 'ajustes' },
];
const MENU_MECANICO = [
  { titulo: 'Meu trabalho' },
  { rota: 'meu-painel', nome: 'Meu painel', ic: 'painel' },
  { rota: 'ordens', nome: 'Minhas ordens', ic: 'os' },
  { rota: 'kanban', nome: 'Meu quadro', ic: 'kanban' },
  { rota: 'disponiveis', nome: 'Serviços disponíveis', ic: 'assumir' },
];

// Cada rota carrega o módulo da tela correspondente.
const ROTAS = [
  { padrao: /^login$/, modulo: 'login', publica: true },
  { padrao: /^esqueci-senha$/, modulo: 'login', publica: true, modo: 'esqueci' },
  { padrao: /^redefinir-senha$/, modulo: 'login', publica: true, modo: 'redefinir' },
  { padrao: /^configurar$/, modulo: 'login', publica: true, modo: 'configurar' },
  { padrao: /^painel$/, modulo: 'painel', admin: true, menu: 'painel' },
  { padrao: /^meu-painel$/, modulo: 'meu-painel', menu: 'meu-painel' },
  { padrao: /^disponiveis$/, modulo: 'disponiveis', menu: 'disponiveis' },
  { padrao: /^clientes$/, modulo: 'clientes', admin: true, menu: 'clientes' },
  { padrao: /^clientes\/(\d+)$/, modulo: 'cliente', admin: true, menu: 'clientes' },
  { padrao: /^veiculos$/, modulo: 'veiculos', admin: true, menu: 'veiculos' },
  { padrao: /^veiculos\/(\d+)$/, modulo: 'veiculo', admin: true, menu: 'veiculos' },
  { padrao: /^mecanicos$/, modulo: 'mecanicos', admin: true, menu: 'mecanicos' },
  { padrao: /^mecanicos\/(\d+)$/, modulo: 'mecanico', admin: true, menu: 'mecanicos' },
  { padrao: /^ordens$/, modulo: 'ordens', menu: 'ordens' },
  { padrao: /^ordens\/nova$/, modulo: 'ordem-nova', admin: true, menu: 'ordens' },
  { padrao: /^ordens\/(\d+)$/, modulo: 'ordem', menu: 'ordens' },
  { padrao: /^kanban$/, modulo: 'kanban', menu: 'kanban' },
  { padrao: /^estoque$/, modulo: 'estoque', admin: true, menu: 'estoque' },
  { padrao: /^financeiro$/, modulo: 'financeiro', admin: true, menu: 'financeiro' },
  { padrao: /^relatorios$/, modulo: 'relatorios', admin: true, menu: 'relatorios' },
  { padrao: /^auditoria$/, modulo: 'auditoria', admin: true, menu: 'auditoria' },
  { padrao: /^usuarios$/, modulo: 'usuarios', admin: true, menu: 'usuarios' },
  { padrao: /^configuracoes$/, modulo: 'configuracoes', admin: true, menu: 'configuracoes' },
  { padrao: /^perfil$/, modulo: 'perfil' },
];

export const inicio = () => (estado.usuario?.perfil === 'admin' ? '#/painel' : '#/meu-painel');
export const ir = (hash) => { if (location.hash === hash) rotear(); else location.hash = hash; };

function lerHash() {
  const bruto = location.hash.replace(/^#\/?/, '');
  const [caminho, qs] = bruto.split('?');
  return { caminho: caminho || '', query: Object.fromEntries(new URLSearchParams(qs || '')) };
}

// ------------------------------------------------------------------ layout
function montarLayout() {
  const u = estado.usuario;
  const menu = u.perfil === 'admin' ? MENU_ADMIN : MENU_MECANICO;
  const perfilNome = u.perfil === 'admin' ? 'Administrador' : `Mecânico${u.especialidade ? ' · ' + u.especialidade : ''}`;
  $('#raiz').innerHTML = `
  <div class="app">
    <aside class="sidebar" aria-label="Menu principal">
      <a class="marca" href="${inicio()}" style="text-decoration:none">
        <img src="/img/logo.svg" alt="">
        <div class="marca-texto"><strong>Ideal<span> Oficina</span></strong><small>Gestão automotiva</small></div>
      </a>
      <nav class="menu">${menu.map((m) => m.titulo ? `<div class="menu-titulo">${m.titulo}</div>` :
        `<a href="#/${m.rota}" data-menu="${m.rota}" title="${esc(m.nome)}">${icone(m.ic)}<span>${esc(m.nome)}</span></a>`).join('')}</nav>
      <div class="sidebar-usuario">
        <div class="avatar laranja">${esc(fmt.iniciais(u.nome))}</div>
        <div class="info"><strong>${esc(u.nome)}</strong><small>${esc(perfilNome)}</small></div>
        <button data-sair title="Sair do sistema" aria-label="Sair">${icone('sair')}</button>
      </div>
    </aside>
    <div class="principal">
      <header class="topo">
        <button class="btn-icone so-mobile" data-abrir-menu aria-label="Abrir menu">${icone('menu')}</button>
        <button class="btn-icone so-desktop" data-recolher aria-label="Recolher menu" title="Recolher menu">${icone('recolher')}</button>
        <div class="busca-global">
          ${icone('busca')}
          <input type="search" placeholder="${u.perfil === 'admin' ? 'Buscar cliente, placa, OS ou peça...' : 'Buscar OS ou placa...'}" aria-label="Busca global" data-busca>
          <div class="busca-resultados" data-resultados></div>
        </div>
        <div class="topo-acoes">
          <div class="notificacoes">
            <button class="btn-icone" data-notif aria-label="Notificações">${icone('sino')}<span class="contador" hidden data-contador></span></button>
            <div class="painel-notif" data-painel-notif><header>Notificações</header><div class="lista" data-lista-notif></div></div>
          </div>
          <a class="perfil-topo" href="#/perfil" title="Meu perfil" style="text-decoration:none;color:inherit">
            <div class="avatar">${esc(fmt.iniciais(u.nome))}</div>
            <div class="txt"><strong style="font-size:13px">${esc(u.nome.split(' ')[0])}</strong><br><small>${esc(perfilNome)}</small></div>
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
  document.addEventListener('click', (e) => {
    if (document.body.classList.contains('menu-aberto') && !e.target.closest('.sidebar') && !e.target.closest('[data-abrir-menu]')) {
      document.body.classList.remove('menu-aberto');
    }
  });
  $('[data-sair]').onclick = sair;
  ligarBusca();
  ligarNotificacoes();
}

async function sair() {
  try { await api.post('/auth/logout'); } catch { /* ignora */ }
  estado.usuario = null;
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
        ['Peças', r.pecas.map((p) => ({ link: `#/estoque?q=${encodeURIComponent(p.sku)}`, ic: 'caixa', txt: p.nome, sub: `${p.quantidade} un.` }))],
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
  document.addEventListener('click', (e) => { if (!e.target.closest('.busca-global')) fechar(); });
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)) { e.preventDefault(); inp.focus(); }
  });
}

async function atualizarNotificacoes() {
  if (!estado.usuario || !$('[data-lista-notif]')) return;
  try {
    const itens = await api.get('/dashboard/notificacoes');
    const cont = $('[data-contador]');
    cont.hidden = !itens.length;
    cont.textContent = itens.length > 99 ? '99+' : itens.length;
    $('[data-lista-notif]').innerHTML = itens.length ? itens.map((n) => `<a class="notif" href="${n.link}"><span class="ponto ${n.tipo}"></span><span>${esc(n.texto)}</span></a>`).join('')
      : vazio({ ic: 'check', titulo: 'Tudo em dia', texto: 'Nenhuma pendência no momento.' });
  } catch { /* silencioso */ }
}

function ligarNotificacoes() {
  const painel = $('[data-painel-notif]');
  $('[data-notif]').onclick = (e) => { e.stopPropagation(); painel.classList.toggle('aberto'); };
  painel.addEventListener('click', (e) => { if (e.target.closest('a')) painel.classList.remove('aberto'); });
  document.addEventListener('click', (e) => { if (!e.target.closest('.notificacoes')) painel.classList.remove('aberto'); });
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

  if (rota.publica) {
    if (estado.usuario && rota.modo !== 'redefinir') { location.hash = inicio(); return; }
    document.body.classList.remove('menu-aberto');
    const mod = await import(`./pages/${rota.modulo}.js`);
    if (minha !== navegacao) return;
    await mod.default({ el: $('#raiz'), query, modo: rota.modo });
    return;
  }
  if (!estado.usuario) { location.hash = '#/login'; return; }
  if (rota.admin && estado.usuario.perfil !== 'admin') { location.hash = inicio(); toast('Você não tem permissão para acessar esta página.', 'erro'); return; }
  if (!$('#conteudo')) montarLayout();
  document.body.classList.remove('menu-aberto');
  $$('[data-menu]').forEach((a) => a.classList.toggle('ativo', a.dataset.menu === rota.menu));
  const el = $('#conteudo');
  el.innerHTML = '<div class="carregando-bloco" style="padding:80px"><div class="spinner"></div></div>';
  window.scrollTo(0, 0);
  try {
    const mod = await import(`./pages/${rota.modulo}.js`);
    if (minha !== navegacao) return;
    const params = caminho.match(rota.padrao).slice(1);
    await mod.default({ el, params, query, usuario: estado.usuario, ir });
    const titulo = $('h1', el)?.textContent;
    document.title = titulo ? `${titulo} · Ideal Oficina` : 'Ideal Oficina';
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

async function iniciar() {
  definirAoExpirar(() => {
    if (!estado.usuario) return;
    estado.usuario = null;
    toast('Sua sessão expirou. Faça login novamente.', 'erro');
    location.hash = '#/login';
  });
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
    if (!estado.usuario && $('#conteudo')) $('#raiz').innerHTML = '';
    rotear();
  });
  if (!location.hash || location.hash === '#/' || location.hash === '#') location.hash = estado.usuario ? inicio() : '#/login';
  else rotear();
}

iniciar();
