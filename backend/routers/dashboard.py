from datetime import date

from fastapi import APIRouter, Depends

from backend import db
from backend.routers.financeiro import resumo_periodo
from backend.routers.mecanicos import dados_mecanico
from backend.security import Usuario, somente_admin, somente_mecanico, usuario_atual
from backend.services.ordens import STATUS

router = APIRouter(prefix="/api/dashboard", tags=["Painel"])

MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]


def _ultimos_meses(n=12):
    hoje = date.today()
    ano, mes = hoje.year, hoje.month
    lista = []
    for _ in range(n):
        lista.append((ano, mes))
        mes -= 1
        if mes == 0:
            ano, mes = ano - 1, 12
    return list(reversed(lista))


def _serie(sql, params=()):
    dados = {(r["ano"], r["mes"]): r for r in db.fetch_all(sql, params)}
    return [(a, m, dados.get((a, m), {})) for a, m in _ultimos_meses()]


def alertas():
    atrasadas = db.fetch_all(
        "SELECT o.id, o.numero, o.previsao_entrega, v.placa FROM ordens_servico o JOIN veiculos v ON v.id = o.veiculo_id "
        "WHERE o.previsao_entrega < CURDATE() AND o.status NOT IN "
        "('concluido','aguardando_pagamento','pronto_retirada','entregue','cancelado') ORDER BY o.previsao_entrega LIMIT 20"
    )
    estoque = db.fetch_all(
        "SELECT id, sku, nome, quantidade, estoque_minimo FROM pecas WHERE ativo = 1 AND quantidade <= estoque_minimo "
        "ORDER BY quantidade LIMIT 20"
    )
    aprovacao = db.fetch_all(
        "SELECT o.id, o.numero, v.placa, o.valor_total FROM ordens_servico o JOIN veiculos v ON v.id = o.veiculo_id "
        "WHERE o.orcamento_status = 'pendente' AND o.status NOT IN ('entregue','cancelado') LIMIT 20"
    )
    pagamentos = db.fetch_all(
        "SELECT o.id, o.numero, v.placa, (o.valor_total - o.valor_pago) AS saldo FROM ordens_servico o "
        "JOIN veiculos v ON v.id = o.veiculo_id WHERE o.status IN ('concluido','aguardando_pagamento','entregue') "
        "AND o.valor_total > o.valor_pago LIMIT 20"
    )
    retirada = db.fetch_all(
        "SELECT o.id, o.numero, v.placa, c.nome AS cliente_nome FROM ordens_servico o "
        "JOIN veiculos v ON v.id = o.veiculo_id JOIN clientes c ON c.id = o.cliente_id "
        "WHERE o.status = 'pronto_retirada' LIMIT 20"
    )
    return {"atrasadas": atrasadas, "estoque_baixo": estoque, "aguardando_aprovacao": aprovacao,
            "pagamentos_pendentes": pagamentos, "prontos_retirada": retirada}


@router.get("")
def painel(_: Usuario = Depends(somente_admin)):
    totais = db.fetch_one(
        "SELECT (SELECT COUNT(*) FROM clientes WHERE ativo = 1) AS clientes, "
        "(SELECT COUNT(*) FROM veiculos WHERE ativo = 1) AS veiculos, "
        "(SELECT COUNT(*) FROM mecanicos WHERE ativo = 1) AS mecanicos, "
        "(SELECT COUNT(*) FROM ordens_servico WHERE status NOT IN ('entregue','cancelado')) AS ordens_abertas, "
        "(SELECT COUNT(*) FROM ordens_servico WHERE status IN ('em_diagnostico','em_execucao','em_revisao')) AS em_andamento, "
        "(SELECT COUNT(*) FROM ordens_servico WHERE status = 'aguardando_pecas') AS aguardando_pecas, "
        "(SELECT COUNT(*) FROM ordens_servico WHERE status = 'pronto_retirada') AS prontos, "
        "(SELECT COUNT(*) FROM ordens_servico WHERE status <> 'cancelado' AND valor_total > valor_pago) AS pagamentos_pendentes, "
        "(SELECT COUNT(*) FROM ordens_servico WHERE demo = 1) AS registros_demo"
    )
    hoje = date.today()
    fin = resumo_periodo(hoje.replace(day=1), hoje)

    faturamento = _serie(
        "SELECT YEAR(data_pagamento) AS ano, MONTH(data_pagamento) AS mes, SUM(valor) AS total FROM pagamentos "
        "WHERE estornado = 0 AND data_pagamento >= DATE_SUB(CURDATE(), INTERVAL 12 MONTH) GROUP BY ano, mes"
    )
    ordens_mes = _serie(
        "SELECT YEAR(data_entrada) AS ano, MONTH(data_entrada) AS mes, COUNT(*) AS total FROM ordens_servico "
        "WHERE data_entrada >= DATE_SUB(CURDATE(), INTERVAL 12 MONTH) GROUP BY ano, mes"
    )
    despesas = _serie(
        "SELECT ano, mes, SUM(total) AS total FROM ("
        " SELECT YEAR(data) AS ano, MONTH(data) AS mes, valor AS total FROM despesas "
        " WHERE data >= DATE_SUB(CURDATE(), INTERVAL 12 MONTH) "
        " UNION ALL SELECT YEAR(criado_em), MONTH(criado_em), quantidade*custo_unitario FROM movimentacoes_estoque "
        " WHERE tipo = 'entrada' AND criado_em >= DATE_SUB(CURDATE(), INTERVAL 12 MONTH)) x GROUP BY ano, mes"
    )
    por_status = {r["status"]: r["total"] for r in db.fetch_all(
        "SELECT status, COUNT(*) AS total FROM ordens_servico GROUP BY status")}
    por_mecanico = db.fetch_all(
        "SELECT m.nome, COUNT(o.id) AS total FROM mecanicos m JOIN ordens_servico o ON o.mecanico_id = m.id "
        "WHERE o.status IN ('concluido','aguardando_pagamento','pronto_retirada','entregue') "
        "GROUP BY m.id, m.nome ORDER BY total DESC LIMIT 8"
    )
    atividades = db.fetch_all(
        "SELECT usuario_nome, acao, entidade, entidade_id, descricao, criado_em FROM auditoria "
        "WHERE acao <> 'login' ORDER BY id DESC LIMIT 12"
    )
    rotulo = lambda a, m: f"{MESES[m - 1]}/{str(a)[2:]}"  # noqa: E731
    return {
        "totais": totais,
        "financeiro_mes": fin,
        "graficos": {
            "faturamento_mensal": [{"rotulo": rotulo(a, m), "valor": d.get("total", 0)} for a, m, d in faturamento],
            "ordens_mes": [{"rotulo": rotulo(a, m), "valor": d.get("total", 0)} for a, m, d in ordens_mes],
            "desempenho": [{"rotulo": rotulo(a, m), "receitas": f.get("total", 0), "despesas": d.get("total", 0)}
                           for (a, m, f), (_, _, d) in zip(faturamento, despesas)],
            "por_status": [{"codigo": c, "rotulo": n, "valor": por_status.get(c, 0)} for c, n in STATUS],
            "por_mecanico": [{"rotulo": r["nome"], "valor": r["total"]} for r in por_mecanico],
        },
        "atividades": atividades,
        "alertas": alertas(),
    }


