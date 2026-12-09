// Agenda: carros agendados para entrar e entregas previstas, semana a semana.
import { api } from '../api.js';
import { pode } from '../app.js';
import { $, esc, fmt, icone } from '../ui.js';

const DIAS = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

export default async function agenda({ el, query }) {
  const base = query.data ? new Date(query.data + 'T12:00:00') : new Date();
  let inicio = new Date(base); inicio.setDate(base.getDate() - ((base.getDay() + 6) % 7)); inicio.setHours(12, 0, 0, 0);

  el.innerHTML = `
    <div class="cabecalho entrada"><div><span class="rotulo-secao">operação</span><h1>Agenda</h1>
      <p>Entradas agendadas e entregas previstas. Clique em um item para abrir a OS.</p></div>
      <div class="cabecalho-acoes">
        <button class="btn btn-secundario btn-sm" data-ant aria-label="Semana anterior">${icone('esquerda')}</button>
        <button class="btn btn-secundario btn-sm" data-hoje>Hoje</button>
        <button class="btn btn-secundario btn-sm" data-prox aria-label="Próxima semana">${icone('direita')}</button>
        ${pode('os_editar') ? `<a class="btn btn-primario" href="#/ordens/nova?agendar=1">${icone('calendario')} Agendar entrada</a>` : ''}</div></div>
    <div class="flex mb wrap" style="justify-content:space-between"><h3 data-titulo style="font-weight:300;font-size:20px"></h3>
      <span class="legenda"><span><i style="background:var(--ouro)"></i>entrada agendada</span><span><i style="background:var(--verde)"></i>entrega prevista</span></span></div>
    <div class="agenda-dias" data-dias></div>`;

  const carregar = async () => {
    const fim = new Date(inicio); fim.setDate(inicio.getDate() + 6);
    $('[data-titulo]', el).textContent = `${inicio.toLocaleDateString('pt-BR', { day: 'numeric', month: 'long' })} a ${fim.toLocaleDateString('pt-BR', { day: 'numeric', month: 'long', year: 'numeric' })}`;
    const d = await api.get('/ordens/agenda', { inicio: iso(inicio), fim: iso(fim) });
    const hoje = iso(new Date());
    const dias = [...Array(7)].map((_, i) => { const x = new Date(inicio); x.setDate(inicio.getDate() + i); return x; });
    $('[data-dias]', el).innerHTML = dias.map((dia) => {
      const k = iso(dia);
      const ag = d.agendados.filter((o) => String(o.agendado_para).slice(0, 10) === k);
      const en = d.entregas.filter((o) => String(o.previsao_entrega).slice(0, 10) === k);
      return `<div class="agenda-dia ${k === hoje ? 'hoje' : ''}"><header><span>${DIAS[dia.getDay()]}</span><strong>${String(dia.getDate()).padStart(2, '0')}</strong></header>
        ${ag.map((o) => `<a class="agenda-item" href="#/ordens/${o.id}"><span class="hora">${fmt.hora(o.agendado_para)}</span> ${esc(o.placa)}<br>
          <span class="muted">${esc(o.modelo)} · ${esc(o.cliente_nome.replace(/\[DEMO\]\s*/, ''))}</span></a>`).join('')}
        ${en.map((o) => `<a class="agenda-item entrega" href="#/ordens/${o.id}">Entrega · ${esc(o.placa)}<br><span class="muted">${esc(o.modelo)} · ${esc(o.numero)}</span></a>`).join('')}
        ${!ag.length && !en.length ? '<span class="muted pequeno">—</span>' : ''}</div>`;
    }).join('');
  };
  const mudar = (dias) => { inicio = new Date(inicio); inicio.setDate(inicio.getDate() + dias); carregar(); };
  $('[data-ant]', el).onclick = () => mudar(-7);
  $('[data-prox]', el).onclick = () => mudar(7);
  $('[data-hoje]', el).onclick = () => { const h = new Date(); inicio = new Date(h); inicio.setDate(h.getDate() - ((h.getDay() + 6) % 7)); carregar(); };
  await carregar();
}
