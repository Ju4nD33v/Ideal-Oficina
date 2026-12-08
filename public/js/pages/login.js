import { api } from '../api.js';
import { entrar } from '../app.js';
import { $, ativarCampos, comCarregamento, esc, icone } from '../ui.js';

const LADO = `
  <section class="auth-lado">
    <div class="marca"><img src="/img/logo.svg" alt=""><div class="marca-texto"><strong>Ideal<span> Oficina</span></strong><small>Gestão automotiva</small></div></div>
    <div>
      <h1>Sua oficina <span>organizada</span> do diagnóstico à entrega.</h1>
      <p>Clientes, veículos, ordens de serviço, estoque e financeiro em um só lugar — com o controle que a sua operação precisa.</p>
      <div class="auth-recursos">
        <div><span class="ic-bolha">${icone('os')}</span>Ordens de serviço com orçamento, aprovação e histórico</div>
        <div><span class="ic-bolha">${icone('kanban')}</span>Acompanhamento visual de cada veículo no pátio</div>
        <div><span class="ic-bolha">${icone('carteira')}</span>Pagamentos parciais, relatórios e indicadores financeiros</div>
      </div>
    </div>
    <div class="auth-rodape">© ${new Date().getFullYear()} Ideal Oficina · Seus dados protegidos conforme a LGPD</div>
  </section>`;

const MARCA = '<div class="marca"><img src="/img/logo.svg" alt=""><div class="marca-texto"><strong>Ideal<span style="color:var(--laranja)"> Oficina</span></strong><small>Gestão automotiva</small></div></div>';

const campoSenha = (nome, rotulo, auto = 'current-password') => `
  <div class="campo" data-campo="${nome}"><label for="${nome}">${rotulo}</label>
    <div class="input-grupo"><input class="input" id="${nome}" name="${nome}" type="password" autocomplete="${auto}" required>
    <button type="button" class="btn-icone sm" data-ver-senha aria-label="Mostrar senha">${icone('olho')}</button></div>
    <span class="erro-campo"></span></div>`;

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
      return `<h2>Criar nova senha</h2><p class="sub">Use pelo menos 8 caracteres, com letras e números.</p>
        <form data-form novalidate><div class="alerta" role="alert" hidden data-msg></div>
          <div class="form-grade" style="margin-bottom:18px">${campoSenha('senha', 'Nova senha', 'new-password')}${campoSenha('confirmacao', 'Confirme a nova senha', 'new-password')}</div>
          <input type="hidden" name="token" value="${esc(query.token || '')}">
          <button class="btn btn-primario btn-bloco" type="submit">Salvar nova senha</button></form>
        <p style="text-align:center;margin-top:20px"><a href="#/login">Voltar ao login</a></p>`;
    case 'configurar':
      return `<h2>Bem-vindo ao Ideal Oficina</h2><p class="sub">Primeiro acesso: crie a conta do administrador da oficina.</p>
        <form data-form novalidate><div class="alerta" role="alert" hidden data-msg></div>
          <div class="form-grade" style="margin-bottom:18px">
            <div class="campo" data-campo="nome"><label for="nome">Seu nome completo</label><input class="input" id="nome" name="nome" required autocomplete="name"><span class="erro-campo"></span></div>
            <div class="campo" data-campo="email"><label for="email">E-mail de acesso</label><input class="input" id="email" name="email" type="email" required autocomplete="email"><span class="erro-campo"></span></div>
            ${campoSenha('senha', 'Senha', 'new-password')}${campoSenha('confirmacao', 'Confirme a senha', 'new-password')}
          </div>
          <button class="btn btn-primario btn-bloco" type="submit">Criar conta e entrar</button></form>`;
    default:
      return `<h2>Acesse sua conta</h2><p class="sub">Entre com o e-mail e a senha cadastrados.</p>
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
  document.title = 'Ideal Oficina — Acesso';
  el.innerHTML = `<div class="auth">${LADO}<section class="auth-form"><div class="auth-caixa">${MARCA}${telas(modo, query)}</div></section></div>`;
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
