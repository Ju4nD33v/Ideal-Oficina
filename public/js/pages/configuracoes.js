import { api } from '../api.js';
import { $, ativarCampos, comCarregamento, confirmar, erro, icone, lerFormulario, montarCampos, toast } from '../ui.js';

const CAMPOS = [
  { nome: 'oficina_nome', rotulo: 'Nome da oficina', obrigatorio: true, col: 8, secao: 'Dados da oficina (aparecem nos documentos PDF)' },
  { nome: 'oficina_cnpj', rotulo: 'CNPJ', col: 4, mascara: 'documento', secao: 'Dados da oficina (aparecem nos documentos PDF)', vazioComo: '' },
  { nome: 'oficina_telefone', rotulo: 'Telefone', col: 4, mascara: 'telefone', secao: 'Dados da oficina (aparecem nos documentos PDF)', vazioComo: '' },
  { nome: 'oficina_email', rotulo: 'E-mail', col: 8, tipo: 'email', secao: 'Dados da oficina (aparecem nos documentos PDF)', vazioComo: '' },
  { nome: 'oficina_endereco', rotulo: 'Endereço', secao: 'Dados da oficina (aparecem nos documentos PDF)', vazioComo: '' },
  { nome: 'orcamento_validade_dias', rotulo: 'Validade dos orçamentos (dias)', tipo: 'number', min: 1, max: 90, col: 4, secao: 'Orçamentos', obrigatorio: true },
];

export default async function configuracoes({ el }) {
  const cfg = await api.get('/sistema/configuracoes');
  el.innerHTML = `
    <div class="cabecalho"><div><h1>Configurações</h1><p>Dados da oficina, documentos e dados de demonstração.</p></div></div>
    <div class="grade g-2-1">
      <div class="card"><div class="card-corpo"><form data-form novalidate>${montarCampos(CAMPOS, cfg)}
        <div class="form-acoes"><button class="btn btn-primario" type="submit">${icone('check')} Salvar configurações</button></div></form></div></div>
      <div class="grade" style="align-content:start">
        <div class="card"><div class="card-cab"><div><h3>Dados de demonstração</h3><p>Para conhecer o sistema e treinar a equipe.</p></div></div>
          <div class="card-corpo"><p class="pequeno muted" style="margin-top:0">Carrega clientes, veículos, mecânicos, peças, ordens e pagamentos fictícios,
            todos identificados com a marca <span class="badge demo sem-ponto">DEMO</span>. Eles podem ser removidos a qualquer momento sem afetar os dados reais.</p>
            <div class="flex wrap"><button class="btn btn-secundario btn-sm" data-carregar>${icone('camadas')} Carregar demonstração</button>
            <button class="btn btn-secundario btn-sm" data-remover>${icone('lixo')} Remover demonstração</button></div></div></div>
        <div class="card"><div class="card-cab"><div><h3>Segurança e privacidade</h3></div></div><div class="card-corpo pequeno">
          <ul style="margin:0;padding-left:18px;line-height:1.8">
            <li>Senhas armazenadas com criptografia (PBKDF2-SHA256).</li><li>Sessões protegidas e bloqueio após tentativas inválidas.</li>
            <li>Permissões verificadas no servidor para cada ação.</li><li>Todas as ações importantes ficam registradas na auditoria.</li>
            <li>Clientes podem ter os dados pessoais anonimizados (LGPD).</li></ul></div></div>
      </div>
    </div>`;
  const form = $('[data-form]', el);
  ativarCampos(form);
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    let dados;
    try { dados = lerFormulario(form, CAMPOS); } catch (err) { erro(err); return; }
    await comCarregamento($('button[type=submit]', form), async () => {
      try { toast((await api.put('/sistema/configuracoes', dados)).message); } catch (err) { erro(err); }
    });
  });
  $('[data-carregar]', el).onclick = (e) => comCarregamento(e.currentTarget, async () => {
    if (!await confirmar({ titulo: 'Carregar dados de demonstração', mensagem: 'Serão criados registros fictícios marcados como DEMO. Deseja continuar?', botao: 'Carregar' })) return;
    try { toast((await api.post('/sistema/demo')).message); } catch (err) { erro(err); }
  });
  $('[data-remover]', el).onclick = (e) => comCarregamento(e.currentTarget, async () => {
    if (!await confirmar({ titulo: 'Remover dados de demonstração', perigo: true, mensagem: 'Todos os registros marcados como DEMO serão excluídos. Os dados reais não serão afetados.', botao: 'Remover' })) return;
    try { toast((await api.del('/sistema/demo')).message); } catch (err) { erro(err); }
  });
}
