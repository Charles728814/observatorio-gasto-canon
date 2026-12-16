"""Descarga y normalización de población oficial del INEI (distrital 2018-2026 y departamental 2012-2026)."""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd

from scraper.config import (
    DATA_PROCESSED_DIR,
    DATA_RAW_DIR,
    DEPARTMENTS,
    FOCAL_DEPARTMENTS,
    INEI_POB_DEPARTAMENTAL_URL,
    INEI_POB_DISTRITAL_URL,
    SERIES_START_YEAR,
)
from scraper.http_client import PoliteHttpClient

logger = logging.getLogger(__name__)


def _clean_inei_name(raw: object) -> str:
    txt = str(raw or "").strip()
    # Quitar notas al pie tipo " 12/", " 13/ 14/"
    txt = re.sub(r"\s+\d+/(?:\s+\d+/)*\s*$", "", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def fetch_and_parse_poblacion_distrital(
    http: PoliteHttpClient | None = None,
    raw_dir: Path = DATA_RAW_DIR,
    out_path: Path | None = None,
) -> pd.DataFrame:
    """Descarga el XLSX oficial del INEI (2018-2026) y extrae distritos de Cusco e Ica."""
    client = http or PoliteHttpClient()
    raw_path = raw_dir / "inei_poblacion_distrital_2018_2026.xlsx"
    client.download_file(INEI_POB_DISTRITAL_URL, raw_path)

    raw_df = pd.read_excel(raw_path, sheet_name=0, header=None, dtype={0: str})
    # Detectar fila de años (contiene 2018 .. 2026)
    year_row_idx = None
    year_cols: dict[int, int] = {}
    for idx in range(min(12, len(raw_df))):
        row_vals = raw_df.iloc[idx].tolist()
        found = {}
        for col_i, val in enumerate(row_vals):
            try:
                y = int(float(val))
                if 2015 <= y <= 2035:
                    found[col_i] = y
            except (TypeError, ValueError):
                continue
        if 2018 in found.values() and 2026 in found.values():
            year_row_idx = idx
            year_cols = found
            break
    if year_row_idx is None:
        raise ValueError("No se encontró fila de años 2018-2026 en el Excel distrital del INEI")

    data = raw_df.iloc[year_row_idx + 1 :].copy()
    records = []
    focal_prefixes = tuple(FOCAL_DEPARTMENTS.keys())
    for _, row in data.iterrows():
        ub = str(row.iloc[0] or "").strip()
        if not re.fullmatch(r"\d{6}", ub):
            continue
        dep = ub[:2]
        if dep not in focal_prefixes:
            continue
        # Excluir filas de total departamental (XX0000) y provincial (XXXX00)
        if ub.endswith("00"):
            continue
        dist_name = _clean_inei_name(row.iloc[1])
        for col_i, year in sorted(year_cols.items()):
            raw_val = row.iloc[col_i]
            num = pd.to_numeric(raw_val, errors="coerce")
            nota = ""
            if pd.isna(num):
                s_val = str(raw_val or "").strip()
                nota = s_val if s_val and s_val.lower() != "nan" else "sin dato"
            records.append(
                {
                    "ubigeo": ub,
                    "dep_code": dep,
                    "departamento": FOCAL_DEPARTMENTS[dep],
                    "distrito_inei": dist_name,
                    "anio": year,
                    "poblacion": int(round(float(num))) if pd.notna(num) else None,
                    "fuente": "INEI - Población proyectada al 30 de junio (2018-2026)",
                    "nota": nota,
                }
            )

    df = pd.DataFrame(records).sort_values(["ubigeo", "anio"]).reset_index(drop=True)
    if df.empty:
        raise ValueError("Sin registros de población distrital para Cusco e Ica")

    dest = out_path or (DATA_PROCESSED_DIR / "poblacion_distrital.csv")
    dest.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dest, index=False, encoding="utf-8")
    logger.info(
        "Población distrital INEI guardada en %s (%d filas, %d distritos)",
        dest,
        len(df),
        df["ubigeo"].nunique(),
    )
    return df


def _parse_lima_metro_poblacion(raw_dist_path: Path) -> dict[int, int]:
    """Extrae la población anual oficial de la provincia de Lima (150100, Lima Metropolitana)
    del Excel distrital del INEI (2018-2026) para descontarla del ámbito del GR Lima y del
    promedio nacional de Gobiernos Regionales.
    """
    raw_df = pd.read_excel(raw_dist_path, sheet_name=0, header=None, dtype={0: str})
    year_row_idx = None
    year_cols: dict[int, int] = {}
    for idx in range(min(12, len(raw_df))):
        row_vals = raw_df.iloc[idx].tolist()
        found = {}
        for col_i, val in enumerate(row_vals):
            try:
                y = int(float(val))
                if 2015 <= y <= 2035:
                    found[col_i] = y
            except (TypeError, ValueError):
                continue
        if 2018 in found.values() and 2026 in found.values():
            year_row_idx = idx
            year_cols = found
            break
    if year_row_idx is None:
        raise ValueError("No se encontró fila de años 2018-2026 en el Excel distrital del INEI")

    data = raw_df.iloc[year_row_idx + 1 :]
    matches = data[data.iloc[:, 0].astype(str).str.strip() == "150100"]
    if matches.empty:
        raise ValueError("No se encontró fila 150100 (Lima Metropolitana) en el Excel distrital del INEI")
    row = matches.iloc[0]
    out: dict[int, int] = {}
    for col_i, year in sorted(year_cols.items()):
        val = pd.to_numeric(row.iloc[col_i], errors="coerce")
        if pd.notna(val):
            out[year] = int(round(float(val)))
    return out


