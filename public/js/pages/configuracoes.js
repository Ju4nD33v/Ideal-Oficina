// Dados da oficina (administrador): identidade, logotipo, unidade, horário, mensagem ao cliente,
// metas, documentos e dados de demonstração.
import { api } from '../api.js';
import { estado } from '../app.js';
import { $, ativarCampos, comCarregamento, confirmar, erro, esc, icone, lerArquivo, lerFormulario, montarCampos, toast } from '../ui.js';

const S1 = 'Identificação (aparece nos documentos PDF e no portal do cliente)';
const S2 = 'Atendimento ao cliente';
const S3 = 'Metas e regras';
const CAMPOS = [
  { nome: 'oficina_nome', rotulo: 'Nome da oficina', obrigatorio: true, col: 8, secao: S1 },
  { nome: 'oficina_unidade', rotulo: 'Unidade', col: 4, secao: S1, placeholder: 'Ex.: Unidade Centro', vazioComo: '' },
  { nome: 'oficina_cnpj', rotulo: 'CNPJ', col: 4, mascara: 'documento', secao: S1, vazioComo: '' },
  { nome: 'oficina_telefone', rotulo: 'Telefone / WhatsApp', col: 4, mascara: 'telefone', secao: S1, vazioComo: '' },
  { nome: 'oficina_email', rotulo: 'E-mail', col: 4, tipo: 'email', secao: S1, vazioComo: '' },
  { nome: 'oficina_endereco', rotulo: 'Endereço', secao: S1, vazioComo: '' },
  { nome: 'horario_funcionamento', rotulo: 'Horário de funcionamento', tipo: 'textarea', secao: S2, vazioComo: '',
    placeholder: 'Seg. a sex.: 8h às 18h\nSábado: 8h às 12h' },
  { nome: 'mensagem_boas_vindas', rotulo: 'Mensagem de boas-vindas no portal do cliente', tipo: 'textarea', secao: S2, vazioComo: '',
    placeholder: 'Ex.: Obrigado por confiar o seu carro à nossa equipe! Qualquer dúvida, fale com a gente por aqui.' },
  { nome: 'orcamento_validade_dias', rotulo: 'Validade dos orçamentos (dias)', tipo: 'number', min: 1, max: 90, col: 4, secao: S3, obrigatorio: true },
  { nome: 'meta_aprovacao', rotulo: 'Meta de orçamentos aprovados (%)', tipo: 'number', min: 1, max: 100, col: 4, secao: S3, obrigatorio: true },
  { nome: 'comissao_padrao', rotulo: 'Comissão padrão dos mecânicos (%)', tipo: 'number', min: 0, max: 100, step: '0.5', col: 4, secao: S3, obrigatorio: true,
    ajuda: 'Usada quando o mecânico não tem comissão própria.' },
];

