"""Descarga y procesamiento del IPC de Lima Metropolitana (BCRP) para soles constantes 2025."""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd

from scraper.config import (
    BASE_IPC_YEAR,
    BCRP_IPC_SERIES,
    BCRP_IPC_URL_TEMPLATE,
    DATA_PROCESSED_DIR,
    SERIES_START_YEAR,
)
from scraper.http_client import PoliteHttpClient

logger = logging.getLogger(__name__)


def fetch_ipc_lima(
    start_year: int = SERIES_START_YEAR,
    end_year: int = 2026,
    base_year: int = BASE_IPC_YEAR,
    http: PoliteHttpClient | None = None,
    out_path: Path | None = None,
) -> pd.DataFrame:
    """Descarga la serie mensual PN38705PM del BCRP y calcula promedios anuales y deflactor."""
    client = http or PoliteHttpClient()
    url = BCRP_IPC_URL_TEMPLATE.format(
        series=BCRP_IPC_SERIES, start_year=start_year, end_year=end_year
    )
    resp = client.get(url)
    payload = resp.json()
    periods = payload.get("periods", [])
    if not periods:
        raise ValueError("Respuesta vacía de la API del BCRP para IPC Lima")

    rows = []
    for item in periods:
        name = str(item.get("name", ""))
        vals = item.get("values", [])
        m = re.search(r"(\d{4})$", name)
        if not m or not vals:
            continue
        raw_val = str(vals[0]).strip()
        if raw_val in ("", "n.d.", "null", "None"):
            continue
        rows.append({"anio": int(m.group(1)), "periodo": name, "ipc": float(raw_val)})

    df_m = pd.DataFrame(rows)
    if df_m.empty:
        raise ValueError("No se encontraron observaciones numéricas de IPC Lima en BCRP")

    df_y = (
        df_m.groupby("anio", as_index=False)
        .agg(ipc_promedio=("ipc", "mean"), meses_disponibles=("ipc", "count"))
        .sort_values("anio")
    )
    base_rows = df_y[df_y["anio"] == base_year]
    if base_rows.empty:
        raise ValueError(f"Año base {base_year} ausente en la serie IPC BCRP")
    ipc_base = float(base_rows["ipc_promedio"].iloc[0])

    df_y["ipc_promedio"] = df_y["ipc_promedio"].round(4)
    df_y["deflactor_2025"] = (ipc_base / df_y["ipc_promedio"]).round(6)
    df_y["serie_bcrp"] = BCRP_IPC_SERIES
    df_y["base_constante"] = base_year

    dest = out_path or (DATA_PROCESSED_DIR / "ipc_lima_bcrp.csv")
    dest.parent.mkdir(parents=True, exist_ok=True)
    df_y.to_csv(dest, index=False, encoding="utf-8")
    logger.info("IPC BCRP guardado en %s (%d años)", dest, len(df_y))
    return df_y
