from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from mysql.connector import IntegrityError

from backend import db
from backend.models import DespesaIn, FormaPagamentoIn
from backend.security import Usuario, auditar, ip_de, somente_admin, usuario_atual

router = APIRouter(prefix="/api/financeiro", tags=["Financeiro"])

POS_SERVICO = "('concluido','aguardando_pagamento','pronto_retirada','entregue')"


def periodo_padrao(inicio: Optional[date], fim: Optional[date]):
    hoje = date.today()
    return inicio or hoje.replace(day=1), fim or hoje


def resumo_periodo(inicio: date, fim: date):
    faturado = db.fetch_one(
        "SELECT COALESCE(SUM(valor_total),0) AS total, COALESCE(SUM(valor_mao_obra),0) AS mao_obra, "
        "COALESCE(SUM(valor_pecas),0) AS pecas, COUNT(*) AS qtd FROM ordens_servico "
        f"WHERE status IN {POS_SERVICO} AND DATE(COALESCE(data_conclusao, atualizado_em)) BETWEEN %s AND %s",
        (inicio, fim),
    )
    recebido = db.scalar(
        "SELECT COALESCE(SUM(valor),0) FROM pagamentos WHERE estornado = 0 AND data_pagamento BETWEEN %s AND %s",
        (inicio, fim),
    )
    custo_pecas = db.scalar(
        "SELECT COALESCE(SUM(CASE WHEN tipo='saida' THEN quantidade*custo_unitario "
        "WHEN tipo='estorno' THEN -quantidade*custo_unitario END),0) FROM movimentacoes_estoque "
        "WHERE os_id IS NOT NULL AND DATE(criado_em) BETWEEN %s AND %s", (inicio, fim),
    )
    compras = db.scalar(
        "SELECT COALESCE(SUM(quantidade*custo_unitario),0) FROM movimentacoes_estoque "
        "WHERE tipo='entrada' AND DATE(criado_em) BETWEEN %s AND %s", (inicio, fim),
    )
    despesas = db.scalar("SELECT COALESCE(SUM(valor),0) FROM despesas WHERE data BETWEEN %s AND %s", (inicio, fim))
    a_receber = db.fetch_one(
        "SELECT COALESCE(SUM(valor_total - valor_pago),0) AS total, COUNT(*) AS qtd FROM ordens_servico "
        "WHERE status <> 'cancelado' AND valor_total > valor_pago",
    )
    custo_pecas = Decimal(custo_pecas)
    return {
        "inicio": inicio, "fim": fim,
        "faturamento": faturado["total"],
        "ordens_faturadas": faturado["qtd"],
        "mao_obra": faturado["mao_obra"],
        "receita_pecas": faturado["pecas"],
        "recebido": recebido,
        "a_receber": a_receber["total"],
        "ordens_a_receber": a_receber["qtd"],
        "custo_pecas": custo_pecas,
        "compras_pecas": compras,
        "despesas": despesas,
        "despesas_totais": Decimal(despesas) + Decimal(compras),
        "lucro_estimado": Decimal(faturado["total"]) - custo_pecas - Decimal(despesas),
    }


@router.get("/resumo")
def resumo(inicio: Optional[date] = None, fim: Optional[date] = None, _: Usuario = Depends(somente_admin)):
    inicio, fim = periodo_padrao(inicio, fim)
    dados = resumo_periodo(inicio, fim)
    dados["por_forma"] = db.fetch_all(
        "SELECT forma, COALESCE(SUM(valor),0) AS total, COUNT(*) AS qtd FROM pagamentos WHERE estornado = 0 "
        "AND data_pagamento BETWEEN %s AND %s GROUP BY forma ORDER BY total DESC", (inicio, fim),
    )
    dados["por_dia"] = db.fetch_all(
        "SELECT data_pagamento AS dia, SUM(valor) AS total FROM pagamentos WHERE estornado = 0 "
        "AND data_pagamento BETWEEN %s AND %s GROUP BY data_pagamento ORDER BY data_pagamento", (inicio, fim),
    )
    return dados


@router.get("/pagamentos")
def pagamentos(inicio: Optional[date] = None, fim: Optional[date] = None, forma: str = "", page: int = 1,
               page_size: int = 15, _: Usuario = Depends(somente_admin)):
    inicio, fim = periodo_padrao(inicio, fim)
    where, params = ["p.data_pagamento BETWEEN %s AND %s"], [inicio, fim]
    if forma:
        where.append("p.forma = %s")
        params.append(forma)
    return db.paginate(
        "p.*, o.numero, o.id AS os_id, c.nome AS cliente_nome, u.nome AS usuario_nome "
        "||| FROM pagamentos p JOIN ordens_servico o ON o.id = p.os_id JOIN clientes c ON c.id = o.cliente_id "
        f"LEFT JOIN usuarios u ON u.id = p.usuario_id WHERE {' AND '.join(where)}",
        params, "p.data_pagamento DESC, p.id DESC", page, page_size,
    )


