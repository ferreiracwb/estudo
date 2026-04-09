from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from insider_b3.config import settings
from insider_b3.pipeline import run_pipeline

st.set_page_config(layout="wide", page_title="Insider Monitor B3")
st.title("📊 Insider Monitor B3 - CVM/B3")


@st.cache_data(ttl=60 * 60)
def load_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    paths = run_pipeline()
    events = pd.read_parquet(paths["events"])
    companies = pd.read_parquet(paths["companies"])
    trend = pd.read_parquet(paths["trend"])
    return events, companies, trend


events, companies, trend = load_data()

st.sidebar.header("Filtros")
tickers = sorted([t for t in events["ticker"].dropna().unique()])
selected_ticker = st.sidebar.selectbox("Ticker", ["Todos"] + tickers)
periodo = st.sidebar.selectbox("Período", [30, 90, 180, 365], index=1)
tipo_insider = st.sidebar.multiselect(
    "Tipo insider",
    sorted(events["tipo_insider"].dropna().unique().tolist()),
)
only_buy = st.sidebar.checkbox("Apenas compras")
only_positive = st.sidebar.checkbox("Apenas fluxo positivo")

filt = events.copy()
cutoff = events["data"].max() - pd.Timedelta(days=periodo)
filt = filt[filt["data"] >= cutoff]
if selected_ticker != "Todos":
    filt = filt[filt["ticker"] == selected_ticker]
if tipo_insider:
    filt = filt[filt["tipo_insider"].isin(tipo_insider)]
if only_buy:
    filt = filt[filt["is_compra"]]
if only_positive:
    positive_tickers = companies[companies["fluxo_liquido_insiders"] > 0]["ticker"]
    filt = filt[filt["ticker"].isin(positive_tickers)]

col1, col2, col3, col4, col5 = st.columns(5)
base_company = companies if selected_ticker == "Todos" else companies[companies["ticker"] == selected_ticker]

col1.metric("Score insider médio", f"{base_company['score_confiança_insider'].mean():.1f}")
col2.metric("Fluxo líquido", f"R$ {base_company['fluxo_liquido_insiders'].sum():,.0f}")
ultima = filt[filt["is_compra"]].sort_values("data").tail(1)
col3.metric("Última compra relevante", ultima["data"].dt.strftime("%Y-%m-%d").iloc[0] if not ultima.empty else "N/A")
col4.metric("Compras controlador", f"R$ {base_company['compras_controlador'].sum():,.0f}")
col5.metric("Recompra ativa", "Sim" if base_company["compras_companhia"].sum() > 0 else "Não")

st.subheader("Tabela principal")
main_cols = [
    "tipo_insider",
    "data",
    "operacao",
    "quantidade",
    "preco",
    "valor_total",
    "tipo_negociacao",
    "ticker",
]
st.dataframe(filt[main_cols].sort_values("data", ascending=False), use_container_width=True)

c1, c2 = st.columns(2)
with c1:
    st.subheader("Compras vs vendas")
    bars = (
        filt.groupby(["ticker"])[["valor_compra", "valor_venda"]]
        .sum()
        .reset_index()
        .melt(id_vars="ticker", var_name="tipo", value_name="valor")
    )
    st.plotly_chart(px.bar(bars, x="ticker", y="valor", color="tipo", barmode="group"), use_container_width=True)

with c2:
    st.subheader("Fluxo líquido acumulado")
    line = filt.sort_values("data").copy()
    line["fluxo_acumulado"] = line.groupby("ticker")["fluxo_liquido"].cumsum()
    st.plotly_chart(px.line(line, x="data", y="fluxo_acumulado", color="ticker"), use_container_width=True)

c3, c4 = st.columns(2)
with c3:
    st.subheader("Heatmap de intensidade de compras")
    heat = (
        filt[filt["is_compra"]]
        .groupby(["ticker", pd.Grouper(key="data", freq="M")])["valor_compra"]
        .sum()
        .reset_index()
    )
    if not heat.empty:
        pivot = heat.pivot(index="ticker", columns="data", values="valor_compra").fillna(0)
        st.plotly_chart(px.imshow(pivot, aspect="auto", color_continuous_scale="Greens"), use_container_width=True)

with c4:
    st.subheader("Ranking de acumulação")
    rank = companies[["ticker", "score_confiança_insider", "ranking_acumulacao"]].sort_values("ranking_acumulacao").head(20)
    st.plotly_chart(px.bar(rank, x="ticker", y="score_confiança_insider"), use_container_width=True)

alerts = []
for ticker, grp in filt.groupby("ticker"):
    if grp["is_compra"].sum() >= 3:
        alerts.append(f"{ticker}: compras consecutivas detectadas")

if not trend.empty:
    recent_trend = trend.sort_values("data").groupby("ticker").tail(1)
    for _, row in recent_trend[recent_trend["mudou_tendencia"]].iterrows():
        alerts.append(f"{row['ticker']}: mudança de tendência no fluxo insider")

st.subheader("Alertas")
if alerts:
    for alert in alerts[:20]:
        st.warning(alert)
else:
    st.info("Nenhum alerta relevante no período filtrado.")

st.download_button(
    label="Exportar CSV",
    data=filt.to_csv(index=False).encode("utf-8"),
    file_name="insider_filtrado.csv",
    mime="text/csv",
)

st.caption(f"Arquivos gerados em: {settings.processed_dir}")
