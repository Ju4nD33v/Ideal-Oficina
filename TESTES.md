# Testes do Ideal Oficina

Dois conjuntos automatizados:

| Conjunto | Ferramenta | O que verifica | Arquivos |
|---|---|---|---|
| **API** (92 testes) | PyTest + TestClient do FastAPI | Regras de negócio, permissões, cálculos, estoque, portal do cliente, segurança | `tests/test_*.py` |
| **Interface (E2E)** (68 testes) | Playwright + PyTest | O site de verdade no navegador, como o usuário usa: admin e mecânico no computador, cliente no celular (iPhone 13) | `tests/e2e/test_e2e_*.py` |

Os testes usam bancos próprios (`ideal_oficina_teste`, `ideal_oficina_e2e` e as cópias `_demo` para o site de demonstração), recriados do zero a cada execução. **Nunca tocam no banco de produção.**

## Como rodar

```bash
pip install -r requirements.txt pytest pytest-playwright httpx
```
```bash
python -m playwright install chromium
```
```bash
python -m pytest tests --ignore=tests/e2e -v
```
```bash
python -m pytest tests/e2e -v
```

Para guardar evidências das falhas (print e trace):
```bash
python -m pytest tests/e2e --screenshot only-on-failure --tracing retain-on-failure
```

Variáveis opcionais: `TEST_DB_HOST`, `TEST_DB_PORT`, `TEST_DB_USER`, `TEST_DB_PASSWORD` (padrão `oficina` / `oficina123` em `127.0.0.1:3306`) e `PW_CHROMIUM` (caminho de um Chromium já instalado).

## Resultado da última execução (09/12/2026)

| Conjunto | Resultado |
|---|---|
| API | **92 passaram**, 0 falharam (inclui 38 do site de demonstração) |
| Interface (E2E) | **68 passaram**, 0 falharam (inclui 7 do site de demonstração) |

Ambiente: Linux, Python 3.13, MariaDB local, Chromium (Playwright), viewport 1366×860 para a equipe e iPhone 13 para o cliente.

---

## Cenários cobertos

Cada área tem casos **positivos** (caminho feliz), **negativos** (entrada inválida, acesso proibido) e de **borda** (limites, duplicidade, entradas hostis).

### Acesso e segurança
- **Positivos:** login leva cada perfil à sua tela inicial (admin → visão geral, mecânico → pátio, cliente → portal); e-mail com maiúsculas e espaços; Enter envia o formulário; mostrar/ocultar senha; sair encerra a sessão; recuperação de senha completa (pedido → admin gera link → nova senha → entra); troca de senha pelo perfil.
- **Negativos:** senha errada e e-mail inexistente mostram a **mesma** mensagem (não revela quem tem conta); campos vazios; página protegida sem login volta ao login; link de redefinição inválido; confirmação de senha diferente; usuário inativo perde acesso.
- **Borda / segurança:** bloqueio após 5 tentativas; entradas hostis (`' OR 1=1 --`, `<script>`) recusadas com segurança; injeção SQL direto na API não autentica; cookie de sessão inacessível ao JavaScript (HttpOnly); proteção CSRF; hash de senha PBKDF2.

### Cadastros
- **Positivos:** cliente, veículo, mecânico (com acesso ao sistema) e peça com estoque inicial; um cliente com vários veículos; histórico do veículo.
- **Negativos:** campos obrigatórios; telefone curto; placa duplicada; placa em formato inválido; SKU duplicado; senha fraca; cliente com OS não pode ser excluído.
- **Borda:** limites do telefone (6, 10 e 11 dígitos); placa digitada em minúsculas; nome com HTML aparece como texto (não executa); pesquisa sem resultado; inativar/reativar preserva o cadastro; exclusão pede confirmação.

### Ordens de serviço, estoque e financeiro (API)
- Fórmula do total (mão de obra + peças + outros − descontos); número da OS automático.
- **Estoque nunca negativo**, inclusive com **saídas simultâneas**; remover peça devolve ao estoque; entradas e ajustes.
- Fluxo completo com orçamento, aprovação e pagamentos parciais; cancelamento devolve peças e é bloqueado se houver pagamento.
- Mecânico assume um serviço **uma única vez** (concorrência); especialidade exigida.
- Desconto acima de 5% exige permissão; mecânico não cancela OS sem permissão.
- Painel, financeiro, relatórios e auditoria.

