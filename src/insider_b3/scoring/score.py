from __future__ import annotations

import numpy as np
import pandas as pd


def calcular_score_insider(df_empresas: pd.DataFrame) -> pd.DataFrame:
    out = df_empresas.copy()

    def norm(col: str) -> pd.Series:
        s = out[col].fillna(0)
        denom = s.max() if s.max() else 1
        return (s / denom).clip(0, 1)

    compra_controlador = norm("compras_controlador")
    recompra_companhia = norm("compras_companhia")
    recorrencia = norm("compras_recorrentes")
    ausencia_vendas = 1 - norm("volume_total_vendido")
    fluxo_relativo = norm("fluxo_liquido_insiders")

    score = (
        0.30 * compra_controlador
        + 0.25 * recompra_companhia
        + 0.15 * recorrencia
        + 0.10 * ausencia_vendas
        + 0.20 * fluxo_relativo
    )

    out["score_confiança_insider"] = np.round(score * 100, 2)
    out["ranking_acumulacao"] = out["score_confiança_insider"].rank(ascending=False, method="min")
    return out.sort_values("score_confiança_insider", ascending=False)
