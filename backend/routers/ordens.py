import json
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response

from backend import db
from backend.models import (
    AtribuirIn, CancelarIn, DecisaoOrcamentoIn, DescontoIn, DiagnosticoIn, OrcamentoIn, OrdemIn, OrdemUpdate,
    OsPecaIn, PagamentoIn, ServicoIn, ServicoUpdate, StatusIn,
)
from backend.security import Usuario, auditar, ip_de, somente_admin, somente_mecanico, usuario_atual
from backend.services import documentos, estoque
from backend.services.ordens import (
    STATUS, STATUS_FINAIS, aplicar_status, carregar_para_alteracao, exigir_acesso_escrita, exigir_acesso_leitura,
    exigir_editavel, historico, label, numero_os, recalcular_totais, saldo, validar_transicao,
)

router = APIRouter(prefix="/api/ordens", tags=["Ordens de serviço"])

COLUNAS_LISTA = (
    "o.id, o.numero, o.status, o.data_entrada, o.previsao_entrega, o.data_conclusao, o.km_entrada, "
    "o.problema_relatado, o.valor_total, o.valor_pago, o.orcamento_status, o.requer_aprovacao, o.mecanico_id, "
    "o.especialidade_requerida, o.demo, c.nome AS cliente_nome, c.id AS cliente_id, v.placa, v.marca, v.modelo, "
    "m.nome AS mecanico_nome, "
    "(o.previsao_entrega IS NOT NULL AND o.previsao_entrega < CURDATE() "
    " AND o.status NOT IN ('concluido','aguardando_pagamento','pronto_retirada','entregue','cancelado')) AS atrasada"
)
FROM_LISTA = ("FROM ordens_servico o JOIN clientes c ON c.id = o.cliente_id JOIN veiculos v ON v.id = o.veiculo_id "
              "LEFT JOIN mecanicos m ON m.id = o.mecanico_id")


@router.get("/status")
def listar_status(_: Usuario = Depends(usuario_atual)):
    return [{"codigo": c, "nome": n} for c, n in STATUS]


@router.get("")
def listar(numero: str = Query("", max_length=20), placa: str = Query("", max_length=10),
           cliente: str = Query("", max_length=80), mecanico_id: int = 0, status: str = "",
           inicio: Optional[date] = None, fim: Optional[date] = None, atrasadas: bool = False,
           page: int = 1, page_size: int = 15, usuario: Usuario = Depends(usuario_atual)):
    where, params = ["1=1"], []
    if not usuario.is_admin:
        where.append("o.mecanico_id = %s")
        params.append(usuario.mecanico_id or -1)
    if numero.strip():
        where.append("o.numero LIKE %s")
        params.append(f"%{numero.strip().upper()}%")
    if placa.strip():
        where.append("v.placa LIKE %s")
        params.append(f"%{placa.strip().upper().replace('-', '')}%")
    if cliente.strip():
        where.append("c.nome LIKE %s")
        params.append(f"%{cliente.strip()}%")
    if mecanico_id and usuario.is_admin:
        where.append("o.mecanico_id = %s")
        params.append(mecanico_id)
    if status == "abertas":
        where.append("o.status NOT IN ('entregue','cancelado')")
    elif status:
        where.append("o.status = %s")
        params.append(status)
    if inicio:
        where.append("DATE(o.data_entrada) >= %s")
        params.append(inicio)
    if fim:
        where.append("DATE(o.data_entrada) <= %s")
        params.append(fim)
    if atrasadas:
        where.append("o.previsao_entrega < CURDATE() AND o.status NOT IN "
                     "('concluido','aguardando_pagamento','pronto_retirada','entregue','cancelado')")
    return db.paginate(f"{COLUNAS_LISTA} ||| {FROM_LISTA} WHERE {' AND '.join(where)}", params,
                       "o.data_entrada DESC, o.id DESC", page, page_size)


@router.get("/kanban")
def kanban(mecanico_id: int = 0, usuario: Usuario = Depends(usuario_atual)):
    where, params = ["(o.status NOT IN ('entregue','cancelado') OR o.atualizado_em >= NOW() - INTERVAL 15 DAY)"], []
    if not usuario.is_admin:
        where.append("o.mecanico_id = %s")
        params.append(usuario.mecanico_id or -1)
    elif mecanico_id:
        where.append("o.mecanico_id = %s")
        params.append(mecanico_id)
    itens = db.fetch_all(f"SELECT {COLUNAS_LISTA} {FROM_LISTA} WHERE {' AND '.join(where)} ORDER BY o.data_entrada",
                         params)
    return {"colunas": [{"codigo": c, "nome": n, "itens": [i for i in itens if i["status"] == c]} for c, n in STATUS]}


