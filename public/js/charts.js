// Gráficos em SVG, sem bibliotecas externas.
// Regras: barras finas com cantos de 4px na ponta, grade discreta, um único eixo,
// dica (tooltip) ao passar o mouse e tabela de dados alternativa.
import { esc, fmt } from './ui.js';

const CORES = ['var(--serie-1)', 'var(--serie-2)'];

function escalaMax(max) {
  if (max <= 0) return 1;
  const pot = 10 ** Math.floor(Math.log10(max));
  const passo = [1, 2, 2.5, 5, 10].find((m) => (m * pot) * 4 >= max) * pot;
  return passo * 4;
}

function compacto(v, formato) {
  if (formato === 'moeda') {
    if (Math.abs(v) >= 1e6) return `R$ ${(v / 1e6).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} mi`;
    if (Math.abs(v) >= 1e3) return `R$ ${(v / 1e3).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} mil`;
    return `R$ ${Math.round(v)}`;
  }
  return fmt.numero(v);
}

const valorFmt = (v, formato) => (formato === 'moeda' ? fmt.moeda(v) : fmt.numero(v));

// Barra com cantos arredondados apenas na ponta (topo), presa à base.
function barraV(x, y, w, h) {
  if (h <= 0) return '';
  const r = Math.min(4, w / 2, h);
  return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
}
function barraH(x, y, w, h) {
  if (w <= 0) return '';
  const r = Math.min(4, h / 2, w);
  return `M${x},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h - r}Q${x + w},${y + h} ${x + w - r},${y + h}H${x}Z`;
}

function montarBase(el, opcoes, desenhar) {
  el.classList.add('grafico');
  el.innerHTML = '';
  const temDados = opcoes.dados.some((d) => (opcoes.series || [{ campo: 'valor' }]).some((s) => Number(d[s.campo]) > 0));
  if (!temDados) {
    el.innerHTML = `<div class="grafico-vazio">${esc(opcoes.vazio || 'Ainda não há dados suficientes para este gráfico.')}</div>`;
    return;
  }
  const area = document.createElement('div');
  area.style.position = 'relative';
  const tip = document.createElement('div');
  tip.className = 'tooltip';
  el.appendChild(area);
  const render = () => { area.innerHTML = ''; area.appendChild(tip); desenhar(area, tip, el.clientWidth || 600); };
  render();
  const ro = new ResizeObserver(() => { if (Math.abs((el._larg || 0) - el.clientWidth) > 4) { el._larg = el.clientWidth; render(); } });
  el._larg = el.clientWidth;
  ro.observe(el);
}

function mostrarTip(tip, x, y, titulo, linhas) {
  tip.innerHTML = `<strong>${esc(titulo)}</strong>${linhas.map((l) => `<div class="linha">${l.cor ? `<span class="cor" style="background:${l.cor}"></span>` : ''}${esc(l.rotulo ? l.rotulo + ': ' : '')}${esc(l.valor)}</div>`).join('')}`;
  tip.style.left = `${x}px`;
  tip.style.top = `${y}px`;
  tip.style.display = 'block';
}

/** Barras verticais. series: [{campo, nome}] (1 ou 2 séries, nunca eixo duplo). */
export function barras(el, { dados, series = [{ campo: 'valor', nome: '' }], formato = 'numero', altura = 240, vazio }) {
  montarBase(el, { dados, series, vazio }, (area, tip, largura) => {
    const m = { t: 12, r: 8, b: 28, l: formato === 'moeda' ? 70 : 40 };
    const w = largura - m.l - m.r;
    const h = altura - m.t - m.b;
    const max = escalaMax(Math.max(...dados.flatMap((d) => series.map((s) => Number(d[s.campo]) || 0))));
    const banda = w / dados.length;
    const larguraGrupo = Math.min(banda * 0.62, series.length > 1 ? 34 : 30);
    const lb = (larguraGrupo - (series.length - 1) * 2) / series.length;
    const y = (v) => m.t + h - (v / max) * h;
    let svg = `<svg viewBox="0 0 ${largura} ${altura}" height="${altura}" role="img">`;
    for (let i = 0; i <= 4; i++) {
      const v = (max / 4) * i;
      svg += `<line class="${i ? 'grade-linha' : 'base'}" x1="${m.l}" x2="${largura - m.r}" y1="${y(v)}" y2="${y(v)}"/>`;
      svg += `<g class="eixo"><text x="${m.l - 8}" y="${y(v) + 4}" text-anchor="end">${esc(compacto(v, formato))}</text></g>`;
    }
    const maiorRotulo = Math.max(...dados.map((d) => String(d.rotulo).length));
    const pularRotulo = Math.max(1, Math.ceil((maiorRotulo * 7.4 + 10) / banda));
    dados.forEach((d, i) => {
      const x0 = m.l + i * banda + (banda - larguraGrupo) / 2;
      series.forEach((s, si) => {
        const v = Number(d[s.campo]) || 0;
        svg += `<path class="barra" data-i="${i}" fill="${CORES[si]}" d="${barraV(x0 + si * (lb + 2), y(v), lb, m.t + h - y(v))}"/>`;
      });
      if (i % pularRotulo === 0) svg += `<g class="eixo"><text x="${m.l + i * banda + banda / 2}" y="${altura - 8}" text-anchor="middle">${esc(d.rotulo)}</text></g>`;
      svg += `<rect class="alvo-hover" data-i="${i}" x="${m.l + i * banda}" y="${m.t}" width="${banda}" height="${h}"/>`;
    });
    svg += '</svg>';
    area.insertAdjacentHTML('beforeend', svg);
    area.querySelectorAll('.alvo-hover').forEach((alvo) => {
      alvo.addEventListener('mouseenter', () => {
        const i = Number(alvo.dataset.i);
        const d = dados[i];
        el.classList.add('hover-ativo');
        area.querySelectorAll(`.barra`).forEach((b) => b.classList.toggle('ativa', b.dataset.i === String(i)));
        const topo = Math.min(...series.map((s) => y(Number(d[s.campo]) || 0)));
        mostrarTip(tip, m.l + i * banda + banda / 2, topo, d.rotulo,
          series.map((s, si) => ({ cor: series.length > 1 ? CORES[si] : null, rotulo: s.nome, valor: valorFmt(d[s.campo], formato) })));
      });
      alvo.addEventListener('mouseleave', () => { el.classList.remove('hover-ativo'); tip.style.display = 'none'; });
    });
  });
}

