"""API somente leitura para os dados analíticos do schema compra_livre."""

from datetime import date
from decimal import Decimal
from typing import Any, Generic, Literal, TypeVar

import psycopg2.extras
import psycopg2
from fastapi import APIRouter, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.config import carregar_config_banco
from src.db import conexao
from src.eligibility import (
    sql_empresa_fonte_confiavel,
    sql_empresa_me_elegivel,
)
from src.transform.naturezas import NATUREZAS_DESPESA

app = FastAPI(
    title="Compra Aberta API",
    description="Dados analíticos de licitações públicas do Ceará.",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)


class Paginacao(BaseModel):
    limit: int
    offset: int


class Municipio(BaseModel):
    codigo_municipio: str
    nome: str
    uf: str
    codigo_ibge: str | None = None
    codigo_geonames: str | None = None


class MunicipiosResponse(Paginacao):
    data: list[Municipio]


class Licitacao(BaseModel):
    id: int
    codigo_municipio: str
    municipio: str
    numero_licitacao: str
    data_realizacao_licitacao: str | None = None
    valor_total_licitacao: str
    quantidade_empresas: int
    quantidade_itens: int
    atualizado_em: str
    naturezas_despesa: list[str]


class LicitacoesResponse(Paginacao):
    data: list[Licitacao]


class Dotacao(BaseModel):
    id: int
    codigo_municipio: str
    numero_licitacao: str
    data_realizacao_licitacao: str | None = None
    exercicio_orcamento: int
    codigo_orgao: str | None = None
    codigo_unidade_orcamentaria: str | None = None
    codigo_funcao: str | None = None
    codigo_subfuncao: str | None = None
    codigo_programa: str | None = None
    codigo_projeto_atividade: str | None = None
    numero_projeto_atividade: str | None = None
    numero_subprojeto_atividade: str | None = None
    codigo_elemento_despesa: str
    codigo_natureza: str | None = None
    nome_natureza: str | None = None
    tipo_fonte: str | None = None
    codigo_fonte: str | None = None
    valor_dotacao_doc: str | None = None
    data_referencia_doc: int


class DotacoesResponse(Paginacao):
    data: list[Dotacao]


class ItemLicitacao(BaseModel):
    id: int
    codigo_municipio: str
    numero_licitacao: str
    numero_sequencial_item_licitacao: int
    cnpj: str | None = None
    razao_social: str | None = None
    porte_empresa: str | None = None
    descricao_item_licitacao: str | None = None
    unidade: str | None = None
    quantidade: str | None = None
    valor_unitario: str | None = None
    valor_vencedor: str | None = None
    data_realizacao_licitacao: str | None = None


class ItensResponse(Paginacao):
    data: list[ItemLicitacao]


class Participacao(BaseModel):
    id: int
    codigo_municipio: str
    municipio: str
    numero_licitacao: str
    cnpj: str
    razao_social: str | None = None
    porte_empresa: str | None = None
    cnae_principal: str | None = None
    valor_total_vencido: str
    quantidade_itens_vencidos: int
    data_realizacao_licitacao: str | None = None


class ParticipacoesResponse(Paginacao):
    data: list[Participacao]


class Empresa(BaseModel):
    cnpj: str
    razao_social: str | None = None
    nome_fantasia: str | None = None
    situacao_cadastral: str | None = None
    cnae_principal: str | None = None
    porte_empresa: str | None = None
    uf_empresa: str | None = None
    municipio_empresa: str | None = None
    encontrado_opencnpj: bool | None = None
    consultado_em: str | None = None
    atualizado_em: str


class EmpresasResponse(Paginacao):
    data: list[Empresa]


class GastoPorNatureza(BaseModel):
    codigo_natureza: str
    nome_natureza: str
    valor_total_dotacao: str
    quantidade_dotacoes: int
    quantidade_licitacoes: int


class GastosPorNaturezaResponse(BaseModel):
    data: list[GastoPorNatureza]
    metrica: str
    observacao: str


class IndicadorMicroempresas(BaseModel):
    quantidade_microempresas: int
    quantidade_licitacoes: int
    quantidade_participacoes: int
    valor_total_vencido: str
    quantidade_itens_vencidos: int


class MicroempresasResponse(BaseModel):
    data: IndicadorMicroempresas
    porte_considerado: list[str]


class UniversoItens(BaseModel):
    quantidade_itens: int
    quantidade_licitacoes: int
    valor_total: str


class ItensPorClassificacao(BaseModel):
    classificacao: str
    quantidade_itens: int
    quantidade_licitacoes: int
    valor_total: str


class ComparativoClassificacaoResponse(BaseModel):
    universo: UniversoItens
    por_classificacao: list[ItensPorClassificacao]


class ParticipacaoMePorNatureza(BaseModel):
    codigo_natureza: str
    nome_natureza: str
    quantidade_licitacoes: int
    licitacoes_com_me: int
    percentual_licitacoes_com_me: float | None = None
    quantidade_participacoes: int
    participacoes_me: int
    percentual_participacoes_me: float | None = None
    valor_vencido: str
    valor_vencido_me: str
    percentual_valor_vencido_me: float | None = None
    itens_vencidos: int
    itens_vencidos_me: int
    percentual_itens_vencidos_me: float | None = None


class ParticipacaoMePorNaturezaResponse(BaseModel):
    data: list[ParticipacaoMePorNatureza]
    associacao: str
    observacao: str


class LicitacaoDetalhada(BaseModel):
    codigo_municipio: str
    municipio: str
    numero_licitacao: str
    ano_licitacao: int | None = None
    valor_total_licitacao: str
    codigo_natureza: str | None = None
    nome_natureza: str | None = None
    cnpj: str
    empresa: str | None = None
    porte_empresa: str | None = None
    endereco: str | None = None
    valor_total_vencido: str
    quantidade_itens_vencidos: int


class LicitacoesDetalhadasResponse(Paginacao):
    data: list[LicitacaoDetalhada]


class ParticipacaoMeLocal(BaseModel):
    codigo_municipio: str
    municipio_consultado: str
    numero_licitacao: str
    data_realizacao_licitacao: str | None = None
    cnpj: str
    empresa: str | None = None
    porte_empresa: str | None = None
    municipio_empresa: str | None = None
    uf_empresa: str | None = None
    endereco: str | None = None
    valor_total_vencido: str
    quantidade_itens_vencidos: int


class PagamentoMeLocal(BaseModel):
    codigo_municipio: str
    municipio_consultado: str
    codigo_natureza: str
    nome_natureza: str | None = None
    documento: str
    empresa: str | None = None
    categoria_porte: str
    porte_codigo: str | None = None
    municipio_empresa: str
    uf_empresa: str | None = None
    quantidade_pagamentos: int
    valor_pago: str


class ParticipacoesMeLocaisResumo(BaseModel):
    total_fornecedores: int
    fornecedores_me_locais: int
    percentual_fornecedores_me_locais: float | None = None
    total_pagamentos: int
    pagamentos_me_locais: int
    percentual_pagamentos_me_locais: float | None = None
    total_controle: str
    valor_pago_me_local: str
    percentual_valor_pago_me_local: float | None = None


class ParticipacoesMeLocaisResponse(Paginacao):
    coleta_id: int
    ano: int
    data: list[PagamentoMeLocal]
    resumo: ParticipacoesMeLocaisResumo


class ParticipacoesMeGeraisResumo(BaseModel):
    total_licitacoes: int
    licitacoes_com_me: int
    percentual_licitacoes_com_me: float | None = None
    total_participacoes: int
    participacoes_me: int
    percentual_participacoes_me: float | None = None
    valor_total_vencido: str
    valor_vencido_me: str
    percentual_valor_vencido_me: float | None = None
    itens_vencidos: int
    itens_vencidos_me: int
    percentual_itens_vencidos_me: float | None = None


class ParticipacoesMeGeraisResponse(Paginacao):
    data: list[ParticipacaoMeLocal]
    resumo: ParticipacoesMeGeraisResumo


def _serializar(valor: Any) -> Any:
    if isinstance(valor, (date,)):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return str(valor)
    return valor


def _linhas(sql: str, parametros: tuple[Any, ...]) -> list[dict[str, Any]]:
    config = carregar_config_banco()
    with conexao(config) as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
            cursor.execute(sql, parametros)
            return [
                {chave: _serializar(valor) for chave, valor in dict(linha).items()}
                for linha in cursor.fetchall()
            ]


def _validar_periodo(data_inicio: date | None, data_fim: date | None) -> None:
    if data_inicio and data_fim and data_inicio > data_fim:
        raise HTTPException(status_code=400, detail="data_inicio não pode ser posterior a data_fim")


def _filtros_data(
    alias: str, data_inicio: date | None, data_fim: date | None
) -> tuple[list[str], list[Any]]:
    filtros: list[str] = []
    valores: list[Any] = []
    if data_inicio:
        filtros.append(f"{alias}.data_realizacao_licitacao >= %s")
        valores.append(data_inicio)
    if data_fim:
        filtros.append(f"{alias}.data_realizacao_licitacao <= %s")
        valores.append(data_fim)
    return filtros, valores


def _porte_microempresa_sql(alias: str) -> str:
    config = carregar_config_banco()
    return sql_empresa_me_elegivel(
        alias,
        config.opencnpj_dias_validade_cache,
    )


def _validar_codigo_natureza(codigo_natureza: str | None) -> None:
    if codigo_natureza and not _linhas(
        """
        SELECT codigo_natureza
        FROM compra_livre.dim_natureza_despesa
        WHERE codigo_natureza = %s
        """,
        (codigo_natureza,),
    ):
        raise HTTPException(status_code=400, detail="codigo_natureza não cadastrado")


def _validar_municipio_estadual(codigo_municipio: str | None) -> None:
    if codigo_municipio and not _linhas(
        """
        SELECT codigo_municipio
        FROM compra_livre.dim_municipio
        WHERE codigo_municipio = %s AND uf = 'CE'
        """,
        (codigo_municipio,),
    ):
        raise HTTPException(
            status_code=400,
            detail="codigo_municipio não cadastrado no Ceará",
        )


def _validar_natureza_estadual(codigo_natureza: str | None) -> None:
    if codigo_natureza is None:
        return
    if codigo_natureza not in NATUREZAS_DESPESA:
        raise HTTPException(
            status_code=400,
            detail="codigo_natureza não está entre as naturezas apuradas",
        )
    _validar_codigo_natureza(codigo_natureza)


@app.get("/health", tags=["sistema"])
def health() -> dict[str, str]:
    try:
        _linhas("SELECT 1 AS ok", ())
    except psycopg2.Error as erro:
        raise HTTPException(status_code=503, detail="Banco de dados indisponível") from erro
    return {"status": "ok"}


