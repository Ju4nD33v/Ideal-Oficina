import { api } from '../api.js';
import { entrar } from '../app.js';
import { $, ativarCampos, comCarregamento, esc, icone } from '../ui.js';

const MARCA_HTML = (nome, logo) => `<div class="marca"><img src="${esc(logo || '/img/logo.svg')}" alt="" style="border-radius:50%;object-fit:cover">
  <div class="marca-texto"><strong>${esc(nome.replace(/\s+oficina$/i, '')) || 'ideal'}<span> oficina</span></strong><small>gestão automotiva</small></div></div>`;

const LADO = (nome, logo) => `
  <section class="auth-lado">
    ${MARCA_HTML(nome, logo)}
    <div class="entrada">
      <span class="rotulo-secao">oficina · equipe · cliente</span>
      <h1>Do diagnóstico à entrega, <span>tudo à vista.</span></h1>
      <p>Pátio, orçamentos, estoque e financeiro para a gestão — e um portal simples para o cliente aprovar o serviço pelo celular.</p>
      <div class="auth-recursos">
        <div><span class="ic-bolha">${icone('escudo')}</span>Administrador: gestão completa, permissões e auditoria</div>
        <div><span class="ic-bolha">${icone('patio')}</span>Mecânico: pátio, inspeção com fotos e orçamento</div>
        <div><span class="ic-bolha">${icone('telefone')}</span>Cliente: acompanha, aprova item a item e paga</div>
      </div>
    </div>
    <div class="auth-rodape">© ${new Date().getFullYear()} ${esc(nome)} · Seus dados protegidos conforme a LGPD</div>
  </section>`;

const campoSenha = (nome, rotulo, auto = 'current-password') => `
  <div class="campo" data-campo="${nome}"><label for="${nome}">${rotulo}</label>
    <div class="input-grupo"><input class="input" id="${nome}" name="${nome}" type="password" autocomplete="${auto}" required>
    <button type="button" class="btn-icone sm" data-ver-senha aria-label="Mostrar senha">${icone('olho')}</button></div>
    <span class="erro-campo"></span></div>`;

const OPCOES_DEMO = [
  ['admin', 'escudo', 'Administrador', 'Painel, ordens de serviço, estoque, financeiro e equipe'],
  ['mecanico', 'patio', 'Mecânico', 'Pátio, inspeção com fotos, diagnóstico e orçamento'],
  ['cliente', 'telefone', 'Cliente', 'Acompanha o serviço e aprova o orçamento pelo celular'],
];

const telaDemo = (estado) => `<h2>Experimente o sistema</h2>
  <p class="sub">Esta é uma demonstração com dados fictícios. Escolha como quer entrar, sem cadastro e sem senha.</p>
  <div class="alerta" role="alert" hidden data-msg></div>
  <div class="demo-opcoes" role="group" aria-label="Entrar na demonstração">
    ${OPCOES_DEMO.map(([perfil, ic, nome, desc]) => `<button type="button" class="demo-opcao" data-demo="${perfil}">
      <span class="ic-bolha">${icone(ic)}</span><span class="txt"><strong>Entrar como ${nome.toLowerCase()}</strong><small>${desc}</small></span>
      ${icone('direita')}</button>`).join('')}
  </div>
  <p class="pequeno muted demo-nota">${icone('relogio')} O acesso termina sozinho em ${estado.demo_sessao_horas || 2} horas e os dados voltam ao original
    ${(estado.demo_restaurar_horas || 24) === 24 ? 'todo dia' : `a cada ${estado.demo_restaurar_horas} horas`}. Convites, senhas e configurações ficam desativados na demonstração.</p>`;