/** Barras horizontais com rótulo e valor direto (para categorias com nomes longos). */
export function barrasH(el, { dados, formato = 'numero', vazio, corFn }) {
  montarBase(el, { dados, vazio }, (area, tip, largura) => {
    const linha = 30;
    const rotuloL = Math.min(170, largura * 0.38);
    const valorL = formato === 'moeda' ? 92 : 40;
    const w = largura - rotuloL - valorL - 8;
    const altura = dados.length * linha;
    const max = Math.max(...dados.map((d) => Number(d.valor) || 0)) || 1;
    let svg = `<svg viewBox="0 0 ${largura} ${altura}" height="${altura}" role="img">`;
    dados.forEach((d, i) => {
      const v = Number(d.valor) || 0;
      const yy = i * linha;
      svg += `<text class="rotulo-barra" x="0" y="${yy + 19}">${esc(d.rotulo.length > 26 ? d.rotulo.slice(0, 25) + '…' : d.rotulo)}</text>`;
      svg += `<rect x="${rotuloL}" y="${yy + 8}" width="${w}" height="14" rx="4" fill="rgba(240,236,228,.06)"/>`;
      svg += `<path class="barra" data-i="${i}" fill="${corFn ? corFn(d) : CORES[0]}" d="${barraH(rotuloL, yy + 8, (v / max) * w, 14)}"/>`;
      svg += `<text class="rotulo-valor" x="${largura}" y="${yy + 19}" text-anchor="end">${esc(formato === 'moeda' ? fmt.moeda(v) : fmt.numero(v))}</text>`;
      svg += `<rect class="alvo-hover" data-i="${i}" x="0" y="${yy}" width="${largura}" height="${linha}"/>`;
    });
    svg += '</svg>';
    area.insertAdjacentHTML('beforeend', svg);
    area.querySelectorAll('.alvo-hover').forEach((alvo) => {
      alvo.addEventListener('mouseenter', () => {
        const i = Number(alvo.dataset.i);
        el.classList.add('hover-ativo');
        area.querySelectorAll('.barra').forEach((b) => b.classList.toggle('ativa', b.dataset.i === String(i)));
        mostrarTip(tip, rotuloL + w / 2, i * linha + 6, dados[i].rotulo, [{ valor: valorFmt(dados[i].valor, formato) }]);
      });
      alvo.addEventListener('mouseleave', () => { el.classList.remove('hover-ativo'); tip.style.display = 'none'; });
    });
  });
}

export function legenda(series) {
  return `<div class="legenda">${series.map((s, i) => `<span><i style="background:${CORES[i]}"></i>${esc(s.nome)}</span>`).join('')}</div>`;
}

/** Tabela alternativa com os mesmos dados do gráfico (acessibilidade). */
export function tabelaDados(dados, series, formato) {
  return `<div class="tabela-wrap"><table class="tabela"><thead><tr><th>Período</th>${series.map((s) => `<th class="num">${esc(s.nome || 'Valor')}</th>`).join('')}</tr></thead>
    <tbody>${dados.map((d) => `<tr><td>${esc(d.rotulo)}</td>${series.map((s) => `<td class="num">${esc(valorFmt(d[s.campo], formato))}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
