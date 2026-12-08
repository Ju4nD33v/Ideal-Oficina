// Componentes visuais reutilizados em todas as telas.
import { api } from './api.js';

// ----------------------------------------------------------------- ícones
const P = {
  painel: '<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>',
  clientes: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  carro: '<path d="M19 17h2c.6 0 1-.4 1-1v-3c0-.9-.7-1.7-1.5-1.9C18.7 10.6 16 10 16 10s-1.3-1.4-2.2-2.3c-.5-.4-1.1-.7-1.8-.7H5c-.6 0-1.1.4-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4c0 .6.4 1 1 1h2"/><circle cx="7" cy="17" r="2"/><path d="M9 17h6"/><circle cx="17" cy="17" r="2"/>',
  chave: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
  os: '<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M12 11h4"/><path d="M12 16h4"/><path d="M8 11h.01"/><path d="M8 16h.01"/>',
  kanban: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M8 7v7"/><path d="M12 7v4"/><path d="M16 7v9"/>',
  caixa: '<path d="M16.5 9.4 7.55 4.24"/><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><path d="M3.27 6.96 12 12.01l8.73-5.05"/><path d="M12 22.08V12"/>',
  carteira: '<path d="M21 12V7H5a2 2 0 0 1 0-4h14v4"/><path d="M3 5v14a2 2 0 0 0 2 2h16v-5"/><path d="M18 12a2 2 0 0 0 0 4h4v-4Z"/>',
  grafico: '<path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
  historico: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>',
  ajustes: '<path d="M4 21v-7"/><path d="M4 10V3"/><path d="M12 21v-9"/><path d="M12 8V3"/><path d="M20 21v-5"/><path d="M20 12V3"/><path d="M1 14h6"/><path d="M9 8h6"/><path d="M17 16h6"/>',
  escudo: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  sair: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/>',
  busca: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  sino: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
  mais: '<path d="M12 5v14"/><path d="M5 12h14"/>',
  editar: '<path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/>',
  lixo: '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>',
  olho: '<path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/>',
  olhoOff: '<path d="M9.88 9.88a3 3 0 1 0 4.24 4.24"/><path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68"/><path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61"/><path d="m2 2 20 20"/>',
  baixar: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
  arquivo: '<path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><path d="M14 2v6h6"/><path d="M16 13H8"/><path d="M16 17H8"/><path d="M10 9H8"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  alerta: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
  relogio: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  esquerda: '<path d="m15 18-6-6 6-6"/>',
  direita: '<path d="m9 18 6-6-6-6"/>',
  menu: '<path d="M4 6h16"/><path d="M4 12h16"/><path d="M4 18h16"/>',
  atualizar: '<path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/>',
  telefone: '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/>',
  email: '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-10 5L2 7"/>',
  calendario: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4"/><path d="M8 2v4"/><path d="M3 10h18"/>',
  usuario: '<circle cx="12" cy="7" r="4"/><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
  cadeado: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  voltar: '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>',
  velocimetro: '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
  dinheiro: '<path d="M12 2v20"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>',
  bloqueio: '<circle cx="12" cy="12" r="10"/><path d="m4.9 4.9 14.2 14.2"/>',
  assumir: '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="m9 11 3 3L22 4"/>',
  lista: '<path d="M8 6h13"/><path d="M8 12h13"/><path d="M8 18h13"/><path d="M3 6h.01"/><path d="M3 12h.01"/><path d="M3 18h.01"/>',
  entrada: '<path d="M12 17V3"/><path d="m6 11 6 6 6-6"/><path d="M19 21H5"/>',
  saida: '<path d="m18 9-6-6-6 6"/><path d="M12 3v14"/><path d="M5 21h14"/>',
  camadas: '<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
  recolher: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18"/><path d="m16 15-3-3 3-3"/>',
  mensagem: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  camera: '<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3"/>',
  video: '<path d="m22 8-6 4 6 4V8Z"/><rect x="2" y="6" width="14" height="12" rx="2"/>',
  enviar: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
  imprimir: '<path d="M6 9V2h12v7"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/>',
  casa: '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/>',
  patio: '<rect x="3" y="3" width="5" height="18" rx="1.5"/><rect x="10" y="3" width="5" height="12" rx="1.5"/><rect x="17" y="3" width="4" height="8" rx="1.5"/>',
  etiqueta: '<path d="M12.6 2.6A2 2 0 0 0 11.2 2H4a2 2 0 0 0-2 2v7.2a2 2 0 0 0 .6 1.4l8.7 8.7a2.4 2.4 0 0 0 3.4 0l6.6-6.6a2.4 2.4 0 0 0 0-3.4z"/><circle cx="7.5" cy="7.5" r=".5"/>',
  caminhao: '<path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/><path d="M15 18H9"/><path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.62l-3.48-4.35A1 1 0 0 0 17.52 8H14"/><circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/>',
  predio: '<rect x="4" y="2" width="16" height="20" rx="2"/><path d="M9 22v-4h6v4"/><path d="M8 6h.01"/><path d="M16 6h.01"/><path d="M12 6h.01"/><path d="M12 10h.01"/><path d="M12 14h.01"/><path d="M16 10h.01"/><path d="M16 14h.01"/><path d="M8 10h.01"/><path d="M8 14h.01"/>',
  convite: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M19 8v6"/><path d="M22 11h-6"/>',
  copiar: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  whatsapp: '<path d="M3 21l1.65-3.8a9 9 0 1 1 3.4 2.9L3 21"/><path d="M9 10a.5.5 0 0 0 1 0V9a.5.5 0 0 0-1 0v1a5 5 0 0 0 5 5h1a.5.5 0 0 0 0-1h-1a.5.5 0 0 0 0 1"/>',
  porta: '<path d="M13 4h3a2 2 0 0 1 2 2v14"/><path d="M2 20h3"/><path d="M13 20h9"/><path d="M10 12v.01"/><path d="M13 4.56v16.88a.5.5 0 0 1-.6.49l-6-1.2A.5.5 0 0 1 6 20.24V5.76a.5.5 0 0 1 .4-.49l6-1.2a.5.5 0 0 1 .6.49Z"/>',
  ferramenta: '<path d="M12 2v4"/><path d="m16.2 7.8 2.9-2.9"/><path d="M18 12h4"/><path d="m16.2 16.2 2.9 2.9"/><path d="M12 18v4"/><path d="m4.9 19.1 2.9-2.9"/><path d="M2 12h4"/><path d="m4.9 4.9 2.9 2.9"/>',
};
export const icone = (nome, extra = '') => `<svg class="ic ${extra}" viewBox="0 0 24 24" aria-hidden="true">${P[nome] || P.info}</svg>`;

