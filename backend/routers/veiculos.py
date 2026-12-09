from fastapi import APIRouter, Depends, HTTPException, Query, Request
from mysql.connector import IntegrityError

from backend import db
from backend.models import VeiculoIn
from backend.security import Usuario, auditar, com_permissao, equipe, ip_de, somente_admin

router = APIRouter(prefix="/api/veiculos", tags=["Veículos"])


@router.get("")
def listar(q: str = Query("", max_length=80), cliente_id: int = 0, page: int = 1, page_size: int = 15,
           _: Usuario = Depends(equipe)):
    where, params = ["1=1"], []
    if cliente_id:
        where.append("v.cliente_id = %s")
        params.append(cliente_id)
    if q.strip():
        termo = f"%{q.strip()}%"
        placa = f"%{q.strip().upper().replace('-', '')}%"
        where.append("(v.placa LIKE %s OR v.modelo LIKE %s OR v.marca LIKE %s OR c.nome LIKE %s)")
        params += [placa, termo, termo, termo]
    return db.paginate(
        "v.id, v.placa, v.marca, v.modelo, v.ano_fabricacao, v.ano_modelo, v.cor, v.quilometragem, v.combustivel, "
        "v.ativo, v.demo, v.criado_em, v.cliente_id, c.nome AS cliente_nome, "
        "(SELECT COUNT(*) FROM ordens_servico o WHERE o.veiculo_id = v.id) AS qtd_ordens "
        f"||| FROM veiculos v JOIN clientes c ON c.id = v.cliente_id WHERE {' AND '.join(where)}",
        params, "v.placa", page, page_size,
    )


@router.get("/opcoes")
def opcoes(q: str = Query("", max_length=80), _: Usuario = Depends(equipe)):
    termo = f"%{q.strip()}%"
    placa = f"%{q.strip().upper().replace('-', '')}%"
    return db.fetch_all(
        "SELECT v.id, v.placa, v.marca, v.modelo, v.quilometragem, v.cliente_id, c.nome AS cliente_nome "
        "FROM veiculos v JOIN clientes c ON c.id = v.cliente_id "
        "WHERE v.ativo = 1 AND c.ativo = 1 AND (v.placa LIKE %s OR v.modelo LIKE %s OR c.nome LIKE %s) "
        "ORDER BY v.placa LIMIT 30", (placa, termo, termo),
    )


@router.get("/{vid}")
def detalhe(vid: int, _: Usuario = Depends(equipe)):
    veiculo = db.fetch_one(
        "SELECT v.*, c.nome AS cliente_nome, c.telefone AS cliente_telefone FROM veiculos v "
        "JOIN clientes c ON c.id = v.cliente_id WHERE v.id = %s", (vid,),
    )
    if not veiculo:
        raise HTTPException(404, "Veículo não encontrado.")
    ordens = db.fetch_all(
        "SELECT o.id, o.numero, o.status, o.data_entrada, o.data_conclusao, o.km_entrada, o.problema_relatado, "
        "o.diagnostico, o.valor_total, o.valor_pago, m.nome AS mecanico_nome FROM ordens_servico o "
        "LEFT JOIN mecanicos m ON m.id = o.mecanico_id WHERE o.veiculo_id = %s ORDER BY o.data_entrada DESC", (vid,),
    )
    servicos = db.fetch_all(
        "SELECT s.descricao, s.tipo, s.horas, s.valor, s.executado, o.numero, o.id AS os_id, o.data_entrada "
        "FROM os_servicos s JOIN ordens_servico o ON o.id = s.os_id WHERE o.veiculo_id = %s "
        "ORDER BY o.data_entrada DESC", (vid,),
    )
    pecas = db.fetch_all(
        "SELECT p.nome, p.sku, op.quantidade, op.preco_unitario, op.total, o.numero, o.id AS os_id, o.data_entrada "
        "FROM os_pecas op JOIN pecas p ON p.id = op.peca_id JOIN ordens_servico o ON o.id = op.os_id "
        "WHERE o.veiculo_id = %s ORDER BY o.data_entrada DESC", (vid,),
    )
    total = sum(o["valor_total"] for o in ordens if o["status"] != "cancelado")
    return {"veiculo": veiculo, "ordens": ordens, "servicos": servicos, "pecas": pecas, "total_gasto": total}


