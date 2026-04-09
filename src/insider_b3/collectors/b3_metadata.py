from __future__ import annotations

import logging

import pandas as pd

from insider_b3.config import settings
from insider_b3.utils.http import HttpClient

logger = logging.getLogger(__name__)


class B3MetadataCollector:
    def __init__(self, http: HttpClient | None = None):
        self.http = http or HttpClient()

    def fetch(self) -> pd.DataFrame:
        try:
            raw = self.http.get(settings.b3_listed_url).content
            df = pd.read_csv(pd.io.common.BytesIO(raw), sep=";", encoding="latin-1")
            return self.normalize(df)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Falha ao carregar base B3 (%s).", exc)
            return pd.DataFrame(columns=["ticker", "empresa", "setor"])

    @staticmethod
    def normalize(df: pd.DataFrame) -> pd.DataFrame:
        out = pd.DataFrame()
        for source, target in [
            ("Código", "ticker"),
            ("Nome de Pregão", "empresa"),
            ("Setor", "setor"),
        ]:
            if source in df.columns:
                out[target] = df[source]
        return out.drop_duplicates(subset=["ticker"])