// ----------------------------------------------------------------- formatação
export const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const nf = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
const nn = new Intl.NumberFormat('pt-BR');
function paraData(v) {
  if (!v) return null;
  if (v instanceof Date) return v;
  const s = String(v);
  return /^\d{4}-\d{2}-\d{2}$/.test(s) ? new Date(s + 'T12:00:00') : new Date(s);
}
export const fmt = {
  moeda: (v) => nf.format(Number(v || 0)),
  numero: (v) => nn.format(Number(v || 0)),
  data: (v) => { const d = paraData(v); return d && !isNaN(d) ? d.toLocaleDateString('pt-BR') : '—'; },
  dataHora: (v) => { const d = paraData(v); return d && !isNaN(d) ? d.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—'; },
  relativo: (v) => {
    const d = paraData(v); if (!d) return '—';
    const s = (Date.now() - d.getTime()) / 1000;
    if (s < 60) return 'agora mesmo';
    if (s < 3600) return `há ${Math.floor(s / 60)} min`;
    if (s < 86400) return `há ${Math.floor(s / 3600)} h`;
    if (s < 86400 * 7) return `há ${Math.floor(s / 86400)} dia(s)`;
    return d.toLocaleDateString('pt-BR');
  },
  placa: (p, grande = false) => `<span class="placa${grande ? ' grande' : ''}" title="Placa ${esc(p)}">${esc(p)}</span>`,
  hora: (v) => { const d = paraData(v); return d && !isNaN(d) ? d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : '—'; },
  duracao: (v) => {
    const d = paraData(v); if (!d) return '';
    const min = Math.max(0, Math.floor((Date.now() - d.getTime()) / 60000));
    if (min < 60) return `${min} min`;
    if (min < 60 * 24) return `${Math.floor(min / 60)}h${String(min % 60).padStart(2, '0')}`;
    return `${Math.floor(min / 1440)} dia(s)`;
  },
  percentual: (v) => (v === null || v === undefined ? '—' : `${String(v).replace('.', ',')}%`),
  iniciais: (nome) => String(nome || '?').replace(/\[DEMO\]\s*/, '').split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]).join('').toUpperCase(),
  hoje: () => new Date().toISOString().slice(0, 10),
  inicioMes: () => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth(), 1).toISOString().slice(0, 10); },
};

