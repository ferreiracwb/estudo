from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class SummaryWindow:
    days: int
    column_name: str


WINDOWS = [
    SummaryWindow(30, "fluxo_30d"),
    SummaryWindow(90, "fluxo_90d"),
    SummaryWindow(180, "fluxo_180d"),
]


def preparar_base(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["is_compra"] = out["operacao"].str.contains("COMPRA", na=False)
    out["is_venda"] = out["operacao"].str.contains("VENDA", na=False)
    out["valor_compra"] = np.where(out["is_compra"], out["valor_total"], 0)
    out["valor_venda"] = np.where(out["is_venda"], out["valor_total"], 0)
    out["fluxo_liquido"] = out["valor_compra"] - out["valor_venda"]
    return out


def resumo_por_empresa(df: pd.DataFrame) -> pd.DataFrame:
    agg = (
        df.groupby("ticker", dropna=False)
        .agg(
            volume_total_comprado=("valor_compra", "sum"),
            volume_total_vendido=("valor_venda", "sum"),
            fluxo_liquido_insiders=("fluxo_liquido", "sum"),
            preco_medio_compras=("preco", lambda s: s[df.loc[s.index, "is_compra"]].mean()),
            preco_medio_vendas=("preco", lambda s: s[df.loc[s.index, "is_venda"]].mean()),
            numero_operacoes=("operacao", "count"),
            compras_controlador=("valor_compra", lambda s: s[df.loc[s.index, "tipo_insider"] == "CONTROLADOR"].sum()),
            compras_companhia=("valor_compra", lambda s: s[df.loc[s.index, "tipo_insider"] == "COMPANHIA"].sum()),
        )
        .reset_index()
    )

    max_date = df["data"].max()
    for window in WINDOWS:
        start = max_date - pd.Timedelta(days=window.days)
        win_df = df[df["data"] >= start]
        window_flux = win_df.groupby("ticker")["fluxo_liquido"].sum()
        agg[window.column_name] = agg["ticker"].map(window_flux).fillna(0)

    agg["compras_recorrentes"] = (
        df[df["is_compra"]]
        .groupby(["ticker", pd.Grouper(key="data", freq="M")])["valor_compra"]
        .sum()
        .gt(0)
        .groupby("ticker")
        .sum()
        .reindex(agg["ticker"])
        .fillna(0)
        .values
    )

    return agg.sort_values("fluxo_liquido_insiders", ascending=False)


def detectar_mudanca_tendencia(df: pd.DataFrame) -> pd.DataFrame:
    series = (
        df.groupby(["ticker", pd.Grouper(key="data", freq="W")])["fluxo_liquido"]
        .sum()
        .reset_index()
        .sort_values(["ticker", "data"])
    )
    series["media_4w"] = series.groupby("ticker")["fluxo_liquido"].transform(
        lambda s: s.rolling(4, min_periods=2).mean()
    )
    series["media_12w"] = series.groupby("ticker")["fluxo_liquido"].transform(
        lambda s: s.rolling(12, min_periods=4).mean()
    )
    series["mudou_tendencia"] = (
        (series["media_4w"] > 0) & (series["media_12w"] <= 0)
    ) | ((series["media_4w"] < 0) & (series["media_12w"] >= 0))
    return series
