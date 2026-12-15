"""
Gera um dataset sintético de títulos a receber com o rótulo "atrasou".

Por que dados sintéticos? Dados reais de contas a receber são sigilosos.
Aqui as regras de geração imitam padrões conhecidos do dia a dia financeiro
(histórico de atraso pesa muito, clientes novos são mais arriscados, boleto
atrasa mais que cartão, órgãos públicos costumam pagar fora do prazo etc.),
com ruído aleatório para que o problema não fique trivial.

A semente fixa garante que qualquer pessoa gere exatamente os mesmos dados.
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEMENTE = 42
QTD_TITULOS = 20_000

FORMAS_PAGAMENTO = ["boleto", "pix", "cartao", "deposito"]
SEGMENTOS = ["varejo", "industria", "servicos", "governo"]


def gerar(qtd: int = QTD_TITULOS, semente: int = SEMENTE) -> pd.DataFrame:
    rng = np.random.default_rng(semente)

    valor_titulo = np.round(rng.lognormal(mean=np.log(3500), sigma=0.9, size=qtd), 2)
    prazo_dias = rng.choice([7, 14, 21, 28, 30, 45, 60, 90], size=qtd,
                            p=[0.05, 0.10, 0.10, 0.15, 0.25, 0.15, 0.12, 0.08])
    tempo_cliente_meses = np.minimum(rng.exponential(scale=30, size=qtd), 180).astype(int)
    qtd_titulos_12m = rng.poisson(lam=np.clip(tempo_cliente_meses / 3, 0.2, 18))
    pct_atraso_12m = np.where(qtd_titulos_12m > 0,
                              np.round(rng.beta(1.2, 5.0, size=qtd), 3), 0.0)
    uso_limite_pct = np.round(np.clip(rng.beta(2.0, 3.0, size=qtd) * 1.2, 0, 1.2), 3)
    forma_pagamento = rng.choice(FORMAS_PAGAMENTO, size=qtd, p=[0.50, 0.25, 0.10, 0.15])
    segmento = rng.choice(SEGMENTOS, size=qtd, p=[0.40, 0.25, 0.25, 0.10])

    efeito_forma = pd.Series(forma_pagamento).map(
        {"boleto": 0.30, "pix": -0.30, "cartao": -0.80, "deposito": 0.0}).to_numpy()
    efeito_segmento = pd.Series(segmento).map(
        {"varejo": 0.20, "industria": 0.0, "servicos": 0.10, "governo": 0.60}).to_numpy()

    logito = (
        -2.3
        + 5.5 * pct_atraso_12m
        + 1.8 * (uso_limite_pct - 0.5)
        + 0.9 * (uso_limite_pct > 0.9)
        + 0.35 * np.log(valor_titulo / 3500)
        + 0.010 * (prazo_dias - 30)
        - 0.015 * np.minimum(tempo_cliente_meses, 60)
        + 0.60 * (qtd_titulos_12m == 0)
        + efeito_forma
        + efeito_segmento
        + rng.normal(0, 0.4, size=qtd)
    )
    probabilidade = 1 / (1 + np.exp(-logito))
    atrasou = rng.binomial(1, probabilidade)

    return pd.DataFrame({
        "valor_titulo": valor_titulo,
        "prazo_dias": prazo_dias,
        "tempo_cliente_meses": tempo_cliente_meses,
        "qtd_titulos_12m": qtd_titulos_12m,
        "pct_atraso_12m": pct_atraso_12m,
        "uso_limite_pct": uso_limite_pct,
        "forma_pagamento": forma_pagamento,
        "segmento": segmento,
        "atrasou": atrasou,
    })


if __name__ == "__main__":
    destino = Path(__file__).resolve().parent.parent / "dados" / "titulos.csv"
    destino.parent.mkdir(parents=True, exist_ok=True)
    df = gerar()
    df.to_csv(destino, index=False)
    print(f"{len(df)} títulos gerados em {destino} | taxa de atraso: {df['atrasou'].mean():.1%}")
