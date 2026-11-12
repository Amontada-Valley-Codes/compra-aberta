from decimal import Decimal

from fastapi.testclient import TestClient

from src import api


def _cobertura():
    return {
        "municipios_com_coleta": 2,
        "municipios_cadastrados": 184,
        "percentual_municipios_cobertos": 1.09,
        "coletas_consideradas": 2,
        "anos_orcamento": [2024, 2025],
        "janelas_referencia_pagamentos": ["202401-202412"],
        "quantidade_pendencias": 0,
    }


def _skip_filter_validation(monkeypatch):
    monkeypatch.setattr(api, "_validar_municipio_estadual", lambda _: None)
    monkeypatch.setattr(api, "_validar_natureza_estadual", lambda _: None)


def test_rotas_estaduais_estao_documentadas_no_openapi():
    resposta = TestClient(api.app).get("/openapi.json")

    assert resposta.status_code == 200
    paths = resposta.json()["paths"]
    assert {
        "/api/v1/estadual/resumo",
        "/api/v1/estadual/anos",
        "/api/v1/estadual/naturezas",
        "/api/v1/estadual/naturezas/evolucao",
        "/api/v1/estadual/fornecedores/localizacao",
        "/api/v1/estadual/municipios",
        "/api/v1/estadual/municipios/evolucao",
        "/api/v1/estadual/fornecedores",
        "/api/v1/estadual/mensal",
        "/api/v1/estadual/orgaos",
    }.issubset(paths)
    anos_response = paths["/api/v1/estadual/anos"]["get"]["responses"]["200"][
        "content"
    ]["application/json"]["schema"]
    anos_schema = resposta.json()["components"]["schemas"][
        anos_response["$ref"].rsplit("/", 1)[-1]
    ]
    item_schema_ref = anos_schema["properties"]["data"]["items"]["$ref"]
    item_schema = resposta.json()["components"]["schemas"][
        item_schema_ref.rsplit("/", 1)[-1]
    ]
    assert {
        "ano_orcamento",
        "total_pago",
        "quantidade_pagamentos",
        "variacao_absoluta",
        "variacao_percentual",
    }.issubset(item_schema["properties"])


