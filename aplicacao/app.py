"""
API de risco de atraso de títulos a receber.

Rotas:
  GET  /                 página com formulário
  POST /                 envia o formulário e mostra o resultado
  POST /api/v1/prever    recebe JSON e devolve a probabilidade de atraso
  GET  /api/v1/modelo    devolve as métricas do modelo em produção
  GET  /saude            verificação simples de funcionamento
"""
from pathlib import Path

import joblib
import pandas as pd
from flask import Flask, jsonify, render_template, request

CAMINHO_MODELO = Path(__file__).resolve().parent / "modelo" / "modelo.joblib"

CAMPOS = {
    # nome: (tipo, mínimo, máximo, rótulo)
    "valor_titulo": (float, 1, 10_000_000, "Valor do título (R$)"),
    "prazo_dias": (int, 1, 365, "Prazo de pagamento (dias)"),
    "tempo_cliente_meses": (int, 0, 600, "Tempo de relacionamento (meses)"),
    "qtd_titulos_12m": (int, 0, 1000, "Títulos nos últimos 12 meses"),
    "pct_atraso_12m": (float, 0, 100, "Percentual pago em atraso nos últimos 12 meses (%)"),
    "uso_limite_pct": (float, 0, 120, "Uso do limite de crédito (%)"),
}
OPCOES = {
    "forma_pagamento": ["boleto", "pix", "cartao", "deposito"],
    "segmento": ["varejo", "industria", "servicos", "governo"],
}

app = Flask(__name__)
artefato = joblib.load(CAMINHO_MODELO) if CAMINHO_MODELO.exists() else None


def validar(dados: dict) -> tuple[dict, list[str]]:
    """Converte e valida os campos. Percentuais chegam de 0 a 100 e viram fração."""
    linha, erros = {}, []
    for nome, (tipo, minimo, maximo, rotulo) in CAMPOS.items():
        bruto = dados.get(nome)
        try:
            valor = tipo(str(bruto).replace(",", "."))
        except (TypeError, ValueError):
            erros.append(f"{rotulo}: valor ausente ou inválido.")
            continue
        if not minimo <= valor <= maximo:
            erros.append(f"{rotulo}: deve ficar entre {minimo} e {maximo}.")
        linha[nome] = valor / 100 if nome.endswith("_pct") or nome.startswith("pct_") else valor
    for nome, opcoes in OPCOES.items():
        valor = str(dados.get(nome, "")).strip().lower()
        if valor not in opcoes:
            erros.append(f"{nome}: use uma das opções {', '.join(opcoes)}.")
        linha[nome] = valor
    return linha, erros


def prever(linha: dict) -> dict:
    limiar = artefato["limiar"]
    proba = float(artefato["pipeline"].predict_proba(pd.DataFrame([linha]))[0, 1])
    if proba >= 0.5:
        faixa = "alto"
    elif proba >= limiar:
        faixa = "medio"
    else:
        faixa = "baixo"
    return {
        "probabilidade_atraso": round(proba, 4),
        "faixa_risco": faixa,
        "alerta": proba >= limiar,
        "limiar": limiar,
        "modelo": artefato["metricas"]["modelo_escolhido"],
    }


def modelo_indisponivel():
    return jsonify(erro="Modelo não encontrado. Rode python ml/treina_modelo.py."), 503


@app.get("/saude")
def saude():
    return jsonify(status="ok", modelo_carregado=artefato is not None)


@app.get("/api/v1/modelo")
def info_modelo():
    if artefato is None:
        return modelo_indisponivel()
    return jsonify(artefato["metricas"])


@app.post("/api/v1/prever")
def api_prever():
    if artefato is None:
        return modelo_indisponivel()
    linha, erros = validar(request.get_json(silent=True) or {})
    if erros:
        return jsonify(erros=erros), 400
    return jsonify(prever(linha))


@app.route("/", methods=["GET", "POST"])
def pagina():
    resultado, erros, valores = None, [], request.form.to_dict()
    if request.method == "POST":
        if artefato is None:
            erros = ["Modelo não encontrado. Rode python ml/treina_modelo.py."]
        else:
            linha, erros = validar(valores)
            if not erros:
                resultado = prever(linha)
    metricas = artefato["metricas"] if artefato else None
    return render_template("index.html", campos=CAMPOS, opcoes=OPCOES, valores=valores,
                           resultado=resultado, erros=erros, metricas=metricas)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