@router.get("/mecanico")
def painel_mecanico(usuario: Usuario = Depends(somente_mecanico)):
    dados = dados_mecanico(usuario.mecanico_id)
    dados["disponiveis"] = db.scalar(
        "SELECT COUNT(*) FROM ordens_servico WHERE mecanico_id IS NULL AND status NOT IN ('entregue','cancelado') "
        "AND (especialidade_requerida IS NULL OR especialidade_requerida = %s)", (usuario.especialidade,),
    )
    return dados


@router.get("/notificacoes")
def notificacoes(usuario: Usuario = Depends(usuario_atual)):
    itens = []
    if usuario.is_admin:
        a = alertas()
        for o in a["atrasadas"]:
            itens.append({"tipo": "perigo", "texto": f"{o['numero']} ({o['placa']}) está atrasada",
                          "link": f"#/ordens/{o['id']}"})
        for o in a["aguardando_aprovacao"]:
            itens.append({"tipo": "aviso", "texto": f"{o['numero']} aguarda aprovação do orçamento",
                          "link": f"#/ordens/{o['id']}"})
        for p in a["estoque_baixo"]:
            itens.append({"tipo": "aviso", "texto": f"Estoque baixo: {p['nome']} ({p['quantidade']} un.)",
                          "link": "#/estoque?baixo=1"})
        for o in a["prontos_retirada"]:
            itens.append({"tipo": "info", "texto": f"{o['placa']} pronto para retirada", "link": f"#/ordens/{o['id']}"})
        for o in a["pagamentos_pendentes"]:
            itens.append({"tipo": "info", "texto": f"{o['numero']} com saldo pendente", "link": f"#/ordens/{o['id']}"})
        n = db.scalar("SELECT COUNT(*) FROM redefinicoes_senha WHERE usado = 0 AND expira_em > NOW()")
        if n:
            itens.append({"tipo": "aviso", "texto": f"{n} solicitação(ões) de redefinição de senha",
                          "link": "#/usuarios"})
    else:
        for o in db.fetch_all(
            "SELECT o.id, o.numero, o.status, v.placa FROM ordens_servico o JOIN veiculos v ON v.id = o.veiculo_id "
            "WHERE o.mecanico_id = %s AND o.status IN ('aguardando_execucao','aguardando_avaliacao','em_diagnostico') "
            "ORDER BY o.data_entrada", (usuario.mecanico_id or -1,),
        ):
            itens.append({"tipo": "info", "texto": f"{o['numero']} ({o['placa']}) aguarda sua ação",
                          "link": f"#/ordens/{o['id']}"})
        n = db.scalar(
            "SELECT COUNT(*) FROM ordens_servico WHERE mecanico_id IS NULL AND status NOT IN ('entregue','cancelado') "
            "AND (especialidade_requerida IS NULL OR especialidade_requerida = %s)", (usuario.especialidade,),
        )
        if n:
            itens.append({"tipo": "aviso", "texto": f"{n} serviço(s) disponível(is) para assumir",
                          "link": "#/disponiveis"})
    return itens