### Os três perfis
**Administrador (E2E)**
- Pátio mostra as 5 etapas e o carro recém-aberto.
- Detalhe da OS: passo a passo com 5 etapas e a atual marcada; botões *Atualizar andamento*, *Reenviar ao cliente* e *Imprimir*.
- Inspeção: checklist padrão de 7 itens, marcação Urgente/Atenção/Ok com observação; a primeira inspeção move a OS para *Em diagnóstico*. **Borda:** item com 1 letra é recusado.
- *Reenviar ao cliente* monta o link `wa.me/55…` com a mensagem e avisa quando o cliente ainda não tem acesso ao portal.
- Agendar entrada (sem quilometragem) e depois *Receber veículo* (com quilometragem). **Negativo:** agendamento no passado é bloqueado.
- *Dar acesso ao portal* gera o convite de uso único.
- Permissões do mecânico: ligar "Ver custo de compra das peças" e salvar grava no servidor.

**Mecânico (E2E + API)**
- Menu sem *Usuários e permissões*, *Auditoria*, *Dados da oficina* e *Mecânicos*.
- **Negativo:** abrir essas páginas pelo endereço mostra "Você não tem permissão" e volta ao pátio (as três rotas, parametrizadas).
- Na OS, vê "Custo de compra e margem não aparecem para este perfil" e não vê *Cancelar*.
- API: permissões padrão seguem a matriz do documento de referência; catálogo de preços; pedido de reposição; caixa do dia e comissão.

**Cliente (E2E no celular + API)**
- Início com "Olá, nome" e o cartão *Precisa da sua decisão*.
- **Aprovação item por item:** itens urgentes vêm marcados; *Confirmar aprovação* só libera quando todos os itens foram decididos; "Aprovado até agora" soma certo; aprovar só uma parte grava `valor_aprovado` correto no servidor.
- Recusar tudo (total R$ 0,00) grava o orçamento como recusado.
- Mensagem para a oficina; **HTML na mensagem aparece como texto**.
- **Negativos:** cliente que tenta abrir telas da oficina volta ao portal; `/api/clientes` responde 403; serviço de outro cliente mostra "Serviço não encontrado"; não vê fotos de outro cliente (API).
- **Borda:** telefone curto no perfil é recusado, telefone válido é salvo.
- API: aprovar sem nenhum item equivale a recusar; item estranho ao orçamento é recusado; peça volta ao estoque na recusa só se já tiver sido retirada; linha do tempo e pagamentos; equipe não acessa o portal.

### Site de demonstração (`MODO_DEMO`)
`tests/test_modo_demonstracao.py` e `tests/e2e/test_e2e_demonstracao.py`

- **Positivos:** o banco vazio recebe os dados de exemplo sem o selo "[DEMO]"; o visitante entra como administrador (conta nova a cada entrada), mecânico ou cliente (no iPhone 13); o aviso aparece no topo; "Entrar com outro perfil" volta para a escolha; o visitante usa o sistema normalmente (cria cliente).
- **Negativos:** 15 ações ficam bloqueadas com uma mensagem clara: login por senha, primeiro acesso, recuperação, redefinição e troca de senha, convites, criação e edição de usuários, link de senha, permissões, acesso do cliente ao portal, dados da oficina, carregar e remover demonstração. Mecânico criado pelo visitante não ganha login. Perfil inexistente é recusado. A rota de entrada não existe no site oficial.
- **Borda:** sessão e cookie expiram no prazo configurado; a auditoria não guarda IP; a restauração apaga o que os visitantes fizeram e derruba as sessões antigas; a restauração automática acontece quando o prazo vence, e só uma instância do servidor a executa; limite de 20 entradas por IP a cada 15 minutos; sessão da demonstração não vale no site oficial e vice-versa.
- **Proteção do site oficial:** com `MODO_DEMO` ligado por engano em um banco com dados reais, o site responde 503 com um aviso e **nenhum dado é apagado**.

### Inspeção, fotos e mensagens (API)
- Upload de foto e vídeo com validação de tipo, **assinatura real do arquivo** (um conteúdo `<script>` declarado como JPEG é recusado) e limite de 3 MB. O limite de 30 arquivos por OS existe no servidor, mas ainda não tem teste.
- Mensagens nos dois sentidos com marcação de lidas.

---

## Problemas encontrados e corrigidos

Durante os testes desta versão foram encontrados os defeitos abaixo no **site** (não nos testes). Todos foram corrigidos e cobertos por testes.

