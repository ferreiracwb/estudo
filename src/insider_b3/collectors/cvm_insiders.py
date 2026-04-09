from __future__ import annotations

import io
import logging
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

from insider_b3.config import settings
from insider_b3.utils.http import HttpClient

logger = logging.getLogger(__name__)

NEGOCIACAO_DIR = (
    "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/NEGOC_ACOES/"
    "DADOS/"
)


class CvmInsiderCollector:
    def __init__(self, http: HttpClient | None = None):
        self.http = http or HttpClient()

    def _list_zip_files(self) -> list[str]:
        html = self.http.get(NEGOCIACAO_DIR).text
        soup = BeautifulSoup(html, "html.parser")
        zips: list[str] = []
        for link in soup.find_all("a"):
            href = (link.get("href") or "").strip()
            if href.lower().endswith(".zip"):
                zips.append(href)
        return sorted(set(zips))

    def _download_zip(self, zip_name: str) -> bytes:
        url = f"{NEGOCIACAO_DIR}{zip_name}"
        return self.http.get(url).content

    def fetch_incremental(self, last_year: int | None = None) -> pd.DataFrame:
        try:
            zip_files = self._list_zip_files()
        except Exception as exc:  # noqa: BLE001
            logger.exception("Falha ao listar arquivos CVM: %s", exc)
            return pd.DataFrame()

        if last_year:
            zip_files = [z for z in zip_files if str(last_year) in z]

        all_frames: list[pd.DataFrame] = []
        for zip_name in zip_files[-6:]:
            try:
                content = self._download_zip(zip_name)
                all_frames.extend(self._extract_csv_frames(content))
            except Exception as exc:  # noqa: BLE001
                logger.warning("Falha no arquivo %s: %s", zip_name, exc)

        if not all_frames:
            return pd.DataFrame()
        df = pd.concat(all_frames, ignore_index=True)
        return self.normalize(df)

    def _extract_csv_frames(self, content: bytes) -> list[pd.DataFrame]:
        frames: list[pd.DataFrame] = []
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            for name in archive.namelist():
                if not name.lower().endswith(".csv"):
                    continue
                raw = archive.read(name)
                frame = pd.read_csv(io.BytesIO(raw), sep=";", encoding="latin-1")
                frames.append(frame)
        return frames

    def normalize(self, df: pd.DataFrame) -> pd.DataFrame:
        rename_map = {
            "Codigo_CVM": "codigo_cvm",
            "Codigo_Negociacao": "ticker",
            "Data_Negocio": "data",
            "Tipo_Movimentacao": "operacao",
            "Quantidade": "quantidade",
            "Preco": "preco",
            "Nome_Investidor": "investidor",
            "Cargo": "cargo",
            "Tipo": "tipo_negociacao",
        }
        cols = {c: rename_map[c] for c in df.columns if c in rename_map}
        out = df.rename(columns=cols).copy()
        for needed in ["ticker", "data", "operacao", "quantidade", "preco", "cargo"]:
            if needed not in out.columns:
                out[needed] = None

        out["data"] = pd.to_datetime(out["data"], errors="coerce")
        out["quantidade"] = pd.to_numeric(out["quantidade"], errors="coerce").fillna(0)
        out["preco"] = pd.to_numeric(out["preco"], errors="coerce").fillna(0)
        out["valor_total"] = out["quantidade"] * out["preco"]
        out["operacao"] = out["operacao"].astype(str).str.upper()

        out["tipo_insider"] = out["cargo"].map(_classificar_tipo_insider).fillna("OUTROS")
        out["updated_at"] = datetime.utcnow()
        return out


def _classificar_tipo_insider(cargo: str | float | None) -> str:
    if cargo is None:
        return "OUTROS"
    c = str(cargo).upper()
    if "CONTROL" in c:
        return "CONTROLADOR"
    if "CONSEL" in c:
        return "CONSELHO"
    if "DIRETOR" in c:
        return "DIRETORIA"
    if "COMPANHIA" in c or "TESOURARIA" in c:
        return "COMPANHIA"
    return "OUTROS"


def save_raw(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