@router.get("/disponiveis")
def disponiveis(usuario: Usuario = Depends(somente_mecanico)):
    itens = db.fetch_all(
        f"SELECT {COLUNAS_LISTA} {FROM_LISTA} WHERE o.mecanico_id IS NULL AND o.status NOT IN ('entregue','cancelado') "
        "ORDER BY o.data_entrada"
    )
    for i in itens:
        i["compativel"] = not i["especialidade_requerida"] or i["especialidade_requerida"] == usuario.especialidade
    return itens


@router.post("", status_code=201)
def criar(dados: OrdemIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute(
            "SELECT v.id, v.cliente_id, v.placa, v.ativo, v.quilometragem, c.ativo AS cliente_ativo FROM veiculos v "
            "JOIN clientes c ON c.id = v.cliente_id WHERE v.id = %s FOR UPDATE", (dados.veiculo_id,),
        )
        veiculo = cur.fetchone()
        if not veiculo:
            raise HTTPException(404, "Veículo não encontrado.")
        if not veiculo["ativo"] or not veiculo["cliente_ativo"]:
            raise HTTPException(409, "O veículo ou o cliente está inativo.")
        if dados.mecanico_id:
            _validar_mecanico(cur, dados.mecanico_id)
        cur.execute(
            "INSERT INTO ordens_servico (cliente_id, veiculo_id, mecanico_id, km_entrada, previsao_entrega, "
            "problema_relatado, especialidade_requerida, observacoes, requer_aprovacao, criado_por) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (veiculo["cliente_id"], veiculo["id"], dados.mecanico_id, dados.km_entrada, dados.previsao_entrega,
             dados.problema_relatado, dados.especialidade_requerida, dados.observacoes, dados.requer_aprovacao,
             admin.id),
        )
        os_id = cur.lastrowid
        numero = numero_os(os_id)
        cur.execute("UPDATE ordens_servico SET numero = %s WHERE id = %s", (numero, os_id))
        if dados.km_entrada > (veiculo["quilometragem"] or 0):
            cur.execute("UPDATE veiculos SET quilometragem = %s WHERE id = %s", (dados.km_entrada, veiculo["id"]))
        historico(cur, os_id, admin, "criacao", f"OS aberta. Problema relatado: {dados.problema_relatado}",
                  None, "aguardando_avaliacao")
        if dados.mecanico_id:
            historico(cur, os_id, admin, "atribuicao", "Mecânico responsável atribuído na abertura.")
        auditar(cur, admin, "os_criada", "ordem", os_id, f"{numero} aberta para o veículo {veiculo['placa']}.",
                ip_de(request))
    return {"id": os_id, "numero": numero, "message": f"Ordem de serviço {numero} criada com sucesso."}


def _validar_mecanico(cur, mecanico_id):
    cur.execute("SELECT id, nome, ativo FROM mecanicos WHERE id = %s", (mecanico_id,))
    mec = cur.fetchone()
    if not mec:
        raise HTTPException(404, "Mecânico não encontrado.")
    if not mec["ativo"]:
        raise HTTPException(409, "O mecânico selecionado está inativo.")
    return mec


