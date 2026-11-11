from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException

from src import api
from src.transform.naturezas import NATUREZAS_DESPESA


def test_pagamentos_outros_portes_agrega_por_categoria_municipio_e_mes(monkeypatch):
    consultas = []
    monkeypatch.setattr(api, "_linhas", lambda sql, params: consultas.append((sql, params)) or [
        {
            "codigo_municipio": "004",
            "codigo_ibge": "2300200",
            "municipio": "ACARAU",
            "categoria_porte": "EPP",
            "periodo": "2025-01",
            "ano": 2025,
            "mes": 1,
            "quantidade_pagamentos": 2,
            "total_valor": "100.1234",
        },
        {
            "codigo_municipio": "004",
            "codigo_ibge": "2300200",
            "municipio": "ACARAU",
            "categoria_porte": "DEMAIS",
            "periodo": "2025-01",
            "ano": 2025,
            "mes": 1,
            "quantidade_pagamentos": 1,
            "total_valor": "50.0000",
        },
        {
            "codigo_municipio": "004",
            "codigo_ibge": "2300200",
            "municipio": "ACARAU",
            "categoria_porte": "EPP",
            "periodo": None,
            "ano": None,
            "mes": None,
            "quantidade_pagamentos": 1,
            "total_valor": "10.2500",
        },
        {
            "codigo_municipio": "005",
            "codigo_ibge": "2300309",
            "municipio": "ACOPIARA",
            "categoria_porte": "DEMAIS",
            "periodo": "2025-02",
            "ano": 2025,
            "mes": 2,
            "quantidade_pagamentos": 1,
            "total_valor": "39.6266",
        },
    ])

    resultado = api.pagamentos_outros_portes(
        codigo_municipio=None,
        data_inicio=None,
        data_fim=None,
        categoria_porte=None,
    )

    sql, parametros = consultas[0]
    assert "DISTINCT ON (codigo_municipio, exercicio_orcamento)" in sql
    assert "JOIN compra_livre.fato_pagamento_despesa" in sql
    assert "JOIN compra_livre.fato_empenho_despesa" in sql
    assert "JOIN compra_livre.dim_orgao_tce" in sql
    assert "JOIN compra_livre.cadastro_porte_fornecedor" in sql
    assert "cl.fonte_cadastral = c.fonte_cadastral" in sql
    assert "cl.referencia_base_cadastral = c.referencia_base_cadastral" in sql
    assert "e.data_emissao_empenho = p.data_emissao_empenho" in sql
    assert "p.estado_de_estornado = '0'" in sql
    assert "p.codigo_orgao <> ALL(c.orgaos_excluidos)" in sql
    assert "cl.porte_codigo IN ('03', '05')" in sql
    assert parametros == (list(NATUREZAS_DESPESA),)

    assert resultado["resumo"] == [
        {
            "categoria_porte": "EPP",
            "total_valor": "110.3734",
            "quantidade_pagamentos": 3,
            "percentual_valor": 55.19,
        },
        {
            "categoria_porte": "DEMAIS",
            "total_valor": "89.6266",
            "quantidade_pagamentos": 2,
            "percentual_valor": 44.81,
        },
    ]
    assert resultado["total_valor"] == "200.0000"
    assert resultado["quantidade_pagamentos"] == 5
    assert resultado["municipios"][0]["valores"] == {
        "EPP": "110.3734",
        "DEMAIS": "50.0000",
    }
    assert resultado["municipios"][0]["quantidade_pagamentos"] == 4
    assert resultado["evolucao_temporal"][-1]["periodo"] is None
    assert resultado["filtros"]["categoria_porte"] is None
    for resumo in resultado["resumo"]:
        categoria = resumo["categoria_porte"]
        assert sum(
            (Decimal(municipio["valores"][categoria]) for municipio in resultado["municipios"]),
            Decimal("0"),
        ) == Decimal(resumo["total_valor"])
        assert sum(
            (Decimal(item["total_valor"]) for item in resultado["evolucao_temporal"]
             if item["categoria_porte"] == categoria),
            Decimal("0"),
        ) == Decimal(resumo["total_valor"])
        assert sum(
            municipio["quantidade_pagamentos_por_porte"][categoria]
            for municipio in resultado["municipios"]
        ) == resumo["quantidade_pagamentos"]
        assert sum(
            item["quantidade_pagamentos"] for item in resultado["evolucao_temporal"]
            if item["categoria_porte"] == categoria
        ) == resumo["quantidade_pagamentos"]


def test_pagamentos_outros_portes_aplica_filtros_de_municipio_periodo_e_porte(monkeypatch):
    consultas = []
    monkeypatch.setattr(api, "_linhas", lambda sql, params: consultas.append((sql, params)) or [])

    api.pagamentos_outros_portes(
        codigo_municipio="004",
        data_inicio=date(2025, 1, 1),
        data_fim=date(2025, 12, 31),
        categoria_porte="EPP",
    )

    sql, parametros = consultas[0]
    assert "p.codigo_municipio = %s" in sql
    assert "p.data_nota_pagamento >= %s" in sql
    assert "p.data_nota_pagamento <= %s" in sql
    assert "cl.porte_codigo = %s" in sql
    assert parametros == (
        list(NATUREZAS_DESPESA),
        "004",
        date(2025, 1, 1),
        date(2025, 12, 31),
        "03",
    )


@pytest.mark.parametrize(
    "kwargs, mensagem",
    [
        (
            {
                "codigo_municipio": None,
                "data_inicio": None,
                "data_fim": None,
                "categoria_porte": "ME",
            },
            "categoria_porte deve ser EPP ou DEMAIS",
        ),
        (
            {
                "codigo_municipio": None,
                "data_inicio": date(2025, 12, 31),
                "data_fim": date(2025, 1, 1),
                "categoria_porte": None,
            },
            "data_inicio não pode ser posterior a data_fim",
        ),
    ],
)
def test_pagamentos_outros_portes_rejeita_filtros_invalidos(monkeypatch, kwargs, mensagem):
    monkeypatch.setattr(api, "_linhas", lambda *_: pytest.fail("não deve consultar o banco"))
    with pytest.raises(HTTPException) as erro:
        api.pagamentos_outros_portes(**kwargs)
    assert erro.value.status_code == 400
    assert erro.value.detail == mensagem


def test_pagamentos_outros_portes_retorna_zeros_sem_registros(monkeypatch):
    monkeypatch.setattr(api, "_linhas", lambda *_: [])

    resultado = api.pagamentos_outros_portes(
        codigo_municipio=None,
        data_inicio=None,
        data_fim=None,
        categoria_porte=None,
    )

    assert [linha["total_valor"] for linha in resultado["resumo"]] == [
        "0.0000",
        "0.0000",
    ]
    assert resultado["total_valor"] == "0.0000"
    assert resultado["municipios"] == []
    assert resultado["evolucao_temporal"] == []
