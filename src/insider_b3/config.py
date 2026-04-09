from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    base_dir: Path = Path(__file__).resolve().parents[2]
    data_dir: Path = base_dir / "data"
    raw_dir: Path = data_dir / "raw"
    processed_dir: Path = data_dir / "processed"
    cache_dir: Path = data_dir / "cache"
    export_dir: Path = data_dir / "exports"

    # endpoints públicos (podem mudar ao longo do tempo)
    cvm_base_url: str = "https://dados.cvm.gov.br"
    b3_listed_url: str = (
        "https://www.b3.com.br/data/files/"
        "B6/17/2D/4A/6BB6A710F8D0A0A7AC094EA8/"
        "Empresas_Listadas.csv"
    )

    request_timeout_sec: int = 30
    user_agent: str = "insider-b3-monitor/0.1"


settings = Settings()