def obter_detalhe(os_id: int, usuario: Usuario):
    ordem = db.fetch_one(
        f"SELECT o.*, c.nome AS cliente_nome, c.telefone AS cliente_telefone, c.email AS cliente_email, "
        "c.cpf_cnpj AS cliente_documento, c.endereco AS cliente_endereco, v.placa, v.marca, v.modelo, v.cor, "
        "v.ano_fabricacao, v.ano_modelo, v.combustivel, v.chassi, m.nome AS mecanico_nome, "
        "m.especialidade AS mecanico_especialidade, u.nome AS criado_por_nome "
        "FROM ordens_servico o JOIN clientes c ON c.id = o.cliente_id JOIN veiculos v ON v.id = o.veiculo_id "
        "LEFT JOIN mecanicos m ON m.id = o.mecanico_id LEFT JOIN usuarios u ON u.id = o.criado_por WHERE o.id = %s",
        (os_id,),
    )
    if not ordem:
        raise HTTPException(404, "Ordem de serviço não encontrada.")
    exigir_acesso_leitura(ordem, usuario)
    if not usuario.is_admin:
        for campo in ("cliente_email", "cliente_documento", "cliente_endereco"):
            ordem[campo] = None
    ordem["status_nome"] = label(ordem["status"])
    ordem["saldo"] = saldo(ordem)
    servicos = db.fetch_all(
        "SELECT s.*, m.nome AS mecanico_nome FROM os_servicos s LEFT JOIN mecanicos m ON m.id = s.mecanico_id "
        "WHERE s.os_id = %s ORDER BY s.id", (os_id,),
    )
    pecas = db.fetch_all(
        "SELECT op.*, p.nome, p.sku FROM os_pecas op JOIN pecas p ON p.id = op.peca_id WHERE op.os_id = %s "
        "ORDER BY op.id", (os_id,),
    )
    hist = db.fetch_all("SELECT * FROM os_historico WHERE os_id = %s ORDER BY criado_em DESC, id DESC", (os_id,))
    orcamentos = db.fetch_all(
        "SELECT o.*, u.nome AS criado_por_nome FROM orcamentos o LEFT JOIN usuarios u ON u.id = o.criado_por "
        "WHERE o.os_id = %s ORDER BY o.versao DESC", (os_id,),
    )
    for orc in orcamentos:
        orc["itens"] = json.loads(orc.pop("itens_json"))
    pagamentos = db.fetch_all(
        "SELECT p.*, u.nome AS usuario_nome FROM pagamentos p LEFT JOIN usuarios u ON u.id = p.usuario_id "
        "WHERE p.os_id = %s ORDER BY p.data_pagamento, p.id", (os_id,),
    ) if usuario.is_admin else []
    anteriores = db.fetch_all(
        "SELECT id, numero, status, data_entrada, km_entrada, problema_relatado, diagnostico FROM ordens_servico "
        "WHERE veiculo_id = %s AND id <> %s ORDER BY data_entrada DESC LIMIT 10", (ordem["veiculo_id"], os_id),
    )
    return {"ordem": ordem, "servicos": servicos, "pecas": pecas, "historico": hist, "orcamentos": orcamentos,
            "pagamentos": pagamentos, "historico_veiculo": anteriores,
            "pode_editar": usuario.is_admin or ordem["mecanico_id"] == usuario.mecanico_id}


@router.get("/{os_id}")
def detalhe(os_id: int, usuario: Usuario = Depends(usuario_atual)):
    return obter_detalhe(os_id, usuario)


