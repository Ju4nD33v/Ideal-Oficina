"""Regras de negócio das ordens de serviço."""
import json
from datetime import date
from decimal import Decimal

from fastapi import HTTPException

from backend.services import estoque, permissoes

STATUS = [
    ("agendado", "Aguardando entrada"),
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

# Colunas do pátio: (código, título, status que entram na coluna, status ao soltar um carro nela)
PATIO = [
    ("entrada", "Aguardando entrada", ["agendado"], "agendado"),
    ("diagnostico", "Em diagnóstico", ["aguardando_avaliacao", "em_diagnostico"], "em_diagnostico"),
    ("aprovacao", "Aguardando aprovação", ["aguardando_aprovacao", "em_negociacao"], "aguardando_aprovacao"),
    ("execucao", "Em execução", ["aguardando_pecas", "aguardando_execucao", "em_execucao", "em_revisao"], "em_execucao"),
    ("pronto", "Pronto para retirada", ["concluido", "aguardando_pagamento", "pronto_retirada"], "pronto_retirada"),
]

# Passo a passo mostrado à equipe e ao cliente.
ETAPAS = ["Recebido", "Diagnóstico", "Orçamento enviado", "Em execução", "Pronto"]
_ETAPA = {"agendado": 0, "aguardando_avaliacao": 1, "em_diagnostico": 2, "aguardando_aprovacao": 3,
          "em_negociacao": 3, "aguardando_pecas": 4, "aguardando_execucao": 4, "em_execucao": 4, "em_revisao": 4,
          "concluido": 5, "aguardando_pagamento": 5, "pronto_retirada": 5, "entregue": 5, "cancelado": 0}


def etapa(status: str) -> int:
    """Quantas etapas do passo a passo já foram alcançadas (0 a 5)."""
    return _ETAPA.get(status, 0)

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


def atribuida_a(ordem, usuario) -> bool:
    return bool(usuario.mecanico_id) and ordem["mecanico_id"] == usuario.mecanico_id


def pode_editar(ordem, usuario) -> bool:
    """Administrador altera qualquer OS. Mecânico altera as atribuídas a ele e, com a
    permissão "Abrir e editar OS", qualquer OS da oficina."""
    if usuario.is_admin:
        return True
    if usuario.perfil != "mecanico":
        return False
    return atribuida_a(ordem, usuario) or permissoes.pode(usuario, "os_editar")


def exigir_acesso_escrita(ordem, usuario):
    if not pode_editar(ordem, usuario):
        raise HTTPException(403, "Esta ordem de serviço não está atribuída a você.")


def exigir_acesso_leitura(ordem, usuario):
    """A equipe (administrador e mecânicos) consulta todas as OS; clientes usam o portal."""
    if usuario.perfil in ("admin", "mecanico"):
        return
    if usuario.perfil == "cliente" and usuario.cliente_id and ordem["cliente_id"] == usuario.cliente_id:
        return
    raise HTTPException(403, "Você não tem acesso a esta ordem de serviço.")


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
    if novo == "agendado":
        raise HTTPException(409, "Uma OS só fica \"Aguardando entrada\" quando é agendada.")
    if ordem["status"] == "agendado" and novo != "aguardando_avaliacao":
        raise HTTPException(409, "Registre a entrada do veículo antes de avançar a OS.")
    if not usuario.is_admin:
        pode_mover = permissoes.pode(usuario, "os_mover")
        if not pode_mover:
            exigir_acesso_escrita(ordem, usuario)
            if novo not in STATUS_MECANICO:
                raise HTTPException(403, f"Seu perfil não pode definir o status \"{label(novo)}\".")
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


# ------------------------------------------------------------------ orçamentos
def itens_atuais(cur, os_id: int) -> dict:
    """Itens da OS no formato guardado no orçamento (cópia fiel no momento do envio)."""
    cur.execute("SELECT id, descricao, tipo, horas, valor, prioridade FROM os_servicos WHERE os_id = %s ORDER BY id",
                (os_id,))
    servicos = cur.fetchall()
    cur.execute("SELECT op.id, p.nome, p.sku, op.quantidade, op.preco_unitario, op.total, op.prioridade "
                "FROM os_pecas op JOIN pecas p ON p.id = op.peca_id WHERE op.os_id = %s ORDER BY op.id", (os_id,))
    return {"servicos": servicos, "pecas": cur.fetchall()}


PRE_APROVACAO = {"aguardando_avaliacao", "em_diagnostico", "em_negociacao", "aguardando_aprovacao"}


def decidir_orcamento(cur, ordem, orc, aprovado: bool, itens_aprovados, usuario, data_decisao=None,
                      observacoes=None, origem="oficina"):
    """Registra a decisão do cliente sobre o orçamento.

    Aprovação parcial: os itens do orçamento que o cliente NÃO aprovou são retirados
    da OS (as peças voltam ao estoque) e o total é recalculado. Se nenhum item for
    aprovado, o orçamento é considerado recusado."""
    if orc["status"] != "pendente":
        raise HTTPException(409, "Apenas o orçamento pendente mais recente pode receber decisão.")
    itens = json.loads(orc["itens_json"]) if isinstance(orc["itens_json"], str) else orc["itens_json"]
    todos = [("servico", s.get("id")) for s in itens.get("servicos", [])] + \
            [("peca", p.get("id")) for p in itens.get("pecas", [])]
    if aprovado and itens_aprovados is not None:
        escolhidos = {(i.tipo, i.id) for i in itens_aprovados}
        desconhecidos = escolhidos - set(todos)
        if desconhecidos:
            raise HTTPException(422, "Há itens selecionados que não fazem parte deste orçamento.")
        if not escolhidos:
            aprovado = False
    else:
        escolhidos = set(todos) if aprovado else set()
    removidos = []
    if aprovado:
        for tipo, item_id in set(todos) - escolhidos:
            if tipo == "servico":
                cur.execute("SELECT descricao FROM os_servicos WHERE id = %s AND os_id = %s", (item_id, ordem["id"]))
                linha = cur.fetchone()
                if linha:
                    cur.execute("DELETE FROM os_servicos WHERE id = %s", (item_id,))
                    removidos.append(linha["descricao"])
            else:
                cur.execute("SELECT op.*, p.nome FROM os_pecas op JOIN pecas p ON p.id = op.peca_id "
                            "WHERE op.id = %s AND op.os_id = %s", (item_id, ordem["id"]))
                linha = cur.fetchone()
                if linha:
                    if linha["baixa_estoque"]:
                        estoque.movimentar(cur, linha["peca_id"], "estorno", linha["quantidade"], usuario.id,
                                           f"Item não aprovado no orçamento da {ordem['numero']}",
                                           os_id=ordem["id"], os_peca_id=item_id)
                    cur.execute("DELETE FROM os_pecas WHERE id = %s", (item_id,))
                    removidos.append(f"{linha['quantidade']}x {linha['nome']}")
    totais = recalcular_totais(cur, ordem["id"]) if removidos else None
    valor_aprovado = (totais or ordem)["valor_total"] if aprovado else None
    novo = "aprovado" if aprovado else "recusado"
    cur.execute(
        "UPDATE orcamentos SET status = %s, decidido_em = %s, decisao_obs = %s, decidido_por = %s, valor_aprovado = %s "
        "WHERE id = %s",
        (novo, data_decisao or date.today(), observacoes, usuario.id, valor_aprovado, orc["id"]),
    )
    cur.execute("UPDATE ordens_servico SET orcamento_status = %s WHERE id = %s", (novo, ordem["id"]))
    quem = "pelo cliente no portal" if origem == "cliente" else "pelo cliente"
    if aprovado and removidos:
        texto = (f"Orçamento v{orc['versao']} APROVADO PARCIALMENTE {quem}: R$ {valor_aprovado}. "
                 f"Itens não aprovados (retirados da OS): {', '.join(removidos)}.")
    else:
        texto = f"Orçamento v{orc['versao']} {'APROVADO' if aprovado else 'RECUSADO'} {quem}."
    if observacoes:
        texto += f" Observações: {observacoes}"
    historico(cur, ordem["id"], usuario, "orcamento", texto)
    if totais:
        ordem.update(totais)
    ordem["orcamento_status"] = novo
    if aprovado and ordem["status"] in PRE_APROVACAO:
        aplicar_status(cur, ordem, "aguardando_execucao", usuario, "Orçamento aprovado.")
    elif not aprovado and ordem["status"] in PRE_APROVACAO and ordem["status"] != "em_negociacao":
        aplicar_status(cur, ordem, "em_negociacao", usuario, "Orçamento recusado.")
    return texto
