// Formulários de cadastro usados em mais de uma tela.
import { api } from '../api.js';
import { formModal } from '../ui.js';

const COMBUSTIVEIS = ['Flex', 'Gasolina', 'Etanol', 'Diesel', 'GNV', 'Híbrido', 'Elétrico'];

export function formCliente(cliente, aoSalvar) {
  const campos = [
    { nome: 'nome', rotulo: 'Nome completo / Razão social', obrigatorio: true, secao: 'Dados pessoais', col: 8 },
    { nome: 'cpf_cnpj', rotulo: 'CPF ou CNPJ', mascara: 'documento', col: 4 },
    { nome: 'telefone', rotulo: 'Telefone / WhatsApp', obrigatorio: true, mascara: 'telefone', tipo: 'tel', col: 6, secao: 'Contato' },
    { nome: 'email', rotulo: 'E-mail', tipo: 'email', col: 6, secao: 'Contato' },
    { nome: 'endereco', rotulo: 'Endereço', secao: 'Contato', placeholder: 'Rua, número, bairro, cidade' },
    { nome: 'observacoes', rotulo: 'Observações', tipo: 'textarea', secao: 'Outras informações', linhas: 2 },
  ];
  return formModal({
    titulo: cliente ? 'Editar cliente' : 'Novo cliente',
    subtitulo: cliente ? cliente.nome : 'Cadastre os dados do cliente da oficina.',
    campos, valores: cliente || {}, tamanho: 'lg',
    enviar: async (dados) => {
      const r = cliente ? await api.put(`/clientes/${cliente.id}`, dados) : await api.post('/clientes', dados);
      aoSalvar?.(r);
      return r;
    },
  });
}

export function formVeiculo(veiculo, aoSalvar, cliente = null) {
  const campos = [
    { nome: 'cliente_id', rotulo: 'Cliente proprietário', tipo: 'busca', busca: 'clientes', obrigatorio: true, secao: 'Proprietário',
      textoInicial: veiculo?.cliente_nome || cliente?.nome || '', placeholder: 'Digite o nome ou telefone do cliente' },
    { nome: 'placa', rotulo: 'Placa', obrigatorio: true, mascara: 'placa', col: 4, secao: 'Identificação', placeholder: 'ABC1D23' },
    { nome: 'marca', rotulo: 'Marca', obrigatorio: true, col: 4, secao: 'Identificação' },
    { nome: 'modelo', rotulo: 'Modelo', obrigatorio: true, col: 4, secao: 'Identificação' },
    { nome: 'ano_fabricacao', rotulo: 'Ano de fabricação', tipo: 'number', min: 1900, max: 2100, col: 3, secao: 'Características' },
    { nome: 'ano_modelo', rotulo: 'Ano do modelo', tipo: 'number', min: 1900, max: 2101, col: 3, secao: 'Características' },
    { nome: 'cor', rotulo: 'Cor', col: 3, secao: 'Características' },
    { nome: 'combustivel', rotulo: 'Combustível', tipo: 'select', opcoes: COMBUSTIVEIS, col: 3, secao: 'Características' },
    { nome: 'quilometragem', rotulo: 'Quilometragem atual', tipo: 'number', min: 0, col: 4, secao: 'Características', vazioComo: 0 },
    { nome: 'chassi', rotulo: 'Chassi (opcional)', col: 8, secao: 'Características' },
    { nome: 'observacoes', rotulo: 'Observações', tipo: 'textarea', linhas: 2, secao: 'Características' },
  ];
  const valores = { ...(veiculo || {}), cliente_id: veiculo?.cliente_id || cliente?.id || '' };
  return formModal({
    titulo: veiculo ? 'Editar veículo' : 'Novo veículo',
    subtitulo: veiculo ? `Placa ${veiculo.placa}` : 'A placa é o principal meio de identificação do veículo.',
    campos, valores, tamanho: 'lg',
    enviar: async (dados) => {
      dados.cliente_id = Number(dados.cliente_id);
      const r = veiculo ? await api.put(`/veiculos/${veiculo.id}`, dados) : await api.post('/veiculos', dados);
      aoSalvar?.(r);
      return r;
    },
  });
}