export const STATUS_COR = {
  agendado: 'roxo', aguardando_avaliacao: 'cinza', em_diagnostico: 'azul', aguardando_aprovacao: 'amarelo', em_negociacao: 'amarelo',
  aguardando_pecas: 'laranja', aguardando_execucao: 'navy', em_execucao: 'azul', em_revisao: 'roxo',
  concluido: 'verde', aguardando_pagamento: 'laranja', pronto_retirada: 'verde', entregue: 'cinza', cancelado: 'vermelho',
};
export const STATUS_NOME = {
  agendado: 'Aguardando entrada', aguardando_avaliacao: 'Aguardando avaliação', em_diagnostico: 'Em diagnóstico',
  aguardando_aprovacao: 'Aguardando aprovação', em_negociacao: 'Em negociação', aguardando_pecas: 'Aguardando peças',
  aguardando_execucao: 'Aguardando execução', em_execucao: 'Em execução', em_revisao: 'Em revisão e testes',
  concluido: 'Serviço concluído', aguardando_pagamento: 'Aguardando pagamento', pronto_retirada: 'Pronto para retirada',
  entregue: 'Entregue', cancelado: 'Cancelado',
};
export const ORDEM_STATUS = Object.keys(STATUS_NOME);
export const badgeStatus = (s) => `<span class="badge ${STATUS_COR[s] || 'cinza'}">${esc(STATUS_NOME[s] || s)}</span>`;
export const badgeDemo = (d) => (d ? ' <span class="badge demo sem-ponto" title="Registro de demonstração">DEMO</span>' : '');
export const badgeAtivo = (a) => (a ? '<span class="badge verde">Ativo</span>' : '<span class="badge cinza">Inativo</span>');

