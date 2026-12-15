import sys
from pathlib import Path

import pytest

PASTA_APP = Path(__file__).resolve().parent.parent / "aplicacao"
sys.path.insert(0, str(PASTA_APP))

if not (PASTA_APP / "modelo" / "modelo.joblib").exists():
    pytest.skip("Treine o modelo antes: python aplicacao/ml/treina_modelo.py",
                allow_module_level=True)

from app import app  # noqa: E402

EXEMPLO = {
    "valor_titulo": 4200, "prazo_dias": 30, "tempo_cliente_meses": 24,
    "qtd_titulos_12m": 10, "pct_atraso_12m": 20, "uso_limite_pct": 60,
    "forma_pagamento": "boleto", "segmento": "varejo",
}


@pytest.fixture
def cliente():
    app.config["TESTING"] = True
    return app.test_client()


def test_saude(cliente):
    assert cliente.get("/saude").get_json()["modelo_carregado"] is True


def test_previsao_json(cliente):
    resposta = cliente.post("/api/v1/prever", json=EXEMPLO)
    corpo = resposta.get_json()
    assert resposta.status_code == 200
    assert 0 <= corpo["probabilidade_atraso"] <= 1
    assert corpo["faixa_risco"] in {"baixo", "medio", "alto"}


def test_historico_ruim_aumenta_risco(cliente):
    bom = cliente.post("/api/v1/prever", json={**EXEMPLO, "pct_atraso_12m": 0}).get_json()
    ruim = cliente.post("/api/v1/prever", json={**EXEMPLO, "pct_atraso_12m": 80}).get_json()
    assert ruim["probabilidade_atraso"] > bom["probabilidade_atraso"]


def test_validacao(cliente):
    resposta = cliente.post("/api/v1/prever", json={**EXEMPLO, "prazo_dias": -5, "segmento": "x"})
    assert resposta.status_code == 400
    assert len(resposta.get_json()["erros"]) == 2


def test_pagina(cliente):
    assert cliente.get("/").status_code == 200
    resposta = cliente.post("/", data={k: str(v) for k, v in EXEMPLO.items()})
    assert "Probabilidade de atraso" in resposta.get_data(as_text=True)
