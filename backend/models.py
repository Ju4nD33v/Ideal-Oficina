"""Validação dos dados recebidos pelos formulários do site."""
import re
from datetime import date
from decimal import Decimal
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

ESPECIALIDADES = [
    "Mecânica geral",
    "Elétrica automotiva",
    "Suspensão",
    "Freios",
    "Motor",
    "Câmbio",
    "Injeção eletrônica",
    "Diagnóstico eletrônico",
    "Ar-condicionado",
    "Funilaria e pintura",
]

COMBUSTIVEIS = ["Gasolina", "Etanol", "Flex", "Diesel", "GNV", "Híbrido", "Elétrico"]

PLACA_RE = re.compile(r"^[A-Z]{3}[0-9][A-Z0-9][0-9]{2}$")


def _limpo(v):
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


class Base(BaseModel):
    model_config = {"str_strip_whitespace": True}


# ------------------------------------------------------------------ auth
class LoginIn(Base):
    email: EmailStr
    senha: str = Field(min_length=1, max_length=128)


class SetupIn(Base):
    nome: str = Field(min_length=3, max_length=120)
    email: EmailStr
    senha: str = Field(min_length=8, max_length=128)


class EsqueciSenhaIn(Base):
    email: EmailStr


class RedefinirSenhaIn(Base):
    token: str = Field(min_length=10, max_length=200)
    senha: str = Field(min_length=8, max_length=128)


class TrocarSenhaIn(Base):
    senha_atual: str = Field(min_length=1, max_length=128)
    nova_senha: str = Field(min_length=8, max_length=128)


class UsuarioIn(Base):
    nome: str = Field(min_length=3, max_length=120)
    email: EmailStr
    perfil: str = Field(pattern="^(admin|mecanico)$")
    cargo: Optional[str] = Field(default=None, max_length=80)
    senha: Optional[str] = Field(default=None, max_length=128)
    ativo: bool = True


class ConviteIn(Base):
    nome: str = Field(min_length=3, max_length=120)
    email: EmailStr
    perfil: str = Field(pattern="^(admin|mecanico)$")
    cargo: Optional[str] = Field(default=None, max_length=80)
    especialidade: Optional[str] = Field(default=None, max_length=60)


class AcessoClienteIn(Base):
    email: EmailStr


class PermissoesIn(Base):
    permissoes: dict


# -------------------------------------------------------------- clientes
class ClienteIn(Base):
    nome: str = Field(min_length=3, max_length=120)
    telefone: str = Field(min_length=8, max_length=30)
    email: Optional[EmailStr] = None
    cpf_cnpj: Optional[str] = Field(default=None, max_length=20)
    endereco: Optional[str] = Field(default=None, max_length=255)
    observacoes: Optional[str] = Field(default=None, max_length=2000)

    _v = field_validator("email", "cpf_cnpj", "endereco", "observacoes", mode="before")(_limpo)

    @field_validator("telefone")
    @classmethod
    def telefone_valido(cls, v):
        digitos = re.sub(r"\D", "", v)
        if len(digitos) < 10 or len(digitos) > 13:
            raise ValueError("Informe um telefone válido com DDD.")
        return v

    @field_validator("cpf_cnpj")
    @classmethod
    def doc_valido(cls, v):
        if v is None:
            return v
        digitos = re.sub(r"\D", "", v)
        if len(digitos) not in (11, 14):
            raise ValueError("CPF deve ter 11 dígitos e CNPJ 14 dígitos.")
        return v


# -------------------------------------------------------------- veículos
class VeiculoIn(Base):
    cliente_id: int = Field(gt=0)
    placa: str = Field(min_length=7, max_length=8)
    marca: str = Field(min_length=2, max_length=60)
    modelo: str = Field(min_length=1, max_length=80)
    ano_fabricacao: Optional[int] = Field(default=None, ge=1900, le=2100)
    ano_modelo: Optional[int] = Field(default=None, ge=1900, le=2101)
    cor: Optional[str] = Field(default=None, max_length=40)
    quilometragem: int = Field(default=0, ge=0, le=5_000_000)
    combustivel: Optional[str] = Field(default=None, max_length=30)
    chassi: Optional[str] = Field(default=None, max_length=30)
    observacoes: Optional[str] = Field(default=None, max_length=2000)

    _v = field_validator("cor", "combustivel", "chassi", "observacoes", mode="before")(_limpo)

    @field_validator("placa")
    @classmethod
    def placa_valida(cls, v):
        placa = v.upper().replace("-", "").replace(" ", "")
        if not PLACA_RE.match(placa):
            raise ValueError("Placa inválida. Use o formato ABC1234 ou Mercosul ABC1D23.")
        return placa