export async function formMecanico(mecanico, aoSalvar) {
  const especialidades = await api.get('/mecanicos/especialidades');
  const temAcesso = !!mecanico?.usuario_id;
  const campos = [
    { nome: 'nome', rotulo: 'Nome completo', obrigatorio: true, secao: 'Dados do profissional', col: 8 },
    { nome: 'especialidade', rotulo: 'Especialidade', tipo: 'select', opcoes: especialidades, obrigatorio: true, col: 4, secao: 'Dados do profissional' },
    { nome: 'email', rotulo: 'E-mail', tipo: 'email', obrigatorio: true, col: 6, secao: 'Dados do profissional' },
    { nome: 'telefone', rotulo: 'Telefone', mascara: 'telefone', tipo: 'tel', col: 6, secao: 'Dados do profissional' },
    { nome: 'data_contratacao', rotulo: 'Data de contratação', tipo: 'date', col: 4, secao: 'Contrato' },
    { nome: 'valor_hora', rotulo: 'Valor da hora de mão de obra', tipo: 'moeda', col: 4, secao: 'Contrato', vazioComo: 0,
      ajuda: 'Usado para calcular a mão de obra pelas horas.' },
    { nome: 'ativo', rotulo: 'Mecânico ativo', tipo: 'checkbox', col: 4, secao: 'Contrato', padrao: true },
  ];
  if (!temAcesso) campos.push({ nome: 'criar_acesso', rotulo: 'Criar acesso ao sistema para este mecânico', tipo: 'checkbox', secao: 'Acesso ao sistema',
    ajuda: 'O mecânico entrará com o e-mail acima e a senha definida abaixo.' });
  campos.push({ nome: 'senha', rotulo: temAcesso ? 'Nova senha (deixe em branco para manter)' : 'Senha inicial', tipo: 'senha', secao: 'Acesso ao sistema',
    ajuda: 'Mínimo de 8 caracteres, com letras e números.' });
  const valores = { ...(mecanico || {}), ativo: mecanico ? !!mecanico.ativo : true };
  return formModal({
    titulo: mecanico ? 'Editar mecânico' : 'Novo mecânico', subtitulo: mecanico?.nome || 'Cadastre um profissional da equipe.',
    campos, valores, tamanho: 'lg',
    aoMontar: (form) => {
      const chk = form.elements.criar_acesso;
      const campoSenha = form.querySelector('[data-campo="senha"]');
      if (chk) { const att = () => { campoSenha.hidden = !chk.checked; }; chk.addEventListener('change', att); att(); }
    },
    enviar: async (dados) => {
      dados.criar_acesso = !!dados.criar_acesso;
      if (!dados.senha) delete dados.senha;
      const r = mecanico ? await api.put(`/mecanicos/${mecanico.id}`, dados) : await api.post('/mecanicos', dados);
      aoSalvar?.(r);
      return r;
    },
  });
}

export async function formPeca(peca, aoSalvar) {
  const [categorias, fornecedores] = await Promise.all([api.get('/pecas/categorias'), api.get('/fornecedores')]);
  const campos = [
    { nome: 'sku', rotulo: 'Código / SKU', obrigatorio: true, col: 4, secao: 'Identificação' },
    { nome: 'nome', rotulo: 'Nome da peça', obrigatorio: true, col: 8, secao: 'Identificação' },
    { nome: 'descricao', rotulo: 'Descrição', secao: 'Identificação' },
    { nome: 'categoria', rotulo: 'Categoria', col: 4, secao: 'Classificação', placeholder: categorias.slice(0, 3).join(', ') || 'Ex.: Freios' },
    { nome: 'fabricante', rotulo: 'Fabricante', col: 4, secao: 'Classificação' },
    { nome: 'fornecedor_id', rotulo: 'Fornecedor', tipo: 'select', col: 4, secao: 'Classificação', vazio: 'Sem fornecedor', numerico: true,
      opcoes: fornecedores.map((f) => ({ valor: f.id, texto: f.nome })) },
    { nome: 'custo', rotulo: 'Custo de aquisição', tipo: 'moeda', col: 4, secao: 'Preços e estoque', vazioComo: 0 },
    { nome: 'preco_venda', rotulo: 'Preço de venda', tipo: 'moeda', obrigatorio: true, col: 4, secao: 'Preços e estoque' },
    { nome: 'garantia', rotulo: 'Garantia', col: 4, secao: 'Preços e estoque', placeholder: 'Ex.: 3 meses' },
    { nome: 'estoque_minimo', rotulo: 'Estoque mínimo', tipo: 'number', min: 0, col: 4, secao: 'Preços e estoque', vazioComo: 0 },
    { nome: 'localizacao', rotulo: 'Localização no estoque', col: 4, secao: 'Preços e estoque', placeholder: 'Ex.: Prateleira B3' },
  ];
  if (!peca) campos.push({ nome: 'quantidade_inicial', rotulo: 'Quantidade inicial', tipo: 'number', min: 0, col: 4, secao: 'Preços e estoque', vazioComo: 0 });
  return formModal({
    titulo: peca ? 'Editar peça' : 'Nova peça', subtitulo: peca ? `${peca.sku} · ${peca.nome}` : 'Cadastre um produto no estoque.',
    campos, valores: peca || {}, tamanho: 'lg',
    enviar: async (dados) => {
      dados.fornecedor = fornecedores.find((f) => f.id === dados.fornecedor_id)?.nome || (dados.fornecedor_id ? null : peca?.fornecedor || null);
      const r = peca ? await api.put(`/pecas/${peca.id}`, dados) : await api.post('/pecas', dados);
      aoSalvar?.(r);
      return r;
    },
  });
}
