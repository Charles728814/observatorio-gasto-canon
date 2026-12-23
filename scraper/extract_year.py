"""Extracción por bloques (streaming) de un archivo anual Gasto-Devengado del MEF."""

from __future__ import annotations

import logging
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from scraper.config import (
    DEPARTMENTS,
    FOCAL_DEPARTMENTS,
    GR_PLIEGO_TO_DEP,
    MML_PLIEGO,
    MONTH_COLUMNS,
)

logger = logging.getLogger(__name__)

USECOLS = [
    "ANO_EJE",
    "NIVEL_GOBIERNO",
    "SECTOR",
    "PLIEGO",
    "PLIEGO_NOMBRE",
    "SEC_EJEC",
    "EJECUTORA",
    "EJECUTORA_NOMBRE",
    "DEPARTAMENTO_EJECUTORA",
    "DEPARTAMENTO_EJECUTORA_NOMBRE",
    "PROVINCIA_EJECUTORA",
    "PROVINCIA_EJECUTORA_NOMBRE",
    "DISTRITO_EJECUTORA",
    "DISTRITO_EJECUTORA_NOMBRE",
    "TIPO_ACT_PROY",
    "PRODUCTO_PROYECTO",
    "PRODUCTO_PROYECTO_NOMBRE",
    "FUNCION",
    "FUNCION_NOMBRE",
    "FUENTE_FINANCIAMIENTO",
    "FUENTE_FINANCIAMIENTO_NOMBRE",
    "RUBRO",
    "RUBRO_NOMBRE",
    "TIPO_TRANSACCION",
    "GENERICA",
    "GENERICA_NOMBRE",
    "MONTO_PIA",
    "MONTO_PIM",
    "MONTO_CERTIFICADO_ANUAL",
    "MONTO_COMPROMETIDO_ANUAL",
    "MONTO_DEVENGADO_ANUAL",
    "MONTO_GIRADO_ANUAL",
] + [col for col, _ in MONTH_COLUMNS]

AMOUNT_COLS = [
    "MONTO_PIA",
    "MONTO_PIM",
    "MONTO_CERTIFICADO_ANUAL",
    "MONTO_DEVENGADO_ANUAL",
    "MONTO_GIRADO_ANUAL",
] + [col for col, _ in MONTH_COLUMNS]


@dataclass
class YearExtraction:
    year: int
    resumen_gobiernos: pd.DataFrame
    promedios_nacionales: pd.DataFrame
    gasto_funcion: pd.DataFrame
    gasto_generica: pd.DataFrame
    gasto_fuente_rubro: pd.DataFrame
    devengado_mensual: pd.DataFrame
    proyectos_focales: pd.DataFrame
    entidades_focales: pd.DataFrame
    canon_departamental: pd.DataFrame


def normalize_name(raw: str) -> str:
    txt = re.sub(r"\s+", " ", str(raw or "").strip())
    return txt


def classify_muni_type(nombre: str, ubigeo: str) -> str:
    upper = nombre.upper()
    if "PROVINCIAL" in upper:
        return "MP"
    if "DISTRITAL" in upper:
        return "MD"
    return "MP" if ubigeo.endswith("01") else "MD"


def _add_grouped(acc: dict[str, list[pd.DataFrame]], key: str, df: pd.DataFrame) -> None:
    if not df.empty:
        acc[key].append(df)


def _concat_sum(parts: list[pd.DataFrame], group_cols: list[str], sum_cols: list[str]) -> pd.DataFrame:
    if not parts:
        return pd.DataFrame(columns=group_cols + sum_cols)
    df = pd.concat(parts, ignore_index=True)
    return df.groupby(group_cols, as_index=False, dropna=False)[sum_cols].sum()


def _safe_pct(num: pd.Series, den: pd.Series) -> pd.Series:
    return (num / den.where(den > 0) * 100.0).round(2)


