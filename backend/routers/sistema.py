import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from mysql.connector import IntegrityError

from backend import db
from backend.models import ConfiguracoesIn
from backend.security import Usuario, auditar, hash_senha, ip_de, somente_admin, usuario_atual
from backend.services import estoque
from backend.services.ordens import historico, itens_atuais, numero_os, recalcular_totais

router = APIRouter(prefix="/api/sistema", tags=["Sistema"])


@router.get("/busca")
def busca(q: str = Query(..., min_length=2, max_length=80), usuario: Usuario = Depends(usuario_atual)):
    termo = f"%{q.strip()}%"
    placa = f"%{q.strip().upper().replace('-', '')}%"
    if not usuario.is_admin:
        ordens = db.fetch_all(
            "SELECT o.id, o.numero, o.status, v.placa, v.modelo FROM ordens_servico o JOIN veiculos v ON v.id = o.veiculo_id "
            "WHERE o.mecanico_id = %s AND (o.numero LIKE %s OR v.placa LIKE %s) ORDER BY o.id DESC LIMIT 8",
            (usuario.mecanico_id or -1, placa, placa))
        return {"clientes": [], "veiculos": [], "ordens": ordens, "pecas": []}
    return {
        "clientes": db.fetch_all("SELECT id, nome, telefone FROM clientes WHERE nome LIKE %s OR telefone LIKE %s "
                                 "OR email LIKE %s ORDER BY nome LIMIT 6", (termo, termo, termo)),
        "veiculos": db.fetch_all("SELECT v.id, v.placa, v.marca, v.modelo, c.nome AS cliente_nome FROM veiculos v "
                                 "JOIN clientes c ON c.id = v.cliente_id WHERE v.placa LIKE %s OR v.modelo LIKE %s "
                                 "ORDER BY v.placa LIMIT 6", (placa, termo)),
        "ordens": db.fetch_all("SELECT o.id, o.numero, o.status, v.placa, v.modelo FROM ordens_servico o "
                               "JOIN veiculos v ON v.id = o.veiculo_id WHERE o.numero LIKE %s OR v.placa LIKE %s "
                               "ORDER BY o.id DESC LIMIT 6", (placa, placa)),
        "pecas": db.fetch_all("SELECT id, sku, nome, quantidade FROM pecas WHERE sku LIKE %s OR nome LIKE %s "
                              "ORDER BY nome LIMIT 6", (termo, termo)),
    }


@router.get("/auditoria")
def auditoria(q: str = Query("", max_length=80), entidade: str = "", usuario_id: int = 0,
              inicio: Optional[date] = None, fim: Optional[date] = None, page: int = 1, page_size: int = 25,
              _: Usuario = Depends(somente_admin)):
    where, params = ["1=1"], []
    if q.strip():
        where.append("(descricao LIKE %s OR usuario_nome LIKE %s)")
        params += [f"%{q.strip()}%"] * 2
    if entidade:
        where.append("entidade = %s")
        params.append(entidade)
    if usuario_id:
        where.append("usuario_id = %s")
        params.append(usuario_id)
    if inicio:
        where.append("DATE(criado_em) >= %s")
        params.append(inicio)
    if fim:
        where.append("DATE(criado_em) <= %s")
        params.append(fim)
    return db.paginate(f"* ||| FROM auditoria WHERE {' AND '.join(where)}", params, "id DESC", page, page_size)


@router.get("/configuracoes")
def obter_config(_: Usuario = Depends(usuario_atual)):
    linhas = db.fetch_all("SELECT chave, valor FROM configuracoes WHERE chave <> 'secret_key'")
    return {r["chave"]: r["valor"] for r in linhas}


