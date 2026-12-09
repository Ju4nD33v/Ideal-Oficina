from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from mysql.connector import IntegrityError

from backend import db
from backend.models import MovimentoIn, PecaIn
from backend.security import Usuario, auditar, equipe, ip_de, somente_admin, usuario_atual
from backend.services import estoque, permissoes


def _sem_custo(linhas, usuario):
    """Oculta o custo de compra de quem não tem a permissão \"Ver custo de compra das peças\"."""
    if not permissoes.pode(usuario, "estoque_custo"):
        for linha in linhas:
            linha.pop("custo", None)
            linha.pop("custo_unitario", None)
    return linhas

router = APIRouter(prefix="/api/pecas", tags=["Estoque"])


@router.get("")
def listar(q: str = Query("", max_length=80), categoria: str = "", baixo: bool = False,
           situacao: str = Query("ativos", pattern="^(ativos|inativos|todos)$"),
           page: int = 1, page_size: int = 15, usuario: Usuario = Depends(equipe)):
    where, params = ["1=1"], []
    if situacao != "todos":
        where.append("p.ativo = %s")
        params.append(1 if situacao == "ativos" else 0)
    if q.strip():
        termo = f"%{q.strip()}%"
        where.append("(p.sku LIKE %s OR p.nome LIKE %s OR p.fabricante LIKE %s OR p.fornecedor LIKE %s)")
        params += [termo] * 4
    if categoria:
        where.append("p.categoria = %s")
        params.append(categoria)
    if baixo:
        where.append("p.quantidade <= p.estoque_minimo")
    pagina = db.paginate(
        "p.*, f.nome AS fornecedor_nome, (p.quantidade <= p.estoque_minimo) AS estoque_baixo, "
        "(SELECT COALESCE(SUM(r.quantidade),0) FROM pedidos_reposicao r WHERE r.peca_id = p.id AND r.status = 'pendente') "
        "AS pedido_pendente "
        f"||| FROM pecas p LEFT JOIN fornecedores f ON f.id = p.fornecedor_id WHERE {' AND '.join(where)}",
        params, "p.nome", page, page_size,
    )
    _sem_custo(pagina["items"], usuario)
    return pagina


@router.get("/categorias")
def categorias(_: Usuario = Depends(usuario_atual)):
    return [r["categoria"] for r in db.fetch_all(
        "SELECT DISTINCT categoria FROM pecas WHERE categoria IS NOT NULL AND categoria <> '' ORDER BY categoria")]


@router.get("/opcoes")
def opcoes(q: str = Query("", max_length=80), _: Usuario = Depends(usuario_atual)):
    termo = f"%{q.strip()}%"
    return db.fetch_all(
        "SELECT id, sku, nome, quantidade, preco_venda, localizacao FROM pecas WHERE ativo = 1 "
        "AND (sku LIKE %s OR nome LIKE %s) ORDER BY nome LIMIT 40", (termo, termo),
    )


@router.get("/movimentacoes")
def movimentacoes(peca_id: int = 0, tipo: str = "", inicio: Optional[date] = None, fim: Optional[date] = None,
                  page: int = 1, page_size: int = 20, usuario: Usuario = Depends(equipe)):
    where, params = ["1=1"], []
    if peca_id:
        where.append("m.peca_id = %s")
        params.append(peca_id)
    if tipo:
        where.append("m.tipo = %s")
        params.append(tipo)
    if inicio:
        where.append("DATE(m.criado_em) >= %s")
        params.append(inicio)
    if fim:
        where.append("DATE(m.criado_em) <= %s")
        params.append(fim)
    pagina = db.paginate(
        "m.*, p.nome AS peca_nome, p.sku, o.numero AS os_numero, u.nome AS usuario_nome "
        "||| FROM movimentacoes_estoque m JOIN pecas p ON p.id = m.peca_id "
        "LEFT JOIN ordens_servico o ON o.id = m.os_id LEFT JOIN usuarios u ON u.id = m.usuario_id "
        f"WHERE {' AND '.join(where)}", params, "m.criado_em DESC, m.id DESC", page, page_size,
    )
    _sem_custo(pagina["items"], usuario)
    return pagina


