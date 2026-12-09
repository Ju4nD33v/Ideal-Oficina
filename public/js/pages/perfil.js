import { api } from '../api.js';
import { $, ativarCampos, comCarregamento, esc, fmt, icone, toast } from '../ui.js';

export default async function perfil({ el, usuario }) {
  el.innerHTML = `
    <div class="cabecalho"><div><h1>Meu perfil</h1><p>Seus dados de acesso e alteração de senha.</p></div></div>
    <div class="grade g-2">
      <div class="card"><div class="card-corpo"><div class="flex" style="gap:16px">
        <div class="avatar laranja" style="width:56px;height:56px;font-size:18px;border-radius:16px">${esc(fmt.iniciais(usuario.nome))}</div>
        <div><h3>${esc(usuario.nome)}</h3><div class="muted">${esc(usuario.email)}</div>
        <span class="badge ${usuario.perfil === 'admin' ? 'navy' : 'laranja'} sem-ponto" style="margin-top:6px">${usuario.perfil === 'admin' ? 'Administrador' : 'Mecânico'}</span></div></div>
        ${usuario.mecanico_id ? `<p class="pequeno" style="margin:18px 0 0">Especialidade: <b>${esc(usuario.especialidade)}</b></p>` : ''}
      </div></div>
      <div class="card"><div class="card-cab"><h3>Alterar senha</h3></div><div class="card-corpo">
        <form data-form novalidate><div class="alerta" role="alert" hidden data-msg></div><div class="form-grade" style="margin-bottom:12px">
          ${['senha_atual:Senha atual', 'nova_senha:Nova senha', 'confirmacao:Confirme a nova senha'].map((x) => { const [n, r] = x.split(':'); return `<div class="campo"><label for="${n}">${r}</label>
            <div class="input-grupo"><input class="input" type="password" id="${n}" name="${n}" autocomplete="${n === 'senha_atual' ? 'current-password' : 'new-password'}">
            <button type="button" class="btn-icone sm" data-ver-senha aria-label="Mostrar senha">${icone('olho')}</button></div></div>`; }).join('')}
        </div><p class="muted pequeno">Mínimo de 8 caracteres, com letras e números.</p>
        <div class="form-acoes"><button class="btn btn-primario" type="submit">${icone('cadeado')} Alterar senha</button></div></form></div></div>
    </div>`;
  const form = $('[data-form]', el);
  ativarCampos(form);
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const msg = $('[data-msg]', form);
    const v = (n) => form.elements[n].value;
    const falha = (t) => { msg.className = 'alerta erro'; msg.textContent = t; msg.hidden = false; };
    msg.hidden = true;
    if (!v('senha_atual')) return falha('Informe a senha atual.');
    if (v('nova_senha').length < 8 || !/\d/.test(v('nova_senha')) || !/[a-zA-Z]/.test(v('nova_senha'))) return falha('A nova senha deve ter 8 caracteres, com letras e números.');
    if (v('nova_senha') !== v('confirmacao')) return falha('As senhas não conferem.');
    await comCarregamento($('button[type=submit]', form), async () => {
      try { toast((await api.post('/auth/trocar-senha', { senha_atual: v('senha_atual'), nova_senha: v('nova_senha') })).message); form.reset(); }
      catch (err) { falha(err.message); }
    });
  });
}