function telas(modo, query) {
  switch (modo) {
    case 'esqueci':
      return `<h2>Recuperar senha</h2><p class="sub">Informe o e-mail cadastrado para receber as instruções de redefinição.</p>
        <form data-form novalidate><div class="alerta" role="alert" hidden data-msg></div>
          <div class="form-grade" style="margin-bottom:18px"><div class="campo" data-campo="email"><label for="email">E-mail</label>
          <input class="input" id="email" name="email" type="email" autocomplete="email" required><span class="erro-campo"></span></div></div>
          <button class="btn btn-primario btn-bloco" type="submit">Enviar instruções</button></form>
        <p style="text-align:center;margin-top:20px"><a href="#/login">${icone('voltar')} Voltar ao login</a></p>`;
    case 'redefinir':
      return `<h2>${query.convite ? 'Criar sua senha' : 'Criar nova senha'}</h2><p class="sub">${query.convite
        ? 'Você recebeu um convite de acesso. Crie uma senha com pelo menos 8 caracteres, com letras e números.'
        : 'Use pelo menos 8 caracteres, com letras e números.'}</p>
        <form data-form novalidate><div class="alerta" role="alert" hidden data-msg></div>
          <div class="form-grade" style="margin-bottom:18px">${campoSenha('senha', 'Nova senha', 'new-password')}${campoSenha('confirmacao', 'Confirme a nova senha', 'new-password')}</div>
          <input type="hidden" name="token" value="${esc(query.token || '')}">
          <button class="btn btn-primario btn-bloco" type="submit">${query.convite ? 'Criar senha e continuar' : 'Salvar nova senha'}</button></form>
        <p style="text-align:center;margin-top:20px"><a href="#/login">Voltar ao login</a></p>`;
    case 'configurar':
      return `<h2>Bem-vindo</h2><p class="sub">Primeiro acesso: crie a conta do administrador da oficina.</p>
        <form data-form novalidate><div class="alerta" role="alert" hidden data-msg></div>
          <div class="form-grade" style="margin-bottom:18px">
            <div class="campo" data-campo="nome"><label for="nome">Seu nome completo</label><input class="input" id="nome" name="nome" required autocomplete="name"><span class="erro-campo"></span></div>
            <div class="campo" data-campo="email"><label for="email">E-mail de acesso</label><input class="input" id="email" name="email" type="email" required autocomplete="email"><span class="erro-campo"></span></div>
            ${campoSenha('senha', 'Senha', 'new-password')}${campoSenha('confirmacao', 'Confirme a senha', 'new-password')}
          </div>
          <button class="btn btn-primario btn-bloco" type="submit">Criar conta e entrar</button></form>`;
    default:
      return `<h2>Acesse sua conta</h2><p class="sub">Equipe da oficina e clientes entram pelo mesmo lugar, com o e-mail e a senha cadastrados.</p>
        <form data-form novalidate><div class="alerta" role="alert" hidden data-msg></div>
          <div class="form-grade" style="margin-bottom:14px">
            <div class="campo" data-campo="email"><label for="email">E-mail</label><input class="input" id="email" name="email" type="email" autocomplete="username" required placeholder="voce@oficina.com.br"><span class="erro-campo"></span></div>
            ${campoSenha('senha', 'Senha')}
          </div>
          <div class="auth-links"><span></span><a href="#/esqueci-senha">Esqueci minha senha</a></div>
          <button class="btn btn-primario btn-bloco" type="submit">${icone('cadeado')} Entrar</button></form>`;
  }
}

function mensagem(form, texto, tipo = 'erro') {
  const m = $('[data-msg]', form);
  m.className = `alerta ${tipo}`;
  m.innerHTML = `${icone(tipo === 'erro' ? 'alerta' : 'check')}<div>${esc(texto)}</div>`;
  m.hidden = false;
}

function validar(form, regras) {
  let ok = true;
  form.querySelectorAll('.campo').forEach((c) => c.classList.remove('invalido'));
  for (const [nome, teste, msg] of regras) {
    const el = form.elements[nome];
    if (!teste(el.value.trim())) {
      ok = false;
      const campo = el.closest('.campo');
      campo.classList.add('invalido');
      campo.querySelector('.erro-campo').textContent = msg;
    }
  }
  if (!ok) form.querySelector('.invalido input')?.focus();
  return ok;
}

