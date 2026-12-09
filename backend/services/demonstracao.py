"""Modo demonstração (variável de ambiente ``MODO_DEMO``).

Feito para um site separado, ligado a um banco de dados próprio. Nesse site:

* qualquer visitante entra sem cadastro, como administrador, mecânico ou cliente;
* a sessão do visitante expira sozinha (``DEMO_SESSAO_HORAS``);
* o banco volta ao estado original a cada ``DEMO_RESTAURAR_HORAS``;
* ações que mexem com acesso, senhas e configurações ficam desativadas.

Proteção do site oficial: o banco só é tratado como de demonstração se estava
vazio quando o modo foi ligado pela primeira vez (fica marcado em
``configuracoes``). Se ``MODO_DEMO`` for ligado por engano em um banco com dados
reais, nada é apagado: o site responde que a configuração está errada.
"""
import re
import secrets
import threading
import time
from datetime import datetime, timedelta

from fastapi import HTTPException

from backend import config, db, schema
from backend.security import Usuario, auditar, hash_senha

MARCA = "banco_demonstracao"
CHAVE_RESTAURACAO = "demo_restaurado_em"
EMAIL_SISTEMA = "sistema@demonstracao.local"
DOMINIO_VISITANTE = "visitante.demonstracao.local"
EMAIL_MECANICO = "carlos.demo@idealoficina.com"
EMAIL_CLIENTE = "cliente.demo@idealoficina.com"
FORMATO = "%Y-%m-%d %H:%M:%S"

# Tabelas com dados da oficina (apagadas e recriadas na restauração).
TABELAS_DADOS = [
    "os_mensagens", "os_midias", "os_inspecao", "pedidos_reposicao", "pagamentos", "orcamentos", "os_historico",
    "movimentacoes_estoque", "os_pecas", "os_servicos", "ordens_servico", "pecas", "mecanicos", "veiculos",
    "clientes", "servicos_catalogo", "fornecedores", "despesas", "auditoria", "redefinicoes_senha",
    "formas_pagamento", "usuarios",
]

# Rotas desativadas na demonstração: acesso, senhas, convites e configurações gerais.
BLOQUEADAS = [
    ("POST", r"/api/auth/(login|configurar|esqueci-senha|redefinir-senha|trocar-senha)"),
    ("PUT", r"/api/usuarios/permissoes"),
    ("POST", r"/api/usuarios(/convite|/\d+/link-senha)?"),
    ("PUT", r"/api/usuarios/\d+"),
    ("POST", r"/api/clientes/\d+/acesso"),
    ("DELETE", r"/api/clientes/\d+/acesso"),
    ("PUT", r"/api/sistema/configuracoes"),
    ("POST", r"/api/sistema/demo"),
    ("DELETE", r"/api/sistema/demo"),
]
_BLOQUEADAS = [(m, re.compile(p + r"/?$")) for m, p in BLOQUEADAS]
MENSAGEM_BLOQUEIO = ("Esta ação fica desativada na demonstração (acesso, senhas, convites e configurações). "
                     "No sistema da oficina ela funciona normalmente.")


class BancoNaoEDemonstracao(RuntimeError):
    pass


def bloqueada(metodo: str, caminho: str) -> bool:
    return any(metodo == m and p.match(caminho) for m, p in _BLOQUEADAS)


def _agora() -> str:
    return datetime.now().strftime(FORMATO)


def _config(chave: str):
    return db.scalar("SELECT valor FROM configuracoes WHERE chave = %s", (chave,))


# Cada instância do servidor confere a restauração no máximo uma vez por minuto.
_ultima_verificacao = 0.0
_lock = threading.Lock()


def preparar():
    """Chamado antes de cada acesso à API no modo demonstração."""
    global _ultima_verificacao
    if time.monotonic() - _ultima_verificacao < 60:
        return
    with _lock:
        if time.monotonic() - _ultima_verificacao < 60:
            return
        if _config(MARCA) != "1":
            _marcar_banco_novo()
        elif _assumir_restauracao():
            try:
                restaurar()
            except Exception:
                _liberar_restauracao()
                raise
        _ultima_verificacao = time.monotonic()


def _marcar_banco_novo():
    with db.transaction() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM usuarios")
        if cur.fetchone()["n"] > 0:
            raise BancoNaoEDemonstracao(
                "MODO_DEMO está ligado, mas este banco de dados já tem usuários e não foi criado para a "
                "demonstração. Nenhum dado foi alterado. Use um banco novo e vazio para o site de demonstração.")
        cur.execute("INSERT INTO configuracoes (chave, valor) VALUES (%s, '1') ON DUPLICATE KEY UPDATE valor = '1'",
                    (MARCA,))
        cur.execute("INSERT INTO configuracoes (chave, valor) VALUES (%s, %s) ON DUPLICATE KEY UPDATE valor = %s",
                    (CHAVE_RESTAURACAO, _agora(), _agora()))
    try:
        restaurar()
    except Exception:
        _liberar_restauracao()
        raise


