"""Criação e atualização automática da estrutura do banco.

Executado sempre que o site é iniciado. As tabelas novas são criadas apenas
se não existirem, e os dados da versão anterior do sistema (tabelas
``cliente``, ``veiculo_cliente``, ``equipe_mecanico``, ``tabela_peças`` e
``ordem_de_serviço``) são copiados uma única vez para a nova estrutura. As
tabelas antigas NÃO são apagadas.
"""
import secrets

from backend import config, db

TABELAS = [
    """
    CREATE TABLE IF NOT EXISTS configuracoes (
        chave VARCHAR(80) PRIMARY KEY,
        valor TEXT
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS schema_migrations (
        nome VARCHAR(80) PRIMARY KEY,
        aplicada_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS usuarios (
        id INT AUTO_INCREMENT PRIMARY KEY,
        nome VARCHAR(120) NOT NULL,
        email VARCHAR(160) NOT NULL UNIQUE,
        senha_hash VARCHAR(255) NOT NULL,
        perfil ENUM('admin','mecanico','cliente') NOT NULL,
        cargo VARCHAR(80) NULL,
        ativo TINYINT(1) NOT NULL DEFAULT 1,
        sessao_versao INT NOT NULL DEFAULT 1,
        ultimo_login DATETIME NULL,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS redefinicoes_senha (
        id INT AUTO_INCREMENT PRIMARY KEY,
        usuario_id INT NOT NULL,
        token_hash CHAR(64) NOT NULL UNIQUE,
        expira_em DATETIME NOT NULL,
        usado TINYINT(1) NOT NULL DEFAULT 0,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS tentativas_acesso (
        id INT AUTO_INCREMENT PRIMARY KEY,
        chave CHAR(64) NOT NULL,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_tent_chave (chave, criado_em)
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS clientes (
        id INT AUTO_INCREMENT PRIMARY KEY,
        nome VARCHAR(120) NOT NULL,
        cpf_cnpj VARCHAR(20) NULL,
        telefone VARCHAR(30) NOT NULL,
        email VARCHAR(160) NULL,
        endereco VARCHAR(255) NULL,
        observacoes TEXT NULL,
        ativo TINYINT(1) NOT NULL DEFAULT 1,
        anonimizado TINYINT(1) NOT NULL DEFAULT 0,
        usuario_id INT NULL UNIQUE,
        demo TINYINT(1) NOT NULL DEFAULT 0,
        legacy_id INT NULL UNIQUE,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_clientes_nome (nome),
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE SET NULL
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS veiculos (
        id INT AUTO_INCREMENT PRIMARY KEY,
        cliente_id INT NOT NULL,
        placa VARCHAR(10) NOT NULL UNIQUE,
        marca VARCHAR(60) NOT NULL,
        modelo VARCHAR(80) NOT NULL,
        ano_fabricacao SMALLINT NULL,
        ano_modelo SMALLINT NULL,
        cor VARCHAR(40) NULL,
        quilometragem INT NOT NULL DEFAULT 0,
        combustivel VARCHAR(30) NULL,
        chassi VARCHAR(30) NULL,
        observacoes TEXT NULL,
        ativo TINYINT(1) NOT NULL DEFAULT 1,
        demo TINYINT(1) NOT NULL DEFAULT 0,
        legacy_id INT NULL UNIQUE,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        FOREIGN KEY (cliente_id) REFERENCES clientes(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS mecanicos (
        id INT AUTO_INCREMENT PRIMARY KEY,
        usuario_id INT NULL UNIQUE,
        nome VARCHAR(120) NOT NULL,
        email VARCHAR(160) NULL,
        telefone VARCHAR(30) NULL,
        especialidade VARCHAR(60) NOT NULL,
        data_contratacao DATE NULL,
        valor_hora DECIMAL(10,2) NOT NULL DEFAULT 0,
        comissao_percentual DECIMAL(5,2) NOT NULL DEFAULT 0,
        ativo TINYINT(1) NOT NULL DEFAULT 1,
        demo TINYINT(1) NOT NULL DEFAULT 0,
        legacy_id INT NULL UNIQUE,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE SET NULL
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS pecas (
        id INT AUTO_INCREMENT PRIMARY KEY,
        sku VARCHAR(40) NOT NULL UNIQUE,
        nome VARCHAR(120) NOT NULL,
        descricao VARCHAR(255) NULL,
        categoria VARCHAR(60) NULL,
        fabricante VARCHAR(80) NULL,
        fornecedor VARCHAR(120) NULL,
        fornecedor_id INT NULL,
        quantidade INT NOT NULL DEFAULT 0,
        estoque_minimo INT NOT NULL DEFAULT 0,
        custo DECIMAL(12,2) NOT NULL DEFAULT 0,
        preco_venda DECIMAL(12,2) NOT NULL DEFAULT 0,
        localizacao VARCHAR(60) NULL,
        garantia VARCHAR(45) NULL,
        ativo TINYINT(1) NOT NULL DEFAULT 1,
        demo TINYINT(1) NOT NULL DEFAULT 0,
        legacy_id INT NULL UNIQUE,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        CONSTRAINT chk_pecas_qtd CHECK (quantidade >= 0)
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS ordens_servico (
        id INT AUTO_INCREMENT PRIMARY KEY,
        numero VARCHAR(20) NULL UNIQUE,
        cliente_id INT NOT NULL,
        veiculo_id INT NOT NULL,
        mecanico_id INT NULL,
        status VARCHAR(30) NOT NULL DEFAULT 'aguardando_avaliacao',
        especialidade_requerida VARCHAR(60) NULL,
        km_entrada INT NOT NULL DEFAULT 0,
        data_entrada DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        agendado_para DATETIME NULL,
        previsao_entrega DATE NULL,
        data_conclusao DATETIME NULL,
        data_entrega DATETIME NULL,
        problema_relatado TEXT NOT NULL,
        diagnostico TEXT NULL,
        observacoes TEXT NULL,
        requer_aprovacao TINYINT(1) NOT NULL DEFAULT 1,
        orcamento_status VARCHAR(20) NOT NULL DEFAULT 'nao_gerado',
        valor_mao_obra DECIMAL(12,2) NOT NULL DEFAULT 0,
        valor_pecas DECIMAL(12,2) NOT NULL DEFAULT 0,
        valor_outros DECIMAL(12,2) NOT NULL DEFAULT 0,
        desconto DECIMAL(12,2) NOT NULL DEFAULT 0,
        valor_total DECIMAL(12,2) NOT NULL DEFAULT 0,
        valor_pago DECIMAL(12,2) NOT NULL DEFAULT 0,
        motivo_cancelamento VARCHAR(255) NULL,
        criado_por INT NULL,
        demo TINYINT(1) NOT NULL DEFAULT 0,
        legacy_id INT NULL UNIQUE,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        FOREIGN KEY (cliente_id) REFERENCES clientes(id) ON DELETE RESTRICT,
        FOREIGN KEY (veiculo_id) REFERENCES veiculos(id) ON DELETE RESTRICT,
        FOREIGN KEY (mecanico_id) REFERENCES mecanicos(id) ON DELETE SET NULL,
        INDEX idx_os_status (status),
        INDEX idx_os_entrada (data_entrada)
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS os_servicos (
        id INT AUTO_INCREMENT PRIMARY KEY,
        os_id INT NOT NULL,
        tipo ENUM('mao_obra','outro') NOT NULL DEFAULT 'mao_obra',
        descricao VARCHAR(255) NOT NULL,
        mecanico_id INT NULL,
        horas DECIMAL(6,2) NOT NULL DEFAULT 0,
        valor DECIMAL(12,2) NOT NULL DEFAULT 0,
        executado TINYINT(1) NOT NULL DEFAULT 0,
        prioridade VARCHAR(12) NOT NULL DEFAULT 'recomendado',
        catalogo_id INT NULL,
        criado_por INT NULL,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (os_id) REFERENCES ordens_servico(id) ON DELETE CASCADE,
        FOREIGN KEY (mecanico_id) REFERENCES mecanicos(id) ON DELETE SET NULL
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS os_pecas (
        id INT AUTO_INCREMENT PRIMARY KEY,
        os_id INT NOT NULL,
        peca_id INT NOT NULL,
        quantidade INT NOT NULL,
        preco_unitario DECIMAL(12,2) NOT NULL,
        custo_unitario DECIMAL(12,2) NOT NULL DEFAULT 0,
        total DECIMAL(12,2) NOT NULL,
        baixa_estoque TINYINT(1) NOT NULL DEFAULT 1,
        prioridade VARCHAR(12) NOT NULL DEFAULT 'recomendado',
        criado_por INT NULL,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (os_id) REFERENCES ordens_servico(id) ON DELETE CASCADE,
        FOREIGN KEY (peca_id) REFERENCES pecas(id) ON DELETE RESTRICT,
        CONSTRAINT chk_os_pecas_qtd CHECK (quantidade > 0)
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS movimentacoes_estoque (
        id INT AUTO_INCREMENT PRIMARY KEY,
        peca_id INT NOT NULL,
        tipo ENUM('entrada','saida','estorno','ajuste') NOT NULL,
        quantidade INT NOT NULL,
        saldo_apos INT NOT NULL,
        custo_unitario DECIMAL(12,2) NOT NULL DEFAULT 0,
        motivo VARCHAR(255) NULL,
        os_id INT NULL,
        os_peca_id INT NULL,
        usuario_id INT NULL,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (peca_id) REFERENCES pecas(id) ON DELETE CASCADE,
        FOREIGN KEY (os_id) REFERENCES ordens_servico(id) ON DELETE SET NULL,
        UNIQUE KEY uq_mov_os_peca (os_peca_id, tipo),
        INDEX idx_mov_data (criado_em)
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS os_historico (
        id INT AUTO_INCREMENT PRIMARY KEY,
        os_id INT NOT NULL,
        usuario_id INT NULL,
        usuario_nome VARCHAR(120) NULL,
        tipo VARCHAR(30) NOT NULL,
        descricao TEXT NOT NULL,
        status_anterior VARCHAR(30) NULL,
        status_novo VARCHAR(30) NULL,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (os_id) REFERENCES ordens_servico(id) ON DELETE CASCADE
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS orcamentos (
        id INT AUTO_INCREMENT PRIMARY KEY,
        os_id INT NOT NULL,
        versao INT NOT NULL,
        valor_mao_obra DECIMAL(12,2) NOT NULL,
        valor_pecas DECIMAL(12,2) NOT NULL,
        valor_outros DECIMAL(12,2) NOT NULL,
        desconto DECIMAL(12,2) NOT NULL,
        valor_total DECIMAL(12,2) NOT NULL,
        diagnostico TEXT NULL,
        itens_json MEDIUMTEXT NOT NULL,
        observacoes TEXT NULL,
        status ENUM('pendente','aprovado','recusado','substituido') NOT NULL DEFAULT 'pendente',
        valor_aprovado DECIMAL(12,2) NULL,
        decidido_em DATETIME NULL,
        decisao_obs TEXT NULL,
        decidido_por INT NULL,
        criado_por INT NULL,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (os_id) REFERENCES ordens_servico(id) ON DELETE CASCADE,
        UNIQUE KEY uq_orc_versao (os_id, versao)
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS formas_pagamento (
        id INT AUTO_INCREMENT PRIMARY KEY,
        nome VARCHAR(60) NOT NULL UNIQUE,
        ativo TINYINT(1) NOT NULL DEFAULT 1
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS pagamentos (
        id INT AUTO_INCREMENT PRIMARY KEY,
        os_id INT NOT NULL,
        valor DECIMAL(12,2) NOT NULL,
        forma VARCHAR(60) NOT NULL,
        data_pagamento DATE NOT NULL,
        observacao VARCHAR(255) NULL,
        estornado TINYINT(1) NOT NULL DEFAULT 0,
        estornado_em DATETIME NULL,
        usuario_id INT NULL,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (os_id) REFERENCES ordens_servico(id) ON DELETE CASCADE,
        INDEX idx_pag_data (data_pagamento),
        CONSTRAINT chk_pag_valor CHECK (valor > 0)
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS despesas (
        id INT AUTO_INCREMENT PRIMARY KEY,
        descricao VARCHAR(160) NOT NULL,
        categoria VARCHAR(60) NOT NULL,
        valor DECIMAL(12,2) NOT NULL,
        data DATE NOT NULL,
        usuario_id INT NULL,
        demo TINYINT(1) NOT NULL DEFAULT 0,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_desp_data (data)
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS auditoria (
        id INT AUTO_INCREMENT PRIMARY KEY,
        usuario_id INT NULL,
        usuario_nome VARCHAR(120) NULL,
        acao VARCHAR(60) NOT NULL,
        entidade VARCHAR(40) NOT NULL,
        entidade_id INT NULL,
        descricao TEXT NOT NULL,
        ip VARCHAR(45) NULL,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_aud_data (criado_em),
        INDEX idx_aud_entidade (entidade, entidade_id)
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS servicos_catalogo (
        id INT AUTO_INCREMENT PRIMARY KEY,
        nome VARCHAR(120) NOT NULL UNIQUE,
        categoria VARCHAR(60) NULL,
        descricao VARCHAR(255) NULL,
        preco DECIMAL(12,2) NOT NULL DEFAULT 0,
        horas_padrao DECIMAL(6,2) NOT NULL DEFAULT 0,
        ativo TINYINT(1) NOT NULL DEFAULT 1,
        demo TINYINT(1) NOT NULL DEFAULT 0,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS fornecedores (
        id INT AUTO_INCREMENT PRIMARY KEY,
        nome VARCHAR(120) NOT NULL,
        cnpj VARCHAR(20) NULL,
        contato VARCHAR(120) NULL,
        telefone VARCHAR(30) NULL,
        email VARCHAR(160) NULL,
        observacoes VARCHAR(255) NULL,
        ativo TINYINT(1) NOT NULL DEFAULT 1,
        demo TINYINT(1) NOT NULL DEFAULT 0,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS pedidos_reposicao (
        id INT AUTO_INCREMENT PRIMARY KEY,
        peca_id INT NOT NULL,
        fornecedor_id INT NULL,
        quantidade INT NOT NULL,
        status ENUM('pendente','recebido','cancelado') NOT NULL DEFAULT 'pendente',
        observacao VARCHAR(255) NULL,
        custo_unitario DECIMAL(12,2) NULL,
        solicitado_por INT NULL,
        solicitado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        atendido_por INT NULL,
        atendido_em DATETIME NULL,
        FOREIGN KEY (peca_id) REFERENCES pecas(id) ON DELETE CASCADE,
        FOREIGN KEY (fornecedor_id) REFERENCES fornecedores(id) ON DELETE SET NULL,
        CONSTRAINT chk_pedido_qtd CHECK (quantidade > 0)
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS os_inspecao (
        id INT AUTO_INCREMENT PRIMARY KEY,
        os_id INT NOT NULL,
        item VARCHAR(120) NOT NULL,
        condicao ENUM('ok','atencao','urgente') NOT NULL DEFAULT 'ok',
        observacao VARCHAR(255) NULL,
        ordem INT NOT NULL DEFAULT 0,
        usuario_id INT NULL,
        usuario_nome VARCHAR(120) NULL,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (os_id) REFERENCES ordens_servico(id) ON DELETE CASCADE
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS os_midias (
        id INT AUTO_INCREMENT PRIMARY KEY,
        os_id INT NOT NULL,
        tipo ENUM('foto','video') NOT NULL,
        mime VARCHAR(60) NOT NULL,
        legenda VARCHAR(160) NULL,
        tamanho INT NOT NULL,
        conteudo LONGBLOB NOT NULL,
        usuario_id INT NULL,
        usuario_nome VARCHAR(120) NULL,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (os_id) REFERENCES ordens_servico(id) ON DELETE CASCADE
    ) ENGINE=InnoDB
    """,
    """
    CREATE TABLE IF NOT EXISTS os_mensagens (
        id INT AUTO_INCREMENT PRIMARY KEY,
        os_id INT NOT NULL,
        autor ENUM('oficina','cliente') NOT NULL,
        usuario_id INT NULL,
        usuario_nome VARCHAR(120) NULL,
        texto TEXT NOT NULL,
        lida TINYINT(1) NOT NULL DEFAULT 0,
        criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (os_id) REFERENCES ordens_servico(id) ON DELETE CASCADE,
        INDEX idx_msg_os (os_id, criado_em)
    ) ENGINE=InnoDB
    """,
]