// ----------------------------------------------------------------- DOM
export const $ = (sel, raiz = document) => raiz.querySelector(sel);
export const $$ = (sel, raiz = document) => [...raiz.querySelectorAll(sel)];
export function html(str) {
  const t = document.createElement('template');
  t.innerHTML = str.trim();
  return t.content.firstElementChild;
}
export function debounce(fn, ms = 300) {
  let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

// ----------------------------------------------------------------- toast
export function toast(mensagem, tipo = 'sucesso') {
  const ic = { sucesso: 'check', erro: 'x', info: 'info' }[tipo] || 'info';
  const el = html(`<div class="toast ${tipo}" role="status"><span class="t-ic">${icone(ic)}</span><div>${esc(mensagem)}</div></div>`);
  $('#toasts').appendChild(el);
  setTimeout(() => { el.classList.add('saindo'); setTimeout(() => el.remove(), 250); }, tipo === 'erro' ? 6000 : 3800);
}
export const erro = (e) => toast(e?.message || String(e), 'erro');

// ----------------------------------------------------------------- modal
export function modal({ titulo, subtitulo = '', corpo = '', tamanho = '', rodape = null, aoFechar }) {
  const el = html(`
    <div class="modal-fundo" role="dialog" aria-modal="true" aria-label="${esc(titulo)}">
      <div class="modal ${tamanho}">
        <div class="modal-cab"><div><h3>${esc(titulo)}</h3>${subtitulo ? `<p>${esc(subtitulo)}</p>` : ''}</div>
          <button class="btn-icone sm" data-fechar aria-label="Fechar">${icone('x')}</button></div>
        <div class="modal-corpo"></div>
        ${rodape !== null ? '<div class="modal-rodape"></div>' : ''}
      </div>
    </div>`);
  const corpoEl = $('.modal-corpo', el);
  if (typeof corpo === 'string') corpoEl.innerHTML = corpo; else corpoEl.appendChild(corpo);
  if (rodape) { const r = $('.modal-rodape', el); if (typeof rodape === 'string') r.innerHTML = rodape; else r.appendChild(rodape); }
  const fechar = () => { el.remove(); document.removeEventListener('keydown', esc_); aoFechar?.(); };
  const esc_ = (e) => { if (e.key === 'Escape') fechar(); };
  document.addEventListener('keydown', esc_);
  el.addEventListener('mousedown', (e) => { if (e.target === el) fechar(); });
  $('[data-fechar]', el).onclick = fechar;
  $('#modais').appendChild(el);
  // Foca o primeiro campo, mas só se a pessoa ainda não tiver clicado em outro campo do diálogo
  // (senão o texto que ela está digitando iria parar no campo errado).
  setTimeout(() => {
    if (el.contains(document.activeElement) && document.activeElement !== el) return;
    $('input:not([type=hidden]),select,textarea', corpoEl)?.focus();
  }, 30);
  return { el, corpo: corpoEl, fechar };
}

export function confirmar({ titulo, mensagem, botao = 'Confirmar', perigo = false, campoMotivo = null, motivoOpcional = false }) {
  return new Promise((resolve) => {
    let resolvido = false;
    const corpo = html(`<div>
      <div class="confirmar-ic ${perigo ? 'perigo' : ''}">${icone('alerta')}</div>
      <p style="margin:0 0 4px">${esc(mensagem)}</p>
      ${campoMotivo ? `<div class="campo" style="margin-top:14px"><label>${esc(campoMotivo)}${motivoOpcional ? '' : ' <span class="obr">*</span>'}</label>
        <textarea class="input" rows="3" data-motivo></textarea><span class="erro-campo">Informe pelo menos 3 caracteres.</span></div>` : ''}
    </div>`);
    const rod = html(`<div style="display:contents"><button class="btn btn-secundario" data-nao>Voltar</button>
      <button class="btn ${perigo ? 'btn-perigo' : 'btn-primario'}" data-sim>${esc(botao)}</button></div>`);
    const m = modal({ titulo, corpo, tamanho: 'sm', rodape: rod, aoFechar: () => { if (!resolvido) resolve(false); } });
    $('[data-nao]', rod).onclick = () => m.fechar();
    $('[data-sim]', rod).onclick = () => {
      if (campoMotivo) {
        const v = $('[data-motivo]', corpo).value.trim();
        if (!motivoOpcional && v.length < 3) { $('[data-motivo]', corpo).parentElement.classList.add('invalido'); return; }
        resolvido = true; m.fechar(); resolve(v); return;
      }
      resolvido = true; m.fechar(); resolve(true);
    };
  });
}

// ----------------------------------------------------------------- botões com carregamento
export async function comCarregamento(botao, fn) {
  if (!botao) return fn();
  const original = botao.innerHTML;
  botao.disabled = true;
  botao.innerHTML = `<span class="spinner sm"></span> ${esc(botao.textContent.trim())}`;
  try { return await fn(); } finally { botao.disabled = false; botao.innerHTML = original; }
}

// ----------------------------------------------------------------- formulários
// Campo: {nome, rotulo, tipo, opcoes, obrigatorio, col, ajuda, placeholder, min, max, step, mascara, busca}
function campoHtml(c, valor) {
  const id = `f_${c.nome}_${Math.random().toString(36).slice(2, 7)}`;
  const req = c.obrigatorio ? ' required' : '';
  const v = valor ?? c.padrao ?? '';
  const attrs = `id="${id}" name="${c.nome}" ${c.placeholder ? `placeholder="${esc(c.placeholder)}"` : ''}${req}
    ${c.min !== undefined ? `min="${c.min}"` : ''} ${c.max !== undefined ? `max="${c.max}"` : ''}
    ${c.maxlength ? `maxlength="${c.maxlength}"` : ''} ${c.desabilitado ? 'disabled' : ''}`;
  let controle;
  switch (c.tipo) {
    case 'textarea':
      controle = `<textarea class="input" rows="${c.linhas || 3}" ${attrs}>${esc(v)}</textarea>`; break;
    case 'select':
      controle = `<select class="input" ${attrs}>${c.vazio !== false ? `<option value="">${esc(c.vazio || 'Selecione...')}</option>` : ''}
        ${(c.opcoes || []).map((o) => { const ov = typeof o === 'object' ? o.valor : o; const ot = typeof o === 'object' ? o.texto : o;
          return `<option value="${esc(ov)}" ${String(ov) === String(v) ? 'selected' : ''}>${esc(ot)}</option>`; }).join('')}</select>`; break;
    case 'checkbox':
      return `<div class="campo c${c.col || 12}"><label class="checkbox"><input type="checkbox" name="${c.nome}" ${v ? 'checked' : ''}> ${esc(c.rotulo)}</label>
        ${c.ajuda ? `<span class="ajuda">${esc(c.ajuda)}</span>` : ''}</div>`;
    case 'moeda':
      controle = `<div class="input-prefixo"><span>R$</span><input class="input" type="number" step="0.01" min="0" inputmode="decimal" ${attrs} value="${esc(v)}"></div>`; break;
    case 'senha':
      controle = `<div class="input-grupo"><input class="input" type="password" autocomplete="new-password" ${attrs} value="${esc(v)}">
        <button type="button" class="btn-icone sm" data-ver-senha aria-label="Mostrar senha">${icone('olho')}</button></div>`; break;
    case 'busca':
      controle = `<div class="combo" data-combo="${esc(c.busca)}"><input type="hidden" name="${c.nome}" value="${esc(v)}">
        <input class="input" type="text" role="combobox" aria-autocomplete="list" autocomplete="off" id="${id}" placeholder="${esc(c.placeholder || 'Digite para pesquisar...')}"
          value="${esc(c.textoInicial || '')}" ${c.desabilitado ? 'disabled' : ''}><div class="combo-lista" role="listbox"></div></div>`; break;
    default:
      controle = `<input class="input" type="${c.tipo || 'text'}" ${c.step ? `step="${c.step}"` : ''} ${attrs} value="${esc(v)}"
        ${c.mascara ? `data-mascara="${c.mascara}"` : ''} ${c.tipo === 'email' ? 'autocomplete="email"' : ''}>`;
  }
  return `<div class="campo c${c.col || 12}" data-campo="${c.nome}">
    <label for="${id}">${esc(c.rotulo)}${c.obrigatorio ? ' <span class="obr">*</span>' : ''}</label>
    ${controle}${c.ajuda ? `<span class="ajuda">${esc(c.ajuda)}</span>` : ''}<span class="erro-campo"></span></div>`;
}

export function montarCampos(campos, valores = {}) {
  const secoes = [];
  campos.forEach((c) => {
    const nome = c.secao || '';
    let s = secoes.find((x) => x.nome === nome);
    if (!s) { s = { nome, campos: [] }; secoes.push(s); }
    s.campos.push(c);
  });
  return secoes.map((s) => `<div class="form-secao">${s.nome ? `<h4>${esc(s.nome)}</h4>` : ''}
    <div class="form-grade">${s.campos.map((c) => campoHtml(c, valores[c.nome])).join('')}</div></div>`).join('');
}

const MASCARAS = {
  telefone: (v) => {
    const d = v.replace(/\D/g, '').slice(0, 11);
    if (d.length <= 2) return d ? `(${d}` : '';
    if (d.length <= 6) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
    if (d.length <= 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
    return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
  },
  placa: (v) => v.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 7),
  documento: (v) => {
    const d = v.replace(/\D/g, '').slice(0, 14);
    if (d.length <= 11) return d.replace(/(\d{3})(\d)/, '$1.$2').replace(/(\d{3})(\d)/, '$1.$2').replace(/(\d{3})(\d{1,2})$/, '$1-$2');
    return d.replace(/^(\d{2})(\d)/, '$1.$2').replace(/^(\d{2})\.(\d{3})(\d)/, '$1.$2.$3').replace(/\.(\d{3})(\d)/, '.$1/$2').replace(/(\d{4})(\d)/, '$1-$2');
  },
};

export function ativarCampos(raiz) {
  $$('[data-mascara]', raiz).forEach((inp) => {
    const f = MASCARAS[inp.dataset.mascara];
    if (!f) return;
    inp.value = f(inp.value);
    inp.addEventListener('input', () => { inp.value = f(inp.value); });
  });
  $$('[data-ver-senha]', raiz).forEach((b) => {
    b.onclick = () => {
      const inp = b.parentElement.querySelector('input');
      const ver = inp.type === 'password';
      inp.type = ver ? 'text' : 'password';
      b.innerHTML = icone(ver ? 'olhoOff' : 'olho');
      b.setAttribute('aria-label', ver ? 'Ocultar senha' : 'Mostrar senha');
    };
  });
  $$('[data-combo]', raiz).forEach(ativarCombo);
  $$('.input', raiz).forEach((i) => i.addEventListener('input', () => i.closest('.campo')?.classList.remove('invalido')));
}

// Combo de busca remota (clientes, veículos, peças...)
const FONTES = {
  clientes: { url: '/clientes/opcoes', texto: (o) => o.nome, sub: (o) => o.telefone },
  veiculos: { url: '/veiculos/opcoes', texto: (o) => `${o.placa} — ${o.marca} ${o.modelo}`, sub: (o) => o.cliente_nome },
  pecas: { url: '/pecas/opcoes', texto: (o) => `${o.nome} (${o.sku})`, sub: (o) => `${fmt.moeda(o.preco_venda)} · ${o.quantidade} em estoque` },
};
function ativarCombo(combo) {
  const fonte = FONTES[combo.dataset.combo];
  const oculto = $('input[type=hidden]', combo);
  const texto = $('input[type=text]', combo);
  const lista = $('.combo-lista', combo);
  let itens = [];
  let foco = -1;
  const render = () => {
    lista.innerHTML = itens.length ? itens.map((o, i) => `<div class="combo-opcao ${i === foco ? 'foco' : ''}" role="option" aria-selected="${i === foco}" data-i="${i}">
      ${esc(fonte.texto(o))}<small>${esc(fonte.sub(o) || '')}</small></div>`).join('') : '<div class="combo-vazio">Nenhum resultado encontrado.</div>';
    lista.classList.add('aberto');
  };
  const escolher = (o) => {
    oculto.value = o.id; texto.value = fonte.texto(o); lista.classList.remove('aberto');
    combo.closest('.campo')?.classList.remove('invalido');
    combo.dispatchEvent(new CustomEvent('selecionado', { detail: o, bubbles: true }));
  };
  const buscar = debounce(async () => {
    try { itens = await api.get(fonte.url, { q: texto.value }); foco = -1; render(); } catch (e) { erro(e); }
  }, 250);
  texto.addEventListener('input', () => { oculto.value = ''; buscar(); });
  texto.addEventListener('focus', buscar);
  texto.addEventListener('keydown', (e) => {
    if (!lista.classList.contains('aberto')) return;
    if (e.key === 'ArrowDown') { foco = Math.min(foco + 1, itens.length - 1); render(); e.preventDefault(); }
    if (e.key === 'ArrowUp') { foco = Math.max(foco - 1, 0); render(); e.preventDefault(); }
    if (e.key === 'Enter' && foco >= 0) { escolher(itens[foco]); e.preventDefault(); }
    if (e.key === 'Escape') lista.classList.remove('aberto');
  });
  lista.addEventListener('mousedown', (e) => {
    const op = e.target.closest('[data-i]');
    if (op) { e.preventDefault(); escolher(itens[op.dataset.i]); }
  });
  texto.addEventListener('blur', () => setTimeout(() => lista.classList.remove('aberto'), 150));
}

export function lerFormulario(form, campos) {
  const dados = {};
  let valido = true;
  campos.forEach((c) => {
    const el = form.elements[c.nome];
    if (!el) return;
    let v;
    if (c.tipo === 'checkbox') v = el.checked;
    else v = (el.value ?? '').trim();
    const campoEl = form.querySelector(`[data-campo="${c.nome}"]`);
    if (c.obrigatorio && (v === '' || v === null)) {
      valido = false;
      if (campoEl) { campoEl.classList.add('invalido'); $('.erro-campo', campoEl).textContent = 'Campo obrigatório.'; }
      return;
    }
    if (c.tipo !== 'checkbox' && v === '') v = c.vazioComo !== undefined ? c.vazioComo : null;
    else if (['number', 'moeda'].includes(c.tipo) || c.numerico) v = v === null ? null : Number(v);
    dados[c.nome] = v;
  });
  if (!valido) {
    form.querySelector('.invalido .input, .invalido input')?.focus();
    throw new Error('Preencha os campos obrigatórios destacados.');
  }
  return dados;
}

/** Abre um formulário em modal. `enviar(dados)` deve retornar a resposta do servidor. */
export function formModal({ titulo, subtitulo, campos, valores = {}, enviar, botao = 'Salvar', tamanho = '', aoMontar }) {
  const form = html(`<form novalidate>${montarCampos(campos, valores)}<div class="alerta erro" role="alert" hidden data-erro></div></form>`);
  const rod = html(`<div style="display:contents"><button type="button" class="btn btn-secundario" data-cancelar>Cancelar</button>
    <button type="button" class="btn btn-primario" data-enviar>${icone('check')} ${esc(botao)}</button></div>`);
  const m = modal({ titulo, subtitulo, corpo: form, rodape: rod, tamanho });
  ativarCampos(form);
  aoMontar?.(form, m);
  $('[data-cancelar]', rod).onclick = m.fechar;
  const submeter = async () => {
    const caixa = $('[data-erro]', form);
    caixa.hidden = true;
    let dados;
    try { dados = lerFormulario(form, campos); } catch (e) { caixa.textContent = e.message; caixa.hidden = false; return; }
    await comCarregamento($('[data-enviar]', rod), async () => {
      try {
        const r = await enviar(dados, form);
        m.fechar();
        if (r?.message) toast(r.message);
      } catch (e) { caixa.innerHTML = `${icone('alerta')}<div>${esc(e.message)}</div>`; caixa.hidden = false; }
    });
  };
  $('[data-enviar]', rod).onclick = submeter;
  form.addEventListener('submit', (e) => { e.preventDefault(); submeter(); });
  form.addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.tagName === 'INPUT' && !e.target.closest('.combo')) { e.preventDefault(); submeter(); } });
  return m;
}

