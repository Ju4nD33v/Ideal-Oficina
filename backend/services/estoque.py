"""Regras de movimentação de estoque.

Todas as funções recebem um cursor de uma transação já aberta e bloqueiam a
linha da peça (``SELECT ... FOR UPDATE``) antes de alterar a quantidade,
impedindo estoque negativo mesmo com acessos simultâneos.
"""
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException


def _peca_bloqueada(cur, peca_id: int):
    cur.execute("SELECT id, nome, quantidade, custo, preco_venda, ativo FROM pecas WHERE id = %s FOR UPDATE",
                (peca_id,))
    peca = cur.fetchone()
    if not peca:
        raise HTTPException(404, "Peça não encontrada.")
    return peca


def movimentar(cur, peca_id: int, tipo: str, quantidade: int, usuario_id: Optional[int], motivo: str,
               custo_unitario: Optional[Decimal] = None, os_id: Optional[int] = None,
               os_peca_id: Optional[int] = None, saldo_ajuste: Optional[int] = None):
    """Registra uma movimentação e atualiza o saldo da peça.

    * ``entrada`` / ``estorno`` somam ao estoque;
    * ``saida`` subtrai e é recusada se não houver saldo suficiente;
    * ``ajuste`` define o saldo como ``quantidade`` (inventário).
    """
    peca = _peca_bloqueada(cur, peca_id)
    atual = int(peca["quantidade"])
    if tipo in ("entrada", "estorno"):
        novo = atual + quantidade
    elif tipo == "saida":
        if quantidade > atual:
            raise HTTPException(
                409,
                f"Estoque insuficiente para \"{peca['nome']}\": disponível {atual}, solicitado {quantidade}.",
            )
        novo = atual - quantidade
    elif tipo == "ajuste":
        novo = quantidade if saldo_ajuste is None else saldo_ajuste
        quantidade = abs(novo - atual)
    else:
        raise HTTPException(422, "Tipo de movimentação inválido.")

    if novo < 0:
        raise HTTPException(409, "A operação deixaria o estoque negativo.")

    custo = custo_unitario if custo_unitario is not None else peca["custo"]
    if os_peca_id is not None:
        cur.execute("SELECT id FROM movimentacoes_estoque WHERE os_peca_id = %s AND tipo = %s", (os_peca_id, tipo))
        if cur.fetchone():
            raise HTTPException(409, "Esta movimentação já foi registrada anteriormente.")
    cur.execute(
        "INSERT INTO movimentacoes_estoque (peca_id, tipo, quantidade, saldo_apos, custo_unitario, motivo, "
        "os_id, os_peca_id, usuario_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (peca_id, tipo, quantidade, novo, custo, motivo, os_id, os_peca_id, usuario_id),
    )
    if tipo == "entrada" and custo_unitario is not None:
        cur.execute("UPDATE pecas SET quantidade = %s, custo = %s WHERE id = %s", (novo, custo_unitario, peca_id))
    else:
        cur.execute("UPDATE pecas SET quantidade = %s WHERE id = %s", (novo, peca_id))
    return novo