# ------------------------------------------------------------- mecânicos
class MecanicoIn(Base):
    nome: str = Field(min_length=3, max_length=120)
    email: EmailStr
    telefone: Optional[str] = Field(default=None, max_length=30)
    especialidade: str = Field(min_length=2, max_length=60)
    data_contratacao: Optional[date] = None
    valor_hora: Decimal = Field(default=Decimal("0"), ge=0, le=100000)
    comissao_percentual: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    cargo: Optional[str] = Field(default=None, max_length=80)
    ativo: bool = True
    criar_acesso: bool = False
    senha: Optional[str] = Field(default=None, max_length=128)

    _v = field_validator("telefone", mode="before")(_limpo)


# ----------------------------------------------------------------- peças
class PecaIn(Base):
    sku: str = Field(min_length=1, max_length=40)
    nome: str = Field(min_length=2, max_length=120)
    descricao: Optional[str] = Field(default=None, max_length=255)
    categoria: Optional[str] = Field(default=None, max_length=60)
    fabricante: Optional[str] = Field(default=None, max_length=80)
    fornecedor: Optional[str] = Field(default=None, max_length=120)
    fornecedor_id: Optional[int] = None
    estoque_minimo: int = Field(default=0, ge=0, le=1_000_000)
    custo: Decimal = Field(default=Decimal("0"), ge=0, le=10_000_000)
    preco_venda: Decimal = Field(ge=0, le=10_000_000)
    localizacao: Optional[str] = Field(default=None, max_length=60)
    garantia: Optional[str] = Field(default=None, max_length=45)
    quantidade_inicial: int = Field(default=0, ge=0, le=1_000_000)

    _v = field_validator("descricao", "categoria", "fabricante", "fornecedor", "localizacao", "garantia",
                         mode="before")(_limpo)


class MovimentoIn(Base):
    tipo: str = Field(pattern="^(entrada|saida|ajuste)$")
    quantidade: int = Field(gt=0, le=1_000_000)
    custo_unitario: Optional[Decimal] = Field(default=None, ge=0)
    motivo: str = Field(min_length=3, max_length=255)


# ------------------------------------------------------------------- OS
class OrdemIn(Base):
    veiculo_id: int = Field(gt=0)
    km_entrada: int = Field(default=0, ge=0, le=5_000_000)
    agendado_para: Optional[datetime] = None
    previsao_entrega: Optional[date] = None
    problema_relatado: str = Field(min_length=3, max_length=5000)
    mecanico_id: Optional[int] = None
    especialidade_requerida: Optional[str] = Field(default=None, max_length=60)
    observacoes: Optional[str] = Field(default=None, max_length=5000)
    requer_aprovacao: bool = True

    _v = field_validator("especialidade_requerida", "observacoes", mode="before")(_limpo)


class OrdemUpdate(Base):
    previsao_entrega: Optional[date] = None
    km_entrada: Optional[int] = Field(default=None, ge=0, le=5_000_000)
    problema_relatado: Optional[str] = Field(default=None, min_length=3, max_length=5000)
    especialidade_requerida: Optional[str] = Field(default=None, max_length=60)
    observacoes: Optional[str] = Field(default=None, max_length=5000)
    requer_aprovacao: Optional[bool] = None


class DiagnosticoIn(Base):
    diagnostico: str = Field(min_length=3, max_length=10000)


class StatusIn(Base):
    status: str = Field(min_length=3, max_length=30)
    observacao: Optional[str] = Field(default=None, max_length=1000)


class AtribuirIn(Base):
    mecanico_id: Optional[int] = None


class ServicoIn(Base):
    tipo: str = Field(default="mao_obra", pattern="^(mao_obra|outro)$")
    descricao: str = Field(min_length=2, max_length=255)
    horas: Decimal = Field(default=Decimal("0"), ge=0, le=1000)
    valor: Decimal = Field(ge=0, le=10_000_000)
    mecanico_id: Optional[int] = None
    executado: bool = False
    prioridade: str = Field(default="recomendado", pattern="^(urgente|recomendado|opcional)$")
    catalogo_id: Optional[int] = None


class ServicoUpdate(Base):
    executado: Optional[bool] = None
    prioridade: Optional[str] = Field(default=None, pattern="^(urgente|recomendado|opcional)$")
    horas: Optional[Decimal] = Field(default=None, ge=0, le=1000)
    valor: Optional[Decimal] = Field(default=None, ge=0, le=10_000_000)
    descricao: Optional[str] = Field(default=None, min_length=2, max_length=255)


class OsPecaIn(Base):
    peca_id: int = Field(gt=0)
    quantidade: int = Field(gt=0, le=10_000)
    preco_unitario: Optional[Decimal] = Field(default=None, ge=0)
    prioridade: str = Field(default="recomendado", pattern="^(urgente|recomendado|opcional)$")


