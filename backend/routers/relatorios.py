from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from backend import db
from backend.routers.financeiro import periodo_padrao
from backend.security import Usuario, com_permissao
from backend.services import documentos
from backend.services.ordens import label

router = APIRouter(prefix="/api/relatorios", tags=["Relatórios"])

POS = "('concluido','aguardando_pagamento','pronto_retirada','entregue')"
M, D, N, T = "moeda", "data", "numero", "texto"


def _col(campo, titulo, tipo=T):
    return {"campo": campo, "titulo": titulo, "tipo": tipo}


def _soma(linhas, campo):
    return sum((Decimal(r.get(campo) or 0) for r in linhas), Decimal(0))


def r_faturamento(i, f):
    linhas = db.fetch_all(
        "SELECT o.numero, DATE(COALESCE(o.data_conclusao, o.atualizado_em)) AS data, c.nome AS cliente, v.placa, "
        "o.valor_mao_obra, o.valor_pecas, o.valor_outros, o.desconto, o.valor_total, o.valor_pago "
        "FROM ordens_servico o JOIN clientes c ON c.id = o.cliente_id JOIN veiculos v ON v.id = o.veiculo_id "
        f"WHERE o.status IN {POS} AND DATE(COALESCE(o.data_conclusao, o.atualizado_em)) BETWEEN %s AND %s "
        "ORDER BY data", (i, f))
    return {
        "titulo": "Faturamento por período",
        "colunas": [_col("numero", "OS"), _col("data", "Conclusão", D), _col("cliente", "Cliente"), _col("placa", "Placa"),
                    _col("valor_mao_obra", "Mão de obra", M), _col("valor_pecas", "Peças", M),
                    _col("desconto", "Desconto", M), _col("valor_total", "Total", M), _col("valor_pago", "Pago", M)],
        "linhas": linhas,
        "resumo": [("Ordens faturadas", len(linhas)), ("Faturamento", documentos.moeda(_soma(linhas, "valor_total"))),
                   ("Recebido destas OS", documentos.moeda(_soma(linhas, "valor_pago")))],
    }


def r_servicos(i, f):
    linhas = db.fetch_all(
        "SELECT o.numero, DATE(o.data_entrada) AS data, s.descricao, m.nome AS mecanico, s.horas, s.valor, "
        "IF(s.executado, 'Sim', 'Não') AS executado FROM os_servicos s JOIN ordens_servico o ON o.id = s.os_id "
        "LEFT JOIN mecanicos m ON m.id = s.mecanico_id WHERE o.status <> 'cancelado' "
        "AND DATE(o.data_entrada) BETWEEN %s AND %s ORDER BY o.data_entrada", (i, f))
    return {
        "titulo": "Serviços realizados",
        "colunas": [_col("numero", "OS"), _col("data", "Data", D), _col("descricao", "Serviço"),
                    _col("mecanico", "Mecânico"), _col("horas", "Horas", N), _col("valor", "Valor", M),
                    _col("executado", "Executado")],
        "linhas": linhas,
        "resumo": [("Serviços", len(linhas)), ("Horas", f"{_soma(linhas, 'horas')}"),
                   ("Valor total", documentos.moeda(_soma(linhas, "valor")))],
    }


def r_ordens(i, f):
    linhas = db.fetch_all(
        "SELECT o.numero, DATE(o.data_entrada) AS data, c.nome AS cliente, v.placa, m.nome AS mecanico, o.status, "
        "o.valor_total FROM ordens_servico o JOIN clientes c ON c.id = o.cliente_id JOIN veiculos v ON v.id = o.veiculo_id "
        "LEFT JOIN mecanicos m ON m.id = o.mecanico_id WHERE DATE(o.data_entrada) BETWEEN %s AND %s "
        "ORDER BY o.data_entrada", (i, f))
    concluidas = sum(1 for r in linhas if r["status"] in ("concluido", "aguardando_pagamento", "pronto_retirada", "entregue"))
    canceladas = sum(1 for r in linhas if r["status"] == "cancelado")
    for r in linhas:
        r["status"] = label(r["status"])
    return {
        "titulo": "Ordens abertas e concluídas",
        "colunas": [_col("numero", "OS"), _col("data", "Entrada", D), _col("cliente", "Cliente"), _col("placa", "Placa"),
                    _col("mecanico", "Mecânico"), _col("status", "Status"), _col("valor_total", "Total", M)],
        "linhas": linhas,
        "resumo": [("Total de ordens", len(linhas)), ("Concluídas", concluidas), ("Canceladas", canceladas),
                   ("Em aberto", len(linhas) - concluidas - canceladas)],
    }


