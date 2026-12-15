"""
Treina o modelo de risco de atraso de títulos a receber.

Etapas:
1. Gera (ou lê) o dataset sintético.
2. Separa 80% para treino e 20% para teste, mantendo a proporção de atrasos.
3. Compara dois algoritmos com validação cruzada de 5 dobras (métrica ROC AUC):
   regressão logística (simples e explicável) e gradient boosting em histogramas.
4. Treina o vencedor no conjunto de treino e mede no conjunto de teste.
5. Calcula a importância de cada variável por permutação.
6. Salva o pipeline em modelo/modelo.joblib e as métricas em modelo/metricas.json.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss,
                             confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import (StratifiedKFold, cross_val_predict, cross_val_score,
                                     train_test_split)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gera_dados import SEMENTE, gerar  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
PASTA_MODELO = RAIZ / "modelo"

NUMERICAS = ["valor_titulo", "prazo_dias", "tempo_cliente_meses",
             "qtd_titulos_12m", "pct_atraso_12m", "uso_limite_pct"]
CATEGORICAS = ["forma_pagamento", "segmento"]
ALVO = "atrasou"


def montar_pipeline(estimador) -> Pipeline:
    preparo = ColumnTransformer([
        ("num", StandardScaler(), NUMERICAS),
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAS),
    ])
    return Pipeline([("preparo", preparo), ("modelo", estimador)])


def main() -> None:
    caminho_csv = RAIZ / "dados" / "titulos.csv"
    df = pd.read_csv(caminho_csv) if caminho_csv.exists() else gerar()

    X, y = df[NUMERICAS + CATEGORICAS], df[ALVO]
    X_treino, X_teste, y_treino, y_teste = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=SEMENTE)

    candidatos = {
        "regressao_logistica": LogisticRegression(max_iter=2000),
        "gradient_boosting": HistGradientBoostingClassifier(
            learning_rate=0.05, max_iter=300, max_leaf_nodes=15,
            l2_regularization=1.0, random_state=SEMENTE),
    }
    dobras = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEMENTE)
    resultados_cv = {}
    for nome, estimador in candidatos.items():
        notas = cross_val_score(montar_pipeline(estimador), X_treino, y_treino,
                                cv=dobras, scoring="roc_auc")
        resultados_cv[nome] = {"roc_auc_media": round(notas.mean(), 4),
                               "roc_auc_desvio": round(notas.std(), 4)}
        print(f"{nome}: ROC AUC {notas.mean():.4f} ± {notas.std():.4f}")

    vencedor = max(resultados_cv, key=lambda n: resultados_cv[n]["roc_auc_media"])

    # Limiar de decisão: em vez de usar 0,5 fixo, escolhe o corte que maximiza o F1
    # usando previsões fora da amostra (cross_val_predict) apenas no treino.
    proba_cv = cross_val_predict(montar_pipeline(candidatos[vencedor]), X_treino, y_treino,
                                 cv=dobras, method="predict_proba")[:, 1]
    cortes = np.arange(0.10, 0.71, 0.01)
    LIMIAR = float(round(max(cortes, key=lambda c: f1_score(y_treino, proba_cv >= c)), 2))
    print(f"Limiar escolhido: {LIMIAR}")

    pipeline = montar_pipeline(candidatos[vencedor]).fit(X_treino, y_treino)

    proba = pipeline.predict_proba(X_teste)[:, 1]
    previsto = (proba >= LIMIAR).astype(int)
    vn, fp, fn, vp = confusion_matrix(y_teste, previsto).ravel()

    importancia = permutation_importance(pipeline, X_teste, y_teste, scoring="roc_auc",
                                         n_repeats=5, random_state=SEMENTE)
    ranking = sorted(zip(X_teste.columns, importancia.importances_mean),
                     key=lambda par: par[1], reverse=True)

    metricas = {
        "modelo_escolhido": vencedor,
        "treinado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "versao_scikit_learn": sklearn.__version__,
        "qtd_treino": int(len(X_treino)),
        "qtd_teste": int(len(X_teste)),
        "taxa_atraso_base": round(float(y.mean()), 4),
        "validacao_cruzada": resultados_cv,
        "teste": {
            "roc_auc": round(roc_auc_score(y_teste, proba), 4),
            "precisao_media_pr": round(average_precision_score(y_teste, proba), 4),
            "brier": round(brier_score_loss(y_teste, proba), 4),
            "limiar": LIMIAR,
            "precisao": round(precision_score(y_teste, previsto), 4),
            "recall": round(recall_score(y_teste, previsto), 4),
            "f1": round(f1_score(y_teste, previsto), 4),
            "matriz_confusao": {"verdadeiro_negativo": int(vn), "falso_positivo": int(fp),
                                "falso_negativo": int(fn), "verdadeiro_positivo": int(vp)},
        },
        "importancia_variaveis": {nome: round(float(valor), 4) for nome, valor in ranking},
    }

    PASTA_MODELO.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": pipeline, "metricas": metricas, "limiar": LIMIAR,
                 "colunas": NUMERICAS + CATEGORICAS}, PASTA_MODELO / "modelo.joblib")
    (PASTA_MODELO / "metricas.json").write_text(
        json.dumps(metricas, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Vencedor: {vencedor} | ROC AUC no teste: {metricas['teste']['roc_auc']}")
    print(f"Modelo salvo em {PASTA_MODELO / 'modelo.joblib'}")


if __name__ == "__main__":
    np.set_printoptions(suppress=True)
    main()