// ----------------------------------------------------------------- tabela
export function vazio({ ic = 'info', titulo, texto = '', acao = '' }) {
  return `<div class="vazio"><div class="vazio-ic">${icone(ic)}</div><h4>${esc(titulo)}</h4><p>${esc(texto)}</p>${acao}</div>`;
}

export function carregando(texto = 'Carregando...') {
  return `<div class="carregando-bloco"><div class="spinner"></div><span>${esc(texto)}</span></div>`;
}

/** colunas: [{titulo, render(l) -> html, classe}] */
export function tabela({ colunas, linhas, vazio: v, aoClicar, rodape = '' }) {
  if (!linhas.length) return vazio(v || { titulo: 'Nenhum registro encontrado' });
  return `<div class="tabela-wrap"><table class="tabela responsiva"><thead><tr>${colunas.map((c) => `<th class="${c.classe || ''}">${esc(c.titulo)}</th>`).join('')}</tr></thead>
    <tbody>${linhas.map((l, i) => `<tr ${aoClicar ? `class="clicavel" data-linha="${i}"` : ''}>${colunas.map((c) => `<td class="${c.classe || ''}" data-rotulo="${esc(c.titulo)}">${c.render(l)}</td>`).join('')}</tr>`).join('')}</tbody>
    ${rodape}</table></div>`;
}