const emailOk = (v) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v);
const senhaForte = (v) => v.length >= 8 && /\d/.test(v) && /[a-zA-Z]/.test(v);

export default async function login({ el, query, modo }) {
  let estado;
  try { estado = await api.get('/auth/estado'); } catch (e) { estado = { precisa_configurar: false }; }
  if (estado.precisa_configurar && modo !== 'configurar') { location.hash = '#/configurar'; return; }
  if (!estado.precisa_configurar && modo === 'configurar') { location.hash = '#/login'; return; }
  const nome = estado.oficina_nome || 'Ideal Oficina';
  if (estado.modo_demo) {
    if (modo) { location.hash = '#/login'; return; }
    document.title = `${nome} — Demonstração`;
    el.innerHTML = `<div class="auth">${LADO(nome, estado.oficina_logo)}<section class="auth-form"><div class="auth-caixa entrada">${MARCA_HTML(nome, estado.oficina_logo)}${telaDemo(estado)}</div></section></div>`;
    el.querySelectorAll('[data-demo]').forEach((b) => b.addEventListener('click', () => comCarregamento(b, async () => {
      try {
        const r = await api.post('/demo/entrar', { perfil: b.dataset.demo });
        entrar(r.usuario);
      } catch (err) {
        const m = $('[data-msg]', el);
        m.className = 'alerta erro';
        m.innerHTML = `${icone('alerta')}<div>${esc(err.message)}</div>`;
        m.hidden = false;
      }
    })));
    return;
  }
  document.title = `${nome} — Acesso`;
  el.innerHTML = `<div class="auth">${LADO(nome, estado.oficina_logo)}<section class="auth-form"><div class="auth-caixa entrada">${MARCA_HTML(nome, estado.oficina_logo)}${telas(modo, query)}</div></section></div>`;
  const form = $('[data-form]', el);
  ativarCampos(form);
  form.querySelector('input:not([type=hidden])')?.focus();
  const botao = $('button[type=submit]', form);

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    $('[data-msg]', form).hidden = true;
    const v = (n) => form.elements[n]?.value.trim();
    await comCarregamento(botao, async () => {
      try {
        if (modo === 'esqueci') {
          if (!validar(form, [['email', emailOk, 'Informe um e-mail válido.']])) return;
          const r = await api.post('/auth/esqueci-senha', { email: v('email') });
          mensagem(form, r.message, 'sucesso');
          form.reset();
        } else if (modo === 'redefinir') {
          if (!validar(form, [['senha', senhaForte, 'Mínimo de 8 caracteres, com letras e números.'],
            ['confirmacao', (x) => x === v('senha'), 'As senhas não conferem.']])) return;
          const r = await api.post('/auth/redefinir-senha', { token: v('token'), senha: v('senha') });
          mensagem(form, r.message, 'sucesso');
          setTimeout(() => { location.hash = '#/login'; }, 1800);
        } else if (modo === 'configurar') {
          if (!validar(form, [['nome', (x) => x.length >= 3, 'Informe seu nome completo.'], ['email', emailOk, 'Informe um e-mail válido.'],
            ['senha', senhaForte, 'Mínimo de 8 caracteres, com letras e números.'], ['confirmacao', (x) => x === v('senha'), 'As senhas não conferem.']])) return;
          const r = await api.post('/auth/configurar', { nome: v('nome'), email: v('email'), senha: v('senha') });
          entrar(r.usuario);
        } else {
          if (!validar(form, [['email', emailOk, 'Informe um e-mail válido.'], ['senha', (x) => x.length > 0, 'Informe a sua senha.']])) return;
          const r = await api.post('/auth/login', { email: v('email'), senha: form.elements.senha.value });
          entrar(r.usuario);
        }
      } catch (err) { mensagem(form, err.message); }
    });
  });
}
