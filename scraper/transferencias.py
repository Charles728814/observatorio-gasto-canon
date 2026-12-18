"""Extracción de transferencias Rubro 18 por concepto (canon gasífero, FOCAM, regalías, canon minero, etc.)."""

from __future__ import annotations

import logging
import zipfile
from pathlib import Path

import pandas as pd

from scraper.config import (
    CANON_REGALIAS_FOCAM_RECURSOS,
    DEPARTMENTS,
    FOCAL_DEPARTMENTS,
    GR_PLIEGO_TO_DEP,
)

logger = logging.getLogger(__name__)


def normalize_recurso_cod(series: pd.Series) -> pd.Series:
    """Normaliza códigos de recurso MEF a cadena de 3 dígitos."""
    return series.fillna("").astype(str).str.strip().str.zfill(3)


def is_canon_regalias_focam_code(code: str) -> bool:
    """Indica si un código de recurso pertenece a canon, regalías o FOCAM."""
    return str(code).strip().zfill(3) in CANON_REGALIAS_FOCAM_RECURSOS


def classify_transferencias_canon(df: pd.DataFrame) -> pd.DataFrame:
    """Etiqueta cada fila de transferencias Rubro 18 según si es canon/regalías/FOCAM."""
    if df.empty:
        out = df.copy()
        out["es_canon_regalias_focam"] = pd.Series(dtype=bool)
        out["concepto_nombre"] = pd.Series(dtype=str)
        out["concepto_grupo"] = pd.Series(dtype=str)
        return out
    out = df.copy()
    out["recurso_cod"] = normalize_recurso_cod(out["recurso_cod"])
    out["es_canon_regalias_focam"] = out["recurso_cod"].isin(CANON_REGALIAS_FOCAM_RECURSOS)
    out["concepto_nombre"] = out["recurso_cod"].map(
        lambda c: CANON_REGALIAS_FOCAM_RECURSOS[c][0]
        if c in CANON_REGALIAS_FOCAM_RECURSOS
        else "Otros conceptos del Rubro 18"
    )
    out["concepto_grupo"] = out["recurso_cod"].map(
        lambda c: CANON_REGALIAS_FOCAM_RECURSOS[c][1]
        if c in CANON_REGALIAS_FOCAM_RECURSOS
        else "Otros Rubro 18 (excluidos)"
    )
    return out

USECOLS_TRANSF = [
    "MES_PRC",
    "ANO_PRC",
    "TIPO_ENTIDAD",
    "PLIEGO",
    "SEC_EJEC",
    "EJECUTORA_NOMBRE",
    "DEPARTAMENTO_EJECUTORA",
    "RUBRO",
    "RUBRO_NOMBRE",
    "RECURSO",
    "RECURSO_NOMBRE",
    "MONTO_AUTORIZADO",
    "MONTO_ACREDITADO",
]