export function ligarCliqueLinhas(raiz, linhas, fn) {
  $$('tr[data-linha]', raiz).forEach((tr) => tr.addEventListener('click', (e) => {
    if (e.target.closest('button, a, input, select')) return;
    fn(linhas[tr.dataset.linha]);
  }));
}

export function paginacao({ page, page_size, total }, aoMudar) {
  const paginas = Math.max(1, Math.ceil(total / page_size));
  const el = html(`<div class="paginacao"><span>${total ? `Mostrando ${(page - 1) * page_size + 1}–${Math.min(page * page_size, total)} de ${fmt.numero(total)}` : 'Nenhum registro'}</span><div class="pags"></div></div>`);
  const pags = $('.pags', el);
  const btn = (rot, p, ativo = false, desab = false) => {
    const b = html(`<button type="button" ${desab ? 'disabled' : ''} class="${ativo ? 'ativo' : ''}">${rot}</button>`);
    b.onclick = () => aoMudar(p);
    pags.appendChild(b);
  };
  btn(icone('esquerda'), page - 1, false, page <= 1);
  const ini = Math.max(1, Math.min(page - 2, paginas - 4));
  for (let p = ini; p <= Math.min(paginas, ini + 4); p++) btn(String(p), p, p === page);
  btn(icone('direita'), page + 1, false, page >= paginas);
  return el;
}