@router.get("/{pid}")
def detalhe(pid: int, usuario: Usuario = Depends(equipe)):
    peca = db.fetch_one("SELECT p.*, (p.quantidade <= p.estoque_minimo) AS estoque_baixo FROM pecas p WHERE id = %s",
                        (pid,))
    if not peca:
        raise HTTPException(404, "Peça não encontrada.")
    return _sem_custo([peca], usuario)[0]


@router.post("", status_code=201)
def criar(dados: PecaIn, request: Request, admin: Usuario = Depends(somente_admin)):
    try:
        with db.transaction() as cur:
            cur.execute(
                "INSERT INTO pecas (sku, nome, descricao, categoria, fabricante, fornecedor, fornecedor_id, estoque_minimo, "
                "custo, preco_venda, localizacao, garantia) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (dados.sku.upper(), dados.nome, dados.descricao, dados.categoria, dados.fabricante, dados.fornecedor,
                 dados.fornecedor_id, dados.estoque_minimo, dados.custo, dados.preco_venda, dados.localizacao,
                 dados.garantia),
            )
            pid = cur.lastrowid
            if dados.quantidade_inicial:
                estoque.movimentar(cur, pid, "entrada", dados.quantidade_inicial, admin.id, "Estoque inicial",
                                   custo_unitario=dados.custo)
            auditar(cur, admin, "peca_criada", "peca", pid,
                    f"Peça {dados.sku.upper()} - {dados.nome} cadastrada (estoque inicial {dados.quantidade_inicial}).",
                    ip_de(request))
    except IntegrityError:
        raise HTTPException(409, f"Já existe uma peça com o código {dados.sku.upper()}.")
    return {"id": pid, "message": "Peça cadastrada com sucesso."}


@router.put("/{pid}")
def atualizar(pid: int, dados: PecaIn, request: Request, admin: Usuario = Depends(somente_admin)):
    try:
        with db.transaction() as cur:
            cur.execute("SELECT preco_venda FROM pecas WHERE id = %s FOR UPDATE", (pid,))
            atual = cur.fetchone()
            if not atual:
                raise HTTPException(404, "Peça não encontrada.")
            cur.execute(
                "UPDATE pecas SET sku=%s, nome=%s, descricao=%s, categoria=%s, fabricante=%s, fornecedor=%s, "
                "fornecedor_id=%s, estoque_minimo=%s, custo=%s, preco_venda=%s, localizacao=%s, garantia=%s WHERE id=%s",
                (dados.sku.upper(), dados.nome, dados.descricao, dados.categoria, dados.fabricante, dados.fornecedor,
                 dados.fornecedor_id, dados.estoque_minimo, dados.custo, dados.preco_venda, dados.localizacao,
                 dados.garantia, pid),
            )
            texto = f"Peça {dados.sku.upper()} atualizada."
            if atual["preco_venda"] != dados.preco_venda:
                texto += f" Preço de venda: {atual['preco_venda']} → {dados.preco_venda}."
            auditar(cur, admin, "peca_alterada", "peca", pid, texto, ip_de(request))
    except IntegrityError:
        raise HTTPException(409, f"Já existe uma peça com o código {dados.sku.upper()}.")
    return {"message": "Peça atualizada com sucesso."}


@router.post("/{pid}/situacao")
def alterar_situacao(pid: int, ativo: bool, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("UPDATE pecas SET ativo = %s WHERE id = %s", (ativo, pid))
        auditar(cur, admin, "peca_situacao", "peca", pid, f"Peça #{pid} {'reativada' if ativo else 'inativada'}.",
                ip_de(request))
    return {"message": "Peça reativada." if ativo else "Peça inativada."}


@router.post("/{pid}/movimentos", status_code=201)
def movimentar(pid: int, dados: MovimentoIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        saldo = estoque.movimentar(
            cur, pid, dados.tipo, dados.quantidade, admin.id, dados.motivo,
            custo_unitario=dados.custo_unitario if dados.tipo == "entrada" else None,
            saldo_ajuste=dados.quantidade if dados.tipo == "ajuste" else None,
        )
        nomes = {"entrada": "Entrada", "saida": "Saída", "ajuste": "Ajuste de inventário"}
        auditar(cur, admin, f"estoque_{dados.tipo}", "peca", pid,
                f"{nomes[dados.tipo]} de estoque: {dados.quantidade} un. Saldo atual {saldo}. Motivo: {dados.motivo}",
                ip_de(request))
    return {"saldo": saldo, "message": "Movimentação registrada com sucesso."}
