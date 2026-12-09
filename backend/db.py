"""Acesso ao banco de dados MySQL/MariaDB.

Todas as consultas usam parâmetros (``%s``) para evitar SQL Injection.
Operações críticas devem usar :func:`transaction`, que garante commit ou
rollback completo.
"""
from contextlib import contextmanager
from typing import Any, Iterable, Optional

import mysql.connector
from mysql.connector import pooling

from backend import config

_pool: Optional[pooling.MySQLConnectionPool] = None


def configure(**overrides):
    """Altera a configuração de conexão (usado pelos testes)."""
    global _pool
    config.DB_CONFIG.update(overrides)
    _pool = None


def _params():
    params = {
        **config.DB_CONFIG,
        "charset": "utf8mb4",
        "collation": "utf8mb4_unicode_ci",
        "autocommit": False,
        "use_pure": True,
        "connection_timeout": 10,
    }
    if config.DB_SSL:
        import certifi

        params.update({"ssl_ca": certifi.where(), "ssl_verify_cert": True, "ssl_verify_identity": True})
    return params


def ensure_database():
    """Cria o banco de dados caso ainda não exista."""
    params = _params()
    nome = params.pop("database")
    try:
        teste = mysql.connector.connect(**params, database=nome)
        teste.close()
        return
    except mysql.connector.Error:
        pass
    conexao = mysql.connector.connect(**params)
    try:
        cursor = conexao.cursor()
        cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS `{nome}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        cursor.close()
    finally:
        conexao.close()


def conectar():
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(pool_name="ideal_oficina", pool_size=config.DB_POOL_SIZE, **_params())
    conexao = _pool.get_connection()
    try:
        conexao.rollback()
        cursor = conexao.cursor()
        cursor.execute("SET time_zone = '-03:00'")
        cursor.close()
    except mysql.connector.Error:
        pass
    return conexao


@contextmanager
def transaction():
    """Abre uma transação. Faz commit ao final ou rollback em caso de erro."""
    conexao = conectar()
    cursor = conexao.cursor(dictionary=True)
    try:
        yield cursor
        conexao.commit()
    except Exception:
        conexao.rollback()
        raise
    finally:
        cursor.close()
        conexao.close()


def fetch_all(sql: str, params: Iterable[Any] = ()):
    with transaction() as cur:
        cur.execute(sql, tuple(params))
        return cur.fetchall()


def fetch_one(sql: str, params: Iterable[Any] = ()):
    with transaction() as cur:
        cur.execute(sql, tuple(params))
        return cur.fetchone()


def scalar(sql: str, params: Iterable[Any] = ()):
    row = fetch_one(sql, params)
    if not row:
        return None
    return next(iter(row.values()))


def execute(sql: str, params: Iterable[Any] = ()):
    with transaction() as cur:
        cur.execute(sql, tuple(params))
        return cur.lastrowid


def paginate(base_sql: str, params: list, order_by: str, page: int, page_size: int):
    """Executa uma consulta paginada. ``base_sql`` deve começar após o SELECT
    (ex.: ``"FROM clientes c WHERE ..."``) e as colunas vêm em ``base_sql``
    no formato ``"<colunas> ||| FROM ..."``."""
    colunas, resto = base_sql.split("|||", 1)
    page = max(page, 1)
    page_size = min(max(page_size, 1), 200)
    with transaction() as cur:
        cur.execute(f"SELECT COUNT(*) AS total {resto}", tuple(params))
        total = cur.fetchone()["total"]
        cur.execute(
            f"SELECT {colunas} {resto} ORDER BY {order_by} LIMIT %s OFFSET %s",
            tuple(params) + (page_size, (page - 1) * page_size),
        )
        itens = cur.fetchall()
    return {"items": itens, "total": total, "page": page, "page_size": page_size}
