from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

import pandas as pd

from insider_b3.collectors.b3_metadata import B3MetadataCollector
from insider_b3.collectors.cvm_insiders import CvmInsiderCollector
from insider_b3.config import settings
from insider_b3.processing.metrics import detectar_mudanca_tendencia, preparar_base, resumo_por_empresa
from insider_b3.scoring.score import calcular_score_insider
from insider_b3.utils.cache import JsonFileCache

logger = logging.getLogger(__name__)


class InsiderPipeline:
    def __init__(self):
        self.cache = JsonFileCache(settings.cache_dir)
        self.collector = CvmInsiderCollector()
        self.b3 = B3MetadataCollector()

    def run(self) -> dict[str, Path]:
        state = self.cache.get("ingestion_state", max_age_hours=None) or {}
        last_year = state.get("last_year")

        raw = self.collector.fetch_incremental(last_year=last_year)
        if raw.empty:
            logger.warning("Sem novos dados remotos; tentando base local.")
            local_path = settings.raw_dir / "sample_insiders.csv"
            raw = pd.read_csv(local_path, parse_dates=["data"])

        enriched = preparar_base(raw)
        companies = resumo_por_empresa(enriched)
        companies = calcular_score_insider(companies)

        trend = detectar_mudanca_tendencia(enriched)
        metadata = self.b3.fetch()
        if not metadata.empty:
            companies = companies.merge(metadata, on="ticker", how="left")

        paths = {
            "events": settings.processed_dir / "insider_events.parquet",
            "companies": settings.processed_dir / "insider_companies.parquet",
            "trend": settings.processed_dir / "insider_trend.parquet",
        }
        for path in paths.values():
            path.parent.mkdir(parents=True, exist_ok=True)

        enriched.to_parquet(paths["events"], index=False)
        companies.to_parquet(paths["companies"], index=False)
        trend.to_parquet(paths["trend"], index=False)

        self.cache.set(
            "ingestion_state",
            {
                "last_run": datetime.utcnow().isoformat(),
                "last_year": datetime.utcnow().year,
                "records": int(len(enriched)),
            },
        )
        return paths


def run_pipeline() -> dict[str, Path]:
    return InsiderPipeline().run()