FORMAS_PAGAMENTO_PADRAO = [
    "Dinheiro",
    "PIX",
    "Cartão de crédito",
    "Cartão de débito",
    "Transferência bancária",
]

CONFIG_PADRAO = {
    "oficina_nome": "Ideal Oficina",
    "oficina_cnpj": "",
    "oficina_telefone": "",
    "oficina_email": "",
    "oficina_endereco": "",
    "orcamento_validade_dias": "7",
    "oficina_unidade": "",
    "oficina_logo": "",
    "horario_funcionamento": "",
    "mensagem_boas_vindas": "",
    "meta_aprovacao": "75",
    "comissao_padrao": "0",
    "permissoes_mecanico": "",
}

# Colunas acrescentadas na versão 2 (para bancos criados pela versão 1).
COLUNAS_V2 = [
    ("usuarios", "cargo", "VARCHAR(80) NULL AFTER perfil"),
    ("clientes", "usuario_id", "INT NULL UNIQUE"),
    ("mecanicos", "comissao_percentual", "DECIMAL(5,2) NOT NULL DEFAULT 0"),
    ("pecas", "fornecedor_id", "INT NULL"),
    ("ordens_servico", "agendado_para", "DATETIME NULL"),
    ("os_servicos", "prioridade", "VARCHAR(12) NOT NULL DEFAULT 'recomendado'"),
    ("os_servicos", "catalogo_id", "INT NULL"),
    ("os_pecas", "prioridade", "VARCHAR(12) NOT NULL DEFAULT 'recomendado'"),
    ("orcamentos", "valor_aprovado", "DECIMAL(12,2) NULL"),
]