@router.put("/configuracoes")
def salvar_config(dados: ConfiguracoesIn, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        for chave, valor in dados.model_dump().items():
            cur.execute("INSERT INTO configuracoes (chave, valor) VALUES (%s,%s) ON DUPLICATE KEY UPDATE valor = %s",
                        (chave, str(valor or ""), str(valor or "")))
        auditar(cur, admin, "configuracoes", "configuracao", None, "Dados da oficina atualizados.", ip_de(request))
    return {"message": "Configurações salvas."}


# ---------------------------------------------------------- dados de demonstração
DEMO_SENHA = "Demo1234"
DEMO_CLIENTE = "cliente.demo@idealoficina.com"


@router.post("/demo")
def carregar_demo(request: Request, admin: Usuario = Depends(somente_admin)):
    if db.scalar("SELECT COUNT(*) FROM clientes WHERE demo = 1"):
        raise HTTPException(409, "Os dados de demonstração já estão carregados.")
    hoje = date.today()
    try:
        with db.transaction() as cur:
            def ins(sql, params):
                cur.execute(sql, params)
                return cur.lastrowid

            clientes = [ins("INSERT INTO clientes (nome, telefone, email, endereco, demo) VALUES (%s,%s,%s,%s,1)", c) for c in [
                ("[DEMO] Mariana Souza", "(16) 99123-4567", "mariana.demo@exemplo.com", "Rua das Acácias, 120"),
                ("[DEMO] Ricardo Almeida", "(16) 98877-1122", "ricardo.demo@exemplo.com", "Av. Brasil, 2000"),
                ("[DEMO] Transportes Rápido Ltda", "(16) 3322-4455", "frota.demo@exemplo.com", "Rod. SP-330, km 310"),
                ("[DEMO] Fernanda Lima", "(16) 99700-8899", None, "Rua XV de Novembro, 45"),
            ]]
            veiculos = [ins("INSERT INTO veiculos (cliente_id, placa, marca, modelo, ano_fabricacao, ano_modelo, cor, "
                            "quilometragem, combustivel, demo) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,1)", v) for v in [
                (clientes[0], "DMO1A23", "Volkswagen", "Gol 1.0", 2019, 2020, "Prata", 68500, "Flex"),
                (clientes[1], "DMO2B34", "Chevrolet", "Onix LT", 2021, 2022, "Branco", 41200, "Flex"),
                (clientes[2], "DMO3C45", "Fiat", "Ducato Cargo", 2018, 2018, "Branco", 182300, "Diesel"),
                (clientes[2], "DMO4D56", "Mercedes-Benz", "Sprinter 415", 2020, 2020, "Branco", 120450, "Diesel"),
                (clientes[3], "DMO5E67", "Honda", "Civic EXL", 2017, 2017, "Preto", 95300, "Flex"),
            ]]
            mecanicos = []
            for nome, email, esp, valor, cargo, comissao in [
                ("[DEMO] Carlos Pereira", "carlos.demo@idealoficina.com", "Mecânica geral", 90, "Chefe de oficina", 10),
                ("[DEMO] João Batista", "joao.demo@idealoficina.com", "Freios", 85, "Mecânico", 8),
                ("[DEMO] Paula Ribeiro", "paula.demo@idealoficina.com", "Injeção eletrônica", 110, "Eletricista automotiva", 8),
            ]:
                cur.execute("SELECT id FROM usuarios WHERE email = %s", (email,))
                existente = cur.fetchone()
                uid = existente["id"] if existente else ins(
                    "INSERT INTO usuarios (nome, email, senha_hash, perfil) VALUES (%s,%s,%s,'mecanico')",
                    (nome, email, hash_senha(DEMO_SENHA)))
                cur.execute("UPDATE usuarios SET cargo = %s WHERE id = %s", (cargo, uid))
                mecanicos.append(ins(
                    "INSERT INTO mecanicos (usuario_id, nome, email, especialidade, valor_hora, comissao_percentual, "
                    "data_contratacao, demo) VALUES (%s,%s,%s,%s,%s,%s,%s,1)",
                    (uid, nome, email, esp, valor, comissao, hoje - timedelta(days=700))))
            fornecedores = [ins("INSERT INTO fornecedores (nome, cnpj, contato, telefone, email, demo) "
                                "VALUES (%s,%s,%s,%s,%s,1)", f) for f in [
                ("[DEMO] Distribuidora Auto Peças Centro", "12.345.678/0001-90", "Marcos", "(16) 3301-1000",
                 "vendas.demo@exemplo.com"),
                ("[DEMO] Lubrificantes Paulista", "98.765.432/0001-10", "Sônia", "(16) 3302-2000",
                 "pedidos.demo@exemplo.com"),
            ]]
            for nome, cat, desc, preco, horas in [
                ("[DEMO] Troca de óleo e filtro", "Revisão", "Óleo sintético e filtro de óleo", 90, 1),
                ("[DEMO] Troca de pastilhas de freio", "Freios", "Eixo dianteiro", 130, 1.5),
                ("[DEMO] Troca de amortecedores", "Suspensão", "Par dianteiro", 200, 2),
                ("[DEMO] Alinhamento e balanceamento", "Suspensão", "Quatro rodas", 120, 1),
                ("[DEMO] Diagnóstico eletrônico", "Elétrica", "Leitura de falhas com scanner", 150, 1),
                ("[DEMO] Revisão completa", "Revisão", "Checklist de 40 itens", 360, 4),
            ]:
                ins("INSERT INTO servicos_catalogo (nome, categoria, descricao, preco, horas_padrao, demo) "
                    "VALUES (%s,%s,%s,%s,%s,1)", (nome, cat, desc, preco, horas))
            pecas = []
            for p in [
                ("DEMO-PF01", "Pastilha de freio dianteira", "Freios", "Cobreq", 85, 159.9, 12, 4),
                ("DEMO-OL01", "Óleo 5W30 sintético (1L)", "Lubrificantes", "Mobil", 32, 58, 40, 10),
                ("DEMO-FO01", "Filtro de óleo", "Filtros", "Tecfil", 18, 39.9, 25, 6),
                ("DEMO-FA01", "Filtro de ar", "Filtros", "Mann", 28, 64.9, 3, 5),
                ("DEMO-VL01", "Vela de ignição", "Ignição", "NGK", 22, 49.9, 16, 8),
                ("DEMO-AM01", "Amortecedor dianteiro", "Suspensão", "Monroe", 280, 489, 4, 2),
                ("DEMO-CR01", "Correia dentada", "Motor", "Gates", 95, 189, 2, 3),
                ("DEMO-BT01", "Bateria 60Ah", "Elétrica", "Moura", 390, 649, 5, 2),
            ]:
                pid = ins("INSERT INTO pecas (sku, nome, categoria, fabricante, fornecedor, custo, preco_venda, "
                          "estoque_minimo, localizacao, garantia, fornecedor_id, demo) VALUES (%s,%s,%s,%s,'Distribuidora Demo',"
                          "%s,%s,%s,'Prateleira A','3 meses',%s,1)",
                          (p[0], p[1], p[2], p[3], p[4], p[5], p[7],
                           fornecedores[1] if p[2] == "Lubrificantes" else fornecedores[0]))
                estoque.movimentar(cur, pid, "entrada", p[6], admin.id, "Estoque inicial (demonstração)",
                                   custo_unitario=Decimal(str(p[4])))
                pecas.append(pid)
            for forma in ("PIX", "Cartão de crédito", "Dinheiro"):
                cur.execute("INSERT IGNORE INTO formas_pagamento (nome) VALUES (%s)", (forma,))

            cenarios = [
                # veículo, mecânico, dias atrás, status, problema, serviços, peças, pagamentos
                (0, 0, 150, "entregue", "Revisão de 60 mil km", [("Revisão completa", 2, 180)], [(1, 4), (2, 1)], "total"),
                (1, 1, 120, "entregue", "Barulho ao frear", [("Troca de pastilhas", 1.5, 130)], [(0, 1)], "total"),
                (2, 0, 95, "entregue", "Troca de óleo da frota", [("Troca de óleo e filtros", 1, 90)], [(1, 6), (2, 1)], "total"),
                (3, 2, 70, "entregue", "Falha na partida a frio", [("Diagnóstico eletrônico", 1, 150), ("Limpeza de bicos", 2, 220)], [(4, 4)], "total"),
                (4, 0, 40, "entregue", "Correia fazendo ruído", [("Troca de correia dentada", 3, 270)], [(6, 1)], "total"),
                (0, 1, 20, "aguardando_pagamento", "Freio dianteiro baixo", [("Troca de pastilhas", 1.5, 130)], [(0, 1)], "parcial"),
                (3, 2, 8, "em_execucao", "Luz da injeção acesa", [("Diagnóstico eletrônico", 1, 150)], [(4, 4)], None),
                (2, None, 3, "aguardando_avaliacao", "Vazamento de óleo no motor", [], [], None),
                (1, 0, 1, "aguardando_aprovacao", "Barulho na suspensão dianteira",
                 [("Troca de amortecedores", 2, 200, "urgente"), ("Alinhamento e balanceamento", 1, 120, "recomendado")],
                 [(5, 2)], None),
                (0, None, -1, "agendado", "Revisão de 70 mil km agendada pelo cliente", [], [], None),
                (4, 1, 2, "pronto_retirada", "Bateria descarregando", [("Teste e troca de bateria", 0.5, 60)], [(7, 1)], "total"),
            ]
            os_por_status = {}
            for vi, mi, dias, status, problema, servs, itens, pag in cenarios:
                entrada = datetime.now() - timedelta(days=max(dias, 0))
                cur.execute("SELECT cliente_id, quilometragem FROM veiculos WHERE id = %s", (veiculos[vi],))
                vei = cur.fetchone()
                aprovado = status not in ("aguardando_avaliacao", "aguardando_aprovacao")
                os_id = ins(
                    "INSERT INTO ordens_servico (cliente_id, veiculo_id, mecanico_id, status, km_entrada, data_entrada, "
                    "previsao_entrega, problema_relatado, diagnostico, orcamento_status, data_conclusao, data_entrega, "
                    "criado_por, demo) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1)",
                    (vei["cliente_id"], veiculos[vi], mecanicos[mi] if mi is not None else None, status,
                     vei["quilometragem"], entrada, (entrada + timedelta(days=3)).date(), problema,
                     None if status == "aguardando_avaliacao" else f"Avaliação confirmou: {problema.lower()}.",
                     "aprovado" if aprovado else ("pendente" if status == "aguardando_aprovacao" else "nao_gerado"),
                     entrada + timedelta(days=2) if status in ("entregue", "aguardando_pagamento", "pronto_retirada") else None,
                     entrada + timedelta(days=3) if status == "entregue" else None, admin.id))
                cur.execute("UPDATE ordens_servico SET numero = %s WHERE id = %s", (numero_os(os_id), os_id))
                os_por_status[status] = os_id
                if status == "agendado":
                    cur.execute("UPDATE ordens_servico SET km_entrada = 0, data_entrada = %s, agendado_para = %s, "
                                "previsao_entrega = NULL WHERE id = %s",
                                (datetime.now(), datetime.combine(hoje + timedelta(days=1), datetime.min.time())
                                 .replace(hour=14), os_id))
                for serv in servs:
                    desc, horas, valor = serv[:3]
                    cur.execute("INSERT INTO os_servicos (os_id, tipo, descricao, mecanico_id, horas, valor, executado, "
                                "prioridade) VALUES (%s,'mao_obra',%s,%s,%s,%s,%s,%s)",
                                (os_id, desc, mecanicos[mi] if mi is not None else None, horas, valor,
                                 status in ("entregue", "aguardando_pagamento", "pronto_retirada"),
                                 serv[3] if len(serv) > 3 else "recomendado"))
                for pi, qtd in itens:
                    cur.execute("SELECT preco_venda, custo FROM pecas WHERE id = %s", (pecas[pi],))
                    pc = cur.fetchone()
                    item = ins("INSERT INTO os_pecas (os_id, peca_id, quantidade, preco_unitario, custo_unitario, total, "
                               "prioridade) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                               (os_id, pecas[pi], qtd, pc["preco_venda"], pc["custo"], pc["preco_venda"] * qtd,
                                "urgente" if status == "aguardando_aprovacao" else "recomendado"))
                    estoque.movimentar(cur, pecas[pi], "saida", qtd, admin.id, f"Utilizada na {numero_os(os_id)}",
                                       os_id=os_id, os_peca_id=item)
                totais = recalcular_totais(cur, os_id)
                if aprovado or status == "aguardando_aprovacao":
                    cur.execute(
                        "INSERT INTO orcamentos (os_id, versao, valor_mao_obra, valor_pecas, valor_outros, desconto, "
                        "valor_total, itens_json, status, decidido_em) VALUES (%s,1,%s,%s,0,0,%s,%s,%s,%s)",
                        (os_id, totais["valor_mao_obra"], totais["valor_pecas"], totais["valor_total"],
                         json.dumps(itens_atuais(cur, os_id), default=str, ensure_ascii=False),
                         "aprovado" if aprovado else "pendente", entrada.date() if aprovado else None))
                if pag:
                    valor = totais["valor_total"] if pag == "total" else (Decimal(totais["valor_total"]) / 2).quantize(Decimal("0.01"))
                    cur.execute("INSERT INTO pagamentos (os_id, valor, forma, data_pagamento, usuario_id) VALUES (%s,%s,%s,%s,%s)",
                                (os_id, valor, "PIX" if dias % 2 else "Cartão de crédito",
                                 (entrada + timedelta(days=2)).date(), admin.id))
                    recalcular_totais(cur, os_id)
                historico(cur, os_id, admin, "criacao", "OS de demonstração criada automaticamente.", None, status)
            aprovacao = os_por_status["aguardando_aprovacao"]
            for ordem_item, (item, condicao, obs) in enumerate([
                ("Amortecedores dianteiros", "urgente", "Vazando óleo, perda de estabilidade em curvas."),
                ("Alinhamento", "atencao", "Pneus dianteiros com desgaste irregular."),
                ("Pastilhas de freio", "ok", "Cerca de 60% de vida útil."),
                ("Nível de óleo", "ok", None),
                ("Bateria", "ok", "Teste de carga aprovado."),
            ]):
                cur.execute("INSERT INTO os_inspecao (os_id, item, condicao, observacao, ordem, usuario_id, usuario_nome) "
                            "VALUES (%s,%s,%s,%s,%s,NULL,%s)",
                            (aprovacao, item, condicao, obs, ordem_item, "[DEMO] Carlos Pereira"))
            for autor, texto, lida in [
                ("oficina", "Olá! O orçamento do seu Onix está pronto. Os amortecedores precisam de troca urgente.", 1),
                ("cliente", "Obrigado! Consigo retirar o carro amanhã à tarde?", 0),
            ]:
                cur.execute("INSERT INTO os_mensagens (os_id, autor, usuario_nome, texto, lida) VALUES (%s,%s,%s,%s,%s)",
                            (aprovacao, autor, "[DEMO] Carlos Pereira" if autor == "oficina" else "[DEMO] Ricardo Almeida",
                             texto, lida))
            cur.execute("SELECT id FROM usuarios WHERE email = %s", (DEMO_CLIENTE,))
            existente = cur.fetchone()
            if existente:
                cliente_uid = existente["id"]
                cur.execute("UPDATE usuarios SET perfil = 'cliente', ativo = 1, senha_hash = %s WHERE id = %s",
                            (hash_senha(DEMO_SENHA), cliente_uid))
            else:
                cliente_uid = ins("INSERT INTO usuarios (nome, email, senha_hash, perfil) VALUES (%s,%s,%s,'cliente')",
                                  ("[DEMO] Ricardo Almeida", DEMO_CLIENTE, hash_senha(DEMO_SENHA)))
            cur.execute("UPDATE clientes SET usuario_id = %s WHERE id = %s", (cliente_uid, clientes[1]))
            cur.execute("INSERT INTO pedidos_reposicao (peca_id, fornecedor_id, quantidade, observacao, solicitado_por) "
                        "VALUES (%s,%s,%s,%s,%s)", (pecas[6], fornecedores[0], 4, "[DEMO] Estoque abaixo do mínimo", admin.id))
            for i, (desc, cat, valor) in enumerate([("Aluguel do galpão", "Aluguel", 3500), ("Energia elétrica", "Contas", 640),
                                                    ("Ferramentas", "Equipamentos", 890)]):
                for mes in range(0, 4):
                    cur.execute("INSERT INTO despesas (descricao, categoria, valor, data, usuario_id, demo) "
                                "VALUES (%s,%s,%s,%s,%s,1)",
                                (f"[DEMO] {desc}", cat, valor, (hoje.replace(day=5) - timedelta(days=30 * mes)), admin.id))
            auditar(cur, admin, "demo_carregada", "sistema", None, "Dados de demonstração carregados.", ip_de(request))
    except IntegrityError as exc:
        raise HTTPException(409, f"Não foi possível carregar os dados de demonstração: {exc.msg}")
    return {"message": f"Dados de demonstração carregados. Mecânicos de teste: carlos.demo@idealoficina.com, "
                       f"joao.demo@idealoficina.com e paula.demo@idealoficina.com. Cliente de teste no portal: "
                       f"{DEMO_CLIENTE}. Senha de todos: {DEMO_SENHA}."}