export default async function configuracoes({ el }) {
  const cfg = await api.get('/sistema/configuracoes');
  let logo = cfg.oficina_logo || '';
  el.innerHTML = `
    <div class="cabecalho entrada"><div><span class="rotulo-secao">administração</span><h1>Dados da <em>oficina</em></h1>
      <p>Informações que aparecem para a equipe, nos documentos e no portal do cliente.</p></div></div>
    <div class="grade g-2-1">
      <div class="card"><div class="card-corpo"><form data-form novalidate>
        <div class="form-secao"><h4>Logotipo</h4>
          <div class="flex wrap" style="gap:18px">
            <div data-previa style="width:88px;height:88px;border-radius:50%;border:1px solid var(--borda-forte);display:grid;place-items:center;overflow:hidden;background:var(--superficie-2)"></div>
            <div class="grade" style="gap:8px">
              <div class="flex wrap"><label class="btn btn-secundario btn-sm" style="cursor:pointer">${icone('camera')} Escolher imagem
                <input type="file" accept="image/png,image/jpeg,image/webp" data-logo hidden></label>
                <button type="button" class="btn btn-fantasma btn-sm" data-sem-logo>${icone('lixo')} Remover</button></div>
              <span class="pequeno muted">PNG, JPG ou WEBP. A imagem é reduzida automaticamente.</span></div></div></div>
        ${montarCampos(CAMPOS, cfg)}
        <div class="form-acoes"><button class="btn btn-primario" type="submit">${icone('check')} Salvar dados da oficina</button></div></form></div></div>
      <div class="grade" style="align-content:start">
        ${estado.modoDemo ? '' : `<div class="card"><div class="card-cab"><div><h3>Dados de demonstração</h3><p>Para conhecer o sistema e treinar a equipe.</p></div></div>
          <div class="card-corpo"><p class="pequeno muted" style="margin-top:0">Carrega clientes, veículos, mecânicos, peças, fornecedores, catálogo,
            ordens com inspeção, mensagens e pagamentos fictícios, todos marcados com <span class="badge demo sem-ponto">DEMO</span>.
            Inclui um acesso de teste ao portal do cliente. Podem ser removidos a qualquer momento sem afetar os dados reais.</p>
            <div class="flex wrap"><button class="btn btn-secundario btn-sm" data-carregar>${icone('camadas')} Carregar demonstração</button>
            <button class="btn btn-perigo btn-sm" data-remover>${icone('lixo')} Remover demonstração</button></div></div></div>`}
        <div class="card"><div class="card-cab"><div><h3>Segurança e privacidade</h3></div></div><div class="card-corpo pequeno">
          <ul style="margin:0;padding-left:18px;line-height:1.9" class="muted">
            <li>Senhas armazenadas com criptografia (PBKDF2-SHA256).</li><li>Sessões protegidas e bloqueio após tentativas inválidas.</li>
            <li>Permissões verificadas no servidor para cada ação.</li><li>Clientes só enxergam os próprios dados.</li>
            <li>Ações importantes ficam registradas na auditoria.</li><li>Dados pessoais podem ser anonimizados (LGPD).</li></ul></div></div>
      </div>
    </div>`;
  const form = $('[data-form]', el);
  ativarCampos(form);
  const previa = () => {
    $('[data-previa]', el).innerHTML = logo ? `<img src="${esc(logo)}" alt="Logotipo atual" style="width:100%;height:100%;object-fit:cover">`
      : `<span class="muted pequeno">sem logo</span>`;
  };
  previa();
  $('[data-logo]', el).addEventListener('change', async (e) => {
    const arq = e.target.files[0];
    if (!arq) return;
    try {
      const r = await lerArquivo(arq, { maxLado: 320, qualidade: 0.85 });
      if (r.dataUrl.length > 390000) throw new Error('A imagem continua grande demais. Escolha outra.');
      logo = r.dataUrl; previa();
    } catch (err) { erro(err); }
    e.target.value = '';
  });
  $('[data-sem-logo]', el).onclick = () => { logo = ''; previa(); };
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    let dados;
    try { dados = lerFormulario(form, CAMPOS); } catch (err) { erro(err); return; }
    dados.oficina_logo = logo;
    await comCarregamento($('button[type=submit]', form), async () => {
      try {
        toast((await api.put('/sistema/configuracoes', dados)).message);
        estado.oficina = dados.oficina_nome; estado.unidade = dados.oficina_unidade || ''; estado.logo = logo;
      } catch (err) { erro(err); }
    });
  });
  ($('[data-carregar]', el) || {}).onclick = (e) => comCarregamento(e.currentTarget, async () => {
    if (!await confirmar({ titulo: 'Carregar dados de demonstração', mensagem: 'Serão criados registros fictícios marcados como DEMO. Deseja continuar?', botao: 'Carregar' })) return;
    try { toast((await api.post('/sistema/demo')).message); } catch (err) { erro(err); }
  });
  ($('[data-remover]', el) || {}).onclick = (e) => comCarregamento(e.currentTarget, async () => {
    if (!await confirmar({ titulo: 'Remover dados de demonstração', perigo: true, mensagem: 'Todos os registros marcados como DEMO serão excluídos. Os dados reais não serão afetados.', botao: 'Remover' })) return;
    try { toast((await api.del('/sistema/demo')).message); } catch (err) { erro(err); }
  });
}
