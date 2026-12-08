"""Regras de negócio das ordens de serviço."""
from decimal import Decimal

from fastapi import HTTPException

STATUS = [
    ("aguardando_avaliacao", "Aguardando avaliação"),
    ("em_diagnostico", "Em diagnóstico"),
    ("aguardando_aprovacao", "Aguardando aprovação do orçamento"),
    ("em_negociacao", "Em negociação"),
    ("aguardando_pecas", "Aguardando peças"),
    ("aguardando_execucao", "Aguardando execução"),
    ("em_execucao", "Em execução"),
    ("em_revisao", "Em revisão e testes"),
    ("concluido", "Serviço concluído"),
    ("aguardando_pagamento", "Aguardando pagamento"),
    ("pronto_retirada", "Pronto para retirada"),
    ("entregue", "Entregue"),
    ("cancelado", "Cancelado"),
]
STATUS_LABEL = dict(STATUS)
STATUS_FINAIS = {"entregue", "cancelado"}
STATUS_ABERTOS = [s for s, _ in STATUS if s not in STATUS_FINAIS]
# Etapas que só podem acontecer depois da aprovação do orçamento.
STATUS_EXIGEM_APROVACAO = {
    "aguardando_pecas", "aguardando_execucao", "em_execucao", "em_revisao",
    "concluido", "aguardando_pagamento", "pronto_retirada", "entregue",
}
# Etapas que o mecânico pode definir nas ordens atribuídas a ele.
STATUS_MECANICO = {
    "em_diagnostico", "aguardando_pecas", "aguardando_execucao",
    "em_execucao", "em_revisao", "concluido",
}
STATUS_POS_SERVICO = {"concluido", "aguardando_pagamento", "pronto_retirada", "entregue"}

D0 = Decimal("0")


def label(status: str) -> str:
    return STATUS_LABEL.get(status, status)


def numero_os(os_id: int) -> str:
    return f"OS-{os_id:06d}"


def carregar_para_alteracao(cur, os_id: int):
    cur.execute("SELECT * FROM ordens_servico WHERE id = %s FOR UPDATE", (os_id,))
    ordem = cur.fetchone()
    if not ordem:
        raise HTTPException(404, "Ordem de serviço não encontrada.")
    return ordem


def exigir_editavel(ordem):
    if ordem["status"] in STATUS_FINAIS:
        raise HTTPException(409, f"A OS está \"{label(ordem['status'])}\" e não pode mais ser alterada.")


def exigir_acesso_escrita(ordem, usuario):
    """Administradores alteram qualquer OS; mecânicos apenas as atribuídas a eles."""
    if usuario.is_admin:
        return
    if not usuario.mecanico_id or ordem["mecanico_id"] != usuario.mecanico_id:
        raise HTTPException(403, "Esta ordem de serviço não está atribuída a você.")


def exigir_acesso_leitura(ordem, usuario):
    if usuario.is_admin:
        return
    if ordem["mecanico_id"] is None or ordem["mecanico_id"] == usuario.mecanico_id:
        return
    raise HTTPException(403, "Esta ordem de serviço não está atribuída a você.")


def historico(cur, os_id: int, usuario, tipo: str, descricao: str, anterior=None, novo=None):
    cur.execute(
        "INSERT INTO os_historico (os_id, usuario_id, usuario_nome, tipo, descricao, status_anterior, status_novo) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s)",
        (os_id, usuario.id if usuario else None, usuario.nome if usuario else "Sistema", tipo, descricao,
         anterior, novo),
    )


def calcular_total(mao_obra: Decimal, pecas: Decimal, outros: Decimal, desconto: Decimal) -> Decimal:
    """Valor total = mão de obra + peças + outros serviços - descontos (nunca negativo)."""
    subtotal = Decimal(mao_obra) + Decimal(pecas) + Decimal(outros)
    total = subtotal - Decimal(desconto)
    return max(total, D0).quantize(Decimal("0.01"))