def _compute_gov_metrics(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in ("pia", "pim", "certificado", "devengado", "girado", "inversion_pim", "inversion_devengado", "rubro18_pim", "rubro18_devengado"):
        out[col] = out[col].round(2)
    out["avance_pct"] = _safe_pct(out["devengado"], out["pim"])
    out["participacion_inversion_pct"] = _safe_pct(out["inversion_devengado"], out["devengado"])
    out["participacion_inversion_pim_pct"] = _safe_pct(out["inversion_pim"], out["pim"])
    out["peso_rubro18_pct"] = _safe_pct(out["rubro18_devengado"], out["devengado"])
    out["peso_rubro18_pim_pct"] = _safe_pct(out["rubro18_pim"], out["pim"])
    return out


def extract_year_from_zip(
    zip_path: Path, year: int, chunksize: int = 250_000, mes_corte: int = 12
) -> YearExtraction:
    """Lee un ZIP anual de Gasto-Devengado en chunks y construye todos los cortes agregados.

    `mes_corte` es el último mes cerrado del año (1 a 12). Si es menor que 12, el
    devengado se recalcula como la suma de enero a `mes_corte` y los meses
    posteriores quedan fuera de todos los cortes (resumen, función, genérica,
    fuente/rubro, mensual y proyectos). PIM, PIA y certificado son los de la
    fecha de descarga: la fuente no los trae por mes.
    """
    if not 1 <= mes_corte <= 12:
        raise ValueError(f"mes_corte fuera de rango para {year}: {mes_corte}")
    logger.info("Procesando %s (año %d)...", zip_path.name, year)

    acc: dict[str, list[pd.DataFrame]] = {
        "gr_resumen": [],
        "muni_nac_resumen": [],
        "muni_focal_resumen": [],
        "funcion": [],
        "generica": [],
        "fuente_rubro": [],
        "mensual": [],
        "proyectos": [],
        "canon_dep": [],
    }
    entidades_meta: dict[str, dict[str, str]] = {}
    muni_focal_meta: dict[str, dict[str, str]] = {}
    gr_meta: dict[str, dict[str, str]] = {}

    month_col_names = [c for c, _ in MONTH_COLUMNS]
    base_metrics = [
        "MONTO_PIA",
        "MONTO_PIM",
        "MONTO_CERTIFICADO_ANUAL",
        "MONTO_DEVENGADO_ANUAL",
        "MONTO_GIRADO_ANUAL",
        "INV_PIM",
        "INV_DEV",
        "R18_PIM",
        "R18_DEV",
    ]
    cut_metrics = ["MONTO_PIA", "MONTO_PIM", "MONTO_CERTIFICADO_ANUAL", "MONTO_DEVENGADO_ANUAL"]
    # Proyectos: además del total (todas las fuentes), la parte financiada con Rubro 18
    # (canon y sobrecanon, regalías, renta de aduanas y participaciones).
    proj_metrics = cut_metrics + ["R18_PIM", "R18_DEV"]

    with zipfile.ZipFile(zip_path) as zf:
        csv_names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
        if not csv_names:
            raise ValueError(f"ZIP sin archivo CSV: {zip_path}")
        with zf.open(csv_names[0]) as fh:
            for chunk in pd.read_csv(
                fh,
                usecols=lambda c: c in set(USECOLS),
                dtype=str,
                chunksize=chunksize,
                encoding="utf-8-sig",
                encoding_errors="replace",
            ):
                # Filtrar solo Gobiernos Regionales (R) y Gobiernos Locales (M)
                chunk = chunk[chunk["NIVEL_GOBIERNO"].isin(["R", "M"])].copy()
                if chunk.empty:
                    continue

                for col in AMOUNT_COLS:
                    if col in chunk.columns:
                        chunk[col] = pd.to_numeric(chunk[col], errors="coerce").fillna(0.0)
                    else:
                        chunk[col] = 0.0

                # Solo meses cerrados: el devengado anual pasa a ser enero..mes_corte
                if mes_corte < 12:
                    for col_name, mes_num in MONTH_COLUMNS:
                        if mes_num > mes_corte:
                            chunk[col_name] = 0.0
                    chunk["MONTO_DEVENGADO_ANUAL"] = chunk[month_col_names].sum(axis=1)

                chunk["RUBRO"] = chunk["RUBRO"].fillna("").str.strip().str.zfill(2)
                chunk["GENERICA"] = chunk["GENERICA"].fillna("").str.strip()
                chunk["TIPO_TRANSACCION"] = chunk["TIPO_TRANSACCION"].fillna("2").str.strip()
                chunk["GENERICA_COD"] = chunk["TIPO_TRANSACCION"] + "." + chunk["GENERICA"]
                chunk["FUNCION"] = chunk["FUNCION"].fillna("").str.strip().str.zfill(2)
                chunk["FUENTE_FINANCIAMIENTO"] = chunk["FUENTE_FINANCIAMIENTO"].fillna("").str.strip()
                chunk["DEPARTAMENTO_EJECUTORA"] = (
                    chunk["DEPARTAMENTO_EJECUTORA"].fillna("").str.strip().str.zfill(2)
                )
                chunk["PROVINCIA_EJECUTORA"] = (
                    chunk["PROVINCIA_EJECUTORA"].fillna("").str.strip().str.zfill(2)
                )
                chunk["DISTRITO_EJECUTORA"] = (
                    chunk["DISTRITO_EJECUTORA"].fillna("").str.strip().str.zfill(2)
                )

                is_inv = chunk["GENERICA_COD"] == "2.6"
                is_r18 = chunk["RUBRO"] == "18"
                chunk["INV_PIM"] = chunk["MONTO_PIM"].where(is_inv, 0.0)
                chunk["INV_DEV"] = chunk["MONTO_DEVENGADO_ANUAL"].where(is_inv, 0.0)
                chunk["R18_PIM"] = chunk["MONTO_PIM"].where(is_r18, 0.0)
                chunk["R18_DEV"] = chunk["MONTO_DEVENGADO_ANUAL"].where(is_r18, 0.0)

                # ---------- 1. GOBIERNOS REGIONALES (pliegos 440..464 + 465 MML) ----------
                c_gr = chunk[chunk["NIVEL_GOBIERNO"] == "R"].copy()
                if not c_gr.empty:
                    c_gr["PLIEGO"] = c_gr["PLIEGO"].fillna("").str.strip().str.zfill(3)
                    valid_gr = set(GR_PLIEGO_TO_DEP.keys()) | {MML_PLIEGO}
                    c_gr = c_gr[c_gr["PLIEGO"].isin(valid_gr)].copy()
                    if not c_gr.empty:
                        c_gr["dep_code"] = c_gr["PLIEGO"].map(
                            lambda p: "15" if p == MML_PLIEGO else GR_PLIEGO_TO_DEP[p]
                        )
                        c_gr["gob_id"] = "GR_" + c_gr["PLIEGO"]
                        for row in c_gr[["PLIEGO", "PLIEGO_NOMBRE", "dep_code"]].drop_duplicates("PLIEGO").itertuples(index=False):
                            if row.PLIEGO not in gr_meta:
                                gr_meta[row.PLIEGO] = {
                                    "pliego": row.PLIEGO,
                                    "nombre_mef": normalize_name(row.PLIEGO_NOMBRE),
                                    "dep_code": row.dep_code,
                                }
                        _add_grouped(
                            acc,
                            "gr_resumen",
                            c_gr.groupby(["gob_id", "PLIEGO", "dep_code"], as_index=False)[base_metrics].sum(),
                        )
                        _add_grouped(
                            acc,
                            "canon_dep",
                            c_gr[c_gr["PLIEGO"] != MML_PLIEGO]
                            .groupby(["dep_code"], as_index=False)[["R18_PIM", "R18_DEV"]]
                            .sum()
                            .assign(nivel="R"),
                        )
                        # Cortes (a)-(d) para todos los 25 GR regulares
                        c_gr_reg = c_gr[c_gr["PLIEGO"] != MML_PLIEGO]
                        if not c_gr_reg.empty:
                            _add_grouped(
                                acc,
                                "funcion",
                                c_gr_reg.groupby(["gob_id", "dep_code", "FUNCION", "FUNCION_NOMBRE"], as_index=False)[cut_metrics]
                                .sum()
                                .assign(nivel="R"),
                            )
                            _add_grouped(
                                acc,
                                "generica",
                                c_gr_reg.groupby(["gob_id", "dep_code", "GENERICA_COD", "GENERICA_NOMBRE"], as_index=False)[cut_metrics]
                                .sum()
                                .assign(nivel="R"),
                            )
                            _add_grouped(
                                acc,
                                "fuente_rubro",
                                c_gr_reg.groupby(
                                    ["gob_id", "dep_code", "FUENTE_FINANCIAMIENTO", "FUENTE_FINANCIAMIENTO_NOMBRE", "RUBRO", "RUBRO_NOMBRE"],
                                    as_index=False,
                                )[cut_metrics]
                                .sum()
                                .assign(nivel="R"),
                            )
                            _add_grouped(
                                acc,
                                "mensual",
                                c_gr_reg.groupby(["gob_id", "dep_code"], as_index=False)[["MONTO_PIM", "MONTO_DEVENGADO_ANUAL"] + month_col_names]
                                .sum()
                                .assign(nivel="R"),
                            )
                            # Corte (e) proyectos solo para GR focales (Cusco 446, Ica 449)
                            c_gr_proj = c_gr_reg[
                                c_gr_reg["dep_code"].isin(FOCAL_DEPARTMENTS.keys())
                                & (c_gr_reg["TIPO_ACT_PROY"].str.upper().str.contains("PROY", na=False))
                            ]
                            if not c_gr_proj.empty:
                                _add_grouped(
                                    acc,
                                    "proyectos",
                                    c_gr_proj.groupby(
                                        ["gob_id", "dep_code", "PRODUCTO_PROYECTO", "PRODUCTO_PROYECTO_NOMBRE", "FUNCION", "FUNCION_NOMBRE"],
                                        as_index=False,
                                    )[proj_metrics]
                                    .sum()
                                    .assign(nivel="R"),
                                )

                # ---------- 2. MUNICIPALIDADES (excluye Mancomunidades) ----------
                c_m = chunk[chunk["NIVEL_GOBIERNO"] == "M"].copy()
                if not c_m.empty:
                    c_m["SEC_EJEC"] = c_m["SEC_EJEC"].fillna("").str.strip()
                    c_m["EJECUTORA"] = c_m["EJECUTORA"].fillna("").str.strip()
                    c_m["EJECUTORA_NOMBRE"] = c_m["EJECUTORA_NOMBRE"].fillna("").str.strip()
                    # Filtrar municipalidades genuinas (SEC_EJEC 30xxxx y sin MANCOMUNIDAD)
                    is_muni = c_m["SEC_EJEC"].str.startswith("30") & (
                        ~c_m["EJECUTORA_NOMBRE"].str.upper().str.contains("MANCOMUNIDAD", na=False)
                    )
                    c_m = c_m[is_muni].copy()
                    if not c_m.empty:
                        c_m["dep_code"] = c_m["DEPARTAMENTO_EJECUTORA"]
                        c_m["ubigeo"] = (
                            c_m["DEPARTAMENTO_EJECUTORA"]
                            + c_m["PROVINCIA_EJECUTORA"]
                            + c_m["DISTRITO_EJECUTORA"]
                        )
                        c_m = c_m[c_m["dep_code"].isin(DEPARTMENTS.keys())].copy()

                        # Resumen nacional por municipalidad (para promedios y medianas exactas)
                        _add_grouped(
                            acc,
                            "muni_nac_resumen",
                            c_m.groupby(["SEC_EJEC", "dep_code"], as_index=False)[base_metrics].sum(),
                        )
                        _add_grouped(
                            acc,
                            "canon_dep",
                            c_m.groupby(["dep_code"], as_index=False)[["R18_PIM", "R18_DEV"]]
                            .sum()
                            .assign(nivel="M"),
                        )

                        # Cortes (a)-(d) agregados a nivel departamento municipal (todos los 25 dep.)
                        c_m_dep_id = "MDEP_" + c_m["dep_code"]
                        c_m_with_dep = c_m.assign(gob_id=c_m_dep_id)
                        _add_grouped(
                            acc,
                            "funcion",
                            c_m_with_dep.groupby(["gob_id", "dep_code", "FUNCION", "FUNCION_NOMBRE"], as_index=False)[cut_metrics]
                            .sum()
                            .assign(nivel="M_DEP"),
                        )
                        _add_grouped(
                            acc,
                            "generica",
                            c_m_with_dep.groupby(["gob_id", "dep_code", "GENERICA_COD", "GENERICA_NOMBRE"], as_index=False)[cut_metrics]
                            .sum()
                            .assign(nivel="M_DEP"),
                        )
                        _add_grouped(
                            acc,
                            "fuente_rubro",
                            c_m_with_dep.groupby(
                                ["gob_id", "dep_code", "FUENTE_FINANCIAMIENTO", "FUENTE_FINANCIAMIENTO_NOMBRE", "RUBRO", "RUBRO_NOMBRE"],
                                as_index=False,
                            )[cut_metrics]
                            .sum()
                            .assign(nivel="M_DEP"),
                        )
                        _add_grouped(
                            acc,
                            "mensual",
                            c_m_with_dep.groupby(["gob_id", "dep_code"], as_index=False)[["MONTO_PIM", "MONTO_DEVENGADO_ANUAL"] + month_col_names]
                            .sum()
                            .assign(nivel="M_DEP"),
                        )

                        # Detalle municipal completo para regiones focales (Cusco 08, Ica 11)
                        c_mf = c_m[c_m["dep_code"].isin(FOCAL_DEPARTMENTS.keys())].copy()
                        if not c_mf.empty:
                            c_mf["gob_id"] = "M_" + c_mf["SEC_EJEC"]
                            for row in (
                                c_mf[
                                    [
                                        "SEC_EJEC",
                                        "EJECUTORA",
                                        "EJECUTORA_NOMBRE",
                                        "ubigeo",
                                        "dep_code",
                                        "PROVINCIA_EJECUTORA_NOMBRE",
                                        "DISTRITO_EJECUTORA_NOMBRE",
                                    ]
                                ]
                                .drop_duplicates("SEC_EJEC")
                                .itertuples(index=False)
                            ):
                                if row.SEC_EJEC not in muni_focal_meta:
                                    nombre_clean = normalize_name(row.EJECUTORA_NOMBRE)
                                    muni_focal_meta[row.SEC_EJEC] = {
                                        "sec_ejec": row.SEC_EJEC,
                                        "ejecutora_mef": row.EJECUTORA.zfill(6),
                                        "ubigeo": row.ubigeo,
                                        "dep_code": row.dep_code,
                                        "provincia": normalize_name(row.PROVINCIA_EJECUTORA_NOMBRE),
                                        "distrito": normalize_name(row.DISTRITO_EJECUTORA_NOMBRE),
                                        "nombre_mef": nombre_clean,
                                        "tipo_gobierno": classify_muni_type(nombre_clean, row.ubigeo),
                                    }
                            _add_grouped(
                                acc,
                                "muni_focal_resumen",
                                c_mf.groupby(["gob_id", "SEC_EJEC", "ubigeo", "dep_code"], as_index=False)[base_metrics].sum(),
                            )
                            _add_grouped(
                                acc,
                                "funcion",
                                c_mf.groupby(["gob_id", "dep_code", "FUNCION", "FUNCION_NOMBRE"], as_index=False)[cut_metrics]
                                .sum()
                                .assign(nivel="M"),
                            )
                            _add_grouped(
                                acc,
                                "generica",
                                c_mf.groupby(["gob_id", "dep_code", "GENERICA_COD", "GENERICA_NOMBRE"], as_index=False)[cut_metrics]
                                .sum()
                                .assign(nivel="M"),
                            )
                            _add_grouped(
                                acc,
                                "fuente_rubro",
                                c_mf.groupby(
                                    ["gob_id", "dep_code", "FUENTE_FINANCIAMIENTO", "FUENTE_FINANCIAMIENTO_NOMBRE", "RUBRO", "RUBRO_NOMBRE"],
                                    as_index=False,
                                )[cut_metrics]
                                .sum()
                                .assign(nivel="M"),
                            )
                            _add_grouped(
                                acc,
                                "mensual",
                                c_mf.groupby(["gob_id", "dep_code"], as_index=False)[["MONTO_PIM", "MONTO_DEVENGADO_ANUAL"] + month_col_names]
                                .sum()
                                .assign(nivel="M"),
                            )
                            c_mf_proj = c_mf[c_mf["TIPO_ACT_PROY"].str.upper().str.contains("PROY", na=False)]
                            if not c_mf_proj.empty:
                                _add_grouped(
                                    acc,
                                    "proyectos",
                                    c_mf_proj.groupby(
                                        ["gob_id", "dep_code", "PRODUCTO_PROYECTO", "PRODUCTO_PROYECTO_NOMBRE", "FUNCION", "FUNCION_NOMBRE"],
                                        as_index=False,
                                    )[proj_metrics]
                                    .sum()
                                    .assign(nivel="M"),
                                )

    # ================= CONSOLIDACIÓN DEL AÑO =================
    rename_base = {
        "MONTO_PIA": "pia",
        "MONTO_PIM": "pim",
        "MONTO_CERTIFICADO_ANUAL": "certificado",
        "MONTO_DEVENGADO_ANUAL": "devengado",
        "MONTO_GIRADO_ANUAL": "girado",
        "INV_PIM": "inversion_pim",
        "INV_DEV": "inversion_devengado",
        "R18_PIM": "rubro18_pim",
        "R18_DEV": "rubro18_devengado",
    }
    rename_cut = {
        "MONTO_PIA": "pia",
        "MONTO_PIM": "pim",
        "MONTO_CERTIFICADO_ANUAL": "certificado",
        "MONTO_DEVENGADO_ANUAL": "devengado",
    }

    # 1. GR resumen
    df_gr = _concat_sum(acc["gr_resumen"], ["gob_id", "PLIEGO", "dep_code"], base_metrics).rename(columns=rename_base)
    df_gr["anio"] = year
    df_gr["nivel"] = "R"
    df_gr["tipo_gobierno"] = df_gr["PLIEGO"].map(lambda p: "MML" if p == MML_PLIEGO else "GR")
    df_gr["codigo_mef"] = df_gr["PLIEGO"]
    df_gr["ubigeo"] = df_gr["dep_code"] + "0000"
    df_gr["departamento"] = df_gr["dep_code"].map(DEPARTMENTS)
    df_gr["provincia"] = ""
    df_gr["distrito"] = ""
    df_gr["nombre"] = df_gr["PLIEGO"].map(lambda p: gr_meta.get(p, {}).get("nombre_mef", f"GR {p}"))
    df_gr["es_focal"] = df_gr["dep_code"].isin(FOCAL_DEPARTMENTS.keys()) & (df_gr["PLIEGO"] != MML_PLIEGO)
    df_gr["es_regimen_especial"] = df_gr["PLIEGO"] == MML_PLIEGO

    # 2. Municipalidades nacionales (para agregados departamentales y promedios nacionales)
    df_mnac = _concat_sum(acc["muni_nac_resumen"], ["SEC_EJEC", "dep_code"], base_metrics).rename(columns=rename_base)
    df_mnac["avance_pct"] = _safe_pct(df_mnac["devengado"], df_mnac["pim"])
    df_mnac["inv_pct"] = _safe_pct(df_mnac["inversion_devengado"], df_mnac["devengado"])

    # Agregado municipal por departamento (25 filas, nivel M_DEP)
    df_mdep = (
        df_mnac.groupby("dep_code", as_index=False)[list(rename_base.values())]
        .sum()
    )
    dep_medians = (
        df_mnac[df_mnac["pim"] > 0]
        .groupby("dep_code", as_index=False)["avance_pct"]
        .median()
        .rename(columns={"avance_pct": "avance_mediana_muni_pct"})
    )
    dep_counts = (
        df_mnac.groupby("dep_code", as_index=False)["SEC_EJEC"]
        .nunique()
        .rename(columns={"SEC_EJEC": "num_municipalidades"})
    )
    df_mdep = df_mdep.merge(dep_medians, on="dep_code", how="left").merge(dep_counts, on="dep_code", how="left")
    df_mdep["anio"] = year
    df_mdep["gob_id"] = "MDEP_" + df_mdep["dep_code"]
    df_mdep["nivel"] = "M_DEP"
    df_mdep["tipo_gobierno"] = "M_DEP"
    df_mdep["codigo_mef"] = df_mdep["dep_code"]
    df_mdep["ubigeo"] = df_mdep["dep_code"] + "0000"
    df_mdep["departamento"] = df_mdep["dep_code"].map(DEPARTMENTS)
    df_mdep["provincia"] = ""
    df_mdep["distrito"] = ""
    df_mdep["nombre"] = "MUNICIPALIDADES DE " + df_mdep["departamento"]
    df_mdep["es_focal"] = df_mdep["dep_code"].isin(FOCAL_DEPARTMENTS.keys())
    df_mdep["es_regimen_especial"] = False

    # 3. Municipalidades focales individuales (Cusco + Ica)
    df_mfoc = _concat_sum(acc["muni_focal_resumen"], ["gob_id", "SEC_EJEC", "ubigeo", "dep_code"], base_metrics).rename(columns=rename_base)
    df_mfoc["anio"] = year
    df_mfoc["nivel"] = "M"
    df_mfoc["tipo_gobierno"] = df_mfoc["SEC_EJEC"].map(lambda s: muni_focal_meta.get(s, {}).get("tipo_gobierno", "MD"))
    df_mfoc["codigo_mef"] = df_mfoc["SEC_EJEC"]
    df_mfoc["departamento"] = df_mfoc["dep_code"].map(DEPARTMENTS)
    df_mfoc["provincia"] = df_mfoc["SEC_EJEC"].map(lambda s: muni_focal_meta.get(s, {}).get("provincia", ""))
    df_mfoc["distrito"] = df_mfoc["SEC_EJEC"].map(lambda s: muni_focal_meta.get(s, {}).get("distrito", ""))
    df_mfoc["nombre"] = df_mfoc["SEC_EJEC"].map(lambda s: muni_focal_meta.get(s, {}).get("nombre_mef", s))
    df_mfoc["es_focal"] = True
    df_mfoc["es_regimen_especial"] = False

    common_cols = [
        "anio",
        "gob_id",
        "nivel",
        "tipo_gobierno",
        "codigo_mef",
        "ubigeo",
        "dep_code",
        "departamento",
        "provincia",
        "distrito",
        "nombre",
        "es_focal",
        "es_regimen_especial",
        "pia",
        "pim",
        "certificado",
        "devengado",
        "girado",
        "inversion_pim",
        "inversion_devengado",
        "rubro18_pim",
        "rubro18_devengado",
    ]
    resumen_gobiernos = pd.concat(
        [df_gr[common_cols], df_mdep[common_cols], df_mfoc[common_cols]],
        ignore_index=True,
    )
    resumen_gobiernos = _compute_gov_metrics(resumen_gobiernos)
    # Adjuntar mediana municipal a filas M_DEP
    mdep_extra = df_mdep[["gob_id", "avance_mediana_muni_pct", "num_municipalidades"]]
    resumen_gobiernos = resumen_gobiernos.merge(mdep_extra, on="gob_id", how="left")

    # 4. Promedios nacionales por nivel (GR excl. MML; Municipalidades todas)
    gr_reg = _compute_gov_metrics(df_gr[~df_gr["es_regimen_especial"]].copy())
    gr_valid = gr_reg[gr_reg["pim"] > 0]
    mnac_valid = df_mnac[df_mnac["pim"] > 0]

    prom_rows = []
    for nivel_key, df_n, label in [
        ("R", gr_valid, "Gobiernos Regionales (25 GR, excl. MML y Mancomunidades)"),
        ("M", mnac_valid, "Gobiernos Locales (Municipalidades, excl. Mancomunidades)"),
    ]:
        tot_pia = float(df_n["pia"].sum())
        tot_pim = float(df_n["pim"].sum())
        tot_cert = float(df_n["certificado"].sum())
        tot_dev = float(df_n["devengado"].sum())
        tot_inv_pim = float(df_n["inversion_pim"].sum())
        tot_inv_dev = float(df_n["inversion_devengado"].sum())
        tot_r18_pim = float(df_n["rubro18_pim"].sum())
        tot_r18_dev = float(df_n["rubro18_devengado"].sum())
        av = df_n["avance_pct"].dropna()
        prom_rows.append(
            {
                "anio": year,
                "nivel": nivel_key,
                "ambito": label,
                "n_gobiernos": int(len(df_n)),
                "pia": round(tot_pia, 2),
                "pim": round(tot_pim, 2),
                "certificado": round(tot_cert, 2),
                "devengado": round(tot_dev, 2),
                "inversion_pim": round(tot_inv_pim, 2),
                "inversion_devengado": round(tot_inv_dev, 2),
                "rubro18_pim": round(tot_r18_pim, 2),
                "rubro18_devengado": round(tot_r18_dev, 2),
                "avance_ponderado_pct": round(tot_dev / tot_pim * 100.0, 2) if tot_pim > 0 else None,
                "avance_promedio_simple_pct": round(float(av.mean()), 2) if len(av) else None,
                "avance_mediana_pct": round(float(av.median()), 2) if len(av) else None,
                "avance_p25_pct": round(float(av.quantile(0.25)), 2) if len(av) else None,
                "avance_p75_pct": round(float(av.quantile(0.75)), 2) if len(av) else None,
                "participacion_inversion_pct": round(tot_inv_dev / tot_dev * 100.0, 2) if tot_dev > 0 else None,
                "peso_rubro18_pct": round(tot_r18_dev / tot_dev * 100.0, 2) if tot_dev > 0 else None,
            }
        )
    promedios_nacionales = pd.DataFrame(prom_rows)

    # 5. Cortes (a) función, (b) genérica, (c) fuente/rubro
    df_func = _concat_sum(acc["funcion"], ["nivel", "gob_id", "dep_code", "FUNCION", "FUNCION_NOMBRE"], cut_metrics).rename(
        columns={**rename_cut, "FUNCION": "funcion_cod", "FUNCION_NOMBRE": "funcion_nombre"}
    )
    df_func["anio"] = year
    df_func["avance_pct"] = _safe_pct(df_func["devengado"], df_func["pim"])

    df_gen = _concat_sum(acc["generica"], ["nivel", "gob_id", "dep_code", "GENERICA_COD", "GENERICA_NOMBRE"], cut_metrics).rename(
        columns={**rename_cut, "GENERICA_COD": "generica_cod", "GENERICA_NOMBRE": "generica_nombre"}
    )
    df_gen["anio"] = year
    df_gen["avance_pct"] = _safe_pct(df_gen["devengado"], df_gen["pim"])

    df_fr = _concat_sum(
        acc["fuente_rubro"],
        ["nivel", "gob_id", "dep_code", "FUENTE_FINANCIAMIENTO", "FUENTE_FINANCIAMIENTO_NOMBRE", "RUBRO", "RUBRO_NOMBRE"],
        cut_metrics,
    ).rename(
        columns={
            **rename_cut,
            "FUENTE_FINANCIAMIENTO": "fuente_cod",
            "FUENTE_FINANCIAMIENTO_NOMBRE": "fuente_nombre",
            "RUBRO": "rubro_cod",
            "RUBRO_NOMBRE": "rubro_nombre",
        }
    )
    df_fr["anio"] = year
    df_fr["es_rubro18"] = df_fr["rubro_cod"] == "18"
    df_fr["avance_pct"] = _safe_pct(df_fr["devengado"], df_fr["pim"])

    # 6. Corte (d) devengado mensual (formato largo mes 1..12 + acumulado)
    df_mens_wide = _concat_sum(acc["mensual"], ["nivel", "gob_id", "dep_code"], ["MONTO_PIM", "MONTO_DEVENGADO_ANUAL"] + month_col_names)
    mens_records = []
    for row in df_mens_wide.itertuples(index=False):
        pim_val = float(row.MONTO_PIM)
        cum = 0.0
        for col_name, mes_num in MONTH_COLUMNS:
            if mes_num > mes_corte:
                break
            val = float(getattr(row, col_name))
            cum += val
            mens_records.append(
                {
                    "anio": year,
                    "nivel": row.nivel,
                    "gob_id": row.gob_id,
                    "dep_code": row.dep_code,
                    "mes": mes_num,
                    "devengado_mes": round(val, 2),
                    "devengado_acumulado": round(cum, 2),
                    "pim_anual": round(pim_val, 2),
                    "avance_acumulado_pct": round(cum / pim_val * 100.0, 2) if pim_val > 0 else None,
                }
            )
    devengado_mensual = pd.DataFrame(mens_records)

    # 7. Corte (e) proyectos (CUI) focales
    df_proj = _concat_sum(
        acc["proyectos"],
        ["nivel", "gob_id", "dep_code", "PRODUCTO_PROYECTO", "PRODUCTO_PROYECTO_NOMBRE", "FUNCION", "FUNCION_NOMBRE"],
        proj_metrics,
    ).rename(
        columns={
            **rename_cut,
            "R18_PIM": "pim_r18",
            "R18_DEV": "devengado_r18",
            "PRODUCTO_PROYECTO": "cui",
            "PRODUCTO_PROYECTO_NOMBRE": "proyecto_nombre",
            "FUNCION": "funcion_cod",
            "FUNCION_NOMBRE": "funcion_nombre",
        }
    )
    if not df_proj.empty:
        df_proj = df_proj[(df_proj["pim"] > 0) | (df_proj["devengado"] > 0)].copy()
        df_proj["anio"] = year
        df_proj["avance_pct"] = _safe_pct(df_proj["devengado"], df_proj["pim"])
        for col in ("pia", "pim", "certificado", "devengado", "pim_r18", "devengado_r18"):
            df_proj[col] = df_proj[col].round(2)

    # 8. Entidades focales vistas en este año (para construir correspondencia)
    ent_rows = []
    for p, meta in gr_meta.items():
        if p == MML_PLIEGO:
            continue
        ent_rows.append(
            {
                "anio": year,
                "gob_id": f"GR_{p}",
                "nivel": "R",
                "tipo_gobierno": "GR",
                "codigo_mef": p,
                "ejecutora_mef": "",
                "ubigeo_inei": meta["dep_code"] + "0000",
                "dep_code": meta["dep_code"],
                "departamento": DEPARTMENTS[meta["dep_code"]],
                "provincia": "",
                "distrito": "",
                "nombre_mef": meta["nombre_mef"],
                "es_focal": meta["dep_code"] in FOCAL_DEPARTMENTS,
            }
        )
    for sec, meta in muni_focal_meta.items():
        ent_rows.append(
            {
                "anio": year,
                "gob_id": f"M_{sec}",
                "nivel": "M",
                "tipo_gobierno": meta["tipo_gobierno"],
                "codigo_mef": sec,
                "ejecutora_mef": meta["ejecutora_mef"],
                "ubigeo_inei": meta["ubigeo"],
                "dep_code": meta["dep_code"],
                "departamento": DEPARTMENTS[meta["dep_code"]],
                "provincia": meta["provincia"],
                "distrito": meta["distrito"],
                "nombre_mef": meta["nombre_mef"],
                "es_focal": True,
            }
        )
    entidades_focales = pd.DataFrame(ent_rows)

    # 9. Canon departamental (Rubro 18 por departamento y nivel)
    canon_dep = _concat_sum(acc["canon_dep"], ["dep_code", "nivel"], ["R18_PIM", "R18_DEV"]).rename(
        columns={"R18_PIM": "rubro18_pim", "R18_DEV": "rubro18_devengado"}
    )
    canon_dep["anio"] = year

    logger.info(
        "Año %d extraído: %d GRs, %d munis focales, %d munis nacionales, %d proyectos focales",
        year,
        len(df_gr),
        len(df_mfoc),
        len(df_mnac),
        len(df_proj),
    )

    return YearExtraction(
        year=year,
        resumen_gobiernos=resumen_gobiernos,
        promedios_nacionales=promedios_nacionales,
        gasto_funcion=df_func,
        gasto_generica=df_gen,
        gasto_fuente_rubro=df_fr,
        devengado_mensual=devengado_mensual,
        proyectos_focales=df_proj,
        entidades_focales=entidades_focales,
        canon_departamental=canon_dep,
    )