def extract_transferencias_year(
    zip_path: Path, year: int, mes_corte: int = 12
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extrae transferencias del Rubro 18 por concepto para gobiernos focales y totales departamentales.

    Solo cuenta los meses cerrados: filas con MES_PRC <= `mes_corte`.
    """
    logger.info("Procesando transferencias %s (año %d)...", zip_path.name, year)
    focal_parts: list[pd.DataFrame] = []
    dep_parts: list[pd.DataFrame] = []

    with zipfile.ZipFile(zip_path) as zf:
        csv_names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
        if not csv_names:
            raise ValueError(f"ZIP de transferencias sin CSV: {zip_path}")
        with zf.open(csv_names[0]) as fh:
            for chunk in pd.read_csv(
                fh,
                usecols=lambda c: c in set(USECOLS_TRANSF),
                dtype=str,
                chunksize=200_000,
                encoding="utf-8-sig",
                encoding_errors="replace",
            ):
                chunk["RUBRO"] = chunk["RUBRO"].fillna("").str.strip().str.zfill(2)
                chunk = chunk[chunk["RUBRO"] == "18"].copy()
                if chunk.empty:
                    continue
                chunk["TIPO_ENTIDAD"] = chunk["TIPO_ENTIDAD"].fillna("").str.strip()
                chunk = chunk[chunk["TIPO_ENTIDAD"].isin(["R", "M"])].copy()
                if chunk.empty:
                    continue
                if mes_corte < 12:
                    mes_prc = pd.to_numeric(chunk["MES_PRC"], errors="coerce")
                    chunk = chunk[mes_prc.notna() & (mes_prc <= mes_corte)].copy()
                    if chunk.empty:
                        continue

                for col in ("MONTO_AUTORIZADO", "MONTO_ACREDITADO"):
                    chunk[col] = pd.to_numeric(chunk[col], errors="coerce").fillna(0.0)

                chunk["DEPARTAMENTO_EJECUTORA"] = (
                    chunk["DEPARTAMENTO_EJECUTORA"].fillna("").str.strip().str.zfill(2)
                )
                chunk["PLIEGO"] = chunk["PLIEGO"].fillna("").str.strip().str.zfill(3)
                chunk["SEC_EJEC"] = chunk["SEC_EJEC"].fillna("").str.strip()
                chunk["RECURSO"] = chunk["RECURSO"].fillna("").str.strip().str.zfill(3)
                chunk["RECURSO_NOMBRE"] = chunk["RECURSO_NOMBRE"].fillna("").str.strip()
                chunk["EJECUTORA_NOMBRE"] = chunk["EJECUTORA_NOMBRE"].fillna("").str.strip()

                # Filtrar entidades válidas (GR 440..464 o Municipalidades 30xxxx)
                is_gr = (chunk["TIPO_ENTIDAD"] == "R") & (chunk["PLIEGO"].isin(GR_PLIEGO_TO_DEP.keys()))
                is_muni = (
                    (chunk["TIPO_ENTIDAD"] == "M")
                    & chunk["SEC_EJEC"].str.startswith("30")
                    & (~chunk["EJECUTORA_NOMBRE"].str.upper().str.contains("MANCOMUNIDAD", na=False))
                )
                chunk = chunk[is_gr | is_muni].copy()
                if chunk.empty:
                    continue

                # Departamento consistente
                chunk["dep_code"] = chunk["DEPARTAMENTO_EJECUTORA"]
                mask_gr = chunk["TIPO_ENTIDAD"] == "R"
                chunk.loc[mask_gr, "dep_code"] = chunk.loc[mask_gr, "PLIEGO"].map(GR_PLIEGO_TO_DEP)
                chunk = chunk[chunk["dep_code"].isin(DEPARTMENTS.keys())].copy()

                # Totales departamentales por nivel y concepto
                dep_parts.append(
                    chunk.groupby(
                        ["dep_code", "TIPO_ENTIDAD", "RECURSO", "RECURSO_NOMBRE"],
                        as_index=False,
                    )[["MONTO_AUTORIZADO", "MONTO_ACREDITADO"]].sum()
                )

                # Detalle por gobierno para Cusco e Ica
                cf = chunk[chunk["dep_code"].isin(FOCAL_DEPARTMENTS.keys())].copy()
                if not cf.empty:
                    cf["gob_id"] = cf.apply(
                        lambda r: f"GR_{r['PLIEGO']}" if r["TIPO_ENTIDAD"] == "R" else f"M_{r['SEC_EJEC']}",
                        axis=1,
                    )
                    focal_parts.append(
                        cf.groupby(
                            ["gob_id", "TIPO_ENTIDAD", "dep_code", "RECURSO", "RECURSO_NOMBRE"],
                            as_index=False,
                        )[["MONTO_AUTORIZADO", "MONTO_ACREDITADO"]].sum()
                    )

    if focal_parts:
        df_focal = (
            pd.concat(focal_parts, ignore_index=True)
            .groupby(["gob_id", "TIPO_ENTIDAD", "dep_code", "RECURSO", "RECURSO_NOMBRE"], as_index=False)[
                ["MONTO_AUTORIZADO", "MONTO_ACREDITADO"]
            ]
            .sum()
            .rename(
                columns={
                    "TIPO_ENTIDAD": "nivel",
                    "RECURSO": "recurso_cod",
                    "RECURSO_NOMBRE": "recurso_nombre",
                    "MONTO_AUTORIZADO": "monto_autorizado",
                    "MONTO_ACREDITADO": "monto_acreditado",
                }
            )
        )
        df_focal["anio"] = year
        df_focal["monto_autorizado"] = df_focal["monto_autorizado"].round(2)
        df_focal["monto_acreditado"] = df_focal["monto_acreditado"].round(2)
    else:
        df_focal = pd.DataFrame(
            columns=[
                "anio",
                "gob_id",
                "nivel",
                "dep_code",
                "recurso_cod",
                "recurso_nombre",
                "monto_autorizado",
                "monto_acreditado",
            ]
        )

    if dep_parts:
        df_dep = (
            pd.concat(dep_parts, ignore_index=True)
            .groupby(["dep_code", "TIPO_ENTIDAD", "RECURSO", "RECURSO_NOMBRE"], as_index=False)[
                ["MONTO_AUTORIZADO", "MONTO_ACREDITADO"]
            ]
            .sum()
            .rename(
                columns={
                    "TIPO_ENTIDAD": "nivel",
                    "RECURSO": "recurso_cod",
                    "RECURSO_NOMBRE": "recurso_nombre",
                    "MONTO_AUTORIZADO": "monto_autorizado",
                    "MONTO_ACREDITADO": "monto_acreditado",
                }
            )
        )
        df_dep["anio"] = year
        df_dep["departamento"] = df_dep["dep_code"].map(DEPARTMENTS)
        df_dep["monto_autorizado"] = df_dep["monto_autorizado"].round(2)
        df_dep["monto_acreditado"] = df_dep["monto_acreditado"].round(2)
    else:
        df_dep = pd.DataFrame(
            columns=[
                "anio",
                "dep_code",
                "departamento",
                "nivel",
                "recurso_cod",
                "recurso_nombre",
                "monto_autorizado",
                "monto_acreditado",
            ]
        )

    return df_focal, df_dep