STATUS_LEGADO = {
    "em análise": "aguardando_avaliacao",
    "em analise": "aguardando_avaliacao",
    "em andamento": "em_execucao",
    "aguardando peça": "aguardando_pecas",
    "aguardando peca": "aguardando_pecas",
    "concluída": "concluido",
    "concluida": "concluido",
    "cancelada": "cancelado",
}


def _tabela_existe(cur, nome: str) -> bool:
    cur.execute(
        "SELECT COUNT(*) AS n FROM information_schema.tables "
        "WHERE table_schema = DATABASE() AND table_name = %s",
        (nome,),
    )
    return cur.fetchone()["n"] > 0


def _migracao_aplicada(cur, nome: str) -> bool:
    cur.execute("SELECT nome FROM schema_migrations WHERE nome = %s", (nome,))
    return cur.fetchone() is not None


VERSAO_ESTRUTURA = "estrutura_v2"


def _coluna_existe(cur, tabela: str, coluna: str) -> bool:
    cur.execute(
        "SELECT COUNT(*) AS n FROM information_schema.columns "
        "WHERE table_schema = DATABASE() AND table_name = %s AND column_name = %s",
        (tabela, coluna),
    )
    return cur.fetchone()["n"] > 0


def _atualizar_para_v2():
    """Acrescenta as colunas da versão 2 sem apagar nenhum dado existente."""
    with db.transaction() as cur:
        for tabela, coluna, definicao in COLUNAS_V2:
            if not _coluna_existe(cur, tabela, coluna):
                cur.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")
        cur.execute("SELECT COLUMN_TYPE AS t FROM information_schema.columns WHERE table_schema = DATABASE() "
                    "AND table_name = 'usuarios' AND column_name = 'perfil'")
        if "cliente" not in cur.fetchone()["t"]:
            cur.execute("ALTER TABLE usuarios MODIFY perfil ENUM('admin','mecanico','cliente') NOT NULL")