def r_mecanicos(i, f):
    linhas = db.fetch_all(
        "SELECT m.nome, m.especialidade, COUNT(DISTINCT o.id) AS ordens, "
        f"COUNT(DISTINCT CASE WHEN o.status IN {POS} THEN o.id END) AS concluidas, "
        "(SELECT COALESCE(SUM(s.horas),0) FROM os_servicos s JOIN ordens_servico o2 ON o2.id = s.os_id "
        " WHERE s.mecanico_id = m.id AND DATE(o2.data_entrada) BETWEEN %s AND %s) AS horas, "
        "(SELECT COALESCE(SUM(s.valor),0) FROM os_servicos s JOIN ordens_servico o2 ON o2.id = s.os_id "
        " WHERE s.mecanico_id = m.id AND s.tipo = 'mao_obra' AND DATE(o2.data_entrada) BETWEEN %s AND %s) AS mao_obra "
        "FROM mecanicos m LEFT JOIN ordens_servico o ON o.mecanico_id = m.id AND DATE(o.data_entrada) BETWEEN %s AND %s "
        "GROUP BY m.id, m.nome, m.especialidade ORDER BY concluidas DESC, m.nome", (i, f, i, f, i, f))
    return {
        "titulo": "Serviços por mecânico",
        "colunas": [_col("nome", "Mecânico"), _col("especialidade", "Especialidade"), _col("ordens", "OS atribuídas", N),
                    _col("concluidas", "Concluídas", N), _col("horas", "Horas", N), _col("mao_obra", "Mão de obra", M)],
        "linhas": linhas,
        "resumo": [("Mão de obra total", documentos.moeda(_soma(linhas, "mao_obra")))],
    }


def r_clientes(i, f):
    linhas = db.fetch_all(
        "SELECT c.nome, c.telefone, COUNT(o.id) AS atendimentos, COALESCE(SUM(o.valor_total),0) AS total "
        "FROM clientes c JOIN ordens_servico o ON o.cliente_id = c.id WHERE o.status <> 'cancelado' "
        "AND DATE(o.data_entrada) BETWEEN %s AND %s GROUP BY c.id, c.nome, c.telefone "
        "ORDER BY atendimentos DESC, total DESC LIMIT 50", (i, f))
    return {"titulo": "Clientes com mais atendimentos",
            "colunas": [_col("nome", "Cliente"), _col("telefone", "Telefone"), _col("atendimentos", "Atendimentos", N),
                        _col("total", "Valor total", M)], "linhas": linhas}


def r_veiculos(i, f):
    linhas = db.fetch_all(
        "SELECT v.placa, CONCAT(v.marca, ' ', v.modelo) AS veiculo, c.nome AS cliente, COUNT(o.id) AS manutencoes, "
        "COALESCE(SUM(o.valor_total),0) AS total FROM veiculos v JOIN clientes c ON c.id = v.cliente_id "
        "JOIN ordens_servico o ON o.veiculo_id = v.id WHERE o.status <> 'cancelado' "
        "AND DATE(o.data_entrada) BETWEEN %s AND %s GROUP BY v.id, v.placa, v.marca, v.modelo, c.nome "
        "ORDER BY manutencoes DESC, total DESC LIMIT 50", (i, f))
    return {"titulo": "Veículos com mais manutenções",
            "colunas": [_col("placa", "Placa"), _col("veiculo", "Veículo"), _col("cliente", "Cliente"),
                        _col("manutencoes", "Manutenções", N), _col("total", "Valor total", M)], "linhas": linhas}


def r_pecas(i, f):
    linhas = db.fetch_all(
        "SELECT p.sku, p.nome, SUM(op.quantidade) AS quantidade, SUM(op.total) AS receita, "
        "SUM(op.quantidade * op.custo_unitario) AS custo FROM os_pecas op JOIN pecas p ON p.id = op.peca_id "
        "JOIN ordens_servico o ON o.id = op.os_id WHERE o.status <> 'cancelado' "
        "AND DATE(o.data_entrada) BETWEEN %s AND %s GROUP BY p.id, p.sku, p.nome ORDER BY quantidade DESC LIMIT 50",
        (i, f))
    return {"titulo": "Peças mais utilizadas",
            "colunas": [_col("sku", "Código"), _col("nome", "Peça"), _col("quantidade", "Quantidade", N),
                        _col("receita", "Receita", M), _col("custo", "Custo", M)], "linhas": linhas,
            "resumo": [("Receita com peças", documentos.moeda(_soma(linhas, "receita"))),
                       ("Custo das peças", documentos.moeda(_soma(linhas, "custo")))]}