@router.get("/a-receber")
def a_receber(page: int = 1, page_size: int = 15, _: Usuario = Depends(somente_admin)):
    return db.paginate(
        "o.id, o.numero, o.status, o.valor_total, o.valor_pago, (o.valor_total - o.valor_pago) AS saldo, "
        "o.data_entrada, o.data_conclusao, c.nome AS cliente_nome, c.telefone AS cliente_telefone, v.placa "
        "||| FROM ordens_servico o JOIN clientes c ON c.id = o.cliente_id JOIN veiculos v ON v.id = o.veiculo_id "
        "WHERE o.status <> 'cancelado' AND o.valor_total > o.valor_pago",
        [], "o.data_entrada", page, page_size,
    )


# --------------------------------------------------------- formas de pagamento
@router.get("/formas")
def formas(todas: bool = False, _: Usuario = Depends(usuario_atual)):
    sql = "SELECT * FROM formas_pagamento" + ("" if todas else " WHERE ativo = 1") + " ORDER BY nome"
    return db.fetch_all(sql)


@router.post("/formas", status_code=201)
def criar_forma(dados: FormaPagamentoIn, request: Request, admin: Usuario = Depends(somente_admin)):
    try:
        with db.transaction() as cur:
            cur.execute("INSERT INTO formas_pagamento (nome, ativo) VALUES (%s,%s)", (dados.nome, dados.ativo))
            fid = cur.lastrowid
            auditar(cur, admin, "forma_pagamento", "configuracao", fid, f"Forma de pagamento \"{dados.nome}\" criada.",
                    ip_de(request))
    except IntegrityError:
        raise HTTPException(409, "Esta forma de pagamento já existe.")
    return {"id": fid, "message": "Forma de pagamento criada."}


@router.put("/formas/{fid}")
def atualizar_forma(fid: int, dados: FormaPagamentoIn, request: Request, admin: Usuario = Depends(somente_admin)):
    try:
        with db.transaction() as cur:
            cur.execute("UPDATE formas_pagamento SET nome=%s, ativo=%s WHERE id=%s", (dados.nome, dados.ativo, fid))
            auditar(cur, admin, "forma_pagamento", "configuracao", fid,
                    f"Forma de pagamento \"{dados.nome}\" {'ativa' if dados.ativo else 'desativada'}.", ip_de(request))
    except IntegrityError:
        raise HTTPException(409, "Esta forma de pagamento já existe.")
    return {"message": "Forma de pagamento atualizada."}


# ------------------------------------------------------------------ despesas
@router.get("/despesas")
def despesas(inicio: Optional[date] = None, fim: Optional[date] = None, page: int = 1, page_size: int = 15,
             _: Usuario = Depends(somente_admin)):
    inicio, fim = periodo_padrao(inicio, fim)
    return db.paginate(
        "d.*, u.nome AS usuario_nome ||| FROM despesas d LEFT JOIN usuarios u ON u.id = d.usuario_id "
        "WHERE d.data BETWEEN %s AND %s", [inicio, fim], "d.data DESC, d.id DESC", page, page_size,
    )


@router.post("/despesas", status_code=201)
def criar_despesa(dados: DespesaIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("INSERT INTO despesas (descricao, categoria, valor, data, usuario_id) VALUES (%s,%s,%s,%s,%s)",
                    (dados.descricao, dados.categoria, dados.valor, dados.data, admin.id))
        did = cur.lastrowid
        auditar(cur, admin, "despesa_criada", "despesa", did, f"Despesa \"{dados.descricao}\" de R$ {dados.valor}.",
                ip_de(request))
    return {"id": did, "message": "Despesa registrada."}


@router.delete("/despesas/{did}")
def excluir_despesa(did: int, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("SELECT * FROM despesas WHERE id = %s", (did,))
        d = cur.fetchone()
        if not d:
            raise HTTPException(404, "Despesa não encontrada.")
        cur.execute("DELETE FROM despesas WHERE id = %s", (did,))
        auditar(cur, admin, "despesa_excluida", "despesa", did,
                f"Despesa \"{d['descricao']}\" de R$ {d['valor']} ({d['data']}) excluída.", ip_de(request))
    return {"message": "Despesa excluída."}