def _verificar_cliente(cur, cliente_id):
    cur.execute("SELECT id, ativo FROM clientes WHERE id = %s", (cliente_id,))
    cli = cur.fetchone()
    if not cli:
        raise HTTPException(404, "Cliente proprietário não encontrado.")
    if not cli["ativo"]:
        raise HTTPException(409, "O cliente selecionado está inativo.")


@router.post("", status_code=201)
def criar(dados: VeiculoIn, request: Request, admin: Usuario = Depends(com_permissao("os_editar"))):
    try:
        with db.transaction() as cur:
            _verificar_cliente(cur, dados.cliente_id)
            cur.execute(
                "INSERT INTO veiculos (cliente_id, placa, marca, modelo, ano_fabricacao, ano_modelo, cor, quilometragem, "
                "combustivel, chassi, observacoes) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (dados.cliente_id, dados.placa, dados.marca, dados.modelo, dados.ano_fabricacao, dados.ano_modelo,
                 dados.cor, dados.quilometragem, dados.combustivel, dados.chassi, dados.observacoes),
            )
            vid = cur.lastrowid
            auditar(cur, admin, "veiculo_criado", "veiculo", vid,
                    f"Veículo {dados.placa} ({dados.marca} {dados.modelo}) cadastrado.", ip_de(request))
    except IntegrityError:
        raise HTTPException(409, f"Já existe um veículo cadastrado com a placa {dados.placa}.")
    return {"id": vid, "message": "Veículo cadastrado com sucesso."}


@router.put("/{vid}")
def atualizar(vid: int, dados: VeiculoIn, request: Request, admin: Usuario = Depends(com_permissao("os_editar"))):
    try:
        with db.transaction() as cur:
            cur.execute("SELECT id FROM veiculos WHERE id = %s FOR UPDATE", (vid,))
            if not cur.fetchone():
                raise HTTPException(404, "Veículo não encontrado.")
            _verificar_cliente(cur, dados.cliente_id)
            cur.execute(
                "UPDATE veiculos SET cliente_id=%s, placa=%s, marca=%s, modelo=%s, ano_fabricacao=%s, ano_modelo=%s, "
                "cor=%s, quilometragem=%s, combustivel=%s, chassi=%s, observacoes=%s WHERE id=%s",
                (dados.cliente_id, dados.placa, dados.marca, dados.modelo, dados.ano_fabricacao, dados.ano_modelo,
                 dados.cor, dados.quilometragem, dados.combustivel, dados.chassi, dados.observacoes, vid),
            )
            auditar(cur, admin, "veiculo_alterado", "veiculo", vid, f"Veículo {dados.placa} atualizado.",
                    ip_de(request))
    except IntegrityError:
        raise HTTPException(409, f"Já existe um veículo cadastrado com a placa {dados.placa}.")
    return {"message": "Veículo atualizado com sucesso."}


@router.post("/{vid}/situacao")
def alterar_situacao(vid: int, ativo: bool, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("SELECT placa FROM veiculos WHERE id = %s", (vid,))
        v = cur.fetchone()
        if not v:
            raise HTTPException(404, "Veículo não encontrado.")
        cur.execute("UPDATE veiculos SET ativo = %s WHERE id = %s", (ativo, vid))
        auditar(cur, admin, "veiculo_situacao", "veiculo", vid,
                f"Veículo {v['placa']} {'reativado' if ativo else 'inativado'}.", ip_de(request))
    return {"message": "Veículo reativado." if ativo else "Veículo inativado. O histórico foi preservado."}


@router.delete("/{vid}")
def excluir(vid: int, request: Request, admin: Usuario = Depends(somente_admin)):
    with db.transaction() as cur:
        cur.execute("SELECT placa FROM veiculos WHERE id = %s FOR UPDATE", (vid,))
        v = cur.fetchone()
        if not v:
            raise HTTPException(404, "Veículo não encontrado.")
        cur.execute("SELECT COUNT(*) AS n FROM ordens_servico WHERE veiculo_id = %s", (vid,))
        if cur.fetchone()["n"]:
            raise HTTPException(409, "O veículo possui ordens de serviço. Utilize Inativar para preservar o histórico.")
        cur.execute("DELETE FROM veiculos WHERE id = %s", (vid,))
        auditar(cur, admin, "veiculo_excluido", "veiculo", vid, f"Veículo {v['placa']} excluído.", ip_de(request))
    return {"message": "Veículo excluído com sucesso."}
