# Ideal Oficina — gestão de oficina mecânica

Site completo para oficinas mecânicas com **três visões**:

| Perfil | Onde entra | O que faz |
|---|---|---|
| **Administrador** | Computador | Gestão completa: visão geral com indicadores, pátio, ordens de serviço, clientes e veículos, equipe e permissões, tabela de preços, peças e fornecedores, financeiro, relatórios em PDF/Excel, dados da oficina e auditoria. |
| **Mecânico** | Computador ou tablet | Pátio (arrasta o carro entre as etapas), inspeção com fotos e vídeos, monta e envia o orçamento, dá baixa e pede reposição de peças, caixa do dia e a própria comissão. O que ele pode fazer é configurável pelo administrador. |
| **Cliente** | Celular | Portal com o andamento do serviço, fotos da inspeção, aprovação do orçamento **item por item**, mensagens com a oficina, pagamentos e perfil. Vê somente os próprios dados. |

Todos entram pela mesma tela de login; o sistema abre a visão certa para cada perfil.

> A primeira versão do projeto (API + terminal) está documentada em [docs/README_versao_anterior.md](docs/README_versao_anterior.md).

---

## Funcionalidades

**Atendimento**
- Pátio em 5 etapas (entrada → diagnóstico → aprovação → execução → pronto), com placa Mercosul, tempo na etapa, previsão e situação do pagamento.
- Ordem de serviço com 14 status, passo a passo visual, inspeção (Urgente / Atenção / Ok), até 30 fotos e vídeos por OS, diagnóstico, serviços com prioridade, peças, orçamento com revisões, pagamentos parciais, histórico e PDF.
- Agendamento de entrada (agenda semanal) e recebimento do veículo com quilometragem.
- "Reenviar ao cliente": monta a mensagem de WhatsApp com o link do portal.
- Mensagens entre oficina e cliente, por OS.

**Gestão**
- Visão geral: faturamento do mês, OS em andamento, ticket médio, taxa de aprovação com meta, faturamento por semana, checklist de configuração, equipe, auditoria recente e alertas.
- Usuários e permissões: perfis, convites por link, e 12 permissões do mecânico agrupadas por área (aplicadas pelo servidor, não só escondidas na tela).
- Tabela de serviços e preços; peças com fornecedor, estoque mínimo, pedidos de reposição e **estoque que nunca fica negativo**.
- Financeiro com contas a receber, despesas, caixa do dia e comissão por mecânico. Relatórios em PDF e Excel.
- Auditoria de todas as ações importantes.

**Segurança e LGPD**
- Senhas com PBKDF2, sessão em cookie HttpOnly assinado, proteção CSRF, limite de tentativas de login.
- Permissões verificadas no servidor em cada rota; o cliente nunca recebe custos, margens ou dados de outros clientes.
- Anonimização de clientes (direito de eliminação) mantendo o histórico financeiro.
- Operações com dinheiro e estoque em transações.

**Dados de demonstração** — em *Dados da oficina* é possível carregar e remover um conjunto de exemplo. Todos os registros ficam marcados como **[DEMO]** e são removidos sem tocar nos dados reais.

---

## Tecnologias

- **Backend:** Python 3.11+ · FastAPI · mysql-connector · Pydantic · ReportLab (PDF) · openpyxl (Excel)
- **Frontend:** HTML, CSS e JavaScript puro (módulos ES), servido pelo próprio FastAPI em `public/`
- **Banco:** MySQL / MariaDB local, ou **TiDB Cloud Serverless** (compatível com MySQL) em produção
- **Hospedagem:** Vercel (`app.py` é o ponto de entrada)
- **Testes:** PyTest (API) e Playwright + PyTest (interface)

O banco é criado e atualizado automaticamente na primeira execução (migrações em `backend/schema.py`). A estrutura atual também está em [`database/esquema_atual.sql`](database/esquema_atual.sql).

---

## Rodar no computador

1. Instale o Python 3.11+ e o MySQL ou MariaDB, e crie um banco vazio:
   ```sql
   CREATE DATABASE oficina_mecanica CHARACTER SET utf8mb4;
   ```
2. Instale as dependências:
   ```bash
   python -m venv venv
   ```
   ```bash
   venv/bin/pip install -r requirements.txt
   ```
   (no Windows: `venv\Scripts\pip install -r requirements.txt`)
3. Copie `senhas/.env.example` para `senhas/.env` e preencha os dados do banco e uma `SECRET_KEY`.
4. Inicie o site:
   ```bash
   venv/bin/python -m uvicorn app:app --reload
   ```
   No Windows, basta dar dois cliques em `start_api.bat`.
5. Abra <http://127.0.0.1:8000>. No primeiro acesso o site pede para criar a conta do administrador.

### Contas de demonstração
Depois de carregar os dados de demonstração (em *Dados da oficina*), estas contas ficam disponíveis — todas com a senha `Demo1234`:

| Perfil | E-mail |
|---|---|
| Mecânico (chefe de oficina) | `carlos.demo@idealoficina.com` |
| Mecânico | `joao.demo@idealoficina.com` |
| Mecânica (eletricista) | `paula.demo@idealoficina.com` |
| Cliente (portal) | `cliente.demo@idealoficina.com` |

Ao remover os dados de demonstração, essas contas são apagadas.

---

## Site de demonstração (para portfólio)