def _liberar_restauracao():
    """Se a restauração falhar, o próximo acesso tenta de novo (em vez de esperar o prazo inteiro)."""
    db.execute("UPDATE configuracoes SET valor = '2000-01-01 00:00:00' WHERE chave = %s", (CHAVE_RESTAURACAO,))


def _assumir_restauracao() -> bool:
    """Só uma instância restaura: a que conseguir atualizar a data primeiro."""
    limite = (datetime.now() - timedelta(hours=config.DEMO_RESTAURAR_HORAS)).strftime(FORMATO)
    with db.transaction() as cur:
        cur.execute("UPDATE configuracoes SET valor = %s WHERE chave = %s AND valor < %s",
                    (_agora(), CHAVE_RESTAURACAO, limite))
        return cur.rowcount == 1


def restaurar():
    """Apaga tudo o que os visitantes fizeram e recria os dados de demonstração."""
    from backend.routers.sistema import semear_demonstracao

    if _config(MARCA) != "1":
        raise BancoNaoEDemonstracao("Este banco não é de demonstração.")
    with db.transaction() as cur:
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")
        try:
            for tabela in TABELAS_DADOS:
                cur.execute(f"DELETE FROM {tabela}")
        finally:
            cur.execute("SET FOREIGN_KEY_CHECKS = 1")
        for nome in schema.FORMAS_PAGAMENTO_PADRAO:
            cur.execute("INSERT IGNORE INTO formas_pagamento (nome) VALUES (%s)", (nome,))
        for chave, valor in schema.CONFIG_PADRAO.items():
            cur.execute("INSERT INTO configuracoes (chave, valor) VALUES (%s,%s) ON DUPLICATE KEY UPDATE valor = %s",
                        (chave, valor, valor))
        # Dono dos dados de exemplo. A senha é aleatória e o login fica desativado: ninguém entra com ela.
        cur.execute("INSERT INTO usuarios (nome, email, senha_hash, perfil, cargo) VALUES (%s,%s,%s,'admin',%s)",
                    ("Ideal Oficina", EMAIL_SISTEMA, hash_senha(secrets.token_urlsafe(32)), "Sistema"))
        sistema = Usuario(id=cur.lastrowid, nome="Ideal Oficina", email=EMAIL_SISTEMA, perfil="admin")
        semear_demonstracao(cur, sistema)
        # Na demonstração tudo é fictício: tira o selo "[DEMO]" para as telas ficarem como no uso real.
        for tabela, coluna in [("clientes", "nome"), ("mecanicos", "nome"), ("usuarios", "nome"),
                               ("fornecedores", "nome"), ("servicos_catalogo", "nome"), ("despesas", "descricao"),
                               ("os_inspecao", "usuario_nome"), ("os_mensagens", "usuario_nome"),
                               ("pedidos_reposicao", "observacao")]:
            cur.execute(f"UPDATE {tabela} SET {coluna} = REPLACE({coluna}, '[DEMO] ', '') "
                        f"WHERE {coluna} LIKE '%[DEMO] %'")
        for tabela in ("clientes", "veiculos", "mecanicos", "pecas", "ordens_servico", "despesas",
                       "servicos_catalogo", "fornecedores"):
            cur.execute(f"UPDATE {tabela} SET demo = 0")
        auditar(cur, sistema, "demo_restaurada", "sistema", None,
                "Demonstração restaurada: os dados voltaram ao estado original.", None)


def entrar(perfil: str) -> tuple[int, int]:
    """Devolve (id do usuário, versão da sessão) para o visitante entrar no perfil escolhido."""
    if perfil == "admin":
        codigo = secrets.token_hex(3).upper()
        with db.transaction() as cur:
            # Visitantes antigos deixam de existir na prática: a sessão já expirou e não há senha conhecida.
            cur.execute("UPDATE usuarios SET ativo = 0 WHERE email LIKE %s AND ativo = 1 "
                        "AND criado_em < NOW() - INTERVAL %s HOUR",
                        (f"%@{DOMINIO_VISITANTE}", config.DEMO_SESSAO_HORAS))
            cur.execute("INSERT INTO usuarios (nome, email, senha_hash, perfil, cargo) VALUES (%s,%s,%s,'admin',%s)",
                        (f"Visitante {codigo}", f"visitante-{codigo.lower()}-{secrets.token_hex(4)}@{DOMINIO_VISITANTE}",
                         hash_senha(secrets.token_urlsafe(32)), "Visitante da demonstração"))
            uid = cur.lastrowid
            u = Usuario(id=uid, nome=f"Visitante {codigo}", email="", perfil="admin")
            auditar(cur, u, "login", "usuario", uid, "Visitante entrou na demonstração como administrador.", None)
        return uid, 1
    email = EMAIL_MECANICO if perfil == "mecanico" else EMAIL_CLIENTE
    row = db.fetch_one("SELECT id, sessao_versao FROM usuarios WHERE email = %s AND ativo = 1", (email,))
    if not row:
        raise HTTPException(503, "A demonstração está sendo preparada. Tente novamente em alguns segundos.")
    return row["id"], row["sessao_versao"]