@app.get("/municipios", response_model=MunicipiosResponse, tags=["dimensões"])
def municipios(
    uf: str | None = Query(default=None, min_length=2, max_length=2),
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    filtro = "WHERE uf = %s" if uf else ""
    parametros: tuple[Any, ...] = (uf.upper(), limit, offset) if uf else (limit, offset)
    rows = _linhas(
        f"""
        SELECT codigo_municipio, nome, uf, codigo_ibge, codigo_geonames
        FROM compra_livre.dim_municipio
        {filtro}
        ORDER BY nome
        LIMIT %s OFFSET %s
        """,
        parametros,
    )
    return {"data": rows, "limit": limit, "offset": offset}


@app.get("/licitacoes", response_model=LicitacoesResponse, tags=["licitações"])
def licitacoes(
    codigo_municipio: str | None = Query(default=None, max_length=20),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    data_inicio: date | None = None,
    data_fim: date | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    _validar_periodo(data_inicio, data_fim)
    filtros: list[str] = []
    valores: list[Any] = []
    if codigo_municipio:
        filtros.append("f.codigo_municipio = %s")
        valores.append(codigo_municipio)
    if codigo_natureza:
        _validar_codigo_natureza(codigo_natureza)
        filtros.append(
            """
            EXISTS (
                SELECT 1
                FROM compra_livre.fato_dotacao_licitacao fd
                WHERE fd.codigo_municipio = f.codigo_municipio
                  AND fd.numero_licitacao = f.numero_licitacao
                  AND fd.codigo_natureza = %s
            )
            """
        )
        valores.append(codigo_natureza)
    if data_inicio:
        filtros.append("f.data_realizacao_licitacao >= %s")
        valores.append(data_inicio)
    if data_fim:
        filtros.append("f.data_realizacao_licitacao <= %s")
        valores.append(data_fim)
    where = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    valores.extend([limit, offset])
    rows = _linhas(
        f"""
        SELECT f.id, f.codigo_municipio, m.nome AS municipio,
               f.numero_licitacao, f.data_realizacao_licitacao,
               f.valor_total_licitacao, f.quantidade_empresas,
               f.quantidade_itens, f.atualizado_em,
               COALESCE((
                   SELECT json_agg(DISTINCT nd.nome_natureza ORDER BY nd.nome_natureza)
                   FROM compra_livre.fato_dotacao_licitacao d
                   JOIN compra_livre.dim_natureza_despesa nd
                     ON nd.codigo_natureza = d.codigo_natureza
                   WHERE d.codigo_municipio = f.codigo_municipio
                     AND d.numero_licitacao = f.numero_licitacao
               ), '[]'::json) AS naturezas_despesa
        FROM compra_livre.fato_licitacao f
        JOIN compra_livre.dim_municipio m
          ON m.codigo_municipio = f.codigo_municipio
        {where}
        ORDER BY f.data_realizacao_licitacao DESC NULLS LAST, f.id DESC
        LIMIT %s OFFSET %s
        """,
        tuple(valores),
    )
    return {"data": rows, "limit": limit, "offset": offset}


@app.get(
    "/licitacoes/{codigo_municipio}/{numero_licitacao:path}/dotacoes",    response_model=DotacoesResponse,
    tags=["licitações"],
)
def dotacoes_licitacao(
    codigo_municipio: str,
    numero_licitacao: str,
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    rows = _linhas(
        """
        SELECT d.id, d.codigo_municipio, d.numero_licitacao,
               d.data_realizacao_licitacao, d.exercicio_orcamento,
               d.codigo_orgao, d.codigo_unidade_orcamentaria,
               d.codigo_funcao, d.codigo_subfuncao, d.codigo_programa,
               d.codigo_projeto_atividade, d.numero_projeto_atividade,
               d.numero_subprojeto_atividade, d.codigo_elemento_despesa,
               d.codigo_natureza, nd.nome_natureza, d.tipo_fonte,
               d.codigo_fonte, d.valor_dotacao_doc, d.data_referencia_doc
        FROM compra_livre.fato_dotacao_licitacao d
        LEFT JOIN compra_livre.dim_natureza_despesa nd
          ON nd.codigo_natureza = d.codigo_natureza
        WHERE d.codigo_municipio = %s
          AND d.numero_licitacao = %s
        ORDER BY d.data_referencia_doc, d.id
        LIMIT %s OFFSET %s
        """,
        (codigo_municipio, numero_licitacao, limit, offset),
    )
    return {"data": rows, "limit": limit, "offset": offset}


@app.get(
    "/licitacoes/{codigo_municipio}/{numero_licitacao:path}/itens",    response_model=ItensResponse,
    tags=["licitações"],
)
def itens_licitacao(
    codigo_municipio: str,
    numero_licitacao: str,
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    rows = _linhas(
        f"""
        SELECT i.id, i.codigo_municipio, i.numero_licitacao,
               i.numero_sequencial_item_licitacao, i.cnpj,
               e.razao_social, e.porte_empresa,
               i.descricao_item_licitacao, i.unidade, i.quantidade,
               i.valor_unitario, i.valor_vencedor,
               i.data_realizacao_licitacao
        FROM compra_livre.fato_item_licitacao i
        LEFT JOIN compra_livre.dim_empresa e ON e.cnpj = i.cnpj
        WHERE i.codigo_municipio = %s
          AND i.numero_licitacao = %s
          AND {_porte_microempresa_sql("e")}
        ORDER BY i.numero_sequencial_item_licitacao, i.id
        LIMIT %s OFFSET %s
        """,
        (codigo_municipio, numero_licitacao, limit, offset),
    )
    return {"data": rows, "limit": limit, "offset": offset}


@app.get("/participacoes", response_model=ParticipacoesResponse, tags=["empresas"])
def participacoes(
    codigo_municipio: str | None = Query(default=None, max_length=20),
    porte_empresa: str | None = Query(default=None, max_length=100),
    cnpj: str | None = Query(default=None, max_length=14),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    filtros: list[str] = []
    valores: list[Any] = []
    filtros.append(_porte_microempresa_sql("e"))
    if codigo_municipio:
        filtros.append("p.codigo_municipio = %s")
        valores.append(codigo_municipio)
    if porte_empresa:
        filtros.append("e.porte_empresa = %s")
        valores.append(porte_empresa)
    if cnpj:
        documento = "".join(ch for ch in cnpj if ch.isdigit())
        if len(documento) not in (11, 14):
            raise HTTPException(status_code=400, detail="cnpj deve conter 11 ou 14 dígitos")
        filtros.append("p.cnpj = %s")
        valores.append(documento)
    where = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    valores.extend([limit, offset])
    rows = _linhas(
        f"""
        SELECT p.id, p.codigo_municipio, m.nome AS municipio,
               p.numero_licitacao, p.cnpj, e.razao_social,
               e.porte_empresa, e.cnae_principal,
               p.valor_total_vencido, p.quantidade_itens_vencidos,
               p.data_realizacao_licitacao
        FROM compra_livre.fato_participacao_empresa p
        JOIN compra_livre.dim_municipio m
          ON m.codigo_municipio = p.codigo_municipio
        JOIN compra_livre.dim_empresa e ON e.cnpj = p.cnpj
        {where}
        ORDER BY p.data_realizacao_licitacao DESC NULLS LAST, p.id DESC
        LIMIT %s OFFSET %s
        """,
        tuple(valores),
    )
    return {"data": rows, "limit": limit, "offset": offset}


@app.get("/empresas", response_model=EmpresasResponse, tags=["empresas"])
def empresas(
    porte_empresa: str | None = Query(default=None, max_length=100),
    cnae_principal: str | None = Query(default=None, max_length=20),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    filtros: list[str] = [_porte_microempresa_sql("e")]
    valores: list[Any] = []
    if porte_empresa:
        filtros.append("porte_empresa = %s")
        valores.append(porte_empresa)
    if cnae_principal:
        filtros.append("cnae_principal = %s")
        valores.append(cnae_principal)
    where = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    valores.extend([limit, offset])
    rows = _linhas(
        f"""
        SELECT cnpj, razao_social, nome_fantasia, situacao_cadastral,
               cnae_principal, porte_empresa, uf_empresa,
               municipio_empresa, encontrado_opencnpj,
               consultado_em, atualizado_em
        FROM compra_livre.dim_empresa e
        {where}
        ORDER BY razao_social NULLS LAST, cnpj
        LIMIT %s OFFSET %s
        """,
        tuple(valores),
    )
    return {"data": rows, "limit": limit, "offset": offset}


@app.get(
    "/analytics/licitacoes-detalhadas",
    response_model=LicitacoesDetalhadasResponse,
    tags=["indicadores"],
)
def licitacoes_detalhadas(
    codigo_municipio: str | None = Query(default=None, max_length=20),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    ano: int | None = Query(default=None, ge=2000, le=2100),
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Retorna licitação, natureza e empresa vencedora na mesma linha."""
    _validar_codigo_natureza(codigo_natureza)
    filtros: list[str] = []
    valores: list[Any] = []
    if codigo_municipio:
        filtros.append("f.codigo_municipio = %s")
        valores.append(codigo_municipio)
    if codigo_natureza:
        filtros.append("n.codigo_natureza = %s")
        valores.append(codigo_natureza)
    if ano:
        filtros.append("EXTRACT(YEAR FROM f.data_realizacao_licitacao) = %s")
        valores.append(ano)
    where = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    valores.extend([limit, offset])
    rows = _linhas(
        f"""
        WITH naturezas AS (
            SELECT codigo_municipio, numero_licitacao,
                   d.codigo_natureza, MAX(n.nome_natureza) AS nome_natureza
            FROM compra_livre.fato_dotacao_licitacao d
            LEFT JOIN compra_livre.dim_natureza_despesa n
              ON n.codigo_natureza = d.codigo_natureza
            GROUP BY d.codigo_municipio, d.numero_licitacao, d.codigo_natureza
        ),
        participacoes AS (
            SELECT p.codigo_municipio, p.numero_licitacao, p.cnpj,
                   p.valor_total_vencido, p.quantidade_itens_vencidos,
                   e.razao_social, e.porte_empresa,
                   e.municipio_empresa, e.uf_empresa
            FROM compra_livre.fato_participacao_empresa p
            JOIN compra_livre.dim_empresa e ON e.cnpj = p.cnpj
            WHERE {_porte_microempresa_sql("e")}
        )
        SELECT f.codigo_municipio, m.nome AS municipio,
               f.numero_licitacao,
               EXTRACT(YEAR FROM f.data_realizacao_licitacao)::INTEGER
                   AS ano_licitacao,
               f.valor_total_licitacao,
               n.codigo_natureza, n.nome_natureza,
               p.cnpj, p.razao_social AS empresa, p.porte_empresa,
               COALESCE(sl.endereco_negociante, NULL) AS endereco,
               p.valor_total_vencido, p.quantidade_itens_vencidos
        FROM compra_livre.fato_licitacao f
        JOIN compra_livre.dim_municipio m
          ON m.codigo_municipio = f.codigo_municipio
        JOIN naturezas n
          ON n.codigo_municipio = f.codigo_municipio
         AND n.numero_licitacao = f.numero_licitacao
        JOIN participacoes p
          ON p.codigo_municipio = f.codigo_municipio
         AND p.numero_licitacao = f.numero_licitacao
        LEFT JOIN LATERAL (
            SELECT s.endereco_negociante
            FROM compra_livre.stg_licitante s
            WHERE s.codigo_municipio = p.codigo_municipio
              AND s.numero_licitacao = p.numero_licitacao
              AND s.numero_documento_negociante = p.cnpj
            ORDER BY s.id DESC
            LIMIT 1
        ) sl ON TRUE
        {where}
        ORDER BY f.data_realizacao_licitacao DESC NULLS LAST,
                 f.codigo_municipio, f.numero_licitacao, n.codigo_natureza
        LIMIT %s OFFSET %s
        """,
        tuple(valores),
    )
    return {"data": rows, "limit": limit, "offset": offset}


@app.get(
    "/analytics/participacoes-me-locais",
    response_model=ParticipacoesMeLocaisResponse,
    tags=["indicadores"],
)
def participacoes_me_locais(
    codigo_municipio: str = Query(..., min_length=1, max_length=20),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    ano: int = Query(..., ge=2000, le=2100),
    coleta_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Pagamentos a fornecedores ME cujo município cadastral é o consultado."""
    _validar_codigo_natureza(codigo_natureza)
    coleta = _coleta_pagamentos(codigo_municipio, ano, coleta_id)
    filtro_natureza_categoria = " AND elemento_despesa = %s" if codigo_natureza else ""
    filtro_natureza_fornecedor = " AND f.elemento_despesa = %s" if codigo_natureza else ""
    valores_resumo: list[Any] = [coleta["coleta_id"]]
    valores_resumo_fornecedores: list[Any] = [coleta["coleta_id"]]
    valores_resumo_local: list[Any] = [coleta["coleta_id"], codigo_municipio]
    if codigo_natureza:
        valores_resumo.append(codigo_natureza)
        valores_resumo_fornecedores.append(codigo_natureza)
        valores_resumo_local.append(codigo_natureza)
    rows = _linhas(
        f"""
        SELECT m.codigo_municipio, m.nome AS municipio_consultado,
               f.elemento_despesa AS codigo_natureza, n.nome_natureza,
               f.documento, COALESCE(f.nome_negociante, e.razao_social) AS empresa,
               f.categoria_porte, f.porte_codigo,
               e.municipio_empresa, e.uf_empresa,
               f.quantidade_pagamentos,
               ROUND(f.valor_pago, 2)::text AS valor_pago
        FROM compra_livre.resumo_pagamento_fornecedor f
        JOIN compra_livre.coleta_pagamentos c
          ON c.id = f.coleta_id
        JOIN compra_livre.dim_municipio m
          ON m.codigo_municipio = c.codigo_municipio
        JOIN compra_livre.dim_empresa e ON e.cnpj = f.documento
        LEFT JOIN compra_livre.dim_natureza_despesa n
          ON n.codigo_natureza = f.elemento_despesa
        WHERE f.coleta_id = %s
          AND c.codigo_municipio = %s
          AND f.categoria_porte = 'ME'
          AND f.documento ~ '^[0-9]{{14}}$'
          AND e.municipio_empresa IS NOT NULL
          AND LOWER(TRIM(e.municipio_empresa)) = LOWER(TRIM(m.nome))
          {filtro_natureza_fornecedor}
        ORDER BY f.valor_pago DESC, f.elemento_despesa, f.documento
        LIMIT %s OFFSET %s
        """,
        (*valores_resumo_local, limit, offset),
    )
    resumo_rows = _linhas(
        f"""
        WITH pagamentos AS (
            SELECT COALESCE(SUM(quantidade_pagamentos), 0) AS total_pagamentos,
                   COALESCE(SUM(valor_pago), 0) AS total_controle
            FROM compra_livre.resumo_pagamento_categoria
            WHERE coleta_id = %s{filtro_natureza_categoria}
        ),
        fornecedores AS (
            SELECT COUNT(DISTINCT documento) AS total_fornecedores
            FROM compra_livre.resumo_pagamento_fornecedor f
            WHERE coleta_id = %s{filtro_natureza_fornecedor}
        ),
        locais AS (
            SELECT COUNT(DISTINCT f.documento) AS fornecedores_me_locais,
                   COALESCE(SUM(f.quantidade_pagamentos), 0) AS pagamentos_me_locais,
                   COALESCE(SUM(f.valor_pago), 0) AS valor_pago_me_local
            FROM compra_livre.resumo_pagamento_fornecedor f
            JOIN compra_livre.coleta_pagamentos c
              ON c.id = f.coleta_id
            JOIN compra_livre.dim_municipio m
              ON m.codigo_municipio = c.codigo_municipio
            JOIN compra_livre.dim_empresa e ON e.cnpj = f.documento
            WHERE f.coleta_id = %s
              AND c.codigo_municipio = %s
              AND f.categoria_porte = 'ME'
              AND f.documento ~ '^[0-9]{{14}}$'
              AND e.municipio_empresa IS NOT NULL
              AND LOWER(TRIM(e.municipio_empresa)) = LOWER(TRIM(m.nome))
              {filtro_natureza_fornecedor}
        )
        SELECT fornecedores.total_fornecedores,
               locais.fornecedores_me_locais,
               pagamentos.total_pagamentos,
               locais.pagamentos_me_locais,
               ROUND(pagamentos.total_controle, 2)::text AS total_controle,
               ROUND(locais.valor_pago_me_local, 2)::text AS valor_pago_me_local
        FROM pagamentos CROSS JOIN fornecedores CROSS JOIN locais
        """,
        (
            *valores_resumo,
            *valores_resumo_fornecedores,
            *valores_resumo_local,
        ),
    )
    resumo = resumo_rows[0]
    for total, numerator, percentage in (
        ("total_fornecedores", "fornecedores_me_locais", "percentual_fornecedores_me_locais"),
        ("total_pagamentos", "pagamentos_me_locais", "percentual_pagamentos_me_locais"),
        ("total_controle", "valor_pago_me_local", "percentual_valor_pago_me_local"),
    ):
        total_value = float(resumo[total])
        resumo[percentage] = round(float(resumo[numerator]) / total_value * 100, 2) if total_value else None
    return {
        "coleta_id": coleta["coleta_id"],
        "ano": ano,
        "data": rows,
        "resumo": resumo,
        "limit": limit,
        "offset": offset,
    }


@app.get(
    "/analytics/participacoes-me-gerais",
    response_model=ParticipacoesMeGeraisResponse,
    tags=["indicadores"],
)
def participacoes_me_gerais(
    codigo_municipio: str = Query(..., min_length=1, max_length=20),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    ano: int | None = Query(default=None, ge=2000, le=2100),
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Retorna todas as ME vencedoras em licitações do município consultado."""
    _validar_codigo_natureza(codigo_natureza)
    filtros = ["p.codigo_municipio = %s", _porte_microempresa_sql("e")]
    valores: list[Any] = [codigo_municipio]
    resumo_filtros = ["p.codigo_municipio = %s"]
    resumo_valores: list[Any] = [codigo_municipio]
    if codigo_natureza:
        natureza_filtro = """
            EXISTS (
                SELECT 1
                FROM compra_livre.fato_dotacao_licitacao d
                WHERE d.codigo_municipio = p.codigo_municipio
                  AND d.numero_licitacao = p.numero_licitacao
                  AND d.codigo_natureza = %s
            )
        """
        filtros.append(natureza_filtro)
        valores.append(codigo_natureza)
        resumo_filtros.append(natureza_filtro)
        resumo_valores.append(codigo_natureza)
    if ano:
        ano_filtro = "EXTRACT(YEAR FROM p.data_realizacao_licitacao) = %s"
        filtros.append(ano_filtro)
        valores.append(ano)
        resumo_filtros.append(ano_filtro)
        resumo_valores.append(ano)
    valores.extend([limit, offset])
    rows = _linhas(
        f"""
        SELECT p.codigo_municipio, m.nome AS municipio_consultado,
               p.numero_licitacao, p.data_realizacao_licitacao,
               p.cnpj, e.razao_social AS empresa, e.porte_empresa,
               e.municipio_empresa, e.uf_empresa,
               COALESCE(sl.endereco_negociante, NULL) AS endereco,
               p.valor_total_vencido, p.quantidade_itens_vencidos
        FROM compra_livre.fato_participacao_empresa p
        JOIN compra_livre.dim_municipio m
          ON m.codigo_municipio = p.codigo_municipio
        JOIN compra_livre.dim_empresa e ON e.cnpj = p.cnpj
        LEFT JOIN LATERAL (
            SELECT s.endereco_negociante
            FROM compra_livre.stg_licitante s
            WHERE s.codigo_municipio = p.codigo_municipio
              AND s.numero_licitacao = p.numero_licitacao
              AND s.numero_documento_negociante = p.cnpj
            ORDER BY s.id DESC
            LIMIT 1
        ) sl ON TRUE
        WHERE {' AND '.join(filtros)}
        ORDER BY p.data_realizacao_licitacao DESC NULLS LAST, p.id DESC
        LIMIT %s OFFSET %s
        """,
        tuple(valores),
    )
    resumo_rows = _linhas(
        f"""
        SELECT
            COUNT(DISTINCT (p.codigo_municipio, p.numero_licitacao))
                AS total_licitacoes,
            COUNT(DISTINCT (p.codigo_municipio, p.numero_licitacao))
                FILTER (WHERE {_porte_microempresa_sql("e")}) AS licitacoes_com_me,
            COUNT(*) AS total_participacoes,
            COUNT(*) FILTER (WHERE {_porte_microempresa_sql("e")})
                AS participacoes_me,
            COALESCE(SUM(p.valor_total_vencido), 0) AS valor_total_vencido,
            COALESCE(SUM(p.valor_total_vencido) FILTER (
                WHERE {_porte_microempresa_sql("e")}
            ), 0) AS valor_vencido_me,
            COALESCE(SUM(p.quantidade_itens_vencidos), 0) AS itens_vencidos,
            COALESCE(SUM(p.quantidade_itens_vencidos) FILTER (
                WHERE {_porte_microempresa_sql("e")}
            ), 0) AS itens_vencidos_me
        FROM compra_livre.fato_participacao_empresa p
        JOIN compra_livre.dim_municipio m
          ON m.codigo_municipio = p.codigo_municipio
        JOIN compra_livre.dim_empresa e ON e.cnpj = p.cnpj
        WHERE {' AND '.join(resumo_filtros)}
        """,
        tuple(resumo_valores),
    )
    resumo = resumo_rows[0]
    for total, numerator, percentage in (
        ("total_licitacoes", "licitacoes_com_me", "percentual_licitacoes_com_me"),
        ("total_participacoes", "participacoes_me", "percentual_participacoes_me"),
        ("valor_total_vencido", "valor_vencido_me", "percentual_valor_vencido_me"),
        ("itens_vencidos", "itens_vencidos_me", "percentual_itens_vencidos_me"),
    ):
        total_value = float(resumo[total])
        resumo[percentage] = (
            round(float(resumo[numerator]) / total_value * 100, 2)
            if total_value
            else None
        )
    return {"data": rows, "resumo": resumo, "limit": limit, "offset": offset}


@app.get(
    "/analytics/gastos-por-natureza",
    response_model=GastosPorNaturezaResponse,
    tags=["indicadores"],
)
def gastos_por_natureza(
    codigo_municipio: str | None = Query(default=None, max_length=20),
    data_inicio: date | None = None,
    data_fim: date | None = None,
) -> dict[str, Any]:
    """Agrega o valor das dotações classificadas nas sete naturezas.

    O valor retornado é dotação associada à contratação, não pagamento efetivo.
    """
    _validar_periodo(data_inicio, data_fim)
    filtros, valores = _filtros_data("d", data_inicio, data_fim)
    if codigo_municipio:
        filtros.append("d.codigo_municipio = %s")
        valores.append(codigo_municipio)
    where = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    return {
        "data": _linhas(
            f"""
            SELECT d.codigo_natureza, n.nome_natureza,
                   COALESCE(SUM(d.valor_dotacao_doc), 0) AS valor_total_dotacao,
                   COUNT(*) AS quantidade_dotacoes,
                   COUNT(DISTINCT (d.codigo_municipio, d.numero_licitacao))
                       AS quantidade_licitacoes
            FROM compra_livre.fato_dotacao_licitacao d
            JOIN compra_livre.dim_natureza_despesa n
              ON n.codigo_natureza = d.codigo_natureza
            {where}
            GROUP BY d.codigo_natureza, n.nome_natureza
            ORDER BY d.codigo_natureza
            """,
            tuple(valores),
        ),
        "metrica": "valor_total_dotacao",
        "observacao": "Valor de dotacoes associado as contratacoes; nao representa pagamento efetivo.",
    }


@app.get(
    "/analytics/microempresas",
    response_model=MicroempresasResponse,
    tags=["indicadores"],
)
def indicador_microempresas(
    codigo_municipio: str | None = Query(default=None, max_length=20),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    data_inicio: date | None = None,
    data_fim: date | None = None,
) -> dict[str, Any]:
    """Consolida empresas ME vencedoras e suas participações registradas."""
    _validar_periodo(data_inicio, data_fim)
    _validar_codigo_natureza(codigo_natureza)
    filtros, valores = _filtros_data("p", data_inicio, data_fim)
    if codigo_municipio:
        filtros.append("p.codigo_municipio = %s")
        valores.append(codigo_municipio)
    if codigo_natureza:
        filtros.append(
            """
            EXISTS (
                SELECT 1
                FROM compra_livre.fato_dotacao_licitacao d
                WHERE d.codigo_municipio = p.codigo_municipio
                  AND d.numero_licitacao = p.numero_licitacao
                  AND d.codigo_natureza = %s
            )
            """
        )
        valores.append(codigo_natureza)
    filtros.append(_porte_microempresa_sql("e"))
    where = f"WHERE {' AND '.join(filtros)}"
    rows = _linhas(
        f"""
        SELECT COUNT(DISTINCT p.cnpj) AS quantidade_microempresas,
               COUNT(DISTINCT (p.codigo_municipio, p.numero_licitacao))
                   AS quantidade_licitacoes,
               COUNT(*) AS quantidade_participacoes,
               COALESCE(SUM(p.valor_total_vencido), 0) AS valor_total_vencido,
               COALESCE(SUM(p.quantidade_itens_vencidos), 0)
                   AS quantidade_itens_vencidos
        FROM compra_livre.fato_participacao_empresa p
        JOIN compra_livre.dim_empresa e ON e.cnpj = p.cnpj
        {where}
        """,
        tuple(valores),
    )
    return {"data": rows[0], "porte_considerado": ["ME", "Microempresa", "Microempresa (ME)"]}


@app.get(
    "/analytics/comparativo-classificacao",
    response_model=ComparativoClassificacaoResponse,
    tags=["indicadores"],
)
def comparativo_classificacao(
    codigo_municipio: str | None = Query(default=None, max_length=20),
    data_inicio: date | None = None,
    data_fim: date | None = None,
) -> dict[str, Any]:
    """Compara vencedores ME com demais portes e empresas sem classificação.

    O universo total inclui todos os itens persistidos, também sem CNPJ.
    Classificações não verificáveis ou desatualizadas ficam como desconhecidas.
    """
    _validar_periodo(data_inicio, data_fim)
    filtros, valores = _filtros_data("i", data_inicio, data_fim)
    if codigo_municipio:
        filtros.append("i.codigo_municipio = %s")
        valores.append(codigo_municipio)
    where = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    confiavel = sql_empresa_fonte_confiavel(
        "e",
        carregar_config_banco().opencnpj_dias_validade_cache,
    )
    rows = _linhas(
        f"""
        WITH base AS (
            SELECT i.codigo_municipio, i.numero_licitacao,
                   i.valor_vencedor,
                   CASE
                       WHEN e.cnpj IS NULL THEN 'DESCONHECIDA'
                       WHEN {confiavel}
                            AND UPPER(TRIM(COALESCE(e.opcao_mei, ''))) = 'N'
                            AND LOWER(TRIM(COALESCE(e.porte_empresa, '')))
                                IN ('me', 'microempresa', 'microempresa (me)')
                           THEN 'ME'
                       WHEN {confiavel}
                            AND LOWER(TRIM(COALESCE(e.porte_empresa, '')))
                                IN ('me', 'microempresa', 'microempresa (me)')
                            AND UPPER(TRIM(COALESCE(e.opcao_mei, ''))) = 'S'
                           THEN 'MEI'
                       WHEN {confiavel}
                            AND LOWER(TRIM(COALESCE(e.porte_empresa, '')))
                                IN ('epp', 'empresa de pequeno porte',
                                    'empresa de pequeno porte (epp)')
                           THEN 'EPP'
                       WHEN {confiavel}
                            AND LOWER(TRIM(COALESCE(e.porte_empresa, '')))
                                IN ('demais')
                           THEN 'OUTRO'
                       ELSE 'DESCONHECIDA'
                   END AS classificacao
            FROM compra_livre.fato_item_licitacao i
            LEFT JOIN compra_livre.dim_empresa e ON e.cnpj = i.cnpj
            {where}
        ),
        universo AS (
            SELECT COUNT(*) AS quantidade_itens,
                   COUNT(DISTINCT (codigo_municipio, numero_licitacao))
                       AS quantidade_licitacoes,
                   COALESCE(SUM(valor_vencedor), 0) AS valor_total
            FROM base
        ),
        agrupados AS (
            SELECT classificacao,
                   COUNT(*) AS quantidade_itens,
                   COUNT(DISTINCT (codigo_municipio, numero_licitacao))
                       AS quantidade_licitacoes,
                   COALESCE(SUM(valor_vencedor), 0) AS valor_total
            FROM base
            GROUP BY classificacao
        ),
        categorias(classificacao, ordem) AS (
            VALUES ('ME', 1), ('MEI', 2), ('EPP', 3), ('OUTRO', 4),
                   ('DESCONHECIDA', 5)
        )
        SELECT u.quantidade_itens AS total_itens,
               u.quantidade_licitacoes AS total_licitacoes,
               u.valor_total AS valor_total_universo,
               c.classificacao,
               COALESCE(a.quantidade_itens, 0) AS quantidade_itens,
               COALESCE(a.quantidade_licitacoes, 0) AS quantidade_licitacoes,
               COALESCE(a.valor_total, 0) AS valor_total
        FROM categorias c
        LEFT JOIN agrupados a USING (classificacao)
        CROSS JOIN universo u
        ORDER BY c.ordem
        """,
        tuple(valores),
    )
    if not rows:
        return {
            "universo": {
                "quantidade_itens": 0,
                "quantidade_licitacoes": 0,
                "valor_total": "0",
            },
            "por_classificacao": [],
        }
    return {
        "universo": {
            "quantidade_itens": rows[0]["total_itens"],
            "quantidade_licitacoes": rows[0]["total_licitacoes"],
            "valor_total": rows[0]["valor_total_universo"],
        },
        "por_classificacao": [
            {
                "classificacao": row["classificacao"],
                "quantidade_itens": row["quantidade_itens"],
                "quantidade_licitacoes": row["quantidade_licitacoes"],
                "valor_total": row["valor_total"],
            }
            for row in rows
        ],
    }


@app.get(
    "/analytics/participacao-me-por-natureza",
    response_model=ParticipacaoMePorNaturezaResponse,
    tags=["indicadores"],
)
def participacao_me_por_natureza(
    codigo_municipio: str | None = Query(default=None, max_length=20),
    data_inicio: date | None = None,
    data_fim: date | None = None,
) -> dict[str, Any]:
    """Calcula a presença de ME por natureza no nível da licitação.

    Uma licitação com várias naturezas aparece em cada natureza relacionada;
    os valores não são repartidos entre itens porque o TCE não fornece essa
    ligação diretamente nesta base.
    """
    _validar_periodo(data_inicio, data_fim)
    dotacao_filtros, dotacao_valores = _filtros_data("d", data_inicio, data_fim)
    if codigo_municipio:
        dotacao_filtros.append("d.codigo_municipio = %s")
        dotacao_valores.append(codigo_municipio)
    dotacao_where = (
        f"WHERE {' AND '.join(dotacao_filtros)}" if dotacao_filtros else ""
    )
    participacao_filtros, participacao_valores = _filtros_data(
        "p", data_inicio, data_fim
    )
    if codigo_municipio:
        participacao_filtros.append("p.codigo_municipio = %s")
        participacao_valores.append(codigo_municipio)
    participacao_where = (
        f"WHERE {' AND '.join(participacao_filtros)}"
        if participacao_filtros
        else ""
    )
    rows = _linhas(
        f"""
        WITH licitacoes_naturezas AS (
            SELECT DISTINCT d.codigo_municipio, d.numero_licitacao,
                            d.codigo_natureza
            FROM compra_livre.fato_dotacao_licitacao d
            {dotacao_where}
              {"AND" if dotacao_where else "WHERE"} d.codigo_natureza IS NOT NULL
        ),
        participacoes AS (
            SELECT p.codigo_municipio, p.numero_licitacao,
                   COUNT(*) AS quantidade_participacoes,
                   COUNT(*) FILTER (WHERE {_porte_microempresa_sql("e")})
                       AS participacoes_me,
                   SUM(p.valor_total_vencido) AS valor_vencido,
                   SUM(p.valor_total_vencido) FILTER (
                       WHERE {_porte_microempresa_sql("e")}
                   ) AS valor_vencido_me,
                   SUM(p.quantidade_itens_vencidos) AS itens_vencidos,
                   SUM(p.quantidade_itens_vencidos) FILTER (
                       WHERE {_porte_microempresa_sql("e")}
                   ) AS itens_vencidos_me
            FROM compra_livre.fato_participacao_empresa p
            JOIN compra_livre.dim_empresa e ON e.cnpj = p.cnpj
            {participacao_where}
            GROUP BY p.codigo_municipio, p.numero_licitacao
        ),
        agregados AS (
            SELECT ln.codigo_natureza,
                   COUNT(*) AS quantidade_licitacoes,
                   COUNT(*) FILTER (WHERE p.participacoes_me > 0)
                       AS licitacoes_com_me,
                   COALESCE(SUM(p.quantidade_participacoes), 0)
                       AS quantidade_participacoes,
                   COALESCE(SUM(p.participacoes_me), 0) AS participacoes_me,
                   COALESCE(SUM(p.valor_vencido), 0) AS valor_vencido,
                   COALESCE(SUM(p.valor_vencido_me), 0) AS valor_vencido_me,
                   COALESCE(SUM(p.itens_vencidos), 0) AS itens_vencidos,
                   COALESCE(SUM(p.itens_vencidos_me), 0) AS itens_vencidos_me
            FROM licitacoes_naturezas ln
            LEFT JOIN participacoes p
              ON p.codigo_municipio = ln.codigo_municipio
             AND p.numero_licitacao = ln.numero_licitacao
            GROUP BY ln.codigo_natureza
        )
        SELECT a.codigo_natureza, n.nome_natureza,
               a.quantidade_licitacoes, a.licitacoes_com_me,
               ROUND(100.0 * a.licitacoes_com_me
                   / NULLIF(a.quantidade_licitacoes, 0), 2)
                   AS percentual_licitacoes_com_me,
               a.quantidade_participacoes, a.participacoes_me,
               ROUND(100.0 * a.participacoes_me
                   / NULLIF(a.quantidade_participacoes, 0), 2)
                   AS percentual_participacoes_me,
               a.valor_vencido, a.valor_vencido_me,
               ROUND(100.0 * a.valor_vencido_me
                   / NULLIF(a.valor_vencido, 0), 2)
                   AS percentual_valor_vencido_me,
               a.itens_vencidos, a.itens_vencidos_me,
               ROUND(100.0 * a.itens_vencidos_me
                   / NULLIF(a.itens_vencidos, 0), 2)
                   AS percentual_itens_vencidos_me
        FROM agregados a
        JOIN compra_livre.dim_natureza_despesa n
          ON n.codigo_natureza = a.codigo_natureza
        ORDER BY a.codigo_natureza
        """,
        tuple(
        dotacao_valores
        + participacao_valores
        ),
    )
    return {
        "data": rows,
        "associacao": "licitacao",
        "observacao": "Quando uma licitacao possui varias naturezas, ela e contabilizada em cada natureza relacionada.",
    }


# ----------------------------------------------------------------------------
# Pagamentos da Prefeitura por natureza e recorte de Microempresas
# (dados gravados por: python -m src.main pagamentos ...)
# ----------------------------------------------------------------------------

CATEGORIAS_PORTE = (
    "ME", "EPP", "DEMAIS", "PORTE_NAO_INFORMADO", "SEM_CLASSIFICACAO",
    "ME_EXCLUIDA_REGRA_MEI", "FAVORECIDO_CPF", "DOCUMENTO_INVALIDO_OU_AUSENTE",
)


class ColetaPagamentos(BaseModel):
    coleta_id: int
    codigo_municipio: str
    exercicio_orcamento: str
    referencia_empenhos_inicio: str
    referencia_empenhos_fim: str
    referencia_pagamentos_inicio: str
    referencia_pagamentos_fim: str
    orgaos_excluidos: list[str]
    regra_mei: str
    fonte_cadastral: str
    referencia_base_cadastral: str
    status: str
    reconciliado: bool | None = None
    quantidade_pendencias: int | None = None
    finalizado_em: str | None = None


class PagamentoNatureza(BaseModel):
    codigo_natureza: str
    nome_natureza: str
    total_controle: str
    quantidade_pagamentos: int
    valores_por_categoria: dict[str, str]
    valor_me: str
    percentual_me: float | None = None
    reconciliado: bool


class PendenciaResumo(BaseModel):
    tipo: str
    quantidade: int
    valor: str | None = None


class PagamentosResumoResponse(BaseModel):
    coleta: ColetaPagamentos
    data: list[PagamentoNatureza]
    total_controle: str
    total_me: str
    percentual_me: float | None = None
    pendencias: list[PendenciaResumo]
    observacao: str


class FornecedorPagamento(BaseModel):
    codigo_natureza: str
    nome_natureza: str | None = None
    documento: str
    tipo_documento: str | None = None
    nome_negociante: str | None = None
    categoria_porte: str
    porte_codigo: str | None = None
    situacao_classificacao: str | None = None
    quantidade_pagamentos: int
    valor_pago: str


class FornecedoresPagamentoResponse(Paginacao):
    coleta_id: int
    data: list[FornecedorPagamento]


class ResumoOutrosPortes(BaseModel):
    categoria_porte: str
    porte_codigo: str
    total_valor: str
    quantidade_pagamentos: int
    percentual_valor: float | None = None


class MunicipioOutrosPortes(BaseModel):
    codigo_municipio: str
    codigo_ibge: str | None = None
    nome: str | None = None
    valores: dict[str, str]
    quantidade_pagamentos: int
    quantidade_pagamentos_por_porte: dict[str, int]


class EvolucaoOutrosPortes(BaseModel):
    periodo: str | None
    ano: int | None = None
    mes: int | None = None
    categoria_porte: str
    porte_codigo: str
    total_valor: str
    quantidade_pagamentos: int


class PagamentosOutrosPortesResponse(BaseModel):
    filtros: dict[str, str | int | None]
    periodo: dict[str, str]
    resumo: list[ResumoOutrosPortes]
    municipios: list[MunicipioOutrosPortes]
    evolucao_temporal: list[EvolucaoOutrosPortes]
    total_valor: str
    quantidade_pagamentos: int
    fonte_classificacao: str
    observacao: str


def _exercicio_de_ano(ano: int) -> str:
    return f"{ano:04d}00"


def _coleta_pagamentos(
    codigo_municipio: str, ano: int, coleta_id: int | None
) -> dict[str, Any]:
    filtros = ["codigo_municipio = %s", "exercicio_orcamento = %s",
               "status IN ('concluido', 'concluido_com_pendencias')"]
    valores: list[Any] = [codigo_municipio, _exercicio_de_ano(ano)]
    if coleta_id is not None:
        filtros.append("id = %s")
        valores.append(coleta_id)
    rows = _linhas(
        f"""
        SELECT id AS coleta_id, codigo_municipio, exercicio_orcamento,
               referencia_empenhos_inicio, referencia_empenhos_fim,
               referencia_pagamentos_inicio, referencia_pagamentos_fim,
               orgaos_excluidos, regra_mei, fonte_cadastral,
               referencia_base_cadastral, status, reconciliado,
               quantidade_pendencias, finalizado_em::text AS finalizado_em
        FROM compra_livre.coleta_pagamentos
        WHERE {' AND '.join(filtros)}
        ORDER BY finalizado_em DESC NULLS LAST, id DESC
        LIMIT 1
        """,
        tuple(valores),
    )
    if not rows:
        raise HTTPException(
            status_code=404,
            detail="Nenhuma apuração de pagamentos concluída para esse município/ano",
        )
    return rows[0]


@app.get(
    "/analytics/pagamentos/resumo",
    response_model=PagamentosResumoResponse,
    tags=["pagamentos"],
)
def pagamentos_resumo(
    codigo_municipio: str = Query(..., min_length=3, max_length=3),
    ano: int = Query(..., ge=2000, le=2100),
    coleta_id: int | None = Query(default=None, ge=1),
) -> dict[str, Any]:
    """Pagamentos da Prefeitura nas 7 naturezas: total de controle (todos os
    portes) e subtotal de Microempresas (porte 01), por natureza."""
    coleta = _coleta_pagamentos(codigo_municipio, ano, coleta_id)
    linhas = _linhas(
        """
        SELECT r.elemento_despesa, n.nome_natureza, r.categoria_porte,
               r.quantidade_pagamentos, r.valor_pago
        FROM compra_livre.resumo_pagamento_categoria r
        LEFT JOIN compra_livre.dim_natureza_despesa n
          ON n.codigo_natureza = r.elemento_despesa
        WHERE r.coleta_id = %s
        ORDER BY r.elemento_despesa
        """,
        (coleta["coleta_id"],),
    )
    por_elemento: dict[str, dict[str, Any]] = {}
    for linha in linhas:
        item = por_elemento.setdefault(linha["elemento_despesa"], {
            "codigo_natureza": linha["elemento_despesa"],
            "nome_natureza": linha["nome_natureza"] or linha["elemento_despesa"],
            "total": Decimal("0"),
            "quantidade_pagamentos": 0,
            "valores": {c: Decimal("0") for c in CATEGORIAS_PORTE},
        })
        valor = Decimal(linha["valor_pago"])
        item["total"] += valor
        item["quantidade_pagamentos"] += linha["quantidade_pagamentos"]
        item["valores"][linha["categoria_porte"]] = valor

    def pct(parte: Decimal, total: Decimal) -> float | None:
        return round(float(parte / total * 100), 2) if total else None

    centavo = Decimal("0.01")
    data = []
    total_controle, total_me = Decimal("0"), Decimal("0")
    for item in por_elemento.values():
        me = item["valores"]["ME"]
        total_controle += item["total"]
        total_me += me
        data.append({
            "codigo_natureza": item["codigo_natureza"],
            "nome_natureza": item["nome_natureza"],
            "total_controle": str(item["total"].quantize(centavo)),
            "quantidade_pagamentos": item["quantidade_pagamentos"],
            "valores_por_categoria": {
                c: str(v.quantize(centavo)) for c, v in item["valores"].items()
            },
            "valor_me": str(me.quantize(centavo)),
            "percentual_me": pct(me, item["total"]),
            "reconciliado": bool(coleta["reconciliado"]),
        })

    pendencias = _linhas(
        """
        SELECT tipo, COUNT(*) AS quantidade, ROUND(SUM(valor), 2)::text AS valor
        FROM compra_livre.pendencia_coleta_pagamentos
        WHERE coleta_id = %s
        GROUP BY tipo
        ORDER BY tipo
        """,
        (coleta["coleta_id"],),
    )
    return {
        "coleta": coleta,
        "data": data,
        "total_controle": str(total_controle.quantize(centavo)),
        "total_me": str(total_me.quantize(centavo)),
        "percentual_me": pct(total_me, total_controle),
        "pendencias": pendencias,
        "observacao": (
            "Valor pago = notas de pagamento não estornadas vinculadas aos empenhos "
            f"do orçamento {ano}, com referências de "
            f"{coleta['referencia_pagamentos_inicio']} a {coleta['referencia_pagamentos_fim']}; "
            "Câmara excluída. Porte conforme "
            f"{coleta['fonte_cadastral']} (referência da base: "
            f"{coleta['referencia_base_cadastral']}). Fornecedores sem "
            "classificação ficam fora do subtotal ME até serem reprocessados."
        ),
    }


@app.get(
    "/analytics/pagamentos/fornecedores",
    response_model=FornecedoresPagamentoResponse,
    tags=["pagamentos"],
)
def pagamentos_fornecedores(
    codigo_municipio: str = Query(..., min_length=3, max_length=3),
    ano: int = Query(..., ge=2000, le=2100),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    categoria_porte: str | None = Query(default="ME", max_length=40),
    coleta_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Total pago por fornecedor em cada natureza. Por padrão só ME;
    envie categoria_porte vazio para todas as categorias."""
    if categoria_porte and categoria_porte not in CATEGORIAS_PORTE:
        raise HTTPException(status_code=400, detail="categoria_porte inválida")
    coleta = _coleta_pagamentos(codigo_municipio, ano, coleta_id)
    filtros = ["f.coleta_id = %s"]
    valores: list[Any] = [coleta["coleta_id"]]
    if codigo_natureza:
        filtros.append("f.elemento_despesa = %s")
        valores.append(codigo_natureza)
    if categoria_porte:
        filtros.append("f.categoria_porte = %s")
        valores.append(categoria_porte)
    valores.extend([limit, offset])
    rows = _linhas(
        f"""
        SELECT f.elemento_despesa AS codigo_natureza, n.nome_natureza,
               f.documento, f.tipo_documento, f.nome_negociante,
               f.categoria_porte, f.porte_codigo, f.situacao_classificacao,
               f.quantidade_pagamentos, ROUND(f.valor_pago, 2)::text AS valor_pago
        FROM compra_livre.resumo_pagamento_fornecedor f
        LEFT JOIN compra_livre.dim_natureza_despesa n
          ON n.codigo_natureza = f.elemento_despesa
        WHERE {' AND '.join(filtros)}
        ORDER BY f.valor_pago DESC, f.documento
        LIMIT %s OFFSET %s
        """,
        tuple(valores),
    )
    return {"coleta_id": coleta["coleta_id"], "data": rows, "limit": limit, "offset": offset}


@app.get(
    "/analytics/pagamentos/outros-portes",
    response_model=PagamentosOutrosPortesResponse,
    tags=["pagamentos"],
)
def pagamentos_outros_portes(
    codigo_municipio: str = Query(..., min_length=3, max_length=3),
    ano: int = Query(..., ge=2000, le=2100),
    categoria_porte: str | None = Query(default=None, max_length=10),
) -> dict[str, Any]:
    """Agrega por ano completo os pagamentos classificados como EPP ou DEMAIS."""
    categorias_por_codigo = {"03": "EPP", "05": "DEMAIS"}
    codigos_por_categoria = {valor: chave for chave, valor in categorias_por_codigo.items()}
    if categoria_porte is not None:
        categoria_porte = categorias_por_codigo.get(
            categoria_porte,
            categoria_porte,
        )
    if categoria_porte is not None and categoria_porte not in codigos_por_categoria:
        raise HTTPException(
            status_code=400,
            detail="categoria_porte deve ser EPP, DEMAIS, 03 ou 05",
        )
    categorias = tuple(categorias_por_codigo.values())

    coleta = _coleta_pagamentos(codigo_municipio, ano, None)
    data_inicio = date(ano, 1, 1)
    data_fim = date(ano, 12, 31)
    filtros = [
        "e.tipo_documento = 'CNPJ'",
        "e.elemento_despesa = ANY(%s)",
        "p.codigo_orgao <> ALL(c.orgaos_excluidos)",
        "cl.situacao_classificacao = 'classificado'",
        "cl.porte_codigo IN ('03', '05')",
    ]
    parametros: list[Any] = [
        codigo_municipio,
        data_inicio,
        data_fim,
        coleta["coleta_id"],
        list(NATUREZAS_DESPESA),
    ]
    if categoria_porte is not None:
        filtros.append("cl.porte_codigo = %s")
        parametros.append(codigos_por_categoria[categoria_porte])
    parametros.extend((data_inicio, date(ano, 12, 1), codigo_municipio))

    rows = _linhas(
        f"""
        WITH pagamentos_filtrados AS MATERIALIZED (
            SELECT p.*
            FROM compra_livre.fato_pagamento_despesa p
            WHERE p.codigo_municipio = %s
              AND p.data_nota_pagamento >= %s
              AND p.data_nota_pagamento <= %s
              AND p.estado_de_estornado = '0'
              AND p.valor_nota_pagamento IS NOT NULL
              AND p.data_nota_pagamento IS NOT NULL
        ),
        pagamentos_classificados AS (
            SELECT p.codigo_municipio,
                   CASE cl.porte_codigo
                       WHEN '03' THEN 'EPP'
                       WHEN '05' THEN 'DEMAIS'
                   END AS categoria_porte,
                   date_trunc('month', p.data_nota_pagamento)::date AS mes,
                   p.valor_nota_pagamento
            FROM pagamentos_filtrados p
            JOIN compra_livre.coleta_pagamentos c
              ON c.id = %s
             AND c.status IN ('concluido', 'concluido_com_pendencias')
             AND c.codigo_municipio = p.codigo_municipio
             AND p.exercicio_orcamento = c.exercicio_orcamento
            JOIN compra_livre.fato_empenho_despesa e
              ON e.codigo_municipio = p.codigo_municipio
             AND e.exercicio_orcamento = p.exercicio_orcamento
             AND e.codigo_orgao = p.codigo_orgao
             AND e.codigo_unidade_orcamentaria = p.codigo_unidade_orcamentaria
             AND e.data_emissao_empenho = p.data_emissao_empenho
             AND e.numero_empenho = p.numero_empenho
            JOIN compra_livre.dim_orgao_tce o
              ON o.codigo_municipio = p.codigo_municipio
             AND o.exercicio_orcamento = p.exercicio_orcamento
             AND o.codigo_orgao = p.codigo_orgao
            JOIN compra_livre.cadastro_porte_fornecedor cl
              ON cl.cnpj_completo = e.documento
             AND cl.fonte_cadastral = c.fonte_cadastral
             AND cl.referencia_base_cadastral = c.referencia_base_cadastral
            WHERE {" AND ".join(filtros)}
        ),
        agregado AS (
            SELECT codigo_municipio, categoria_porte, mes,
                   COUNT(*) AS quantidade_pagamentos,
                   SUM(valor_nota_pagamento) AS total_valor
            FROM pagamentos_classificados
            GROUP BY codigo_municipio, categoria_porte, mes
        )
        SELECT m.codigo_municipio, m.codigo_ibge, m.nome AS municipio,
               categorias.categoria_porte,
               to_char(meses.mes, 'YYYY-MM') AS periodo,
               EXTRACT(YEAR FROM meses.mes)::integer AS ano,
               EXTRACT(MONTH FROM meses.mes)::integer AS mes,
               COALESCE(a.quantidade_pagamentos, 0)::bigint AS quantidade_pagamentos,
               COALESCE(a.total_valor, 0)::text AS total_valor
        FROM compra_livre.dim_municipio m
        CROSS JOIN generate_series(
            %s::date, %s::date, interval '1 month'
        ) AS meses(mes)
        CROSS JOIN (VALUES ('EPP'::text), ('DEMAIS'::text))
            AS categorias(categoria_porte)
        LEFT JOIN agregado a
          ON a.codigo_municipio = m.codigo_municipio
         AND a.categoria_porte = categorias.categoria_porte
         AND a.mes = meses.mes
        WHERE m.codigo_municipio = %s
        ORDER BY meses.mes, categorias.categoria_porte
        """,
        tuple(parametros),
    )

    por_categoria = {
        categoria: {"valor": Decimal("0.0000"), "quantidade": 0}
        for categoria in categorias
    }
    por_municipio: dict[str, dict[str, Any]] = {}
    por_periodo: dict[tuple[str, str], dict[str, Any]] = {}

    for row in rows:
        categoria = row["categoria_porte"]
        valor = Decimal(row["total_valor"])
        quantidade = int(row["quantidade_pagamentos"])
        resumo = por_categoria[categoria]
        resumo["valor"] += valor
        resumo["quantidade"] += quantidade

        codigo = row["codigo_municipio"]
        municipio = por_municipio.setdefault(
            codigo,
            {
                "codigo_municipio": codigo,
                "codigo_ibge": row["codigo_ibge"],
                "nome": row["municipio"],
                "valores": {item: Decimal("0.0000") for item in categorias},
                "quantidades": {item: 0 for item in categorias},
            },
        )
        municipio["valores"][categoria] += valor
        municipio["quantidades"][categoria] += quantidade

        periodo = row["periodo"]
        evolucao = por_periodo.setdefault(
            (periodo, categoria),
            {"ano": row["ano"], "mes": row["mes"], "valor": Decimal("0.0000"), "quantidade": 0},
        )
        evolucao["valor"] += valor
        evolucao["quantidade"] += quantidade

    total_valor = sum(
        (item["valor"] for item in por_categoria.values()), Decimal("0.0000")
    )
    total_quantidade = sum(item["quantidade"] for item in por_categoria.values())
    resumo_response = []
    for categoria, item in por_categoria.items():
        resumo_response.append({
            "categoria_porte": categoria,
            "porte_codigo": codigos_por_categoria[categoria],
            "total_valor": format(item["valor"], "f"),
            "quantidade_pagamentos": item["quantidade"],
            "percentual_valor": (
                round(float(item["valor"] / total_valor * 100), 2)
                if total_valor else None
            ),
        })

    municipios_response = []
    for item in sorted(por_municipio.values(), key=lambda municipio: municipio["codigo_municipio"]):
        municipios_response.append({
            "codigo_municipio": item["codigo_municipio"],
            "codigo_ibge": item["codigo_ibge"],
            "nome": item["nome"],
            "valores": {
                categoria: format(item["valores"][categoria], "f")
                for categoria in categorias
            },
            "quantidade_pagamentos": sum(item["quantidades"].values()),
            "quantidade_pagamentos_por_porte": item["quantidades"],
        })

    evolucao_response = [
        {
            "periodo": periodo,
            "ano": item["ano"],
            "mes": item["mes"],
            "categoria_porte": categoria,
            "porte_codigo": codigos_por_categoria[categoria],
            "total_valor": format(item["valor"], "f"),
            "quantidade_pagamentos": item["quantidade"],
        }
        for (periodo, categoria), item in sorted(
            por_periodo.items(),
            key=lambda entrada: (
                entrada[0][0],
                categorias.index(entrada[0][1]),
            ),
        )
    ]

    return {
        "filtros": {
            "codigo_municipio": codigo_municipio,
            "ano": ano,
            "categoria_porte": categoria_porte,
            "porte_codigo": (
                codigos_por_categoria[categoria_porte]
                if categoria_porte is not None else None
            ),
        },
        "periodo": {
            "inicio": data_inicio.isoformat(),
            "fim": data_fim.isoformat(),
        },
        "resumo": resumo_response,
        "municipios": municipios_response,
        "evolucao_temporal": evolucao_response,
        "total_valor": format(total_valor, "f"),
        "quantidade_pagamentos": total_quantidade,
        "fonte_classificacao": (
            "compra_livre.cadastro_porte_fornecedor, na fonte e referência "
            "cadastral registradas por coleta"
        ),
        "observacao": (
            "Inclui somente CNPJs classificados com porte_codigo 03 (EPP) ou "
            "05 (DEMAIS), em pagamentos válidos das sete naturezas e das "
            "coletas concluídas mais recentes por município/exercício. ME, "
            "porte não informado, classificação ausente/desconhecida, CPF, "
            "documento inválido, estornos e pagamentos sem empenho não são "
            "incluídos. A consulta cobre o ano civil completo informado e "
            "retorna os 12 meses na evolução_temporal, com zero quando não "
            "há pagamentos classificados naquele mês."
        ),
    }


@app.get("/")
def read_root():
    return {"message": "API Compra Aberta está no ar! Acesse /docs para a documentação."}


class CoberturaEstadual(BaseModel):
    municipios_com_coleta: int
    municipios_cadastrados: int
    percentual_municipios_cobertos: float | None = None
    coletas_consideradas: int
    anos_orcamento: list[int]
    janelas_referencia_pagamentos: list[str]
    quantidade_pendencias: int


LinhaAnalise = TypeVar("LinhaAnalise")


class AnaliseEstadualResponse(BaseModel, Generic[LinhaAnalise]):
    filtros: dict[str, Any]
    cobertura: CoberturaEstadual
    data: list[LinhaAnalise]
    limit: int
    offset: int
    observacao: str


class AnoEstadualItem(BaseModel):
    ano_orcamento: int
    total_pago: str
    quantidade_pagamentos: int
    municipios_com_coleta: int
    quantidade_empresas_cnpj: int
    variacao_absoluta: str | None = None
    variacao_percentual: float | None = None


class NaturezaEstadualItem(BaseModel):
    codigo_natureza: str
    nome_natureza: str | None = None
    total_pago: str
    quantidade_pagamentos: int
    participacao_percentual: float | None = None


class EvolucaoNaturezaEstadualItem(NaturezaEstadualItem):
    ano_orcamento: int
    variacao_absoluta: str | None = None
    variacao_percentual: float | None = None


class LocalizacaoFornecedorItem(BaseModel):
    classificacao_localizacao: str
    uf_empresa: str | None = None
    total_pago: str
    quantidade_pagamentos: int
    quantidade_empresas: int
    participacao_percentual: float | None = None


class MunicipioRankingItem(BaseModel):
    codigo_municipio: str
    municipio: str | None = None
    total_pago: str
    quantidade_pagamentos: int
    quantidade_empresas: int
    valor_fornecedores_ce: str
    quantidade_empresas_ce: int
    valor_fornecedores_outras_ufs: str
    quantidade_empresas_outras_ufs: int
    valor_fornecedores_sem_uf: str
    quantidade_empresas_sem_uf: int
    valor_documentos_nao_cnpj: str
    participacao_estadual_percentual: float | None = None


class EvolucaoMunicipioItem(BaseModel):
    ano_orcamento: int
    codigo_municipio: str
    municipio: str | None = None
    total_pago: str
    quantidade_pagamentos: int
    quantidade_empresas: int
    participacao_estadual_percentual: float | None = None
    variacao_absoluta: str | None = None
    variacao_percentual: float | None = None


class FornecedorRankingItem(BaseModel):
    cnpj: str
    empresa: str | None = None
    valor_pago: str
    quantidade_pagamentos: int
    quantidade_municipios: int
    participacao_entre_empresas_percentual: float | None = None
    participacao_acumulada_entre_empresas_percentual: float | None = None
    posicao_por_valor: int


class PagamentoMensalItem(BaseModel):
    ano_pagamento: int
    mes: int
    periodo: str
    total_pago: str
    quantidade_pagamentos: int


class OrgaoRankingItem(BaseModel):
    codigo_municipio: str
    ano_orcamento: int
    codigo_orgao: str
    nome_orgao: str | None = None
    total_pago: str
    quantidade_pagamentos: int


class ResumoEstadualResponse(BaseModel):
    filtros: dict[str, Any]
    cobertura: CoberturaEstadual
    total_pago: str
    quantidade_pagamentos: int
    quantidade_empresas_cnpj: int
    quantidade_naturezas: int
    concentracao_top_10_empresas_percentual: float | None = None
    observacao: str


estadual_router = APIRouter(
    prefix="/api/v1/estadual",
    tags=["API v1 - Análise estadual"],
)

_OBSERVACAO_ESTADUAL = (
    "Valores são pagamentos (valor_nota_pagamento) de notas não estornadas, "
    "somente nas sete naturezas apuradas e nas coletas concluídas mais recentes "
    "por município e exercício orçamentário. O universo cobre apenas municípios "
    "com coleta concluída; consulte cobertura e janelas de referência antes de "
    "comparar anos. Naturezas são elementos de despesa. Valores permanecem "
    "decimais como texto."
)


def _cte_coletas_estaduais(
    ano: int | None,
    ano_inicio: int | None,
    ano_fim: int | None,
    codigo_municipio: str | None,
) -> tuple[str, tuple[Any, ...]]:
    if ano is not None and (ano_inicio is not None or ano_fim is not None):
        raise HTTPException(
            status_code=400,
            detail="Use ano ou ano_inicio/ano_fim, não os dois formatos juntos",
        )
    if ano_inicio is not None and ano_fim is not None and ano_inicio > ano_fim:
        raise HTTPException(
            status_code=400,
            detail="ano_inicio não pode ser posterior a ano_fim",
        )

    filtros: list[str] = []
    parametros: list[Any] = []
    if ano is not None:
        filtros.append("ano_orcamento = %s")
        parametros.append(ano)
    if ano_inicio is not None:
        filtros.append("ano_orcamento >= %s")
        parametros.append(ano_inicio)
    if ano_fim is not None:
        filtros.append("ano_orcamento <= %s")
        parametros.append(ano_fim)
    if codigo_municipio is not None:
        filtros.append("codigo_municipio = %s")
        parametros.append(codigo_municipio)

    where = f"AND {' AND '.join(filtros)}" if filtros else ""
    return (
        f"""
        WITH coletas_rankeadas AS (
            SELECT c.*,
                   LEFT(c.exercicio_orcamento, 4)::integer AS ano_orcamento,
                   ROW_NUMBER() OVER (
                       PARTITION BY c.codigo_municipio, c.exercicio_orcamento
                       ORDER BY c.finalizado_em DESC NULLS LAST, c.id DESC
                   ) AS posicao
            FROM compra_livre.coleta_pagamentos c
            WHERE c.status IN ('concluido', 'concluido_com_pendencias')
              AND c.exercicio_orcamento ~ '^[0-9]{{4}}'
        ),
        coletas AS (
            SELECT *
            FROM coletas_rankeadas
            WHERE posicao = 1 {where}
        )
        """,
        tuple(parametros),
    )


def _cobertura_estadual(
    cte: str, parametros: tuple[Any, ...], codigo_municipio: str | None
) -> dict[str, Any]:
    rows = _linhas(
        cte
        + """
        SELECT COUNT(DISTINCT c.codigo_municipio)::integer AS municipios_com_coleta,
               (
                   SELECT COUNT(*)::integer
                   FROM compra_livre.dim_municipio m
                   WHERE m.uf = 'CE'
                     AND (%s::text IS NULL OR m.codigo_municipio = %s)
               ) AS municipios_cadastrados,
               COUNT(*)::integer AS coletas_consideradas,
               COALESCE(
                   ARRAY_AGG(DISTINCT c.ano_orcamento ORDER BY c.ano_orcamento)
                       FILTER (WHERE c.ano_orcamento IS NOT NULL),
                   ARRAY[]::integer[]
               ) AS anos_orcamento,
               COALESCE(
                   ARRAY_AGG(
                       DISTINCT c.referencia_pagamentos_inicio || '-' ||
                                c.referencia_pagamentos_fim
                       ORDER BY c.referencia_pagamentos_inicio || '-' ||
                                c.referencia_pagamentos_fim
                   ) FILTER (
                       WHERE c.referencia_pagamentos_inicio IS NOT NULL
                         AND c.referencia_pagamentos_fim IS NOT NULL
                   ),
                   ARRAY[]::text[]
               ) AS janelas_referencia_pagamentos,
               COALESCE(SUM(c.quantidade_pendencias), 0)::integer
                   AS quantidade_pendencias
        FROM coletas c
        """,
        parametros + (codigo_municipio, codigo_municipio),
    )
    cobertura = rows[0]
    total = cobertura["municipios_cadastrados"]
    cobertura["percentual_municipios_cobertos"] = (
        round(cobertura["municipios_com_coleta"] / total * 100, 2)
        if total
        else None
    )
    return cobertura


def _filtros_resposta(
    ano: int | None,
    ano_inicio: int | None,
    ano_fim: int | None,
    codigo_municipio: str | None,
    codigo_natureza: str | None = None,
) -> dict[str, Any]:
    return {
        "ano_orcamento": ano,
        "ano_inicio": ano_inicio,
        "ano_fim": ano_fim,
        "codigo_municipio_comprador": codigo_municipio,
        "codigo_natureza": codigo_natureza,
    }


def _percentual(parte: Decimal, total: Decimal) -> float | None:
    return round(float(parte / total * 100), 2) if total else None


def _percentual_resposta(valor: str | Decimal | None) -> float | None:
    return round(float(valor), 2) if valor is not None else None


def _serializar_analise(
    filtros: dict[str, Any],
    cobertura: dict[str, Any],
    rows: list[dict[str, Any]],
    limit: int,
    offset: int,
    observacao: str = _OBSERVACAO_ESTADUAL,
) -> dict[str, Any]:
    return {
        "filtros": filtros,
        "cobertura": cobertura,
        "data": rows,
        "limit": limit,
        "offset": offset,
        "observacao": observacao,
    }


def _filtro_natureza(
    alias: str, codigo_natureza: str | None, parametros: list[Any]
) -> str:
    if codigo_natureza is None:
        return ""
    parametros.append(codigo_natureza)
    return f" AND {alias}.elemento_despesa = %s"


@estadual_router.get(
    "/resumo",
    response_model=ResumoEstadualResponse,
    summary="Resumo dos pagamentos estaduais",
)
def resumo_estadual(
    ano: int | None = Query(default=None, ge=2000, le=2100),
    ano_inicio: int | None = Query(default=None, ge=2000, le=2100),
    ano_fim: int | None = Query(default=None, ge=2000, le=2100),
    codigo_municipio: str | None = Query(default=None, min_length=3, max_length=3),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
) -> dict[str, Any]:
    """Total pago, pagamentos, empresas identificadas e cobertura das coletas."""
    _validar_municipio_estadual(codigo_municipio)
    _validar_natureza_estadual(codigo_natureza)
    cte, parametros = _cte_coletas_estaduais(
        ano, ano_inicio, ano_fim, codigo_municipio
    )
    cobertura = _cobertura_estadual(cte, parametros, codigo_municipio)
    parametros_resumo = list(parametros)
    filtro_natureza = _filtro_natureza(
        "s", codigo_natureza, parametros_resumo
    )
    parametros_empresas = list(parametros_resumo)
    filtro_empresas = _filtro_natureza(
        "f", codigo_natureza, parametros_empresas
    )
    rows = _linhas(
        cte
        + f""",
        totais AS (
            SELECT COALESCE(SUM(s.valor_pago), 0) AS total_pago,
                   COALESCE(SUM(s.quantidade_pagamentos), 0)::bigint
                       AS quantidade_pagamentos,
                   COUNT(DISTINCT s.elemento_despesa)::integer
                       AS quantidade_naturezas
            FROM coletas c
            LEFT JOIN compra_livre.resumo_pagamento_categoria s
              ON s.coleta_id = c.id {filtro_natureza}
        ),
        empresas AS (
            SELECT f.documento, SUM(f.valor_pago) AS valor_pago
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_fornecedor f
              ON f.coleta_id = c.id
            WHERE f.tipo_documento = 'CNPJ'
              AND f.documento <> '(sem documento)' {filtro_empresas}
            GROUP BY f.documento
        ),
        empresas_rankeadas AS (
            SELECT valor_pago,
                   ROW_NUMBER() OVER (ORDER BY valor_pago DESC, documento) AS posicao
            FROM empresas
        )
        SELECT t.total_pago::text AS total_pago,
               t.quantidade_pagamentos,
               (SELECT COUNT(*)::integer FROM empresas) AS quantidade_empresas_cnpj,
               t.quantidade_naturezas,
               (SELECT COALESCE(SUM(valor_pago), 0)
                FROM empresas_rankeadas WHERE posicao <= 10)::text
                   AS valor_top_10_empresas
        FROM totais t
        """,
        tuple(parametros_empresas),
    )
    row = rows[0]
    total_pago = Decimal(row["total_pago"])
    return {
        "filtros": _filtros_resposta(
            ano, ano_inicio, ano_fim, codigo_municipio, codigo_natureza
        ),
        "cobertura": cobertura,
        "total_pago": row["total_pago"],
        "quantidade_pagamentos": row["quantidade_pagamentos"],
        "quantidade_empresas_cnpj": row["quantidade_empresas_cnpj"],
        "quantidade_naturezas": row["quantidade_naturezas"],
        "concentracao_top_10_empresas_percentual": _percentual(
            Decimal(row["valor_top_10_empresas"]), total_pago
        ),
        "observacao": _OBSERVACAO_ESTADUAL,
    }


@estadual_router.get(
    "/anos",
    response_model=AnaliseEstadualResponse[AnoEstadualItem],
    summary="Pagamentos por exercício orçamentário",
)
def pagamentos_por_ano(
    ano_inicio: int | None = Query(default=None, ge=2000, le=2100),
    ano_fim: int | None = Query(default=None, ge=2000, le=2100),
    codigo_municipio: str | None = Query(default=None, min_length=3, max_length=3),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Totais anuais, CNPJs fornecedores e variações absoluta/percentual."""
    _validar_municipio_estadual(codigo_municipio)
    _validar_natureza_estadual(codigo_natureza)
    cte, parametros = _cte_coletas_estaduais(
        None, ano_inicio, ano_fim, codigo_municipio
    )
    cobertura = _cobertura_estadual(cte, parametros, codigo_municipio)
    parametros_totais = list(parametros)
    filtro_totais = _filtro_natureza(
        "s", codigo_natureza, parametros_totais
    )
    parametros_empresas = list(parametros_totais)
    filtro_empresas = _filtro_natureza(
        "f", codigo_natureza, parametros_empresas
    )
    rows = _linhas(
        cte
        + f""",
        totais AS (
            SELECT c.ano_orcamento,
                   SUM(s.valor_pago) AS total_pago,
                   SUM(s.quantidade_pagamentos)::bigint AS quantidade_pagamentos,
                   COUNT(DISTINCT c.codigo_municipio)::integer
                       AS municipios_com_coleta
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_categoria s
              ON s.coleta_id = c.id
            WHERE TRUE {filtro_totais}
            GROUP BY c.ano_orcamento
        ),
        empresas AS (
            SELECT c.ano_orcamento, COUNT(DISTINCT f.documento)::integer
                       AS quantidade_empresas_cnpj
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_fornecedor f
              ON f.coleta_id = c.id
            WHERE f.tipo_documento = 'CNPJ'
              AND f.documento <> '(sem documento)' {filtro_empresas}
            GROUP BY c.ano_orcamento
        ),
        serie AS (
            SELECT t.*, COALESCE(e.quantidade_empresas_cnpj, 0)
                              AS quantidade_empresas_cnpj,
                   LAG(t.ano_orcamento) OVER (ORDER BY t.ano_orcamento)
                       AS ano_anterior,
                   LAG(t.total_pago) OVER (ORDER BY t.ano_orcamento)
                       AS total_ano_anterior
            FROM totais t
            LEFT JOIN empresas e USING (ano_orcamento)
        )
        SELECT ano_orcamento, total_pago::text AS total_pago,
               quantidade_pagamentos, municipios_com_coleta,
               quantidade_empresas_cnpj,
               CASE WHEN ano_anterior = ano_orcamento - 1
                    THEN (total_pago - total_ano_anterior)::text END
                   AS variacao_absoluta,
               CASE WHEN ano_anterior = ano_orcamento - 1
                          AND total_ano_anterior <> 0
                    THEN ROUND(
                        (total_pago - total_ano_anterior) /
                        total_ano_anterior * 100, 2
                    ) END AS variacao_percentual
        FROM serie
        ORDER BY ano_orcamento
        LIMIT %s OFFSET %s
        """,
        tuple(parametros_empresas) + (limit, offset),
    )
    for row in rows:
        row["variacao_percentual"] = _percentual_resposta(
            row["variacao_percentual"]
        )
    return _serializar_analise(
        _filtros_resposta(
            None, ano_inicio, ano_fim, codigo_municipio, codigo_natureza
        ),
        cobertura,
        rows,
        limit,
        offset,
    )


@estadual_router.get(
    "/naturezas",
    response_model=AnaliseEstadualResponse[NaturezaEstadualItem],
    summary="Pagamentos por natureza de despesa",
)
def pagamentos_por_natureza(
    ano: int | None = Query(default=None, ge=2000, le=2100),
    ano_inicio: int | None = Query(default=None, ge=2000, le=2100),
    ano_fim: int | None = Query(default=None, ge=2000, le=2100),
    codigo_municipio: str | None = Query(default=None, min_length=3, max_length=3),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Valor, participação no total filtrado e pagamentos por elemento."""
    _validar_municipio_estadual(codigo_municipio)
    cte, parametros = _cte_coletas_estaduais(
        ano, ano_inicio, ano_fim, codigo_municipio
    )
    cobertura = _cobertura_estadual(cte, parametros, codigo_municipio)
    rows = _linhas(
        cte
        + """,
        por_natureza AS (
            SELECT s.elemento_despesa AS codigo_natureza,
                   n.nome_natureza,
                   SUM(s.valor_pago) AS total_pago,
                   SUM(s.quantidade_pagamentos)::bigint AS quantidade_pagamentos
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_categoria s
              ON s.coleta_id = c.id
            LEFT JOIN compra_livre.dim_natureza_despesa n
              ON n.codigo_natureza = s.elemento_despesa
            GROUP BY s.elemento_despesa, n.nome_natureza
        )
        SELECT codigo_natureza, nome_natureza,
               total_pago::text AS total_pago, quantidade_pagamentos,
               ROUND(total_pago / NULLIF(SUM(total_pago) OVER (), 0) * 100, 2)
                   AS participacao_percentual
        FROM por_natureza
        ORDER BY total_pago DESC, codigo_natureza
        LIMIT %s OFFSET %s
        """,
        parametros + (limit, offset),
    )
    for row in rows:
        row["participacao_percentual"] = _percentual_resposta(
            row["participacao_percentual"]
        )
    return _serializar_analise(
        _filtros_resposta(ano, ano_inicio, ano_fim, codigo_municipio),
        cobertura,
        rows,
        limit,
        offset,
        _OBSERVACAO_ESTADUAL
        + " Naturezas sem nome no catálogo são retornadas com nome_natureza nulo.",
    )


@estadual_router.get(
    "/naturezas/evolucao",
    response_model=AnaliseEstadualResponse[EvolucaoNaturezaEstadualItem],
    summary="Evolução anual dos pagamentos por natureza",
)
def evolucao_naturezas(
    ano_inicio: int | None = Query(default=None, ge=2000, le=2100),
    ano_fim: int | None = Query(default=None, ge=2000, le=2100),
    codigo_municipio: str | None = Query(default=None, min_length=3, max_length=3),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    limit: int = Query(default=250, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Série anual por natureza, participação e variação contra o ano anterior."""
    _validar_municipio_estadual(codigo_municipio)
    _validar_natureza_estadual(codigo_natureza)
    cte, parametros = _cte_coletas_estaduais(
        None, ano_inicio, ano_fim, codigo_municipio
    )
    cobertura = _cobertura_estadual(cte, parametros, codigo_municipio)
    filtro = _filtro_natureza("s", codigo_natureza, parametros_lista := list(parametros))
    rows = _linhas(
        cte
        + f""",
        por_natureza AS (
            SELECT c.ano_orcamento, s.elemento_despesa AS codigo_natureza,
                   n.nome_natureza, SUM(s.valor_pago) AS total_pago,
                   SUM(s.quantidade_pagamentos)::bigint AS quantidade_pagamentos
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_categoria s
              ON s.coleta_id = c.id
            LEFT JOIN compra_livre.dim_natureza_despesa n
              ON n.codigo_natureza = s.elemento_despesa
            WHERE TRUE {filtro}
            GROUP BY c.ano_orcamento, s.elemento_despesa, n.nome_natureza
        ),
        totais_anuais AS (
            SELECT c.ano_orcamento, SUM(s.valor_pago) AS total_anual
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_categoria s
              ON s.coleta_id = c.id
            GROUP BY c.ano_orcamento
        ),
        serie AS (
            SELECT p.*, t.total_anual,
                   LAG(p.ano_orcamento) OVER (
                       PARTITION BY p.codigo_natureza ORDER BY p.ano_orcamento
                   ) AS ano_anterior,
                   LAG(p.total_pago) OVER (
                       PARTITION BY p.codigo_natureza ORDER BY p.ano_orcamento
                   ) AS total_ano_anterior
            FROM por_natureza p
            JOIN totais_anuais t USING (ano_orcamento)
        )
        SELECT ano_orcamento, codigo_natureza, nome_natureza,
               total_pago::text AS total_pago, quantidade_pagamentos,
               ROUND(
                   total_pago / NULLIF(total_anual, 0) * 100,
                   2
               ) AS participacao_percentual,
               CASE WHEN ano_anterior = ano_orcamento - 1
                    THEN (total_pago - total_ano_anterior)::text END
                   AS variacao_absoluta,
               CASE WHEN ano_anterior = ano_orcamento - 1
                          AND total_ano_anterior <> 0
                    THEN ROUND(
                        (total_pago - total_ano_anterior) /
                        total_ano_anterior * 100, 2
                    ) END AS variacao_percentual
        FROM serie
        ORDER BY ano_orcamento, total_pago DESC, codigo_natureza
        LIMIT %s OFFSET %s
        """,
        tuple(parametros_lista) + (limit, offset),
    )
    for row in rows:
        row["participacao_percentual"] = _percentual_resposta(
            row["participacao_percentual"]
        )
        row["variacao_percentual"] = _percentual_resposta(
            row["variacao_percentual"]
        )
    return _serializar_analise(
        _filtros_resposta(
            None, ano_inicio, ano_fim, codigo_municipio, codigo_natureza
        ),
        cobertura,
        rows,
        limit,
        offset,
    )


@estadual_router.get(
    "/fornecedores/localizacao",
    response_model=AnaliseEstadualResponse[LocalizacaoFornecedorItem],
    summary="Pagamentos por UF do fornecedor",
)
def pagamentos_por_localizacao_fornecedor(
    ano: int | None = Query(default=None, ge=2000, le=2100),
    ano_inicio: int | None = Query(default=None, ge=2000, le=2100),
    ano_fim: int | None = Query(default=None, ge=2000, le=2100),
    codigo_municipio: str | None = Query(default=None, min_length=3, max_length=3),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Distribui pagamentos por UF cadastral; desconhecidos ficam em categorias próprias."""
    _validar_municipio_estadual(codigo_municipio)
    _validar_natureza_estadual(codigo_natureza)
    cte, parametros = _cte_coletas_estaduais(
        ano, ano_inicio, ano_fim, codigo_municipio
    )
    cobertura = _cobertura_estadual(cte, parametros, codigo_municipio)
    parametros_consulta = list(parametros)
    filtro = _filtro_natureza(
        "f", codigo_natureza, parametros_consulta
    )
    rows = _linhas(
        cte
        + f""",
        por_localizacao AS (
            SELECT CASE
                       WHEN f.tipo_documento <> 'CNPJ' OR f.tipo_documento IS NULL
                           THEN 'DOCUMENTO_NAO_CNPJ'
                       WHEN NULLIF(BTRIM(e.uf_empresa), '') IS NULL
                           THEN 'SEM_UF'
                       WHEN UPPER(BTRIM(e.uf_empresa)) = 'CE' THEN 'CE'
                       ELSE 'OUTRA_UF'
                   END AS classificacao_localizacao,
                   CASE
                       WHEN f.tipo_documento = 'CNPJ'
                           THEN NULLIF(UPPER(BTRIM(e.uf_empresa)), '')
                       ELSE NULL
                   END AS uf_empresa,
                   SUM(f.valor_pago) AS total_pago,
                   SUM(f.quantidade_pagamentos)::bigint AS quantidade_pagamentos,
                   COUNT(DISTINCT CASE WHEN f.tipo_documento = 'CNPJ'
                                       THEN f.documento END)::integer
                       AS quantidade_empresas
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_fornecedor f
              ON f.coleta_id = c.id
            LEFT JOIN compra_livre.dim_empresa e
              ON f.tipo_documento = 'CNPJ' AND e.cnpj = f.documento
            WHERE TRUE {filtro}
            GROUP BY 1, 2
        )
        SELECT classificacao_localizacao, uf_empresa,
               total_pago::text AS total_pago, quantidade_pagamentos,
               quantidade_empresas,
               ROUND(total_pago / NULLIF(SUM(total_pago) OVER (), 0) * 100, 2)
                   AS participacao_percentual
        FROM por_localizacao
        ORDER BY total_pago DESC, classificacao_localizacao, uf_empresa
        LIMIT %s OFFSET %s
        """,
        tuple(parametros_consulta) + (limit, offset),
    )
    for row in rows:
        row["participacao_percentual"] = _percentual_resposta(
            row["participacao_percentual"]
        )
    return _serializar_analise(
        _filtros_resposta(
            ano, ano_inicio, ano_fim, codigo_municipio, codigo_natureza
        ),
        cobertura,
        rows,
        limit,
        offset,
        _OBSERVACAO_ESTADUAL
        + " UF da empresa vem do cadastro dim_empresa (endereço cadastral atual); "
        "DOCUMENTO_NAO_CNPJ e SEM_UF são mantidos no denominador.",
    )


@estadual_router.get(
    "/municipios",
    response_model=AnaliseEstadualResponse[MunicipioRankingItem],
    summary="Ranking de municípios compradores",
)
def ranking_municipios_estadual(
    ano: int | None = Query(default=None, ge=2000, le=2100),
    ano_inicio: int | None = Query(default=None, ge=2000, le=2100),
    ano_fim: int | None = Query(default=None, ge=2000, le=2100),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    ordenar_por: Literal[
        "valor_pago", "quantidade_pagamentos", "quantidade_empresas",
        "valor_fornecedores_ce", "valor_fornecedores_outras_ufs",
    ] = "valor_pago",
    ordem: Literal["asc", "desc"] = "desc",
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Municípios compradores com total, participação e CNPJs fornecedores."""
    _validar_natureza_estadual(codigo_natureza)
    cte, parametros = _cte_coletas_estaduais(
        ano, ano_inicio, ano_fim, None
    )
    cobertura = _cobertura_estadual(cte, parametros, None)
    parametros_totais = list(parametros)
    filtro_totais = _filtro_natureza(
        "s", codigo_natureza, parametros_totais
    )
    parametros_empresas = list(parametros_totais)
    filtro_empresas = _filtro_natureza(
        "f", codigo_natureza, parametros_empresas
    )
    parametros_localizacao = list(parametros_empresas)
    filtro_localizacao = _filtro_natureza(
        "f", codigo_natureza, parametros_localizacao
    )
    order_column = {
        "valor_pago": "m.total_pago",
        "quantidade_pagamentos": "m.quantidade_pagamentos",
        "quantidade_empresas": "m.quantidade_empresas",
        "valor_fornecedores_ce": "m.valor_fornecedores_ce",
        "valor_fornecedores_outras_ufs": "m.valor_fornecedores_outras_ufs",
    }[ordenar_por]
    direction = "ASC" if ordem == "asc" else "DESC"
    rows = _linhas(
        cte
        + f""",
        totais_municipio AS (
            SELECT c.codigo_municipio, SUM(s.valor_pago) AS total_pago,
                   SUM(s.quantidade_pagamentos)::bigint AS quantidade_pagamentos
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_categoria s
              ON s.coleta_id = c.id
            WHERE TRUE {filtro_totais}
            GROUP BY c.codigo_municipio
        ),
        empresas_municipio AS (
            SELECT c.codigo_municipio,
                   COUNT(DISTINCT f.documento)::integer AS quantidade_empresas
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_fornecedor f
              ON f.coleta_id = c.id
            WHERE f.tipo_documento = 'CNPJ'
              AND f.documento <> '(sem documento)' {filtro_empresas}
            GROUP BY c.codigo_municipio
        ),
        localizacao_municipio AS (
            SELECT c.codigo_municipio,
                   SUM(f.valor_pago) FILTER (
                       WHERE f.tipo_documento = 'CNPJ'
                         AND UPPER(BTRIM(e.uf_empresa)) = 'CE'
                   ) AS valor_fornecedores_ce,
                   COUNT(DISTINCT f.documento) FILTER (
                       WHERE f.tipo_documento = 'CNPJ'
                         AND UPPER(BTRIM(e.uf_empresa)) = 'CE'
                   )::integer AS quantidade_empresas_ce,
                   SUM(f.valor_pago) FILTER (
                       WHERE f.tipo_documento = 'CNPJ'
                         AND NULLIF(BTRIM(e.uf_empresa), '') IS NOT NULL
                         AND UPPER(BTRIM(e.uf_empresa)) <> 'CE'
                   ) AS valor_fornecedores_outras_ufs,
                   COUNT(DISTINCT f.documento) FILTER (
                       WHERE f.tipo_documento = 'CNPJ'
                         AND NULLIF(BTRIM(e.uf_empresa), '') IS NOT NULL
                         AND UPPER(BTRIM(e.uf_empresa)) <> 'CE'
                   )::integer AS quantidade_empresas_outras_ufs,
                   SUM(f.valor_pago) FILTER (
                       WHERE f.tipo_documento = 'CNPJ'
                         AND NULLIF(BTRIM(e.uf_empresa), '') IS NULL
                   ) AS valor_fornecedores_sem_uf,
                   COUNT(DISTINCT f.documento) FILTER (
                       WHERE f.tipo_documento = 'CNPJ'
                         AND NULLIF(BTRIM(e.uf_empresa), '') IS NULL
                   )::integer AS quantidade_empresas_sem_uf,
                   SUM(f.valor_pago) FILTER (
                       WHERE f.tipo_documento IS DISTINCT FROM 'CNPJ'
                   ) AS valor_documentos_nao_cnpj
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_fornecedor f
              ON f.coleta_id = c.id
            LEFT JOIN compra_livre.dim_empresa e
              ON f.tipo_documento = 'CNPJ' AND e.cnpj = f.documento
            WHERE TRUE {filtro_localizacao}
            GROUP BY c.codigo_municipio
        ),
        municipios AS (
            SELECT t.codigo_municipio, d.nome AS municipio,
                   t.total_pago, t.quantidade_pagamentos,
                   COALESCE(e.quantidade_empresas, 0) AS quantidade_empresas,
                   COALESCE(l.valor_fornecedores_ce, 0) AS valor_fornecedores_ce,
                   COALESCE(l.quantidade_empresas_ce, 0) AS quantidade_empresas_ce,
                   COALESCE(l.valor_fornecedores_outras_ufs, 0)
                       AS valor_fornecedores_outras_ufs,
                   COALESCE(l.quantidade_empresas_outras_ufs, 0)
                       AS quantidade_empresas_outras_ufs,
                   COALESCE(l.valor_fornecedores_sem_uf, 0)
                       AS valor_fornecedores_sem_uf,
                   COALESCE(l.quantidade_empresas_sem_uf, 0)
                       AS quantidade_empresas_sem_uf,
                   COALESCE(l.valor_documentos_nao_cnpj, 0)
                       AS valor_documentos_nao_cnpj
            FROM totais_municipio t
            LEFT JOIN compra_livre.dim_municipio d
              ON d.codigo_municipio = t.codigo_municipio
            LEFT JOIN empresas_municipio e
              ON e.codigo_municipio = t.codigo_municipio
            LEFT JOIN localizacao_municipio l
              ON l.codigo_municipio = t.codigo_municipio
        )
        SELECT m.codigo_municipio, m.municipio, m.total_pago::text AS total_pago,
               m.quantidade_pagamentos, m.quantidade_empresas,
               m.valor_fornecedores_ce::text AS valor_fornecedores_ce,
               m.quantidade_empresas_ce,
               m.valor_fornecedores_outras_ufs::text
                   AS valor_fornecedores_outras_ufs,
               m.quantidade_empresas_outras_ufs,
               m.valor_fornecedores_sem_uf::text AS valor_fornecedores_sem_uf,
               m.quantidade_empresas_sem_uf,
               m.valor_documentos_nao_cnpj::text AS valor_documentos_nao_cnpj,
               ROUND(m.total_pago / NULLIF(SUM(m.total_pago) OVER (), 0) * 100, 2)
                   AS participacao_estadual_percentual
        FROM municipios m
        ORDER BY {order_column} {direction}, m.codigo_municipio
        LIMIT %s OFFSET %s
        """,
        tuple(parametros_localizacao) + (limit, offset),
    )
    for row in rows:
        row["participacao_estadual_percentual"] = _percentual_resposta(
            row["participacao_estadual_percentual"]
        )
    return _serializar_analise(
        _filtros_resposta(
            ano, ano_inicio, ano_fim, None, codigo_natureza
        ),
        cobertura,
        rows,
        limit,
        offset,
    )


@estadual_router.get(
    "/municipios/evolucao",
    response_model=AnaliseEstadualResponse[EvolucaoMunicipioItem],
    summary="Evolução anual dos pagamentos por município",
)
def evolucao_municipios(
    ano_inicio: int | None = Query(default=None, ge=2000, le=2100),
    ano_fim: int | None = Query(default=None, ge=2000, le=2100),
    codigo_municipio: str | None = Query(default=None, min_length=3, max_length=3),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    limit: int = Query(default=250, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Valores por município e exercício, participação anual e variação interanual."""
    _validar_municipio_estadual(codigo_municipio)
    _validar_natureza_estadual(codigo_natureza)
    cte, parametros = _cte_coletas_estaduais(
        None, ano_inicio, ano_fim, None
    )
    cte_cobertura, parametros_cobertura = _cte_coletas_estaduais(
        None, ano_inicio, ano_fim, codigo_municipio
    )
    cobertura = _cobertura_estadual(
        cte_cobertura, parametros_cobertura, codigo_municipio
    )
    parametros_totais = list(parametros)
    filtro_totais = _filtro_natureza(
        "s", codigo_natureza, parametros_totais
    )
    parametros_empresas = list(parametros_totais)
    filtro_empresas = _filtro_natureza(
        "f", codigo_natureza, parametros_empresas
    )
    rows = _linhas(
        cte
        + f""",
        totais AS (
            SELECT c.ano_orcamento, c.codigo_municipio,
                   SUM(s.valor_pago) AS total_pago,
                   SUM(s.quantidade_pagamentos)::bigint AS quantidade_pagamentos
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_categoria s
              ON s.coleta_id = c.id
            WHERE TRUE {filtro_totais}
            GROUP BY c.ano_orcamento, c.codigo_municipio
        ),
        empresas AS (
            SELECT c.ano_orcamento, c.codigo_municipio,
                   COUNT(DISTINCT f.documento)::integer AS quantidade_empresas
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_fornecedor f
              ON f.coleta_id = c.id
            WHERE f.tipo_documento = 'CNPJ'
              AND f.documento <> '(sem documento)' {filtro_empresas}
            GROUP BY c.ano_orcamento, c.codigo_municipio
        ),
        serie AS (
            SELECT t.*, d.nome AS municipio,
                   COALESCE(e.quantidade_empresas, 0) AS quantidade_empresas
            FROM totais t
            LEFT JOIN compra_livre.dim_municipio d
              ON d.codigo_municipio = t.codigo_municipio
            LEFT JOIN empresas e
              ON e.ano_orcamento = t.ano_orcamento
             AND e.codigo_municipio = t.codigo_municipio
        ),
        evolucao AS (
            SELECT s.*,
                   LAG(s.ano_orcamento) OVER (
                       PARTITION BY s.codigo_municipio ORDER BY s.ano_orcamento
                   ) AS ano_anterior,
                   LAG(s.total_pago) OVER (
                       PARTITION BY s.codigo_municipio ORDER BY s.ano_orcamento
                   ) AS total_ano_anterior
            FROM serie s
        ),
        municipio_metricas AS (
            SELECT ano_orcamento, codigo_municipio, municipio,
                   total_pago, quantidade_pagamentos, quantidade_empresas,
                   ROUND(
                       total_pago /
                           NULLIF(SUM(total_pago) OVER (
                               PARTITION BY ano_orcamento
                           ), 0) * 100,
                       2
                   ) AS participacao_estadual_percentual,
                   CASE WHEN ano_anterior = ano_orcamento - 1
                        THEN (total_pago - total_ano_anterior)::text END
                       AS variacao_absoluta,
                   CASE WHEN ano_anterior = ano_orcamento - 1
                              AND total_ano_anterior <> 0
                        THEN ROUND(
                            (total_pago - total_ano_anterior) /
                            total_ano_anterior * 100, 2
                        ) END AS variacao_percentual
            FROM evolucao
        )
        SELECT ano_orcamento, codigo_municipio, municipio,
               total_pago::text AS total_pago, quantidade_pagamentos,
               quantidade_empresas,
               participacao_estadual_percentual, variacao_absoluta,
               variacao_percentual
        FROM municipio_metricas
        WHERE (%s::text IS NULL OR codigo_municipio = %s)
        ORDER BY ano_orcamento, total_pago DESC, codigo_municipio
        LIMIT %s OFFSET %s
        """,
        tuple(parametros_empresas)
        + (codigo_municipio, codigo_municipio, limit, offset),
    )
    for row in rows:
        row["participacao_estadual_percentual"] = _percentual_resposta(
            row["participacao_estadual_percentual"]
        )
        row["variacao_percentual"] = _percentual_resposta(
            row["variacao_percentual"]
        )
    return _serializar_analise(
        _filtros_resposta(
            None, ano_inicio, ano_fim, codigo_municipio, codigo_natureza
        ),
        cobertura,
        rows,
        limit,
        offset,
    )


@estadual_router.get(
    "/fornecedores",
    response_model=AnaliseEstadualResponse[FornecedorRankingItem],
    summary="Ranking de empresas fornecedoras",
)
def ranking_fornecedores_estadual(
    ano: int | None = Query(default=None, ge=2000, le=2100),
    ano_inicio: int | None = Query(default=None, ge=2000, le=2100),
    ano_fim: int | None = Query(default=None, ge=2000, le=2100),
    codigo_municipio: str | None = Query(default=None, min_length=3, max_length=3),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    ordenar_por: Literal["valor_pago", "quantidade_pagamentos", "municipios"] = "valor_pago",
    ordem: Literal["asc", "desc"] = "desc",
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Ranking de CNPJs, com pagamentos, municípios atendidos e participação acumulada."""
    _validar_municipio_estadual(codigo_municipio)
    _validar_natureza_estadual(codigo_natureza)
    cte, parametros_base = _cte_coletas_estaduais(
        ano, ano_inicio, ano_fim, codigo_municipio
    )
    cobertura = _cobertura_estadual(cte, parametros_base, codigo_municipio)
    parametros = list(parametros_base)
    filtro = _filtro_natureza("f", codigo_natureza, parametros)
    order_column = {
        "valor_pago": "valor_pago",
        "quantidade_pagamentos": "quantidade_pagamentos",
        "municipios": "quantidade_municipios",
    }[ordenar_por]
    direction = "ASC" if ordem == "asc" else "DESC"
    rows = _linhas(
        cte
        + f""",
        empresas AS (
            SELECT f.documento AS cnpj,
                   COALESCE(MAX(e.razao_social), MAX(f.nome_negociante))
                       AS empresa,
                   SUM(f.valor_pago) AS valor_pago,
                   SUM(f.quantidade_pagamentos)::bigint AS quantidade_pagamentos,
                   COUNT(DISTINCT c.codigo_municipio)::integer
                       AS quantidade_municipios
            FROM coletas c
            JOIN compra_livre.resumo_pagamento_fornecedor f
              ON f.coleta_id = c.id
            LEFT JOIN compra_livre.dim_empresa e ON e.cnpj = f.documento
            WHERE f.tipo_documento = 'CNPJ'
              AND f.documento <> '(sem documento)' {filtro}
            GROUP BY f.documento
        ),
        classificadas AS (
            SELECT empresas.*,
                   SUM(valor_pago) OVER () AS total_estadual,
                   SUM(valor_pago) OVER (
                       ORDER BY valor_pago DESC, cnpj
                       ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                   ) AS acumulado,
                   ROW_NUMBER() OVER (
                       ORDER BY valor_pago DESC, cnpj
                   ) AS posicao
            FROM empresas
        )
        SELECT cnpj, empresa, valor_pago::text AS valor_pago,
               quantidade_pagamentos, quantidade_municipios,
               ROUND(valor_pago / NULLIF(total_estadual, 0) * 100, 2)
                   AS participacao_entre_empresas_percentual,
               ROUND(acumulado / NULLIF(total_estadual, 0) * 100, 2)
                   AS participacao_acumulada_entre_empresas_percentual,
               posicao AS posicao_por_valor
        FROM classificadas
        ORDER BY {order_column} {direction}, cnpj
        LIMIT %s OFFSET %s
        """,
        tuple(parametros) + (limit, offset),
    )
    for row in rows:
        row["participacao_entre_empresas_percentual"] = _percentual_resposta(
            row["participacao_entre_empresas_percentual"]
        )
        row["participacao_acumulada_entre_empresas_percentual"] = (
            _percentual_resposta(
                row["participacao_acumulada_entre_empresas_percentual"]
            )
        )
    return _serializar_analise(
        _filtros_resposta(
            ano, ano_inicio, ano_fim, codigo_municipio, codigo_natureza
        ),
        cobertura,
        rows,
        limit,
        offset,
        _OBSERVACAO_ESTADUAL
        + " O ranking de empresas conta apenas documentos identificados como CNPJ.",
    )


def _cte_pagamentos_brutos() -> str:
    return """
        pagamentos_validos AS MATERIALIZED (
            SELECT c.codigo_municipio, c.ano_orcamento, c.id AS coleta_id,
                   p.data_nota_pagamento, p.valor_nota_pagamento,
                   p.codigo_orgao, e.elemento_despesa,
                   o.nome_orgao
            FROM coletas c
            JOIN compra_livre.fato_pagamento_despesa p
              ON p.codigo_municipio = c.codigo_municipio
             AND p.exercicio_orcamento = c.exercicio_orcamento
            JOIN compra_livre.fato_empenho_despesa e
              ON e.codigo_municipio = p.codigo_municipio
             AND e.exercicio_orcamento = p.exercicio_orcamento
             AND e.codigo_orgao = p.codigo_orgao
             AND e.codigo_unidade_orcamentaria = p.codigo_unidade_orcamentaria
             AND e.data_emissao_empenho = p.data_emissao_empenho
             AND e.numero_empenho = p.numero_empenho
            JOIN compra_livre.dim_orgao_tce o
              ON o.codigo_municipio = p.codigo_municipio
             AND o.exercicio_orcamento = p.exercicio_orcamento
             AND o.codigo_orgao = p.codigo_orgao
            WHERE p.estado_de_estornado = '0'
              AND p.valor_nota_pagamento IS NOT NULL
              AND p.data_nota_pagamento IS NOT NULL
              AND p.codigo_orgao <> ALL(c.orgaos_excluidos)
              AND e.elemento_despesa = ANY(%s)
              AND p.data_nota_pagamento >=
                  TO_DATE(c.referencia_pagamentos_inicio || '01', 'YYYYMMDD')
              AND p.data_nota_pagamento <= (
                  DATE_TRUNC(
                      'month',
                      TO_DATE(c.referencia_pagamentos_fim || '01', 'YYYYMMDD')
                  ) + INTERVAL '1 month - 1 day'
              )::date
        )
    """


@estadual_router.get(
    "/mensal",
    response_model=AnaliseEstadualResponse[PagamentoMensalItem],
    summary="Pagamentos por mês e ano",
)
def pagamentos_mensais(
    ano: int | None = Query(
        default=None,
        ge=2000,
        le=2100,
        description="Exercício orçamentário da coleta; a série usa a data efetiva da nota.",
    ),
    ano_inicio: int | None = Query(default=None, ge=2000, le=2100),
    ano_fim: int | None = Query(default=None, ge=2000, le=2100),
    codigo_municipio: str | None = Query(default=None, min_length=3, max_length=3),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Agrupa notas válidas pelo ano/mês da data de pagamento."""
    _validar_municipio_estadual(codigo_municipio)
    _validar_natureza_estadual(codigo_natureza)
    cte, parametros_base = _cte_coletas_estaduais(
        ano, ano_inicio, ano_fim, codigo_municipio
    )
    cobertura = _cobertura_estadual(cte, parametros_base, codigo_municipio)
    parametros = list(parametros_base) + [list(NATUREZAS_DESPESA)]
    filtro = _filtro_natureza("p", codigo_natureza, parametros)
    rows = _linhas(
        cte
        + ","
        + _cte_pagamentos_brutos()
        + f"""
        ,mensal AS (
            SELECT DATE_TRUNC('month', p.data_nota_pagamento)::date AS mes_inicio,
                   SUM(p.valor_nota_pagamento) AS total_pago,
                   COUNT(*)::bigint AS quantidade_pagamentos
            FROM pagamentos_validos p
            WHERE TRUE {filtro}
            GROUP BY DATE_TRUNC('month', p.data_nota_pagamento)
        )
        SELECT EXTRACT(YEAR FROM p.mes_inicio)::integer AS ano_pagamento,
               EXTRACT(MONTH FROM p.mes_inicio)::integer AS mes,
               TO_CHAR(p.mes_inicio, 'YYYY-MM')
                   AS periodo,
               p.total_pago::text AS total_pago,
               p.quantidade_pagamentos
        FROM mensal p
        ORDER BY p.mes_inicio
        LIMIT %s OFFSET %s
        """,
        tuple(parametros) + (limit, offset),
    )
    return _serializar_analise(
        _filtros_resposta(
            ano, ano_inicio, ano_fim, codigo_municipio, codigo_natureza
        ),
        cobertura,
        rows,
        limit,
        offset,
        _OBSERVACAO_ESTADUAL
        + " ano_orcamento filtra as coletas; ano_pagamento/mes derivam da data da nota.",
    )


@estadual_router.get(
    "/orgaos",
    response_model=AnaliseEstadualResponse[OrgaoRankingItem],
    summary="Ranking de órgãos públicos",
)
def ranking_orgaos_estadual(
    ano: int | None = Query(default=None, ge=2000, le=2100),
    ano_inicio: int | None = Query(default=None, ge=2000, le=2100),
    ano_fim: int | None = Query(default=None, ge=2000, le=2100),
    codigo_municipio: str | None = Query(default=None, min_length=3, max_length=3),
    codigo_natureza: str | None = Query(default=None, min_length=2, max_length=2),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Ranking por órgão identificado no empenho; órgãos excluídos pela coleta não entram."""
    _validar_municipio_estadual(codigo_municipio)
    _validar_natureza_estadual(codigo_natureza)
    cte, parametros_base = _cte_coletas_estaduais(
        ano, ano_inicio, ano_fim, codigo_municipio
    )
    cobertura = _cobertura_estadual(cte, parametros_base, codigo_municipio)
    parametros = list(parametros_base) + [list(NATUREZAS_DESPESA)]
    filtro = _filtro_natureza("p", codigo_natureza, parametros)
    rows = _linhas(
        cte
        + ","
        + _cte_pagamentos_brutos()
        + f"""
        SELECT p.codigo_municipio, p.ano_orcamento, p.codigo_orgao,
               MAX(p.nome_orgao) AS nome_orgao,
               SUM(p.valor_nota_pagamento)::text AS total_pago,
               COUNT(*)::bigint AS quantidade_pagamentos
        FROM pagamentos_validos p
        WHERE TRUE {filtro}
        GROUP BY p.codigo_municipio, p.ano_orcamento, p.codigo_orgao
        ORDER BY SUM(p.valor_nota_pagamento) DESC,
                 p.codigo_municipio, p.ano_orcamento, p.codigo_orgao
        LIMIT %s OFFSET %s
        """,
        tuple(parametros) + (limit, offset),
    )
    return _serializar_analise(
        _filtros_resposta(
            ano, ano_inicio, ano_fim, codigo_municipio, codigo_natureza
        ),
        cobertura,
        rows,
        limit,
        offset,
        _OBSERVACAO_ESTADUAL
        + " A dimensão dim_orgao_tce fornece a identificação disponível.",
    )


app.include_router(estadual_router)
