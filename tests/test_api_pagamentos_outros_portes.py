from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src import api
from src.transform.naturezas import NATUREZAS_DESPESA


def _linha(
    mes: int,
    categoria: str,
    valor: str,
    quantidade: int,
) -> dict:
    return {
        "codigo_municipio": "004",
        "codigo_ibge": "2300200",
        "municipio": "ACARAU",
        "categoria_porte": categoria,
        "porte_codigo": "03" if categoria == "EPP" else "05",
        "periodo": f"2025-{mes:02d}",
        "ano": 2025,
        "mes": mes,
        "quantidade_pagamentos": quantidade,
        "total_valor": valor,
    }


def test_pagamentos_outros_portes_consulta_ano_e_municipio_com_12_meses(monkeypatch):
    consultas = []
    linhas = [
        _linha(mes, categoria, "0.0000", 0)
        for mes in range(1, 13)
        for categoria in ("EPP", "DEMAIS")
    ]
    linhas[0] = _linha(1, "EPP", "100.1234", 2)
    linhas[1] = _linha(1, "DEMAIS", "50.0000", 1)
    linhas[-2] = _linha(12, "EPP", "10.2500", 1)
    linhas[-1] = _linha(12, "DEMAIS", "39.6266", 1)
    monkeypatch.setattr(
        api,
        "_linhas",
        lambda sql, params: consultas.append((sql, params)) or linhas,
    )
    monkeypatch.setattr(
        api,
        "_coleta_pagamentos",
        lambda codigo_municipio, ano, coleta_id: {
            "coleta_id": 82,
            "codigo_municipio": codigo_municipio,
        },
    )

    resultado = api.pagamentos_outros_portes(
        codigo_municipio="004",
        ano=2025,
        categoria_porte=None,
    )

    sql, parametros = consultas[0]
    assert "pagamentos_filtrados AS MATERIALIZED" in sql
    assert "p.codigo_municipio = %s" in sql
    assert "p.data_nota_pagamento >= %s" in sql
    assert "p.data_nota_pagamento <= %s" in sql
    assert "JOIN compra_livre.coleta_pagamentos c" in sql
    assert "c.id = %s" in sql
    assert "JOIN compra_livre.fato_empenho_despesa" in sql
    assert "JOIN compra_livre.dim_orgao_tce" in sql
    assert "JOIN compra_livre.cadastro_porte_fornecedor" in sql
    assert "cl.fonte_cadastral = c.fonte_cadastral" in sql
    assert "cl.referencia_base_cadastral = c.referencia_base_cadastral" in sql
    assert "p.estado_de_estornado = '0'" in sql
    assert "p.codigo_orgao <> ALL(c.orgaos_excluidos)" in sql
    assert "generate_series(" in sql
    assert "VALUES ('EPP'::text), ('DEMAIS'::text)" in sql
    assert parametros == (
        "004",
        date(2025, 1, 1),
        date(2025, 12, 31),
        82,
        list(NATUREZAS_DESPESA),
        date(2025, 1, 1),
        date(2025, 12, 1),
        "004",
    )

    assert resultado["filtros"] == {
        "codigo_municipio": "004",
        "ano": 2025,
        "categoria_porte": None,
        "porte_codigo": None,
    }
    assert resultado["periodo"] == {
        "inicio": "2025-01-01",
        "fim": "2025-12-31",
    }
    assert resultado["total_valor"] == "200.0000"
    assert resultado["quantidade_pagamentos"] == 5
    assert len(resultado["evolucao_temporal"]) == 24
    assert resultado["evolucao_temporal"][0] == {
        "periodo": "2025-01",
        "ano": 2025,
        "mes": 1,
        "categoria_porte": "EPP",
        "porte_codigo": "03",
        "total_valor": "100.1234",
        "quantidade_pagamentos": 2,
    }
    assert resultado["evolucao_temporal"][1]["categoria_porte"] == "DEMAIS"
    assert resultado["evolucao_temporal"][2] == {
        "periodo": "2025-02",
        "ano": 2025,
        "mes": 2,
        "categoria_porte": "EPP",
        "porte_codigo": "03",
        "total_valor": "0.0000",
        "quantidade_pagamentos": 0,
    }
    assert resultado["evolucao_temporal"][-1] == {
        "periodo": "2025-12",
        "ano": 2025,
        "mes": 12,
        "categoria_porte": "DEMAIS",
        "porte_codigo": "05",
        "total_valor": "39.6266",
        "quantidade_pagamentos": 1,
    }
    assert resultado["municipios"][0]["codigo_municipio"] == "004"
    assert resultado["municipios"][0]["valores"] == {
        "EPP": "110.3734",
        "DEMAIS": "89.6266",
    }
    for resumo in resultado["resumo"]:
        categoria = resumo["categoria_porte"]
        assert sum(
            (
                Decimal(linha["total_valor"])
                for linha in resultado["evolucao_temporal"]
                if linha["categoria_porte"] == categoria
            ),
            Decimal("0"),
        ) == Decimal(resumo["total_valor"])


@pytest.mark.parametrize(
    "filtro, codigo",
    [("EPP", "03"), ("03", "03"), ("DEMAIS", "05"), ("05", "05")],
)
def test_pagamentos_outros_portes_filtra_por_porte(monkeypatch, filtro, codigo):
    consultas = []
    monkeypatch.setattr(api, "_linhas", lambda sql, params: consultas.append((sql, params)) or [])
    monkeypatch.setattr(
        api,
        "_coleta_pagamentos",
        lambda *_: {"coleta_id": 82},
    )

    api.pagamentos_outros_portes(
        codigo_municipio="004",
        ano=2025,
        categoria_porte=filtro,
    )

    assert "cl.porte_codigo = %s" in consultas[0][0]
    assert consultas[0][1][5] == codigo


@pytest.mark.parametrize(
    "codigo, categoria",
    [("03", "EPP"), ("05", "DEMAIS")],
)
def test_endpoint_aceita_codigo_numerico_de_porte(monkeypatch, codigo, categoria):
    monkeypatch.setattr(api, "_linhas", lambda *_: [])
    monkeypatch.setattr(
        api,
        "_coleta_pagamentos",
        lambda *_: {"coleta_id": 82},
    )

    resposta = TestClient(api.app).get(
        "/analytics/pagamentos/outros-portes",
        params={
            "codigo_municipio": "004",
            "ano": 2025,
            "categoria_porte": codigo,
        },
    )

    assert resposta.status_code == 200
    filtros = resposta.json()["filtros"]
    assert filtros["categoria_porte"] == categoria
    assert filtros["porte_codigo"] == codigo


@pytest.mark.parametrize(
    "query",
    ["", "?codigo_municipio=004", "?ano=2025"],
)
def test_pagamentos_outros_portes_exige_municipio_e_ano(query):
    resposta = TestClient(api.app).get(
        f"/analytics/pagamentos/outros-portes{query}"
    )
    assert resposta.status_code == 422


def test_pagamentos_outros_portes_rejeita_porte_me(monkeypatch):
    monkeypatch.setattr(api, "_linhas", lambda *_: pytest.fail("não deve consultar o banco"))
    with pytest.raises(HTTPException) as erro:
        api.pagamentos_outros_portes("004", 2025, "ME")
    assert erro.value.status_code == 400
    assert erro.value.detail == "categoria_porte deve ser EPP, DEMAIS, 03 ou 05"