def recalcular_totais(cur, os_id: int):
    cur.execute(
        "SELECT COALESCE(SUM(CASE WHEN tipo='mao_obra' THEN valor END),0) AS mo, "
        "COALESCE(SUM(CASE WHEN tipo='outro' THEN valor END),0) AS outros FROM os_servicos WHERE os_id = %s",
        (os_id,),
    )
    serv = cur.fetchone()
    cur.execute("SELECT COALESCE(SUM(total),0) AS pecas FROM os_pecas WHERE os_id = %s", (os_id,))
    pecas = cur.fetchone()["pecas"]
    cur.execute(
        "SELECT COALESCE(SUM(valor),0) AS pago FROM pagamentos WHERE os_id = %s AND estornado = 0", (os_id,)
    )
    pago = cur.fetchone()["pago"]
    cur.execute("SELECT desconto FROM ordens_servico WHERE id = %s", (os_id,))
    desconto = cur.fetchone()["desconto"]
    subtotal = Decimal(serv["mo"]) + Decimal(serv["outros"]) + Decimal(pecas)
    if Decimal(desconto) > subtotal:
        desconto = subtotal
    total = calcular_total(serv["mo"], pecas, serv["outros"], desconto)
    if Decimal(pago) > total:
        raise HTTPException(
            409, "O valor já pago é maior que o novo total da OS. Estorne um pagamento antes de reduzir o valor."
        )
    cur.execute(
        "UPDATE ordens_servico SET valor_mao_obra=%s, valor_pecas=%s, valor_outros=%s, desconto=%s, "
        "valor_total=%s, valor_pago=%s WHERE id=%s",
        (serv["mo"], pecas, serv["outros"], desconto, total, pago, os_id),
    )
    return {"valor_mao_obra": serv["mo"], "valor_pecas": pecas, "valor_outros": serv["outros"],
            "desconto": desconto, "valor_total": total, "valor_pago": pago}


def saldo(ordem) -> Decimal:
    return Decimal(ordem["valor_total"]) - Decimal(ordem["valor_pago"])


def validar_transicao(ordem, novo: str, usuario):
    if novo not in STATUS_LABEL:
        raise HTTPException(422, "Status inválido.")
    exigir_editavel(ordem)
    if novo == ordem["status"]:
        raise HTTPException(409, "A OS já está neste status.")
    if novo == "cancelado":
        raise HTTPException(422, "Use a opção \"Cancelar OS\" para cancelar uma ordem de serviço.")
    if not usuario.is_admin:
        exigir_acesso_escrita(ordem, usuario)
        if novo not in STATUS_MECANICO:
            raise HTTPException(403, f"Mecânicos não podem definir o status \"{label(novo)}\".")
    if novo in STATUS_EXIGEM_APROVACAO and ordem["requer_aprovacao"] and ordem["orcamento_status"] != "aprovado":
        raise HTTPException(
            409,
            "Esta etapa depende da aprovação do orçamento pelo cliente. Gere o orçamento e registre a aprovação.",
        )
    if novo == "aguardando_aprovacao" and ordem["orcamento_status"] != "pendente":
        raise HTTPException(409, "Gere um orçamento antes de enviar a OS para aprovação.")
    if novo in ("em_execucao", "em_revisao", "concluido") and not ordem["mecanico_id"]:
        raise HTTPException(409, "Atribua um mecânico responsável antes de iniciar a execução.")
    if novo in ("pronto_retirada", "entregue") and saldo(ordem) > 0:
        raise HTTPException(
            409, "Existe saldo pendente nesta OS. Registre o pagamento completo antes de liberar o veículo."
        )


def aplicar_status(cur, ordem, novo: str, usuario, observacao: str = None):
    extras = ""
    if novo == "concluido":
        extras = ", data_conclusao = COALESCE(data_conclusao, NOW())"
    elif novo == "entregue":
        extras = ", data_entrega = NOW(), data_conclusao = COALESCE(data_conclusao, NOW())"
    cur.execute(f"UPDATE ordens_servico SET status = %s {extras} WHERE id = %s", (novo, ordem["id"]))
    texto = f"Status alterado de \"{label(ordem['status'])}\" para \"{label(novo)}\"."
    if observacao:
        texto += f" Observação: {observacao}"
    historico(cur, ordem["id"], usuario, "status", texto, ordem["status"], novo)