### BUG-01 — Texto digitado ia parar no campo errado ao abrir um formulário
- **Ambiente:** qualquer navegador; formulários em janela (Novo cliente, Nova peça etc.).
- **Passos:** abrir *Novo cliente* → clicar rápido no campo *Telefone* e digitar.
- **Esperado:** o telefone fica no campo Telefone.
- **Obtido:** às vezes o texto ia para o campo *Nome* ("Joana Teste 917BCD16999887766"). A janela colocava o cursor no primeiro campo 30 ms depois de abrir, tirando o foco de onde a pessoa já estava digitando.
- **Evidência:** `test_cadastrar_cliente_pela_tela` e `test_limites_do_telefone_do_cliente` falhavam de forma intermitente (3 em 6 execuções).
- **Severidade:** alta (gera cadastro com dado errado) · **Prioridade:** alta.
- **Correção:** o foco automático só acontece se a pessoa ainda não estiver em outro campo da janela (`public/js/ui.js`). Depois disso: 6 de 6 execuções passaram.

### BUG-02 — Uma página lenta podia sobrescrever a página aberta em seguida
- **Passos:** entrar como administrador e, antes de a visão geral terminar de carregar, abrir *Peças e fornecedores*.
- **Esperado:** aparece a tela de peças.
- **Obtido:** a visão geral terminava de carregar depois e substituía a tela de peças; o botão *Nova peça* sumia enquanto era clicado.
- **Evidência:** 6 testes de cadastro falhavam de forma intermitente ("element was detached from the DOM").
- **Severidade:** média · **Prioridade:** alta.
- **Correção:** cada navegação ganha um contêiner próprio; uma tela atrasada escreve num elemento que já saiu da página (`public/js/app.js`).

### BUG-03 — A coluna "Pronto para retirada" do pátio ficava fora da tela
- **Passos:** abrir o pátio em uma tela de 1366 a 1440 px de largura.
- **Obtido:** a 5ª coluna ficava escondida; era preciso rolar para o lado.
- **Severidade:** média · **Correção:** as colunas passam a dividir a largura disponível (mínimo de 214 px).

### BUG-04 — Rótulos dos meses sobrepostos no gráfico de faturamento mensal
- **Obtido:** "Jan/26Fev/26Mar/26…" encavalados.
- **Severidade:** baixa · **Correção:** o gráfico calcula quantos rótulos cabem pela largura do texto e pula os que não cabem.

### BUG-05 — Acessibilidade no formulário de nova OS
- A aba *Agendar entrada* aberta pelo link `?agendar=1` não era anunciada como selecionada (`aria-selected`), e a caixa de erro não era anunciada por leitores de tela (`role="alert"`).
- **Severidade:** baixa · **Correção:** `public/js/pages/ordem-nova.js`.

### BUG-06 — Orçamento dos dados de demonstração sem prioridade dos itens
- **Obtido:** no portal, todos os itens do orçamento de demonstração apareciam como "Recomendado", inclusive os urgentes.
- **Severidade:** baixa (só dados DEMO) · **Correção:** o orçamento de demonstração passou a ser gerado a partir dos itens atuais da OS.

### Ajustes nos testes (defeito do teste, não do site)
- Textos antigos após a nova identidade visual ("Bom dia, Ana" → "Visão geral da oficina"; tela inicial do mecânico `#/meu-painel` → `#/patio`; nomes do quadro e da janela de redefinição de senha; botão "Cancelar" → "Voltar" na confirmação).
- `test_cliente_recusa_tudo` percorria os itens do orçamento antes de eles aparecerem na tela; passou a esperar os 2 itens.
- `test_patio_mostra_as_cinco_etapas_e_o_carro` procurava "Pronto", mas o nome da coluna é "Pronto para retirada".

---

## O que ainda não tem teste automatizado

- **Envio de foto/vídeo pela tela** (a API valida os arquivos, mas o seletor de arquivos não é exercitado pelo navegador).
- **Arrastar o carro entre colunas do pátio** (a mudança de status é testada pela API; o arrastar e soltar não).
- **Conteúdo dos PDFs e planilhas Excel** (os testes verificam que são gerados, não o layout).
- Telas de **agenda**, **financeiro**, **relatórios**, **caixa do dia** e **dados da oficina** pela interface (cobertas pela API).
- **E-mail real** de recuperação de senha (SMTP) e o **envio real do WhatsApp** (o teste verifica o link montado).
- **Ambiente de produção** (Vercel + TiDB Cloud): os testes rodam em MariaDB local; recomenda-se um teste manual de fumaça após o primeiro deploy (login, abrir OS, enviar foto, aprovar pelo portal).
- **Desempenho/carga**, outros navegadores (Firefox/Safari) e auditoria automática de acessibilidade.
