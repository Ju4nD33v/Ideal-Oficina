import { $, badgeAtivo, badgeDemo, debounce, esc, fmt, icone, listaPaginada } from '../ui.js';
import { formVeiculo } from './_formularios.js';

export default async function veiculos({ el, query, ir }) {
  el.innerHTML = `
    <div class="cabecalho"><div><h1>Veículos</h1><p>Frota atendida pela oficina, identificada pela placa.</p></div>
      <div class="cabecalho-acoes"><button class="btn btn-primario" data-novo>${icone('mais')} Novo veículo</button></div></div>
    <div class="card">
      <div class="barra-filtros"><div class="campo-busca">${icone('busca')}<input class="input" data-q placeholder="Pesquisar por placa, marca, modelo ou proprietário" value="${esc(query.q || '')}"></div></div>
      <div data-lista></div>
    </div>`;
  const lista = listaPaginada({
    alvo: $('[data-lista]', el), url: '/veiculos', filtros: () => ({ q: $('[data-q]', el).value }),
    colunas: [
      { titulo: 'ID', render: (v) => `<span class="muted">#${v.id}</span>` },
      { titulo: 'Placa', render: (v) => fmt.placa(v.placa) + badgeDemo(v.demo) },
      { titulo: 'Veículo', render: (v) => `<span class="forte">${esc(v.marca)} ${esc(v.modelo)}</span><span class="sub">${esc(v.cor || '')} ${v.combustivel ? '· ' + esc(v.combustivel) : ''}</span>` },
      { titulo: 'Ano', render: (v) => `${v.ano_fabricacao || '—'}${v.ano_modelo ? '/' + v.ano_modelo : ''}` },
      { titulo: 'KM', classe: 'num', render: (v) => fmt.numero(v.quilometragem) },
      { titulo: 'Proprietário', render: (v) => `<a href="#/clientes/${v.cliente_id}">${esc(v.cliente_nome)}</a>` },
      { titulo: 'OS', classe: 'num', render: (v) => v.qtd_ordens },
      { titulo: 'Situação', render: (v) => badgeAtivo(v.ativo) },
      { titulo: '', classe: 'acoes', render: (v) => `<a class="btn btn-secundario btn-sm" href="#/veiculos/${v.id}">${icone('olho')} Histórico</a>` },
    ],
    vazio: { ic: 'carro', titulo: 'Nenhum veículo encontrado', texto: 'Cadastre um veículo vinculado a um cliente.' },
    aoClicar: (v) => ir(`#/veiculos/${v.id}`),
  });
  $('[data-novo]', el).onclick = () => formVeiculo(null, (r) => ir(`#/veiculos/${r.id}`));
  $('[data-q]', el).addEventListener('input', debounce(() => lista.carregar(1)));
  lista.carregar(1);
}