def fetch_and_parse_poblacion_departamental(
    http: PoliteHttpClient | None = None,
    raw_dir: Path = DATA_RAW_DIR,
    out_path: Path | None = None,
    start_year: int = SERIES_START_YEAR,
    use_local_only: bool = False,
) -> pd.DataFrame:
    """Descarga el XLSX oficial del INEI (2000-2026) por departamento y extrae 2012-2026.

    Además calcula `poblacion_gr`: población del ámbito atendido por Gobiernos Regionales,
    que descuenta la provincia de Lima (150100, Lima Metropolitana, atendida por la MML en
    régimen especial) tanto en Lima (`dep_code=15`, resultando Lima Provincias) como en el
    total nacional (`dep_code=00`). Dado que la serie provincial del INEI inicia en 2018,
    para 2012-2017 `poblacion_gr` de `15` y `00` queda vacía (sin interpolación).
    """
    raw_path = raw_dir / "inei_poblacion_departamental_2000_2026.xlsx"
    raw_dist_path = raw_dir / "inei_poblacion_distrital_2018_2026.xlsx"
    if not use_local_only or not raw_path.exists():
        client = http or PoliteHttpClient()
        client.download_file(INEI_POB_DEPARTAMENTAL_URL, raw_path)
    if not use_local_only or not raw_dist_path.exists():
        client = http or PoliteHttpClient()
        client.download_file(INEI_POB_DISTRITAL_URL, raw_dist_path)

    lima_metro_map = _parse_lima_metro_poblacion(raw_dist_path)

    xl = pd.ExcelFile(raw_path)
    records = []
    for sheet in xl.sheet_names:
        raw_df = pd.read_excel(raw_path, sheet_name=sheet, header=None, dtype={0: str})
        # Fila 2 contiene los años cada 3 columnas (Total, Hombre, Mujer)
        year_row_idx = None
        year_cols: dict[int, int] = {}
        for idx in range(min(8, len(raw_df))):
            row_vals = raw_df.iloc[idx].tolist()
            found = {}
            for col_i, val in enumerate(row_vals):
                try:
                    y = int(float(val))
                    if 1995 <= y <= 2035:
                        found[col_i] = y
                except (TypeError, ValueError):
                    continue
            if found:
                year_row_idx = idx
                year_cols = found
                break
        if year_row_idx is None:
            continue

        for _, row in raw_df.iloc[year_row_idx + 2 :].iterrows():
            ub = str(row.iloc[0] or "").strip()
            if not re.fullmatch(r"\d{6}", ub):
                continue
            dep_code = ub[:2]
            if dep_code != "00" and dep_code not in DEPARTMENTS:
                continue
            dep_name = "PERU" if dep_code == "00" else DEPARTMENTS[dep_code]
            for col_i, year in sorted(year_cols.items()):
                if year < start_year:
                    continue
                val = pd.to_numeric(row.iloc[col_i], errors="coerce")
                if pd.isna(val):
                    continue
                pob_tot = int(round(float(val)))
                if dep_code in ("00", "15"):
                    lm = lima_metro_map.get(year)
                    pob_gr: int | None = (pob_tot - lm) if lm is not None else None
                else:
                    pob_gr = pob_tot
                records.append(
                    {
                        "dep_code": dep_code,
                        "departamento": dep_name,
                        "anio": year,
                        "poblacion": pob_tot,
                        "poblacion_gr": pob_gr,
                        "fuente": "INEI - Boletín Especial N° 25 (2000-2026) y serie provincial 2018-2026 (excl. 1501 para ámbito GR)",
                    }
                )

    df = (
        pd.DataFrame(records)
        .drop_duplicates(subset=["dep_code", "anio"])
        .sort_values(["dep_code", "anio"])
        .reset_index(drop=True)
    )
    if df.empty:
        raise ValueError("Sin registros de población departamental INEI")
    df["poblacion_gr"] = pd.Series(df["poblacion_gr"], dtype="Int64")

    dest = out_path or (DATA_PROCESSED_DIR / "poblacion_departamental.csv")
    dest.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dest, index=False, encoding="utf-8")
    logger.info(
        "Población departamental INEI guardada en %s (%d filas, %d departamentos+Perú)",
        dest,
        len(df),
        df["dep_code"].nunique(),
    )
    return df