def r_estoque_baixo(i, f):
    linhas = db.fetch_all(
        "SELECT sku, nome, categoria, fornecedor, quantidade, estoque_minimo, localizacao FROM pecas "
        "WHERE ativo = 1 AND quantidade <= estoque_minimo ORDER BY quantidade, nome")
    return {"titulo": "Produtos com estoque baixo",
            "colunas": [_col("sku", "Código"), _col("nome", "Peça"), _col("categoria", "Categoria"),
                        _col("fornecedor", "Fornecedor"), _col("quantidade", "Disponível", N),
                        _col("estoque_minimo", "Mínimo", N), _col("localizacao", "Localização")],
            "linhas": linhas, "sem_periodo": True}


def r_receitas_despesas(i, f):
    linhas = db.fetch_all(
        "SELECT data, descricao, categoria, tipo, valor FROM ("
        " SELECT p.data_pagamento AS data, CONCAT('Pagamento ', o.numero, ' (', p.forma, ')') AS descricao, "
        " 'Serviços' AS categoria, 'Receita' AS tipo, p.valor FROM pagamentos p JOIN ordens_servico o ON o.id = p.os_id "
        " WHERE p.estornado = 0 AND p.data_pagamento BETWEEN %s AND %s "
        " UNION ALL SELECT d.data, d.descricao, d.categoria, 'Despesa', -d.valor FROM despesas d "
        " WHERE d.data BETWEEN %s AND %s "
        " UNION ALL SELECT DATE(m.criado_em), CONCAT('Compra: ', pc.nome, ' (', m.quantidade, ' un.)'), 'Peças', "
        " 'Despesa', -(m.quantidade * m.custo_unitario) FROM movimentacoes_estoque m JOIN pecas pc ON pc.id = m.peca_id "
        " WHERE m.tipo = 'entrada' AND DATE(m.criado_em) BETWEEN %s AND %s) x ORDER BY data", (i, f, i, f, i, f))
    receitas = sum((Decimal(r["valor"]) for r in linhas if r["tipo"] == "Receita"), Decimal(0))
    despesas = -sum((Decimal(r["valor"]) for r in linhas if r["tipo"] == "Despesa"), Decimal(0))
    return {"titulo": "Despesas e receitas",
            "colunas": [_col("data", "Data", D), _col("descricao", "Descrição"), _col("categoria", "Categoria"),
                        _col("tipo", "Tipo"), _col("valor", "Valor", M)], "linhas": linhas,
            "resumo": [("Receitas", documentos.moeda(receitas)), ("Despesas", documentos.moeda(despesas)),
                       ("Saldo", documentos.moeda(receitas - despesas))]}


RELATORIOS = {
    "faturamento": r_faturamento, "servicos": r_servicos, "ordens": r_ordens, "mecanicos": r_mecanicos,
    "clientes": r_clientes, "veiculos": r_veiculos, "pecas": r_pecas, "estoque-baixo": r_estoque_baixo,
    "receitas-despesas": r_receitas_despesas,
}


@router.get("/{tipo}")
def relatorio(tipo: str, inicio: Optional[date] = None, fim: Optional[date] = None,
              formato: str = Query("json", pattern="^(json|pdf|xlsx)$"), _: Usuario = Depends(com_permissao("relatorios"))):
    if tipo not in RELATORIOS:
        raise HTTPException(404, "Relatório não encontrado.")
    inicio, fim = periodo_padrao(inicio, fim)
    if inicio > fim:
        raise HTTPException(422, "A data inicial deve ser anterior à data final.")
    dados = RELATORIOS[tipo](inicio, fim)
    dados["periodo"] = ("Posição atual do estoque" if dados.get("sem_periodo") else
                        f"Período: {inicio.strftime('%d/%m/%Y')} a {fim.strftime('%d/%m/%Y')}")
    dados.setdefault("resumo", [])
    if formato == "pdf":
        return Response(documentos.pdf_relatorio(dados), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="relatorio-{tipo}.pdf"'})
    if formato == "xlsx":
        return Response(documentos.excel_relatorio(dados),
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="relatorio-{tipo}.xlsx"'})
    return dados