def test_resumo_estadual_expõe_cobertura_e_concentracao(monkeypatch):
    _skip_filter_validation(monkeypatch)
    consultas = []

    def linhas(sql, parametros):
        consultas.append((sql, parametros))
        if "janelas_referencia_pagamentos" in sql:
            return [_cobertura()]
        return [{
            "total_pago": "100.0000",
            "quantidade_pagamentos": 20,
            "quantidade_empresas_cnpj": 11,
            "quantidade_naturezas": 3,
            "valor_top_10_empresas": "75.0000",
        }]

    monkeypatch.setattr(api, "_linhas", linhas)
    resposta = TestClient(api.app).get(
        "/api/v1/estadual/resumo",
        params={"ano": 2025, "codigo_natureza": "30"},
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["total_pago"] == "100.0000"
    assert corpo["quantidade_pagamentos"] == 20
    assert corpo["quantidade_empresas_cnpj"] == 11
    assert corpo["concentracao_top_10_empresas_percentual"] == 75.0
    assert corpo["cobertura"]["percentual_municipios_cobertos"] == 1.09
    assert "s.elemento_despesa = %s" in consultas[1][0]
    assert "f.elemento_despesa = %s" in consultas[1][0]
    assert consultas[1][1] == (2025, "30", "30")


def test_anos_expõe_variacoes_calculadas_no_banco(monkeypatch):
    _skip_filter_validation(monkeypatch)
    consultas = []

    def linhas(sql, parametros):
        consultas.append((sql, parametros))
        if "janelas_referencia_pagamentos" in sql:
            return [_cobertura()]
        return [
            {
                "ano_orcamento": 2024,
                "total_pago": "100.0000",
                "quantidade_pagamentos": 10,
                "municipios_com_coleta": 2,
                "quantidade_empresas_cnpj": 5,
                "variacao_absoluta": None,
                "variacao_percentual": None,
            },
            {
                "ano_orcamento": 2025,
                "total_pago": "125.0000",
                "quantidade_pagamentos": 12,
                "municipios_com_coleta": 2,
                "quantidade_empresas_cnpj": 6,
                "variacao_absoluta": "25.0000",
                "variacao_percentual": Decimal("25.00"),
            },
        ]

    monkeypatch.setattr(api, "_linhas", linhas)
    resposta = TestClient(api.app).get(
        "/api/v1/estadual/anos",
        params={"ano_inicio": 2024, "ano_fim": 2025, "codigo_natureza": "30"},
    )

    assert resposta.status_code == 200
    data = resposta.json()["data"]
    assert data[0]["variacao_absoluta"] is None
    assert data[1]["variacao_absoluta"] == "25.0000"
    assert data[1]["variacao_percentual"] == 25.0
    assert "LAG(t.total_pago)" in consultas[1][0]
    assert consultas[1][1] == (2024, 2025, "30", "30", 100, 0)


def test_mensal_usa_notas_nao_estornadas_e_natureza_do_empenho(monkeypatch):
    _skip_filter_validation(monkeypatch)
    consultas = []

    def linhas(sql, parametros):
        consultas.append((sql, parametros))
        if "janelas_referencia_pagamentos" in sql:
            return [_cobertura()]
        return [{
            "ano_pagamento": 2025,
            "mes": 3,
            "periodo": "2025-03",
            "total_pago": "42.5000",
            "quantidade_pagamentos": 2,
        }]

    monkeypatch.setattr(api, "_linhas", linhas)
    resposta = TestClient(api.app).get(
        "/api/v1/estadual/mensal",
        params={"ano": 2025, "codigo_natureza": "39"},
    )

    assert resposta.status_code == 200
    assert resposta.json()["data"][0]["total_pago"] == "42.5000"
    sql, parametros = consultas[1]
    assert "p.estado_de_estornado = '0'" in sql
    assert "JOIN compra_livre.fato_empenho_despesa e" in sql
    assert "e.elemento_despesa = ANY(%s)" in sql
    assert "p.codigo_orgao <> ALL(c.orgaos_excluidos)" in sql
    assert "p.elemento_despesa = %s" in sql
    assert parametros[0] == 2025
    assert parametros[1] == list(api.NATUREZAS_DESPESA)
    assert parametros[2] == "39"


def test_ranking_municipal_join_nao_usa_coluna_ambigua(monkeypatch):
    consultas = []

    def linhas(sql, parametros):
        consultas.append((sql, parametros))
        if "janelas_referencia_pagamentos" in sql:
            return [_cobertura()]
        return []

    monkeypatch.setattr(api, "_linhas", linhas)
    resposta = TestClient(api.app).get(
        "/api/v1/estadual/municipios", params={"ano": 2025, "limit": 1}
    )

    assert resposta.status_code == 200
    sql = consultas[1][0]
    assert "LEFT JOIN empresas_municipio e\n              ON e.codigo_municipio = t.codigo_municipio" in sql
    assert "LEFT JOIN localizacao_municipio l\n              ON l.codigo_municipio = t.codigo_municipio" in sql


def test_evolucao_municipal_nao_exige_campos_de_localizacao(monkeypatch):
    def linhas(sql, parametros):
        if "janelas_referencia_pagamentos" in sql:
            return [_cobertura()]
        return [{
            "ano_orcamento": 2025,
            "codigo_municipio": "004",
            "municipio": "ACARAU",
            "total_pago": "10.0000",
            "quantidade_pagamentos": 2,
            "quantidade_empresas": 1,
            "participacao_estadual_percentual": 1.0,
            "variacao_absoluta": None,
            "variacao_percentual": None,
        }]

    monkeypatch.setattr(api, "_linhas", linhas)
    resposta = TestClient(api.app).get(
        "/api/v1/estadual/municipios/evolucao",
        params={"ano_inicio": 2025, "ano_fim": 2025},
    )

    assert resposta.status_code == 200
    assert resposta.json()["data"][0]["codigo_municipio"] == "004"


def test_evolucao_natureza_usa_total_anual_sem_filtro_de_natureza(monkeypatch):
    _skip_filter_validation(monkeypatch)
    consultas = []

    def linhas(sql, parametros):
        consultas.append((sql, parametros))
        if "janelas_referencia_pagamentos" in sql:
            return [_cobertura()]
        return [{
            "ano_orcamento": 2025,
            "codigo_natureza": "30",
            "nome_natureza": "MATERIAL DE CONSUMO",
            "total_pago": "25.0000",
            "quantidade_pagamentos": 1,
            "participacao_percentual": 25.0,
            "variacao_absoluta": None,
            "variacao_percentual": None,
        }]

    monkeypatch.setattr(api, "_linhas", linhas)
    resposta = TestClient(api.app).get(
        "/api/v1/estadual/naturezas/evolucao",
        params={"ano_inicio": 2025, "ano_fim": 2025, "codigo_natureza": "30"},
    )

    assert resposta.status_code == 200
    assert resposta.json()["data"][0]["participacao_percentual"] == 25.0
    sql = consultas[1][0]
    assert "totais_anuais AS" in sql
    assert "JOIN totais_anuais t USING (ano_orcamento)" in sql
    assert "total_pago / NULLIF(total_anual, 0)" in sql
    assert "WHERE TRUE  AND s.elemento_despesa = %s" in sql


def test_evolucao_municipal_preserva_denominador_estadual_com_filtro(monkeypatch):
    _skip_filter_validation(monkeypatch)
    consultas = []

    def linhas(sql, parametros):
        consultas.append((sql, parametros))
        if "janelas_referencia_pagamentos" in sql:
            return [_cobertura()]
        return [{
            "ano_orcamento": 2025,
            "codigo_municipio": "004",
            "municipio": "ACARAU",
            "total_pago": "25.0000",
            "quantidade_pagamentos": 1,
            "quantidade_empresas": 1,
            "participacao_estadual_percentual": 0.25,
            "variacao_absoluta": None,
            "variacao_percentual": None,
        }]

    monkeypatch.setattr(api, "_linhas", linhas)
    resposta = TestClient(api.app).get(
        "/api/v1/estadual/municipios/evolucao",
        params={
            "ano_inicio": 2025,
            "ano_fim": 2025,
            "codigo_municipio": "004",
            "codigo_natureza": "30",
        },
    )

    assert resposta.status_code == 200
    assert resposta.json()["data"][0]["participacao_estadual_percentual"] == 0.25
    sql, parametros = consultas[1]
    assert "WHERE posicao = 1" in sql
    assert "municipio_metricas AS" in sql
    assert "SUM(total_pago) OVER (" in sql
    assert "WHERE (%s::text IS NULL OR codigo_municipio = %s)" in sql
    assert sql.index("WHERE (%s::text IS NULL OR codigo_municipio = %s)") > sql.index(
        "FROM municipio_metricas"
    )
    assert parametros == (2025, 2025, "30", "30", "004", "004", 250, 0)


def test_rejeita_filtros_de_ano_conflitantes_sem_consultar_banco(monkeypatch):
    monkeypatch.setattr(
        api,
        "_linhas",
        lambda *_: (_ for _ in ()).throw(AssertionError("não deve consultar")),
    )

    resposta = TestClient(api.app).get(
        "/api/v1/estadual/resumo",
        params={"ano": 2025, "ano_inicio": 2024},
    )

    assert resposta.status_code == 400
    assert "Use ano ou ano_inicio/ano_fim" in resposta.json()["detail"]


def test_rejeita_natureza_fora_do_universo_apurado(monkeypatch):
    monkeypatch.setattr(
        api,
        "_linhas",
        lambda *_: (_ for _ in ()).throw(AssertionError("não deve consultar")),
    )

    resposta = TestClient(api.app).get(
        "/api/v1/estadual/mensal",
        params={"ano": 2025, "codigo_natureza": "99"},
    )

    assert resposta.status_code == 400
    assert resposta.json()["detail"] == (
        "codigo_natureza não está entre as naturezas apuradas"
    )


def test_rejeita_municipio_inexistente_no_filtro(monkeypatch):
    monkeypatch.setattr(api, "_linhas", lambda *_: [])

    resposta = TestClient(api.app).get(
        "/api/v1/estadual/resumo",
        params={"ano": 2025, "codigo_municipio": "999"},
    )

    assert resposta.status_code == 400
    assert resposta.json()["detail"] == "codigo_municipio não cadastrado no Ceará"


def test_rejeita_paginacao_invalida_e_metodos_nao_suportados():
    client = TestClient(api.app)
    paginacao = client.get(
        "/api/v1/estadual/municipios", params={"limit": 0}
    )
    metodo = client.post("/api/v1/estadual/municipios")

    assert paginacao.status_code == 422
    assert metodo.status_code == 405