Para mostrar o sistema a qualquer pessoa sem expor dados reais, publique **uma segunda cópia** do site com a variável `MODO_DEMO=true` e **um banco de dados próprio, vazio**. Nesse site:

- a tela inicial mostra três botões: **Entrar como administrador**, **como mecânico** e **como cliente**, sem cadastro e sem senha;
- cada visitante que entra como administrador ganha uma conta temporária só dele; o acesso termina sozinho em 2 horas;
- o banco volta ao estado original a cada 24 horas, apagando tudo o que os visitantes fizeram;
- convites, senhas, permissões e dados da oficina ficam desativados, e o IP dos visitantes não é registrado;
- uma faixa no topo avisa que é uma demonstração com dados fictícios.

**Proteção do site oficial:** o modo demonstração só funciona em um banco que estava vazio quando foi ligado. Se `MODO_DEMO` for ligado por engano no banco da oficina, nada é apagado: o site mostra um aviso de configuração errada. Sessões de um site também não valem no outro.

### Como publicar a demonstração
1. No TiDB Cloud, abra o *SQL Editor* do mesmo cluster e crie outro banco: `CREATE DATABASE oficina_demo;`
2. Na Vercel, clique em *Add New → Project* e importe **o mesmo repositório** de novo, com outro nome (ex.: `ideal-oficina-demo`).
3. Cadastre as mesmas variáveis do site oficial, mudando três delas:

| Variável | Valor na demonstração |
|---|---|
| `DB_DATABASE` | `oficina_demo` (nunca o banco da oficina) |
| `SECRET_KEY` | uma chave **diferente** da do site oficial |
| `SITE_URL` | endereço da demonstração (ex.: `https://ideal-oficina-demo.vercel.app`) |
| `MODO_DEMO` | `true` |
| `DEMO_SESSAO_HORAS` | opcional, padrão `2` |
| `DEMO_RESTAURAR_HORAS` | opcional, padrão `24` |

4. Faça o deploy e abra o endereço: os dados de exemplo são criados no primeiro acesso.

---

## Publicar na Vercel com TiDB Cloud

1. **Banco:** crie um cluster gratuito *Serverless* em [tidbcloud.com](https://tidbcloud.com). Em *Connect*, gere a senha e anote host, porta (4000), usuário e senha. Crie o banco `oficina_mecanica` no *SQL Editor* (`CREATE DATABASE oficina_mecanica;`).
2. **Projeto:** na Vercel, importe este repositório do GitHub. Não é preciso configurar comando de build.
3. **Variáveis de ambiente** (*Settings → Environment Variables*):

| Variável | Valor |
|---|---|
| `DB_HOST` | host do TiDB (ex.: `gateway01.us-east-1.prod.aws.tidbcloud.com`) |
| `DB_PORT` | `4000` |
| `DB_USER` | usuário do TiDB (ex.: `xxxx.root`) |
| `DB_PASSWORD` | senha do TiDB |
| `DB_DATABASE` | `oficina_mecanica` |
| `DB_SSL` | `true` |
| `SECRET_KEY` | texto longo e aleatório (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `SITE_URL` | endereço do site (ex.: `https://ideal-oficina.vercel.app`) — usado nos links de convite e WhatsApp |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | opcionais, para enviar e-mail de recuperação de senha |

4. Faça o deploy e abra o site: o primeiro acesso cria as tabelas e pede a conta do administrador.

**Limites da Vercel:** cada envio de foto ou vídeo pode ter até 3 MB (o site reduz fotos automaticamente). As mídias ficam guardadas no banco, porque a Vercel não tem disco permanente.

---

## Testes

Os testes usam bancos próprios (`ideal_oficina_teste` e `ideal_oficina_e2e`), recriados a cada execução — nunca o banco de produção.

```bash
pip install pytest pytest-playwright httpx
```
```bash
python -m pytest tests --ignore=tests/e2e -v
```
```bash
python -m pytest tests/e2e -v
```

Cenários, resultados e problemas encontrados estão em [TESTES.md](TESTES.md).

---

## Estrutura

```
app.py                 ponto de entrada (local e Vercel)
backend/
  main.py              aplicação FastAPI, segurança e arquivos do site
  schema.py            criação e migração automática do banco
  routers/             rotas: auth, ordens, atendimento, portal, clientes, estoque, financeiro...
  services/            regras de negócio: ordens, estoque, permissões, documentos (PDF/Excel)
public/
  index.html           página única do site
  css/app.css          identidade visual
  js/app.js            rotas e menus de cada perfil
  js/pages/            telas (pátio, OS, portal do cliente, permissões...)
database/              esquema atual e o da primeira versão
senhas/.env.example    modelo das variáveis de ambiente
tests/                 testes da API e da interface
```

---

## O que não está incluído

- **Nota fiscal eletrônica (NF-e/NFS-e):** depende de contrato com um emissor (prefeitura ou provedor) e de certificado digital; não foi implementada.
- **Pagamento online:** os pagamentos são registrados pela oficina; o cliente vê os valores no portal, mas não paga por ele.
- **Envio automático de WhatsApp:** o site monta a mensagem e abre o WhatsApp; o envio é feito por quem clica.

## Licença

Veja [LICENSE](LICENSE) e [LICENCAS.md](LICENCAS.md) (bibliotecas e fontes de terceiros).