def _estrutura_atualizada() -> bool:
    try:
        return db.scalar("SELECT COUNT(*) FROM schema_migrations WHERE nome = %s", (VERSAO_ESTRUTURA,)) == 1
    except Exception:  # noqa: BLE001 - tabela ainda não existe
        return False


def inicializar():
    """Cria/atualiza toda a estrutura e importa os dados legados.

    Se a estrutura já estiver na versão atual, faz apenas uma consulta
    (importante para o início rápido das instâncias na Vercel)."""
    if _estrutura_atualizada():
        return
    db.ensure_database()
    with db.transaction() as cur:
        for ddl in TABELAS:
            cur.execute(ddl)
    _atualizar_para_v2()
    with db.transaction() as cur:
        for nome in FORMAS_PAGAMENTO_PADRAO:
            cur.execute("INSERT IGNORE INTO formas_pagamento (nome) VALUES (%s)", (nome,))
        for chave, valor in CONFIG_PADRAO.items():
            cur.execute("INSERT IGNORE INTO configuracoes (chave, valor) VALUES (%s, %s)", (chave, valor))
        cur.execute(
            "INSERT IGNORE INTO configuracoes (chave, valor) VALUES ('secret_key', %s)",
            (secrets.token_hex(32),),
        )
    importar_dados_legados()
    db.execute("INSERT IGNORE INTO schema_migrations (nome) VALUES (%s)", (VERSAO_ESTRUTURA,))