@router.put("/{os_id}")
def atualizar(os_id: int, dados: OrdemUpdate, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        alteracoes = dados.model_dump(exclude_unset=True)
        if not alteracoes:
            return {"message": "Nenhuma alteração informada."}
        nomes = {"previsao_entrega": "previsão de entrega", "km_entrada": "km de entrada",
                 "problema_relatado": "problema relatado", "especialidade_requerida": "especialidade requerida",
                 "observacoes": "observações", "requer_aprovacao": "exigência de aprovação"}
        sets = ", ".join(f"{k} = %s" for k in alteracoes)
        cur.execute(f"UPDATE ordens_servico SET {sets} WHERE id = %s", (*alteracoes.values(), os_id))
        descricao = "Dados gerais alterados: " + ", ".join(nomes[k] for k in alteracoes) + "."
        historico(cur, os_id, admin, "edicao", descricao)
        auditar(cur, admin, "os_alterada", "ordem", os_id, f"{ordem['numero']}: {descricao}", ip_de(request))
    return {"message": "Ordem de serviço atualizada."}


@router.put("/{os_id}/diagnostico")
def diagnostico(os_id: int, dados: DiagnosticoIn, request: Request, usuario: Usuario = Depends(usuario_atual)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        exigir_acesso_escrita(ordem, usuario)
        cur.execute("UPDATE ordens_servico SET diagnostico = %s WHERE id = %s", (dados.diagnostico, os_id))
        historico(cur, os_id, usuario, "diagnostico", f"Diagnóstico técnico registrado: {dados.diagnostico}")
        if ordem["status"] == "aguardando_avaliacao":
            aplicar_status(cur, ordem, "em_diagnostico", usuario, "Diagnóstico iniciado.")
        auditar(cur, usuario, "diagnostico", "ordem", os_id, f"Diagnóstico registrado na {ordem['numero']}.",
                ip_de(request))
    return {"message": "Diagnóstico salvo com sucesso."}


@router.post("/{os_id}/status")
def alterar_status(os_id: int, dados: StatusIn, request: Request, usuario: Usuario = Depends(usuario_atual)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        validar_transicao(ordem, dados.status, usuario)
        aplicar_status(cur, ordem, dados.status, usuario, dados.observacao)
        auditar(cur, usuario, "os_status", "ordem", os_id,
                f"{ordem['numero']}: {label(ordem['status'])} → {label(dados.status)}.", ip_de(request))
    return {"message": f"Status alterado para \"{label(dados.status)}\"."}


@router.post("/{os_id}/atribuir")
def atribuir(os_id: int, dados: AtribuirIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        if dados.mecanico_id:
            mec = _validar_mecanico(cur, dados.mecanico_id)
            texto = f"Mecânico responsável definido: {mec['nome']}."
        else:
            texto = "Mecânico responsável removido. Serviço disponível para os mecânicos."
        cur.execute("UPDATE ordens_servico SET mecanico_id = %s WHERE id = %s", (dados.mecanico_id, os_id))
        historico(cur, os_id, admin, "atribuicao", texto)
        auditar(cur, admin, "os_atribuicao", "ordem", os_id, f"{ordem['numero']}: {texto}", ip_de(request))
    return {"message": texto}


@router.post("/{os_id}/assumir")
def assumir(os_id: int, request: Request, usuario: Usuario = Depends(somente_mecanico)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        if ordem["especialidade_requerida"] and ordem["especialidade_requerida"] != usuario.especialidade:
            raise HTTPException(
                403, f"Este serviço exige a especialidade \"{ordem['especialidade_requerida']}\".")
        # A condição "mecanico_id IS NULL" garante que apenas um mecânico consiga assumir a vaga.
        cur.execute("UPDATE ordens_servico SET mecanico_id = %s WHERE id = %s AND mecanico_id IS NULL",
                    (usuario.mecanico_id, os_id))
        if cur.rowcount != 1:
            raise HTTPException(409, "Este serviço já foi assumido por outro mecânico.")
        historico(cur, os_id, usuario, "atribuicao", f"Serviço assumido por {usuario.nome}.")
        auditar(cur, usuario, "os_assumida", "ordem", os_id, f"{ordem['numero']} assumida por {usuario.nome}.",
                ip_de(request))
    return {"message": f"Você assumiu a {ordem['numero']}."}


# --------------------------------------------------------------- serviços
@router.post("/{os_id}/servicos", status_code=201)
def adicionar_servico(os_id: int, dados: ServicoIn, request: Request, usuario: Usuario = Depends(usuario_atual)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        exigir_acesso_escrita(ordem, usuario)
        mecanico_id = dados.mecanico_id if usuario.is_admin else usuario.mecanico_id
        if dados.tipo == "mao_obra" and not mecanico_id:
            mecanico_id = ordem["mecanico_id"]
        valor = dados.valor
        if mecanico_id:
            mec = _validar_mecanico(cur, mecanico_id)
            if valor == 0 and dados.horas > 0:
                cur.execute("SELECT valor_hora FROM mecanicos WHERE id = %s", (mec["id"],))
                valor = (Decimal(cur.fetchone()["valor_hora"]) * dados.horas).quantize(Decimal("0.01"))
        cur.execute(
            "INSERT INTO os_servicos (os_id, tipo, descricao, mecanico_id, horas, valor, executado, criado_por) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (os_id, dados.tipo, dados.descricao, mecanico_id, dados.horas, valor, dados.executado, usuario.id),
        )
        sid = cur.lastrowid
        totais = recalcular_totais(cur, os_id)
        tipo = "Mão de obra" if dados.tipo == "mao_obra" else "Outro serviço"
        historico(cur, os_id, usuario, "servico",
                  f"{tipo} adicionado: {dados.descricao} ({dados.horas} h, R$ {valor}). Novo total R$ {totais['valor_total']}.")
        auditar(cur, usuario, "os_servico", "ordem", os_id, f"{ordem['numero']}: serviço \"{dados.descricao}\" incluído.",
                ip_de(request))
    return {"id": sid, "message": "Serviço adicionado.", "totais": totais}


@router.patch("/{os_id}/servicos/{sid}")
def atualizar_servico(os_id: int, sid: int, dados: ServicoUpdate, request: Request,
                      usuario: Usuario = Depends(usuario_atual)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        exigir_acesso_escrita(ordem, usuario)
        cur.execute("SELECT * FROM os_servicos WHERE id = %s AND os_id = %s", (sid, os_id))
        serv = cur.fetchone()
        if not serv:
            raise HTTPException(404, "Serviço não encontrado nesta OS.")
        alteracoes = dados.model_dump(exclude_unset=True, exclude_none=True)
        if not usuario.is_admin:
            alteracoes.pop("valor", None)
        if not alteracoes:
            return {"message": "Nenhuma alteração."}
        sets = ", ".join(f"{k} = %s" for k in alteracoes)
        cur.execute(f"UPDATE os_servicos SET {sets} WHERE id = %s", (*alteracoes.values(), sid))
        totais = recalcular_totais(cur, os_id)
        partes = []
        if "executado" in alteracoes:
            partes.append("marcado como executado" if alteracoes["executado"] else "marcado como pendente")
        if "horas" in alteracoes:
            partes.append(f"horas {serv['horas']} → {alteracoes['horas']}")
        if "valor" in alteracoes:
            partes.append(f"valor R$ {serv['valor']} → R$ {alteracoes['valor']}")
        if "descricao" in alteracoes:
            partes.append("descrição alterada")
        historico(cur, os_id, usuario, "servico", f"Serviço \"{serv['descricao']}\": {', '.join(partes)}.")
        auditar(cur, usuario, "os_servico_alterado", "ordem", os_id,
                f"{ordem['numero']}: serviço \"{serv['descricao']}\" alterado ({', '.join(partes)}).", ip_de(request))
    return {"message": "Serviço atualizado.", "totais": totais}


@router.delete("/{os_id}/servicos/{sid}")
def remover_servico(os_id: int, sid: int, request: Request, usuario: Usuario = Depends(usuario_atual)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        exigir_acesso_escrita(ordem, usuario)
        cur.execute("SELECT * FROM os_servicos WHERE id = %s AND os_id = %s", (sid, os_id))
        serv = cur.fetchone()
        if not serv:
            raise HTTPException(404, "Serviço não encontrado nesta OS.")
        cur.execute("DELETE FROM os_servicos WHERE id = %s", (sid,))
        totais = recalcular_totais(cur, os_id)
        historico(cur, os_id, usuario, "servico", f"Serviço removido: {serv['descricao']} (R$ {serv['valor']}).")
        auditar(cur, usuario, "os_servico_removido", "ordem", os_id,
                f"{ordem['numero']}: serviço \"{serv['descricao']}\" removido.", ip_de(request))
    return {"message": "Serviço removido.", "totais": totais}


# ------------------------------------------------------------------ peças
@router.post("/{os_id}/pecas", status_code=201)
def adicionar_peca(os_id: int, dados: OsPecaIn, request: Request, usuario: Usuario = Depends(usuario_atual)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        exigir_acesso_escrita(ordem, usuario)
        cur.execute("SELECT id, nome, sku, preco_venda, custo, ativo FROM pecas WHERE id = %s", (dados.peca_id,))
        peca = cur.fetchone()
        if not peca or not peca["ativo"]:
            raise HTTPException(404, "Peça não encontrada ou inativa.")
        preco = dados.preco_unitario if (usuario.is_admin and dados.preco_unitario is not None) else peca["preco_venda"]
        total = (Decimal(preco) * dados.quantidade).quantize(Decimal("0.01"))
        cur.execute(
            "INSERT INTO os_pecas (os_id, peca_id, quantidade, preco_unitario, custo_unitario, total, criado_por) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (os_id, peca["id"], dados.quantidade, preco, peca["custo"], total, usuario.id),
        )
        item_id = cur.lastrowid
        saldo_estoque = estoque.movimentar(
            cur, peca["id"], "saida", dados.quantidade, usuario.id, f"Utilizada na {ordem['numero']}",
            os_id=os_id, os_peca_id=item_id,
        )
        totais = recalcular_totais(cur, os_id)
        historico(cur, os_id, usuario, "peca",
                  f"Peça adicionada: {dados.quantidade}x {peca['nome']} ({peca['sku']}) a R$ {preco} = R$ {total}.")
        auditar(cur, usuario, "os_peca", "ordem", os_id,
                f"{ordem['numero']}: {dados.quantidade}x {peca['nome']} incluída(s). Estoque restante {saldo_estoque}.",
                ip_de(request))
    return {"id": item_id, "message": "Peça adicionada e baixada do estoque.", "totais": totais}


@router.delete("/{os_id}/pecas/{item_id}")
def remover_peca(os_id: int, item_id: int, request: Request, usuario: Usuario = Depends(usuario_atual)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        exigir_acesso_escrita(ordem, usuario)
        cur.execute("SELECT op.*, p.nome FROM os_pecas op JOIN pecas p ON p.id = op.peca_id "
                    "WHERE op.id = %s AND op.os_id = %s", (item_id, os_id))
        item = cur.fetchone()
        if not item:
            raise HTTPException(404, "Peça não encontrada nesta OS.")
        if item["baixa_estoque"]:
            estoque.movimentar(cur, item["peca_id"], "estorno", item["quantidade"], usuario.id,
                               f"Devolvida da {ordem['numero']}", os_id=os_id, os_peca_id=item_id)
        cur.execute("DELETE FROM os_pecas WHERE id = %s", (item_id,))
        totais = recalcular_totais(cur, os_id)
        historico(cur, os_id, usuario, "peca", f"Peça removida: {item['quantidade']}x {item['nome']} (devolvida ao estoque).")
        auditar(cur, usuario, "os_peca_removida", "ordem", os_id,
                f"{ordem['numero']}: {item['quantidade']}x {item['nome']} removida(s) e devolvida(s) ao estoque.",
                ip_de(request))
    return {"message": "Peça removida e devolvida ao estoque.", "totais": totais}


# ---------------------------------------------------- valores e cancelamento
@router.post("/{os_id}/desconto")
def desconto(os_id: int, dados: DescontoIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        subtotal = Decimal(ordem["valor_mao_obra"]) + Decimal(ordem["valor_pecas"]) + Decimal(ordem["valor_outros"])
        if dados.desconto > subtotal:
            raise HTTPException(422, f"O desconto não pode ser maior que o subtotal (R$ {subtotal}).")
        cur.execute("UPDATE ordens_servico SET desconto = %s WHERE id = %s", (dados.desconto, os_id))
        totais = recalcular_totais(cur, os_id)
        texto = f"Desconto alterado de R$ {ordem['desconto']} para R$ {dados.desconto}."
        if dados.motivo:
            texto += f" Motivo: {dados.motivo}"
        historico(cur, os_id, admin, "valor", texto)
        auditar(cur, admin, "os_desconto", "ordem", os_id, f"{ordem['numero']}: {texto}", ip_de(request))
    return {"message": "Desconto aplicado.", "totais": totais}


@router.post("/{os_id}/cancelar")
def cancelar(os_id: int, dados: CancelarIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        if Decimal(ordem["valor_pago"]) > 0:
            raise HTTPException(409, "Esta OS possui pagamentos registrados. Estorne-os antes de cancelar.")
        cur.execute("SELECT op.id, op.peca_id, op.quantidade FROM os_pecas op WHERE op.os_id = %s AND op.baixa_estoque = 1",
                    (os_id,))
        for item in cur.fetchall():
            estoque.movimentar(cur, item["peca_id"], "estorno", item["quantidade"], admin.id,
                               f"Cancelamento da {ordem['numero']}", os_id=os_id, os_peca_id=item["id"])
            cur.execute("UPDATE os_pecas SET baixa_estoque = 0 WHERE id = %s", (item["id"],))
        cur.execute("UPDATE ordens_servico SET status = 'cancelado', motivo_cancelamento = %s WHERE id = %s",
                    (dados.motivo, os_id))
        cur.execute("UPDATE orcamentos SET status = 'substituido' WHERE os_id = %s AND status = 'pendente'", (os_id,))
        historico(cur, os_id, admin, "status", f"OS cancelada. Motivo: {dados.motivo}. Peças devolvidas ao estoque.",
                  ordem["status"], "cancelado")
        auditar(cur, admin, "os_cancelada", "ordem", os_id, f"{ordem['numero']} cancelada. Motivo: {dados.motivo}",
                ip_de(request))
    return {"message": "Ordem de serviço cancelada. As peças foram devolvidas ao estoque."}


# -------------------------------------------------------------- orçamentos
PRE_APROVACAO = {"aguardando_avaliacao", "em_diagnostico", "em_negociacao", "aguardando_aprovacao"}


@router.post("/{os_id}/orcamentos", status_code=201)
def gerar_orcamento(os_id: int, dados: OrcamentoIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        cur.execute("SELECT descricao, tipo, horas, valor FROM os_servicos WHERE os_id = %s ORDER BY id", (os_id,))
        servicos = cur.fetchall()
        cur.execute("SELECT p.nome, p.sku, op.quantidade, op.preco_unitario, op.total FROM os_pecas op "
                    "JOIN pecas p ON p.id = op.peca_id WHERE op.os_id = %s ORDER BY op.id", (os_id,))
        pecas = cur.fetchall()
        if not servicos and not pecas:
            raise HTTPException(422, "Adicione serviços ou peças à OS antes de gerar o orçamento.")
        cur.execute("SELECT COALESCE(MAX(versao),0) AS v FROM orcamentos WHERE os_id = %s", (os_id,))
        versao = cur.fetchone()["v"] + 1
        cur.execute("UPDATE orcamentos SET status = 'substituido' WHERE os_id = %s AND status IN ('pendente','aprovado')",
                    (os_id,))
        itens = json.dumps({"servicos": servicos, "pecas": pecas}, default=str, ensure_ascii=False)
        cur.execute(
            "INSERT INTO orcamentos (os_id, versao, valor_mao_obra, valor_pecas, valor_outros, desconto, valor_total, "
            "diagnostico, itens_json, observacoes, criado_por) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (os_id, versao, ordem["valor_mao_obra"], ordem["valor_pecas"], ordem["valor_outros"], ordem["desconto"],
             ordem["valor_total"], ordem["diagnostico"], itens, dados.observacoes, admin.id),
        )
        orc_id = cur.lastrowid
        cur.execute("UPDATE ordens_servico SET orcamento_status = 'pendente' WHERE id = %s", (os_id,))
        historico(cur, os_id, admin, "orcamento",
                  f"Orçamento versão {versao} gerado: R$ {ordem['valor_total']}." +
                  (" Revisão do orçamento anterior." if versao > 1 else ""))
        if ordem["status"] in PRE_APROVACAO and ordem["status"] != "aguardando_aprovacao":
            ordem["orcamento_status"] = "pendente"
            aplicar_status(cur, ordem, "aguardando_aprovacao", admin, "Orçamento enviado ao cliente.")
        auditar(cur, admin, "orcamento_gerado", "ordem", os_id,
                f"{ordem['numero']}: orçamento v{versao} de R$ {ordem['valor_total']}.", ip_de(request))
    return {"id": orc_id, "versao": versao, "message": f"Orçamento versão {versao} gerado."}


@router.post("/{os_id}/orcamentos/{orc_id}/decisao")
def decidir_orcamento(os_id: int, orc_id: int, dados: DecisaoOrcamentoIn, request: Request,
                      admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        exigir_editavel(ordem)
        cur.execute("SELECT * FROM orcamentos WHERE id = %s AND os_id = %s FOR UPDATE", (orc_id, os_id))
        orc = cur.fetchone()
        if not orc:
            raise HTTPException(404, "Orçamento não encontrado.")
        if orc["status"] != "pendente":
            raise HTTPException(409, "Apenas o orçamento pendente mais recente pode receber decisão.")
        novo = "aprovado" if dados.aprovado else "recusado"
        cur.execute(
            "UPDATE orcamentos SET status = %s, decidido_em = %s, decisao_obs = %s, decidido_por = %s WHERE id = %s",
            (novo, dados.data_decisao or date.today(), dados.observacoes, admin.id, orc_id),
        )
        cur.execute("UPDATE ordens_servico SET orcamento_status = %s WHERE id = %s", (novo, os_id))
        texto = f"Orçamento v{orc['versao']} {'APROVADO' if dados.aprovado else 'RECUSADO'} pelo cliente."
        if dados.observacoes:
            texto += f" Observações: {dados.observacoes}"
        historico(cur, os_id, admin, "orcamento", texto)
        ordem["orcamento_status"] = novo
        if dados.aprovado and ordem["status"] in PRE_APROVACAO:
            aplicar_status(cur, ordem, "aguardando_execucao", admin, "Orçamento aprovado.")
        elif not dados.aprovado and ordem["status"] in PRE_APROVACAO and ordem["status"] != "em_negociacao":
            aplicar_status(cur, ordem, "em_negociacao", admin, "Orçamento recusado.")
        auditar(cur, admin, f"orcamento_{novo}", "ordem", os_id, f"{ordem['numero']}: {texto}", ip_de(request))
    return {"message": texto}


# -------------------------------------------------------------- pagamentos
@router.post("/{os_id}/pagamentos", status_code=201)
def registrar_pagamento(os_id: int, dados: PagamentoIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        if ordem["status"] == "cancelado":
            raise HTTPException(409, "Não é possível registrar pagamento em uma OS cancelada.")
        cur.execute("SELECT id FROM formas_pagamento WHERE nome = %s AND ativo = 1", (dados.forma,))
        if not cur.fetchone():
            raise HTTPException(422, "Forma de pagamento inválida ou inativa.")
        restante = saldo(ordem)
        if restante <= 0:
            raise HTTPException(409, "Esta OS não possui saldo a pagar.")
        if dados.valor > restante:
            raise HTTPException(422, f"O valor informado é maior que o saldo restante (R$ {restante}).")
        cur.execute(
            "INSERT INTO pagamentos (os_id, valor, forma, data_pagamento, observacao, usuario_id) "
            "VALUES (%s,%s,%s,%s,%s,%s)",
            (os_id, dados.valor, dados.forma, dados.data_pagamento or date.today(), dados.observacao, admin.id),
        )
        pid = cur.lastrowid
        totais = recalcular_totais(cur, os_id)
        novo_saldo = Decimal(totais["valor_total"]) - Decimal(totais["valor_pago"])
        texto = f"Pagamento de R$ {dados.valor} ({dados.forma}) registrado. Saldo restante: R$ {novo_saldo}."
        historico(cur, os_id, admin, "pagamento", texto)
        if novo_saldo <= 0 and ordem["status"] == "aguardando_pagamento":
            ordem.update(totais)
            aplicar_status(cur, ordem, "pronto_retirada", admin, "Pagamento quitado.")
        auditar(cur, admin, "pagamento", "ordem", os_id, f"{ordem['numero']}: {texto}", ip_de(request))
    return {"id": pid, "message": "Pagamento registrado." if novo_saldo > 0 else "Pagamento registrado. OS quitada!",
            "saldo": novo_saldo}


@router.post("/{os_id}/pagamentos/{pid}/estornar")
def estornar_pagamento(os_id: int, pid: int, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        ordem = carregar_para_alteracao(cur, os_id)
        cur.execute("SELECT * FROM pagamentos WHERE id = %s AND os_id = %s FOR UPDATE", (pid, os_id))
        pag = cur.fetchone()
        if not pag:
            raise HTTPException(404, "Pagamento não encontrado.")
        if pag["estornado"]:
            raise HTTPException(409, "Este pagamento já foi estornado.")
        if ordem["status"] == "entregue":
            raise HTTPException(409, "Não é possível estornar pagamentos de uma OS já entregue.")
        cur.execute("UPDATE pagamentos SET estornado = 1, estornado_em = NOW() WHERE id = %s", (pid,))
        recalcular_totais(cur, os_id)
        texto = f"Pagamento de R$ {pag['valor']} ({pag['forma']}) estornado."
        historico(cur, os_id, admin, "pagamento", texto)
        auditar(cur, admin, "pagamento_estornado", "ordem", os_id, f"{ordem['numero']}: {texto}", ip_de(request))
    return {"message": texto}


# -------------------------------------------------------------- documentos
@router.get("/{os_id}/pdf")
def pdf(os_id: int, tipo: str = Query("os", pattern="^(os|orcamento)$"), orcamento_id: int = 0,
        usuario: Usuario = Depends(usuario_atual)):
    dados = obter_detalhe(os_id, usuario)
    if tipo == "orcamento":
        orcs = dados["orcamentos"]
        orc = next((o for o in orcs if o["id"] == orcamento_id), orcs[0] if orcs else None)
        if not orc:
            raise HTTPException(404, "Esta OS ainda não possui orçamento.")
        conteudo = documentos.pdf_orcamento(dados, orc)
        nome = f"orcamento-{dados['ordem']['numero']}-v{orc['versao']}.pdf"
    else:
        conteudo = documentos.pdf_ordem(dados)
        nome = f"{dados['ordem']['numero']}.pdf"
    return Response(conteudo, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{nome}"'})