@router.delete("/demo")
def remover_demo(request: Request, admin: Usuario = Depends(somente_admin)):
    try:
        with db.transaction() as cur:
            cur.execute("SELECT op.id, op.peca_id, op.quantidade, op.os_id FROM os_pecas op "
                        "JOIN ordens_servico o ON o.id = op.os_id JOIN pecas p ON p.id = op.peca_id "
                        "WHERE o.demo = 1 AND p.demo = 0 AND op.baixa_estoque = 1")
            for item in cur.fetchall():
                estoque.movimentar(cur, item["peca_id"], "estorno", item["quantidade"], admin.id,
                                   "Remoção dos dados de demonstração", os_peca_id=item["id"])
            cur.execute("SELECT usuario_id FROM mecanicos WHERE demo = 1 AND usuario_id IS NOT NULL")
            usuarios = [r["usuario_id"] for r in cur.fetchall()]
            cur.execute("SELECT usuario_id FROM clientes WHERE demo = 1 AND usuario_id IS NOT NULL")
            usuarios_clientes = [r["usuario_id"] for r in cur.fetchall()]
            cur.execute("DELETE FROM os_pecas WHERE os_id IN (SELECT id FROM ordens_servico WHERE demo = 1)")
            cur.execute("DELETE FROM ordens_servico WHERE demo = 1")
            cur.execute("DELETE FROM pecas WHERE demo = 1")
            cur.execute("DELETE FROM veiculos WHERE demo = 1")
            cur.execute("DELETE FROM clientes WHERE demo = 1")
            cur.execute("DELETE FROM mecanicos WHERE demo = 1")
            cur.execute("DELETE FROM despesas WHERE demo = 1")
            cur.execute("DELETE FROM servicos_catalogo WHERE demo = 1")
            cur.execute("DELETE FROM fornecedores WHERE demo = 1")
            for uid in usuarios:
                cur.execute("DELETE FROM usuarios WHERE id = %s AND perfil = 'mecanico'", (uid,))
            for uid in usuarios_clientes:
                cur.execute("DELETE FROM usuarios WHERE id = %s AND perfil = 'cliente'", (uid,))
            auditar(cur, admin, "demo_removida", "sistema", None, "Dados de demonstração removidos.", ip_de(request))
    except IntegrityError:
        raise HTTPException(409, "Existem registros reais vinculados aos dados de demonstração (por exemplo, uma OS "
                                 "real em um veículo de demonstração). Remova esses vínculos antes.")
    return {"message": "Dados de demonstração removidos."}