_secret_cache = None


def obter_secret_key() -> str:
    global _secret_cache
    if config.SECRET_KEY:
        return config.SECRET_KEY
    if _secret_cache is None:
        _secret_cache = db.scalar("SELECT valor FROM configuracoes WHERE chave = 'secret_key'")
    return _secret_cache


def importar_dados_legados():
    """Copia os dados da primeira versão do sistema para as novas tabelas."""
    with db.transaction() as cur:
        if _migracao_aplicada(cur, "importacao_legado_v1"):
            return
        if not _tabela_existe(cur, "cliente"):
            cur.execute("INSERT INTO schema_migrations (nome) VALUES ('importacao_legado_v1')")
            return

        cur.execute("SELECT * FROM cliente")
        for c in cur.fetchall():
            cur.execute(
                "INSERT IGNORE INTO clientes (nome, telefone, endereco, legacy_id, observacoes) "
                "VALUES (%s, %s, %s, %s, 'Importado da versão anterior do sistema')",
                (c.get("nome") or "Cliente sem nome", c.get("telefone") or "Não informado",
                 c.get("endereço"), c["id"]),
            )

        if _tabela_existe(cur, "veiculo_cliente"):
            cur.execute("SELECT * FROM veiculo_cliente")
            for v in cur.fetchall():
                cur.execute("SELECT id FROM clientes WHERE legacy_id = %s", (v.get("dono_veiculo"),))
                cli = cur.fetchone()
                if not cli:
                    continue
                placa = (v.get("placa_veiculo") or "").strip().upper().replace("-", "")[:10]
                if not placa:
                    placa = f"SEM{v['id']}"
                cur.execute("SELECT id FROM veiculos WHERE placa = %s", (placa,))
                if cur.fetchone():
                    placa = f"{placa[:6]}-{v['id']}"[:10]
                ano = None
                try:
                    ano = int(str(v.get("ano") or "").strip()[:4])
                except ValueError:
                    pass
                obs = v.get("problema_apresentado")
                cur.execute(
                    "INSERT IGNORE INTO veiculos (cliente_id, placa, marca, modelo, ano_fabricacao, "
                    "ano_modelo, cor, observacoes, legacy_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (cli["id"], placa, "Não informada", v.get("modelo") or "Não informado", ano, ano,
                     v.get("cor"), f"Problema registrado na versão anterior: {obs}" if obs else None, v["id"]),
                )

        if _tabela_existe(cur, "equipe_mecanico"):
            cur.execute("SELECT * FROM equipe_mecanico")
            for m in cur.fetchall():
                cur.execute(
                    "INSERT IGNORE INTO mecanicos (nome, especialidade, legacy_id) VALUES (%s, %s, %s)",
                    (m.get("nome") or "Mecânico", m.get("especialidade") or "Mecânica geral", m["id"]),
                )

        if _tabela_existe(cur, "tabela_peças"):
            cur.execute("SELECT * FROM `tabela_peças`")
            for p in cur.fetchall():
                cur.execute(
                    "INSERT IGNORE INTO pecas (sku, nome, descricao, preco_venda, garantia, legacy_id) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (f"LEG-{p['id']}", p.get("nome_peça") or "Peça", p.get("descriçao"),
                     p.get("valor_peça") or 0, p.get("tempo_garantia"), p["id"]),
                )

        if _tabela_existe(cur, "ordem_de_serviço"):
            cur.execute("SELECT * FROM `ordem_de_serviço`")
            for o in cur.fetchall():
                cur.execute("SELECT id, cliente_id FROM veiculos WHERE legacy_id = %s", (o.get("ordem_veiculo"),))
                vei = cur.fetchone()
                if not vei:
                    continue
                cur.execute("SELECT id FROM mecanicos WHERE legacy_id = %s", (o.get("ordem_mecanico"),))
                mec = cur.fetchone()
                status = STATUS_LEGADO.get(str(o.get("status") or "").strip().lower(), "aguardando_avaliacao")
                cur.execute(
                    "INSERT IGNORE INTO ordens_servico (cliente_id, veiculo_id, mecanico_id, status, data_entrada, "
                    "problema_relatado, requer_aprovacao, orcamento_status, legacy_id, observacoes) "
                    "VALUES (%s,%s,%s,%s,%s,%s,0,'nao_gerado',%s,'Importada da versão anterior do sistema')",
                    (vei["cliente_id"], vei["id"], mec["id"] if mec else None, status,
                     o.get("data_emissao") or None, "Registrado na versão anterior do sistema", o["id"]),
                )
                novo_id = cur.lastrowid
                if not novo_id:
                    continue
                cur.execute("UPDATE ordens_servico SET numero = %s WHERE id = %s", (numero_os(novo_id), novo_id))
                if _tabela_existe(cur, "serviços_os"):
                    cur.execute(
                        "SELECT s.`serviços_solicitados` AS descricao, mo.valor FROM `serviços_os` so "
                        "JOIN `serviços` s ON s.id = so.`id_serviços` "
                        "LEFT JOIN mao_de_obra mo ON mo.id = s.`mao_de_obra_do_serviço` WHERE so.id_ordem = %s",
                        (o["id"],),
                    )
                    for s in cur.fetchall():
                        cur.execute(
                            "INSERT INTO os_servicos (os_id, tipo, descricao, valor, executado) VALUES (%s,'mao_obra',%s,%s,%s)",
                            (novo_id, s["descricao"] or "Serviço", s["valor"] or 0, 1 if status == "concluido" else 0),
                        )
                if _tabela_existe(cur, "peças_na_os"):
                    cur.execute(
                        "SELECT p.id, p.preco_venda FROM `peças_na_os` pn JOIN pecas p ON p.legacy_id = pn.`id_peças` "
                        "WHERE pn.id_ordem = %s",
                        (o["id"],),
                    )
                    for p in cur.fetchall():
                        cur.execute(
                            "INSERT INTO os_pecas (os_id, peca_id, quantidade, preco_unitario, total, baixa_estoque) "
                            "VALUES (%s,%s,1,%s,%s,0)",
                            (novo_id, p["id"], p["preco_venda"], p["preco_venda"]),
                        )
                from backend.services.ordens import recalcular_totais

                recalcular_totais(cur, novo_id)
        cur.execute("INSERT INTO schema_migrations (nome) VALUES ('importacao_legado_v1')")


def numero_os(os_id: int) -> str:
    return f"OS-{os_id:06d}"