/** Lista paginada com filtros: renderiza tabela + paginação em `alvo`. */
export function listaPaginada({ alvo, url, filtros, colunas, vazio: v, aoClicar, pageSize = 15 }) {
  let page = 1;
  let token = 0;
  const carregar = async (p = page) => {
    page = p;
    const meu = ++token;
    alvo.innerHTML = carregando();
    try {
      const r = await api.get(url, { ...filtros(), page, page_size: pageSize });
      if (meu !== token) return;
      alvo.innerHTML = tabela({ colunas, linhas: r.items, vazio: v, aoClicar });
      if (aoClicar) ligarCliqueLinhas(alvo, r.items, aoClicar);
      if (r.total > pageSize) alvo.appendChild(paginacao(r, carregar));
      alvo.dispatchEvent(new CustomEvent('carregado', { detail: r }));
    } catch (e) {
      alvo.innerHTML = vazio({ ic: 'alerta', titulo: 'Não foi possível carregar', texto: e.message });
    }
  };
  return { carregar, recarregar: () => carregar(page) };
}

export function abas(raiz, aoTrocar) {
  $$('.abas', raiz).forEach((l) => l.setAttribute('role', 'tablist'));
  const todas = $$('.aba', raiz);
  const marcar = () => todas.forEach((x) => x.setAttribute('aria-selected', x.classList.contains('ativa') ? 'true' : 'false'));
  todas.forEach((b) => {
    b.setAttribute('role', 'tab');
    b.type = 'button';
    b.addEventListener('click', () => {
      todas.forEach((x) => x.classList.toggle('ativa', x === b));
      marcar();
      // Painéis marcados com data-painel acompanham a aba escolhida automaticamente.
      $$('[data-painel]', raiz).forEach((p) => { p.hidden = p.dataset.painel !== b.dataset.aba; });
      aoTrocar?.(b.dataset.aba);
    });
  });
  marcar();
}