class ReceberIn(Base):
    km_entrada: int = Field(ge=0, le=5_000_000)
    observacao: Optional[str] = Field(default=None, max_length=255)


class InspecaoItemIn(Base):
    item: str = Field(min_length=2, max_length=120)
    condicao: str = Field(pattern="^(ok|atencao|urgente)$")
    observacao: Optional[str] = Field(default=None, max_length=255)


class InspecaoIn(Base):
    itens: List[InspecaoItemIn] = Field(max_length=60)


class MidiaIn(Base):
    tipo: str = Field(pattern="^(foto|video)$")
    mime: str = Field(pattern=r"^(image/(jpeg|png|webp)|video/(mp4|webm|quicktime))$")
    legenda: Optional[str] = Field(default=None, max_length=160)
    conteudo: str = Field(min_length=10, description="Arquivo em base64")


class MensagemIn(Base):
    texto: str = Field(min_length=1, max_length=2000)


class CatalogoIn(Base):
    nome: str = Field(min_length=2, max_length=120)
    categoria: Optional[str] = Field(default=None, max_length=60)
    descricao: Optional[str] = Field(default=None, max_length=255)
    preco: Decimal = Field(ge=0, le=10_000_000)
    horas_padrao: Decimal = Field(default=Decimal("0"), ge=0, le=1000)
    ativo: bool = True


class FornecedorIn(Base):
    nome: str = Field(min_length=2, max_length=120)
    cnpj: Optional[str] = Field(default=None, max_length=20)
    contato: Optional[str] = Field(default=None, max_length=120)
    telefone: Optional[str] = Field(default=None, max_length=30)
    email: Optional[EmailStr] = None
    observacoes: Optional[str] = Field(default=None, max_length=255)
    ativo: bool = True


class PedidoReposicaoIn(Base):
    peca_id: int = Field(gt=0)
    quantidade: int = Field(gt=0, le=100_000)
    fornecedor_id: Optional[int] = None
    observacao: Optional[str] = Field(default=None, max_length=255)


class ReceberPedidoIn(Base):
    custo_unitario: Optional[Decimal] = Field(default=None, ge=0)


class DescontoIn(Base):
    desconto: Decimal = Field(ge=0, le=10_000_000)
    motivo: Optional[str] = Field(default=None, max_length=255)


class CancelarIn(Base):
    motivo: str = Field(min_length=3, max_length=255)


class OrcamentoIn(Base):
    observacoes: Optional[str] = Field(default=None, max_length=2000)


class ItemDecisao(Base):
    tipo: str = Field(pattern="^(servico|peca)$")
    id: int


class DecisaoOrcamentoIn(Base):
    aprovado: bool
    data_decisao: Optional[date] = None
    observacoes: Optional[str] = Field(default=None, max_length=2000)
    # Itens aprovados (aprovação parcial). Vazio/ausente = todos os itens do orçamento.
    itens: Optional[List[ItemDecisao]] = None


# ------------------------------------------------------------ financeiro
class PagamentoIn(Base):
    valor: Decimal = Field(gt=0, le=10_000_000)
    forma: str = Field(min_length=2, max_length=60)
    data_pagamento: Optional[date] = None
    observacao: Optional[str] = Field(default=None, max_length=255)


class FormaPagamentoIn(Base):
    nome: str = Field(min_length=2, max_length=60)
    ativo: bool = True


class DespesaIn(Base):
    descricao: str = Field(min_length=2, max_length=160)
    categoria: str = Field(min_length=2, max_length=60)
    valor: Decimal = Field(gt=0, le=10_000_000)
    data: date


class ConfiguracoesIn(Base):
    oficina_nome: str = Field(min_length=2, max_length=120)
    oficina_cnpj: Optional[str] = Field(default="", max_length=20)
    oficina_telefone: Optional[str] = Field(default="", max_length=30)
    oficina_email: Optional[str] = Field(default="", max_length=160)
    oficina_endereco: Optional[str] = Field(default="", max_length=255)
    orcamento_validade_dias: int = Field(default=7, ge=1, le=90)
    oficina_unidade: Optional[str] = Field(default="", max_length=80)
    oficina_logo: Optional[str] = Field(default="", max_length=400_000)
    horario_funcionamento: Optional[str] = Field(default="", max_length=2000)
    mensagem_boas_vindas: Optional[str] = Field(default="", max_length=1000)
    meta_aprovacao: int = Field(default=75, ge=1, le=100)
    comissao_padrao: Decimal = Field(default=Decimal("0"), ge=0, le=100)

    @field_validator("oficina_logo")
    @classmethod
    def logo_valido(cls, v):
        if v and not re.match(r"^data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$", v):
            raise ValueError("Envie o logotipo em PNG, JPG ou WEBP.")
        return v or ""
