from src import api


def test_participacoes_me_locais_usa_pagamentos_da_coleta(monkeypatch):
    consultas = []
    monkeypatch.setattr(api, "_validar_codigo_natureza", lambda _: None)
    monkeypatch.setattr(
        api,
        "_coleta_pagamentos",
        lambda codigo_municipio, ano, coleta_id: {
            "coleta_id": 61,
            "codigo_municipio": codigo_municipio,
        },
    )

    def linhas(sql, parametros):
        consultas.append((sql, parametros))
        if "WITH pagamentos AS" in sql:
            return [{
                "total_fornecedores": 100,
                "fornecedores_me_locais": 10,
                "total_pagamentos": 500,
                "pagamentos_me_locais": 75,
                "total_controle": "100000.00",
                "valor_pago_me_local": "12000.00",
            }]
        return [{
            "codigo_municipio": "004",
            "municipio_consultado": "ACARAU",
            "codigo_natureza": "30",
            "nome_natureza": "MATERIAL DE CONSUMO",
            "documento": "31748439000120",
            "empresa": "Fornecedor local",
            "categoria_porte": "ME",
            "porte_codigo": "01",
            "municipio_empresa": "ACARAU",
            "uf_empresa": "CE",
            "quantidade_pagamentos": 75,
            "valor_pago": "12000.00",
        }]

    monkeypatch.setattr(api, "_linhas", linhas)

    resultado = api.participacoes_me_locais(
        codigo_municipio="004",
        codigo_natureza="30",
        ano=2025,
        coleta_id=None,
        limit=25,
        offset=10,
    )

    data_sql, data_params = consultas[0]
    summary_sql, summary_params = consultas[1]
    assert "compra_livre.resumo_pagamento_fornecedor" in data_sql
    assert "compra_livre.dim_empresa" in data_sql
    assert "f.categoria_porte = 'ME'" in data_sql
    assert "LOWER(TRIM(e.municipio_empresa)) = LOWER(TRIM(m.nome))" in data_sql
    assert "fato_participacao_empresa" not in data_sql
    assert data_params == (61, "004", "30", 25, 10)
    assert "compra_livre.resumo_pagamento_categoria" in summary_sql
    assert "compra_livre.resumo_pagamento_fornecedor" in summary_sql
    assert summary_params == (61, "30", 61, "30", 61, "004", "30")
    assert resultado["coleta_id"] == 61
    assert resultado["ano"] == 2025
    assert resultado["data"][0]["valor_pago"] == "12000.00"
    assert resultado["resumo"]["valor_pago_me_local"] == "12000.00"
    assert resultado["resumo"]["percentual_valor_pago_me_local"] == 12.0
    assert resultado["resumo"]["percentual_pagamentos_me_locais"] == 15.0