// ----------------------------------------------------------------- componentes extras
export const PRIORIDADE = {
  urgente: ['Urgente', 'vermelho'], recomendado: ['Recomendado', 'amarelo'], opcional: ['Opcional', 'cinza'],
};
export const badgePrioridade = (p) => { const [n, c] = PRIORIDADE[p] || PRIORIDADE.recomendado; return `<span class="badge ${c}">${n}</span>`; };
export const CONDICAO = { urgente: ['Urgente', 'vermelho'], atencao: ['Atenção', 'amarelo'], ok: ['Ok', 'verde'] };
export const badgeCondicao = (c) => { const [n, cor] = CONDICAO[c] || CONDICAO.ok; return `<span class="badge ${cor}">${n}</span>`; };
export const PERFIL_NOME = { admin: 'Administrador', mecanico: 'Mecânico', cliente: 'Cliente' };

// Interruptor liga/desliga acessível (checkbox com role="switch").
export const chaveLiga = ({ nome, marcado = false, rotulo = '', desativado = false }) =>
  `<label class="chave-liga"><input type="checkbox" role="switch" name="${esc(nome)}" ${marcado ? 'checked' : ''} ${desativado ? 'disabled' : ''}
    aria-label="${esc(rotulo)}"><span></span></label>`;

export async function copiarTexto(texto) {
  try { await navigator.clipboard.writeText(texto); toast('Copiado para a área de transferência.'); }
  catch { toast('Não foi possível copiar automaticamente. Selecione o texto e copie.', 'erro'); }
}

// Lê um arquivo do computador/celular como base64; fotos grandes são reduzidas antes do envio.
export function lerArquivo(arquivo, { maxLado = 1600, qualidade = 0.82 } = {}) {
  return new Promise((resolve, reject) => {
    const leitor = new FileReader();
    leitor.onerror = () => reject(new Error('Não foi possível ler o arquivo.'));
    leitor.onload = () => {
      const dataUrl = String(leitor.result);
      if (!arquivo.type.startsWith('image/') || arquivo.type === 'image/gif') {
        resolve({ mime: arquivo.type, base64: dataUrl.split(',')[1], dataUrl }); return;
      }
      const img = new Image();
      img.onerror = () => reject(new Error('A imagem enviada não pôde ser aberta.'));
      img.onload = () => {
        const escala = Math.min(1, maxLado / Math.max(img.width, img.height));
        const c = document.createElement('canvas');
        c.width = Math.round(img.width * escala); c.height = Math.round(img.height * escala);
        c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
        const saida = c.toDataURL('image/jpeg', qualidade);
        resolve({ mime: 'image/jpeg', base64: saida.split(',')[1], dataUrl: saida });
      };
      img.src = dataUrl;
    };
    leitor.readAsDataURL(arquivo);
  });
}
