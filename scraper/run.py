"""Punto de entrada CLI del scraper del Observatorio del gasto subnacional en regiones con canon.

Ejemplos de uso:
    python -m scraper.run --build-static
    python -m scraper.run --backfill 2012-2025
    python -m scraper.run --year 2026
    python -m scraper.run --year auto
    python -m scraper.run --build-json
    python -m scraper.run --verify-ca
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import logging
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from scraper.build_json import build_all_json
from scraper.config import (
    BASE_IPC_YEAR,
    CANON_REGALIAS_FOCAM_RECURSOS,
    COMPARATORS_END_YEAR,
    COMPARATORS_START_YEAR,
    DATA_GEO_DIR,
    DATA_JSON_DIR,
    DATA_PROCESSED_DIR,
    DATA_RAW_DIR,
    DEPARTMENTS,
    FOCAL_DEPARTMENTS,
    GR_PLIEGO_TO_DEP,
    NUM_COMPARATORS,
    RUBRO18_NOMBRE_OFICIAL,
    SERIES_START_YEAR,
)
from scraper.extract_year import YearExtraction, extract_year_from_zip
from scraper.periodo import fin_de_mes, mes_cerrado_del_anio
from scraper.geo_idep import fetch_and_simplify_boundaries
from scraper.http_client import PoliteHttpClient
from scraper.ipc_bcrp import fetch_ipc_lima
from scraper.mef_client import MefDatosAbiertosClient, MefResourceInfo
from scraper.poblacion import (
    fetch_and_parse_poblacion_departamental,
    fetch_and_parse_poblacion_distrital,
)
from scraper.transferencias import (
    classify_transferencias_canon,
    extract_transferencias_year,
)
from scraper.validators import ValidationError, validate_year_tables
from scraper.verify_ca import verify_against_consulta_amigable

logger = logging.getLogger("scraper")

TABLE_FILES = {
    "resumen_anual_gobiernos": "resumen_anual_gobiernos.csv",
    "promedios_nacionales": "promedios_nacionales.csv",
    "gasto_funcion": "gasto_funcion.csv",
    "gasto_generica": "gasto_generica.csv",
    "gasto_fuente_rubro": "gasto_fuente_rubro.csv",
    "devengado_mensual": "devengado_mensual.csv",
    "proyectos_focales": "proyectos_focales.csv",
    "transferencias_rubro18": "transferencias_rubro18.csv",
    "transferencias_rubro18_dep": "transferencias_rubro18_departamental.csv",
}


def setup_logging(log_file: Path | None = None) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=handlers,
        force=True,
    )


def _read_existing_csv(path: Path, dtype: dict[str, Any] | None = None) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    return pd.read_csv(path, dtype=dtype)


def _merge_by_year(existing: pd.DataFrame, new_df: pd.DataFrame, years_replaced: set[int]) -> pd.DataFrame:
    if existing.empty:
        return new_df.copy()
    kept = existing[~existing["anio"].isin(years_replaced)].copy()
    if new_df.empty:
        return kept
    return pd.concat([kept, new_df], ignore_index=True)


def _attach_population_and_deflator(
    resumen: pd.DataFrame,
    promedios: pd.DataFrame,
    processed_dir: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Enriquece resumen y promedios con población INEI y soles constantes de 2025 (IPC BCRP)."""
    res = resumen.copy()
    prom = promedios.copy()

    # Eliminar columnas derivadas previas si existen para recalcular limpiamente
    drop_cols_res = [
        "poblacion",
        "poblacion_anio",
        "gasto_per_capita",
        "pim_per_capita",
        "deflactor_2025",
        "pim_const_2025",
        "devengado_const_2025",
        "gasto_per_capita_const_2025",
    ]
    res = res.drop(columns=[c for c in drop_cols_res if c in res.columns])
    drop_cols_prom = [
        "poblacion",
        "gasto_per_capita",
        "deflactor_2025",
        "pim_const_2025",
        "devengado_const_2025",
        "gasto_per_capita_const_2025",
    ]
    prom = prom.drop(columns=[c for c in drop_cols_prom if c in prom.columns])

    # 1. Población departamental (2012-2026) y distrital (2018-2026)
    pob_dep_path = processed_dir / "poblacion_departamental.csv"
    pob_dist_path = processed_dir / "poblacion_distrital.csv"

    pob_dep_map: dict[tuple[str, int], int] = {}
    pob_gr_map: dict[tuple[str, int], int] = {}
    if pob_dep_path.exists():
        df_pd = pd.read_csv(pob_dep_path, dtype={"dep_code": str})
        has_pob_gr = "poblacion_gr" in df_pd.columns
        for r in df_pd.itertuples(index=False):
            key = (str(r.dep_code).zfill(2), int(r.anio))
            pob_dep_map[key] = int(r.poblacion)
            if has_pob_gr:
                val_gr = getattr(r, "poblacion_gr", None)
                if pd.notna(val_gr):
                    pob_gr_map[key] = int(val_gr)
            else:
                pob_gr_map[key] = int(r.poblacion)

    pob_dist_map: dict[tuple[str, int], int] = {}
    if pob_dist_path.exists():
        df_pdi = pd.read_csv(pob_dist_path, dtype={"ubigeo": str})
        for r in df_pdi.dropna(subset=["poblacion"]).itertuples(index=False):
            pob_dist_map[(str(r.ubigeo).zfill(6), int(r.anio))] = int(r.poblacion)

    pobs: list[int | None] = []
    pob_years: list[int | None] = []
    for r in res.itertuples(index=False):
        y = int(r.anio)
        if r.nivel == "M":
            ub = str(r.ubigeo).zfill(6)
            p = pob_dist_map.get((ub, y))
            pobs.append(p)
            pob_years.append(y if p is not None else None)
        elif r.nivel == "R" and not bool(r.es_regimen_especial):
            # Para Gobiernos Regionales se usa `poblacion_gr`, que excluye la provincia de Lima (1501)
            # del GR Lima (Pliego 463, ámbito Lima Provincias).
            dep = str(r.dep_code).zfill(2)
            p = pob_gr_map.get((dep, y))
            pobs.append(p)
            pob_years.append(y if p is not None else None)
        elif r.nivel == "M_DEP" and not bool(r.es_regimen_especial):
            # El agregado municipal departamental sí incluye las 43 municipalidades de Lima Metropolitana.
            dep = str(r.dep_code).zfill(2)
            p = pob_dep_map.get((dep, y))
            pobs.append(p)
            pob_years.append(y if p is not None else None)
        else:
            pobs.append(None)
            pob_years.append(None)

    res["poblacion"] = pd.Series(pobs, dtype="Int64")
    res["poblacion_anio"] = pd.Series(pob_years, dtype="Int64")
    pob_num = pd.to_numeric(res["poblacion"], errors="coerce")
    res["gasto_per_capita"] = (res["devengado"] / pob_num.where(pob_num > 0)).round(2)
    res["pim_per_capita"] = (res["pim"] / pob_num.where(pob_num > 0)).round(2)

    # Población nacional para promedios nacionales:
    # - Nivel R (25 GR regulares, excl. MML): población de Perú menos provincia de Lima (1501).
    # - Nivel M (todas las municipalidades del país, incl. Lima Metropolitana): población total de Perú.
    prom_pobs: list[int | None] = []
    for r in prom.itertuples(index=False):
        y = int(r.anio)
        if r.nivel == "R":
            prom_pobs.append(pob_gr_map.get(("00", y)))
        else:
            prom_pobs.append(pob_dep_map.get(("00", y)))
    prom["poblacion"] = pd.Series(prom_pobs, dtype="Int64")
    prom_pob = pd.to_numeric(prom["poblacion"], errors="coerce")
    prom["gasto_per_capita"] = (prom["devengado"] / prom_pob.where(prom_pob > 0)).round(2)

    # 2. Deflactor IPC Lima BCRP (base 2025 = 1.0)
    ipc_path = processed_dir / "ipc_lima_bcrp.csv"
    if ipc_path.exists():
        df_ipc = pd.read_csv(ipc_path)
        ipc_map = {int(r.anio): float(r.deflactor_2025) for r in df_ipc.itertuples(index=False)}
        res["deflactor_2025"] = res["anio"].map(ipc_map)
        res["pim_const_2025"] = (res["pim"] * res["deflactor_2025"]).round(2)
        res["devengado_const_2025"] = (res["devengado"] * res["deflactor_2025"]).round(2)
        res["gasto_per_capita_const_2025"] = (res["gasto_per_capita"] * res["deflactor_2025"]).round(2)

        prom["deflactor_2025"] = prom["anio"].map(ipc_map)
        prom["pim_const_2025"] = (prom["pim"] * prom["deflactor_2025"]).round(2)
        prom["devengado_const_2025"] = (prom["devengado"] * prom["deflactor_2025"]).round(2)
        prom["gasto_per_capita_const_2025"] = (prom["gasto_per_capita"] * prom["deflactor_2025"]).round(2)

    return res, prom


def _attach_canon_transferencias(
    resumen: pd.DataFrame,
    transf_focal: pd.DataFrame,
    transf_dep: pd.DataFrame,
) -> pd.DataFrame:
    """Agrega el indicador 'Canon, regalías y FOCAM (transferencias)' acreditadas a resumen_anual_gobiernos."""
    res = resumen.copy()
    for col in ("canon_regalias_focam_acreditado", "canon_regalias_focam_per_capita"):
        if col in res.columns:
            res = res.drop(columns=[col])

    # Mapa (anio, gob_id) -> monto acreditado (solo conceptos de canon, regalías y FOCAM)
    gob_map: dict[tuple[int, str], float] = {}
    years_with_transf: set[int] = set()

    if not transf_dep.empty:
        td = classify_transferencias_canon(transf_dep)
        years_with_transf.update(int(y) for y in td["anio"].unique())
        td_canon = td[td["es_canon_regalias_focam"]].copy()
        dep_to_pliego = {dep: pliego for pliego, dep in GR_PLIEGO_TO_DEP.items()}
        grp_dep = td_canon.groupby(["anio", "dep_code", "nivel"], as_index=False)[
            "monto_acreditado"
        ].sum()
        for r in grp_dep.itertuples(index=False):
            y = int(r.anio)
            dep = str(r.dep_code).zfill(2)
            val = round(float(r.monto_acreditado), 2)
            if r.nivel == "R":
                pliego = dep_to_pliego.get(dep)
                if pliego:
                    gob_map[(y, f"GR_{pliego}")] = val
            elif r.nivel == "M":
                gob_map[(y, f"MDEP_{dep}")] = val

    if not transf_focal.empty:
        tf = classify_transferencias_canon(transf_focal)
        years_with_transf.update(int(y) for y in tf["anio"].unique())
        tf_canon = tf[(tf["es_canon_regalias_focam"]) & (tf["nivel"] == "M")].copy()
        grp_f = tf_canon.groupby(["anio", "gob_id"], as_index=False)["monto_acreditado"].sum()
        for r in grp_f.itertuples(index=False):
            gob_map[(int(r.anio), str(r.gob_id))] = round(float(r.monto_acreditado), 2)

    vals: list[float | None] = []
    for r in res.itertuples(index=False):
        y = int(r.anio)
        if y not in years_with_transf or bool(getattr(r, "es_regimen_especial", False)):
            vals.append(None)
        elif r.nivel in ("R", "M_DEP") or (
            r.nivel == "M" and str(r.dep_code).zfill(2) in FOCAL_DEPARTMENTS
        ):
            vals.append(gob_map.get((y, str(r.gob_id)), 0.0))
        else:
            vals.append(None)

    res["canon_regalias_focam_acreditado"] = pd.Series(vals, dtype="float64").round(2)
    pob_num = pd.to_numeric(res.get("poblacion"), errors="coerce")
    res["canon_regalias_focam_per_capita"] = (
        res["canon_regalias_focam_acreditado"] / pob_num.where(pob_num > 0)
    ).round(2)
    return res


def _build_comparadores(
    resumen: pd.DataFrame,
    transf_dep: pd.DataFrame,
) -> pd.DataFrame:
    """Identifica los 10 departamentos con mayores transferencias acreditadas 2012-2025 de
    canon, regalías y FOCAM (excl. Cusco e Ica; excl. renta de aduanas, participaciones y fondos).
    """
    if transf_dep is None or transf_dep.empty:
        raise ValidationError(
            "No hay datos de transferencias departamentales para calcular los comparadores "
            "de canon, regalías y FOCAM (no se admite respaldo por Rubro 18 completo)."
        )

    sub = resumen[
        (resumen["anio"] >= COMPARATORS_START_YEAR)
        & (resumen["anio"] <= COMPARATORS_END_YEAR)
        & (resumen["nivel"].isin(["R", "M_DEP"]))
        & (~resumen["es_regimen_especial"].fillna(False))
    ].copy()
    agg = (
        sub.groupby(["dep_code", "departamento"], as_index=False)
        .agg(
            rubro18_devengado_2012_2025=("rubro18_devengado", "sum"),
            rubro18_pim_2012_2025=("rubro18_pim", "sum"),
            devengado_total_2012_2025=("devengado", "sum"),
        )
    )

    td = classify_transferencias_canon(transf_dep)
    td["dep_code"] = td["dep_code"].astype(str).str.strip().str.zfill(2)
    t_sub = td[
        (td["anio"] >= COMPARATORS_START_YEAR)
        & (td["anio"] <= COMPARATORS_END_YEAR)
    ]
    t_all = (
        t_sub.groupby("dep_code", as_index=False)["monto_acreditado"]
        .sum()
        .rename(columns={"monto_acreditado": "rubro18_transferido_2012_2025"})
    )
    t_canon = (
        t_sub[t_sub["es_canon_regalias_focam"]]
        .groupby("dep_code", as_index=False)["monto_acreditado"]
        .sum()
        .rename(columns={"monto_acreditado": "canon_regalias_focam_2012_2025"})
    )
    t_aduanas = (
        t_sub[t_sub["recurso_cod"] == "352"]
        .groupby("dep_code", as_index=False)["monto_acreditado"]
        .sum()
        .rename(columns={"monto_acreditado": "renta_aduanas_2012_2025"})
    )

    agg = agg.merge(t_canon, on="dep_code", how="left")
    agg = agg.merge(t_all, on="dep_code", how="left")
    agg = agg.merge(t_aduanas, on="dep_code", how="left")
    agg["canon_regalias_focam_2012_2025"] = agg["canon_regalias_focam_2012_2025"].fillna(0.0)
    agg["renta_aduanas_2012_2025"] = agg["renta_aduanas_2012_2025"].fillna(0.0)

    agg["es_focal"] = agg["dep_code"].isin(FOCAL_DEPARTMENTS.keys())
    agg = agg.sort_values(
        ["canon_regalias_focam_2012_2025", "dep_code"], ascending=[False, True]
    ).reset_index(drop=True)
    agg["ranking_nacional_canon"] = agg.index + 1

    non_focal = agg[~agg["es_focal"]].head(NUM_COMPARATORS)["dep_code"].tolist()
    agg["es_comparador"] = agg["dep_code"].isin(non_focal)
    for col in (
        "canon_regalias_focam_2012_2025",
        "rubro18_transferido_2012_2025",
        "renta_aduanas_2012_2025",
        "rubro18_devengado_2012_2025",
        "rubro18_pim_2012_2025",
        "devengado_total_2012_2025",
    ):
        if col in agg.columns:
            agg[col] = pd.to_numeric(agg[col], errors="coerce").round(2)
    agg["peso_rubro18_2012_2025_pct"] = (
        agg["rubro18_devengado_2012_2025"] / agg["devengado_total_2012_2025"] * 100.0
    ).round(2)
    return agg


def _build_promedios_comparadores(
    resumen: pd.DataFrame,
    comparadores: pd.DataFrame,
) -> pd.DataFrame:
    """Calcula promedios ponderados y medianas anuales de los 10 departamentos comparadores por nivel."""
    comp_deps = set(
        comparadores[comparadores["es_comparador"] == True]["dep_code"].astype(str).str.zfill(2)
    )
    sub = resumen[
        (resumen["nivel"].isin(["R", "M_DEP"]))
        & (resumen["dep_code"].astype(str).str.zfill(2).isin(comp_deps))
        & (~resumen["es_regimen_especial"].fillna(False))
    ].copy()

    rows: list[dict[str, Any]] = []
    for (anio, nivel), grp in sub.groupby(["anio", "nivel"]):
        pim = float(grp["pim"].sum())
        dev = float(grp["devengado"].sum())
        pia = float(grp["pia"].sum())
        cert = float(grp["certificado"].sum())
        inv_pim = float(grp["inversion_pim"].sum())
        inv_dev = float(grp["inversion_devengado"].sum())
        r18_pim = float(grp["rubro18_pim"].sum())
        r18_dev = float(grp["rubro18_devengado"].sum())
        pob_series = pd.to_numeric(grp["poblacion"], errors="coerce")
        all_pob_present = bool(pob_series.notna().all() and (pob_series > 0).all())
        pob = float(pob_series.sum()) if all_pob_present else None
        canon_tr = float(
            pd.to_numeric(grp.get("canon_regalias_focam_acreditado"), errors="coerce")
            .dropna()
            .sum()
        )
        av_valid = grp["avance_pct"].dropna()
        pc_valid = grp["gasto_per_capita"].dropna() if all_pob_present else pd.Series(dtype="float64")
        inv_valid = grp["participacion_inversion_pct"].dropna()
        rows.append(
            {
                "anio": int(anio),
                "nivel": nivel,
                "ambito": (
                    "10 departamentos comparadores – Gobiernos Regionales"
                    if nivel == "R"
                    else "10 departamentos comparadores – Agregado municipal"
                ),
                "n_departamentos": int(grp["dep_code"].nunique()),
                "pia": round(pia, 2),
                "pim": round(pim, 2),
                "certificado": round(cert, 2),
                "devengado": round(dev, 2),
                "inversion_pim": round(inv_pim, 2),
                "inversion_devengado": round(inv_dev, 2),
                "rubro18_pim": round(r18_pim, 2),
                "rubro18_devengado": round(r18_dev, 2),
                "canon_regalias_focam_acreditado": round(canon_tr, 2),
                "avance_ponderado_pct": round(dev / pim * 100.0, 2) if pim > 0 else None,
                "avance_promedio_simple_pct": round(float(av_valid.mean()), 2)
                if not av_valid.empty
                else None,
                "avance_mediana_pct": round(float(av_valid.median()), 2)
                if not av_valid.empty
                else None,
                "participacion_inversion_pct": round(inv_dev / dev * 100.0, 2)
                if dev > 0
                else None,
                "participacion_inversion_mediana_pct": round(float(inv_valid.median()), 2)
                if not inv_valid.empty
                else None,
                "peso_rubro18_pct": round(r18_dev / dev * 100.0, 2) if dev > 0 else None,
                "poblacion": int(pob) if pob is not None and pob > 0 else None,
                "gasto_per_capita": round(dev / pob, 2) if pob is not None and pob > 0 else None,
                "gasto_per_capita_mediana": round(float(pc_valid.median()), 2)
                if not pc_valid.empty
                else None,
            }
        )
    return pd.DataFrame(rows).sort_values(["anio", "nivel"]).reset_index(drop=True)


def _build_correspondencia(
    resumen: pd.DataFrame,
    entidades_hist: pd.DataFrame,
    processed_dir: Path,
) -> pd.DataFrame:
    """Construye la tabla versionada de correspondencia MEF <-> ubigeo INEI."""
    # Combinar historial de entidades de resumen (todos los años) + ejecutora_mef de entidades_hist
    foc = resumen[
        ((resumen["nivel"] == "R") & (resumen["tipo_gobierno"] == "GR"))
        | ((resumen["nivel"] == "M") & (resumen["dep_code"].isin(FOCAL_DEPARTMENTS.keys())))
    ].copy()

    # Último nombre y rango de años en que aparece cada gobierno
    foc_sorted = foc.sort_values(["gob_id", "anio"])
    latest = foc_sorted.groupby("gob_id", as_index=False).last()
    span = (
        foc_sorted.groupby("gob_id", as_index=False)
        .agg(primer_anio=("anio", "min"), ultimo_anio=("anio", "max"), anios_con_datos=("anio", "nunique"))
    )
    out = latest[
        [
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
        ]
    ].merge(span, on="gob_id", how="left")
    out = out.rename(columns={"ubigeo": "ubigeo_inei", "nombre": "nombre_mef"})
    out["ejecutora_mef"] = out.apply(
        lambda r: r["ubigeo_inei"] if r["nivel"] == "M" else "", axis=1
    )

    if not entidades_hist.empty and "ejecutora_mef" in entidades_hist.columns:
        ej_map = (
            entidades_hist.sort_values("anio")
            .dropna(subset=["ejecutora_mef"])
            .groupby("gob_id")["ejecutora_mef"]
            .last()
            .to_dict()
        )
        out["ejecutora_mef"] = out.apply(
            lambda r: ej_map.get(r["gob_id"], r["ejecutora_mef"]), axis=1
        )

    # Enriquecer con nombre oficial INEI de población distrital y verificación contra GeoJSON IDEP
    inei_names: dict[str, str] = {}
    pob_dist_path = processed_dir / "poblacion_distrital.csv"
    if pob_dist_path.exists():
        df_p = pd.read_csv(pob_dist_path, dtype={"ubigeo": str})
        inei_names = df_p.drop_duplicates("ubigeo").set_index("ubigeo")["distrito_inei"].to_dict()

    idep_ubigeos: set[str] = set()
    for dep_name in FOCAL_DEPARTMENTS.values():
        gpath = processed_dir / "geo" / f"{dep_name.lower()}_distritos.geojson"
        if gpath.exists():
            gj = json.loads(gpath.read_text(encoding="utf-8"))
            for feat in gj.get("features", []):
                idep_ubigeos.add(str(feat["properties"]["ubigeo"]).zfill(6))

    out["distrito_inei"] = out["ubigeo_inei"].map(lambda u: inei_names.get(u, ""))
    out["en_idep_geojson"] = out.apply(
        lambda r: (r["ubigeo_inei"] in idep_ubigeos) if r["nivel"] == "M" else None,
        axis=1,
    )
    out["nombre_normalizado"] = out.apply(
        lambda r: (
            f"GR {r['departamento'].title()}"
            if r["tipo_gobierno"] == "GR"
            else (
                f"M.P. {r['distrito'].title()}"
                if r["tipo_gobierno"] == "MP"
                else f"M.D. {r['distrito'].title()}"
            )
        ),
        axis=1,
    )
    out["nota"] = out.apply(
        lambda r: (
            f"Primer registro SIAF en {int(r['primer_anio'])} (distrito creado después de 2012)"
            if r["nivel"] == "M" and int(r["primer_anio"]) > SERIES_START_YEAR
            else ""
        ),
        axis=1,
    )
    return out.sort_values(["nivel", "dep_code", "ubigeo_inei"]).reset_index(drop=True)


def run_build_static(http: PoliteHttpClient | None = None) -> dict[str, Any]:
    """Construye los insumos estáticos: población INEI, IPC BCRP y límites IDEP."""
    client = http or PoliteHttpClient()
    pob_dist = fetch_and_parse_poblacion_distrital(http=client)
    pob_dep = fetch_and_parse_poblacion_departamental(http=client)
    ipc = fetch_ipc_lima(http=client)
    geo = fetch_and_simplify_boundaries(http=client)
    return {
        "poblacion_distrital_distritos": int(pob_dist["ubigeo"].nunique()),
        "poblacion_departamental_deps": int(pob_dep["dep_code"].nunique()),
        "ipc_anios": int(len(ipc)),
        "geo": geo,
    }


def process_years(
    years: list[int],
    is_incremental: bool = False,
    force_download: bool = False,
    skip_transferencias: bool = False,
    workers: int = 1,
    processed_dir: Path = DATA_PROCESSED_DIR,
    raw_dir: Path = DATA_RAW_DIR,
) -> dict[str, Any]:
    """Descarga, procesa, valida y publica atómicamente los años solicitados."""
    http = PoliteHttpClient()
    mef = MefDatosAbiertosClient(http=http)
    processed_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    # Asegurar insumos estáticos (población, IPC, geo) antes de enriquecer
    if not (processed_dir / "poblacion_distrital.csv").exists() or not (processed_dir / "poblacion_departamental.csv").exists():
        fetch_and_parse_poblacion_distrital(http=http, raw_dir=raw_dir, out_path=processed_dir / "poblacion_distrital.csv")
        fetch_and_parse_poblacion_departamental(http=http, raw_dir=raw_dir, out_path=processed_dir / "poblacion_departamental.csv")
    if not (processed_dir / "ipc_lima_bcrp.csv").exists() or is_incremental:
        try:
            fetch_ipc_lima(end_year=max(years), http=http, out_path=processed_dir / "ipc_lima_bcrp.csv")
        except Exception as exc:
            logger.warning("No se pudo refrescar IPC BCRP (%s); se conserva versión previa si existe", exc)
    if not (processed_dir / "geo" / "cusco_distritos.geojson").exists():
        fetch_and_simplify_boundaries(http=http, raw_dir=raw_dir, geo_dir=processed_dir / "geo")

    # Cargar publicación previa (para validación inter-corrida y preservación de años cerrados)
    prev_resumen = _read_existing_csv(
        processed_dir / TABLE_FILES["resumen_anual_gobiernos"],
        dtype={"codigo_mef": str, "ubigeo": str, "dep_code": str},
    )
    prev_meta_path = processed_dir / "metadata.json"
    prev_meta: dict[str, Any] = (
        json.loads(prev_meta_path.read_text(encoding="utf-8")) if prev_meta_path.exists() else {}
    )

    extractions: list[YearExtraction] = []
    transf_focal_parts: list[pd.DataFrame] = []
    transf_dep_parts: list[pd.DataFrame] = []
    cutoffs: dict[str, dict[str, str]] = dict(prev_meta.get("cortes_por_anio", {}))
    validations: list[dict[str, Any]] = []

    current_cal_year = datetime.now(timezone.utc).year
    max_requested = max(years)
    sorted_years = sorted(years)

    # 1. Descarga secuencial y cortés de todos los ZIP requeridos
    downloaded_gasto: list[tuple[int, Path, MefResourceInfo]] = []
    downloaded_transf: dict[int, tuple[Path, MefResourceInfo]] = {}
    for year in sorted_years:
        zip_path, res_info = mef.download_gasto_zip(
            year, raw_dir=raw_dir, force=force_download
        )
        downloaded_gasto.append((year, zip_path, res_info))
        if not skip_transferencias:
            try:
                t_zip, t_info = mef.download_transferencias_zip(
                    year, raw_dir=raw_dir, force=force_download
                )
                downloaded_transf[year] = (t_zip, t_info)
            except Exception as exc:
                logger.warning("Transferencias %d no descargadas (%s); se continúa sin bloquear", year, exc)

    # 1b. Periodo de análisis: solo meses cerrados según la fecha de corte de cada archivo.
    #     Un año sin ningún mes cerrado (p. ej. 2027 descargado el 1 de enero) no se publica.
    mes_por_anio: dict[int, int] = {}
    for yr, _zp, info in list(downloaded_gasto):
        mes = mes_cerrado_del_anio(info.cutoff_date, yr)
        if mes == 0:
            logger.info(
                "Año %d sin meses cerrados (fuente al %s): no se publica todavía", yr, info.cutoff_date
            )
            downloaded_gasto.remove((yr, _zp, info))
            downloaded_transf.pop(yr, None)
            continue
        mes_por_anio[yr] = mes
        logger.info("Año %d: meses cerrados 1..%d (fuente al %s)", yr, mes, info.cutoff_date)
    if not downloaded_gasto:
        logger.info("Ningún año con meses cerrados; no hay nada que publicar")
        return {"years_processed": [], "all_years": [], "validations": [], "json_files": 0, "latest_cutoff": ""}
    years = [yr for yr, _zp, _info in downloaded_gasto]
    max_requested = max(years)

    # 2. Extracción (en paralelo en CPU local si workers > 1 y varios años)
    extracted_by_year: dict[int, YearExtraction] = {}
    if workers > 1 and len(downloaded_gasto) > 1:
        logger.info("Extrayendo %d años en paralelo con %d procesos locales...", len(downloaded_gasto), workers)
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futs = {
                pool.submit(extract_year_from_zip, zp, yr, mes_corte=mes_por_anio[yr]): yr
                for yr, zp, _ in downloaded_gasto
            }
            for fut, yr in futs.items():
                extracted_by_year[yr] = fut.result()
    else:
        for yr, zp, _ in downloaded_gasto:
            extracted_by_year[yr] = extract_year_from_zip(zp, yr, mes_corte=mes_por_anio[yr])

    # 3. Validación estricta año por año ANTES de mezclar o escribir nada
    for year, _zp, res_info in downloaded_gasto:
        ext = extracted_by_year[year]
        # La regla "el devengado no disminuye" solo compara cortes del mismo periodo o
        # posteriores: la publicación previa debe declarar su mes cerrado y no superar el nuevo.
        prev_mes = cutoffs.get(str(year), {}).get("mes_cerrado")
        comparable = (
            is_incremental and prev_mes is not None and int(prev_mes) <= mes_por_anio[year]
        )
        val = validate_year_tables(
            year=year,
            resumen=ext.resumen_gobiernos,
            promedios=ext.promedios_nacionales,
            funcion=ext.gasto_funcion,
            generica=ext.gasto_generica,
            fuente_rubro=ext.gasto_fuente_rubro,
            mensual=ext.devengado_mensual,
            prev_resumen=prev_resumen if comparable else None,
            is_current_year=(year >= current_cal_year or (is_incremental and year == max_requested)),
        )
        validations.append(
            {
                "anio": val.year,
                "n_grs": val.n_grs,
                "n_focal_munis": val.n_focal_munis,
                "total_pim_focal": val.total_pim_focal,
                "total_dev_focal": val.total_dev_focal,
                "checks": val.checks_passed,
            }
        )
        extractions.append(ext)
        cutoffs[str(year)] = {
            "archivo": res_info.filename,
            "url": res_info.zip_url,
            "fecha_corte": fin_de_mes(year, mes_por_anio[year]),
            "mes_cerrado": mes_por_anio[year],
            "fecha_fuente": res_info.cutoff_date,
            "last_modified_fuente": res_info.last_modified_raw,
        }
        if year in downloaded_transf:
            t_zip, t_info = downloaded_transf[year]
            try:
                tf, td = extract_transferencias_year(t_zip, year, mes_corte=mes_por_anio[year])
                transf_focal_parts.append(tf)
                transf_dep_parts.append(td)
                cutoffs[str(year)]["transferencias_archivo"] = t_info.filename
                cutoffs[str(year)]["transferencias_fecha_corte"] = t_info.cutoff_date
            except Exception as exc:
                logger.warning("Transferencias %d no procesadas (%s); se continúa sin bloquear", year, exc)

    years_set = set(years)

    # Mezclar años nuevos con años previos ya publicados
    new_res = pd.concat([e.resumen_gobiernos for e in extractions], ignore_index=True)
    new_prom = pd.concat([e.promedios_nacionales for e in extractions], ignore_index=True)
    new_func = pd.concat([e.gasto_funcion for e in extractions], ignore_index=True)
    new_gen = pd.concat([e.gasto_generica for e in extractions], ignore_index=True)
    new_fr = pd.concat([e.gasto_fuente_rubro for e in extractions], ignore_index=True)
    new_mens = pd.concat([e.devengado_mensual for e in extractions], ignore_index=True)
    new_proj = pd.concat([e.proyectos_focales for e in extractions], ignore_index=True)
    new_ent = pd.concat([e.entidades_focales for e in extractions], ignore_index=True)
    new_tf = pd.concat(transf_focal_parts, ignore_index=True) if transf_focal_parts else pd.DataFrame()
    new_td = pd.concat(transf_dep_parts, ignore_index=True) if transf_dep_parts else pd.DataFrame()

    merged_res = _merge_by_year(prev_resumen, new_res, years_set)
    merged_prom = _merge_by_year(
        _read_existing_csv(processed_dir / TABLE_FILES["promedios_nacionales"]),
        new_prom,
        years_set,
    )
    merged_func = _merge_by_year(
        _read_existing_csv(
            processed_dir / TABLE_FILES["gasto_funcion"],
            dtype={"dep_code": str, "funcion_cod": str},
        ),
        new_func,
        years_set,
    )
    merged_gen = _merge_by_year(
        _read_existing_csv(
            processed_dir / TABLE_FILES["gasto_generica"],
            dtype={"dep_code": str, "generica_cod": str},
        ),
        new_gen,
        years_set,
    )
    merged_fr = _merge_by_year(
        _read_existing_csv(
            processed_dir / TABLE_FILES["gasto_fuente_rubro"],
            dtype={"dep_code": str, "fuente_cod": str, "rubro_cod": str},
        ),
        new_fr,
        years_set,
    )
    merged_mens = _merge_by_year(
        _read_existing_csv(
            processed_dir / TABLE_FILES["devengado_mensual"],
            dtype={"dep_code": str},
        ),
        new_mens,
        years_set,
    )
    merged_proj = _merge_by_year(
        _read_existing_csv(
            processed_dir / TABLE_FILES["proyectos_focales"],
            dtype={"dep_code": str, "cui": str, "funcion_cod": str},
        ),
        new_proj,
        years_set,
    )
    merged_tf = _merge_by_year(
        _read_existing_csv(
            processed_dir / TABLE_FILES["transferencias_rubro18"],
            dtype={"dep_code": str, "recurso_cod": str},
        ),
        new_tf,
        years_set,
    )
    merged_td = _merge_by_year(
        _read_existing_csv(
            processed_dir / TABLE_FILES["transferencias_rubro18_dep"],
            dtype={"dep_code": str, "recurso_cod": str},
        ),
        new_td,
        years_set,
    )

    # Enriquecer con población INEI, soles constantes 2025 (IPC BCRP) y transferencias de canon/regalías/FOCAM
    merged_res, merged_prom = _attach_population_and_deflator(merged_res, merged_prom, processed_dir)
    merged_res = _attach_canon_transferencias(merged_res, merged_tf, merged_td)

    # Ordenar tablas para diffs limpios en git
    merged_res = merged_res.sort_values(["anio", "nivel", "dep_code", "gob_id"]).reset_index(drop=True)
    merged_prom = merged_prom.sort_values(["anio", "nivel"]).reset_index(drop=True)
    merged_func = merged_func.sort_values(["anio", "nivel", "gob_id", "funcion_cod"]).reset_index(drop=True)
    merged_gen = merged_gen.sort_values(["anio", "nivel", "gob_id", "generica_cod"]).reset_index(drop=True)
    merged_fr = merged_fr.sort_values(["anio", "nivel", "gob_id", "fuente_cod", "rubro_cod"]).reset_index(drop=True)
    merged_mens = merged_mens.sort_values(["anio", "nivel", "gob_id", "mes"]).reset_index(drop=True)
    if not merged_proj.empty:
        merged_proj = merged_proj.sort_values(["anio", "gob_id", "pim"], ascending=[True, True, False]).reset_index(drop=True)
    if not merged_tf.empty:
        merged_tf = merged_tf.sort_values(["anio", "gob_id", "recurso_cod"]).reset_index(drop=True)
    if not merged_td.empty:
        merged_td = merged_td.sort_values(["anio", "dep_code", "nivel", "recurso_cod"]).reset_index(drop=True)

    # Comparadores (2012-2025 por canon, regalías y FOCAM), promedios comparadores y correspondencia
    comparadores = _build_comparadores(merged_res, merged_td)
    prom_comparadores = _build_promedios_comparadores(merged_res, comparadores)
    corresp = _build_correspondencia(merged_res, new_ent, processed_dir)

    # Metadatos globales
    all_years = sorted(int(y) for y in merged_res["anio"].unique())
    latest_year = max(all_years)
    latest_cutoff = cutoffs.get(str(latest_year), {}).get("fecha_corte", "")
    metadata = {
        "fuente_primaria": "MEF – Portal de Datos Abiertos (Presupuesto y Ejecución de Gasto – Devengado Mensual)",
        "fuente_transferencias": "MEF – Portal de Datos Abiertos (Transferencias de fondos y asignaciones financieras)",
        "fuente_contraste": "MEF – SIAF Consulta Amigable",
        "fuente_poblacion_distrital": "INEI – Población total proyectada al 30 de junio, 2018-2026",
        "fuente_poblacion_departamental": "INEI – Boletín Especial N° 25 (proy_03_4.xlsx), 2012-2026",
        "fuente_ipc": f"BCRP – IPC Lima Metropolitana ({BASE_IPC_YEAR} = base soles constantes, serie PN38705PM)",
        "fuente_limites": "IDEP – Límite Distrital (FeatureServer/5, simplificado)",
        "anios_disponibles": all_years,
        "anio_en_curso": latest_year,
        "fecha_corte_ultimo_anio": latest_cutoff,
        "mes_cerrado_ultimo_anio": cutoffs.get(str(latest_year), {}).get("mes_cerrado"),
        "fecha_fuente_ultimo_anio": cutoffs.get(str(latest_year), {}).get("fecha_fuente", ""),
        "criterio_periodo": (
            "Solo meses cerrados: el año en curso suma el devengado y las transferencias "
            "de enero al último mes completo antes de la fecha de la fuente MEF. "
            "Actualización el día 1 de cada mes."
        ),
        "actualizado_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "regiones_focales": FOCAL_DEPARTMENTS,
        "comparadores_canon": comparadores[comparadores["es_comparador"] == True]["departamento"].tolist(),
        "criterio_comparadores": (
            f"Top {NUM_COMPARATORS} departamentos por transferencias acreditadas acumuladas "
            f"{COMPARATORS_START_YEAR}-{COMPARATORS_END_YEAR} de canon, regalías y FOCAM "
            "(excluye Cusco e Ica; excluye renta de aduanas, participaciones, fondos, "
            "Plan de Incentivos y saldos)."
        ),
        "rubro18_nombre_oficial": RUBRO18_NOMBRE_OFICIAL,
        "conceptos_canon_regalias_focam": [
            {"codigo": k, "nombre": v[0], "grupo": v[1]}
            for k, v in CANON_REGALIAS_FOCAM_RECURSOS.items()
        ],
        "nota_mml": (
            "La Municipalidad Metropolitana de Lima (Pliego 465, régimen especial) se excluye del promedio "
            "nacional de Gobiernos Regionales. En consistencia con esa exclusión, el denominador poblacional "
            "del GR Lima (Pliego 463, Lima Provincias) y del promedio ponderado nacional de GR (25 GR) "
            "descuenta la provincia de Lima (ubigeo 1501, Lima Metropolitana) según la serie provincial INEI 2018-2026 "
            "(2012-2017 queda sin dato, sin interpolar)."
        ),
        "nota_mancomunidades": "Las Mancomunidades Regionales (sector 98) y Mancomunidades Municipales (SEC_EJEC 35xxxx) se excluyen de los conteos y promedios de GR y municipalidades.",
        "cortes_por_anio": cutoffs,
    }

    # Escritura atómica mediante directorio temporal (si falla algo, nada publicado se toca)
    staging = Path(tempfile.mkdtemp(prefix=".staging_", dir=processed_dir))
    try:
        tables_to_write = {
            TABLE_FILES["resumen_anual_gobiernos"]: merged_res,
            TABLE_FILES["promedios_nacionales"]: merged_prom,
            "promedios_comparadores.csv": prom_comparadores,
            TABLE_FILES["gasto_funcion"]: merged_func,
            TABLE_FILES["gasto_generica"]: merged_gen,
            TABLE_FILES["gasto_fuente_rubro"]: merged_fr,
            TABLE_FILES["devengado_mensual"]: merged_mens,
            TABLE_FILES["proyectos_focales"]: merged_proj,
            TABLE_FILES["transferencias_rubro18"]: merged_tf,
            TABLE_FILES["transferencias_rubro18_dep"]: merged_td,
            "comparadores_canon.csv": comparadores,
            "correspondencia_mef_ubigeo.csv": corresp,
        }
        for fname, df in tables_to_write.items():
            out_p = staging / fname
            df.to_csv(out_p, index=False, encoding="utf-8")
            size_mb = out_p.stat().st_size / 1e6
            if size_mb > 48.0:
                raise ValidationError(
                    f"Archivo {fname} excede límite seguro de versionado ({size_mb:.1f} MB > 48 MB)"
                )

        (staging / "metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        # Mover archivos validados al destino final
        for item in staging.iterdir():
            shutil.move(str(item), str(processed_dir / item.name))
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    # Reconstruir JSON compactos para el sitio
    json_sizes = build_all_json(processed_dir=processed_dir, json_dir=processed_dir / "json")
    return {
        "years_processed": years,
        "all_years": all_years,
        "validations": validations,
        "json_files": len(json_sizes),
        "latest_cutoff": latest_cutoff,
    }


def rebuild_derived_tables(processed_dir: Path = DATA_PROCESSED_DIR) -> dict[str, Any]:
    """Recalcula tablas derivadas (comparadores, promedios comparadores, canon en resumen, metadata y JSONs)
    directamente desde los CSV existentes sin redescargar ZIPs del MEF. Usa las mismas reglas que process_years.
    """
    resumen = _read_existing_csv(
        processed_dir / TABLE_FILES["resumen_anual_gobiernos"],
        dtype={"codigo_mef": str, "ubigeo": str, "dep_code": str},
    )
    promedios = _read_existing_csv(processed_dir / TABLE_FILES["promedios_nacionales"])
    transf_f = _read_existing_csv(
        processed_dir / TABLE_FILES["transferencias_rubro18"],
        dtype={"dep_code": str, "recurso_cod": str},
    )
    transf_d = _read_existing_csv(
        processed_dir / TABLE_FILES["transferencias_rubro18_dep"],
        dtype={"dep_code": str, "recurso_cod": str},
    )

    resumen, promedios = _attach_population_and_deflator(resumen, promedios, processed_dir)
    resumen = _attach_canon_transferencias(resumen, transf_f, transf_d)
    resumen = resumen.sort_values(["anio", "nivel", "dep_code", "gob_id"]).reset_index(drop=True)
    promedios = promedios.sort_values(["anio", "nivel"]).reset_index(drop=True)

    comparadores = _build_comparadores(resumen, transf_d)
    prom_comparadores = _build_promedios_comparadores(resumen, comparadores)

    meta_path = processed_dir / "metadata.json"
    metadata = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    metadata["comparadores_canon"] = comparadores[comparadores["es_comparador"] == True]["departamento"].tolist()
    metadata["criterio_comparadores"] = (
        f"Top {NUM_COMPARATORS} departamentos por transferencias acreditadas acumuladas "
        f"{COMPARATORS_START_YEAR}-{COMPARATORS_END_YEAR} de canon, regalías y FOCAM "
        "(excluye Cusco e Ica; excluye renta de aduanas, participaciones, fondos, "
        "Plan de Incentivos y saldos)."
    )
    metadata["rubro18_nombre_oficial"] = RUBRO18_NOMBRE_OFICIAL
    metadata["conceptos_canon_regalias_focam"] = [
        {"codigo": k, "nombre": v[0], "grupo": v[1]}
        for k, v in CANON_REGALIAS_FOCAM_RECURSOS.items()
    ]
    metadata["nota_mml"] = (
        "La Municipalidad Metropolitana de Lima (Pliego 465, régimen especial) se excluye del promedio "
        "nacional de Gobiernos Regionales. En consistencia con esa exclusión, el denominador poblacional "
        "del GR Lima (Pliego 463, Lima Provincias) y del promedio ponderado nacional de GR (25 GR) "
        "descuenta la provincia de Lima (ubigeo 1501, Lima Metropolitana) según la serie provincial INEI 2018-2026 "
        "(2012-2017 queda sin dato, sin interpolar)."
    )

    staging = Path(tempfile.mkdtemp(prefix=".staging_", dir=processed_dir))
    try:
        for fname, df in (
            (TABLE_FILES["resumen_anual_gobiernos"], resumen),
            (TABLE_FILES["promedios_nacionales"], promedios),
            ("promedios_comparadores.csv", prom_comparadores),
            ("comparadores_canon.csv", comparadores),
        ):
            df.to_csv(staging / fname, index=False, encoding="utf-8")
        (staging / "metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        for item in staging.iterdir():
            shutil.move(str(item), str(processed_dir / item.name))
    finally:
        shutil.rmtree(staging, ignore_errors=True)

    sizes = build_all_json(processed_dir=processed_dir, json_dir=processed_dir / "json")
    return {
        "comparadores": metadata["comparadores_canon"],
        "json_files": len(sizes),
    }


def _parse_year_range(spec: str) -> list[int]:
    if "-" in spec:
        a, b = spec.split("-", 1)
        return list(range(int(a), int(b) + 1))
    return [int(x.strip()) for x in spec.split(",") if x.strip()]


def _resolve_auto_years(processed_dir: Path) -> list[int]:
    """Determina qué año(s) refrescar en modo automático (maneja cambio de año en enero)."""
    mef = MefDatosAbiertosClient()
    available = mef.available_gasto_years()
    now_year = datetime.now(timezone.utc).year
    latest_avail = max(available) if available else now_year
    target_year = min(now_year, latest_avail) if now_year in available else latest_avail

    meta_path = processed_dir / "metadata.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        prev_current = int(meta.get("anio_en_curso", target_year))
        # Si pasamos a enero de un año nuevo, hacer un último corte de cierre del año anterior
        if target_year > prev_current and prev_current in available:
            logger.info(
                "Cambio de año detectado (%d -> %d): cierre final de %d + actualización de %d",
                prev_current,
                target_year,
                prev_current,
                target_year,
            )
            return [prev_current, target_year]
    return [target_year]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Scraper del Observatorio del gasto subnacional en regiones con canon"
    )
    parser.add_argument("--year", help="Año incremental a refrescar (ej. 2026 o 'auto')")
    parser.add_argument("--backfill", help="Rango inicial de años cerrados (ej. 2012-2025)")
    parser.add_argument("--build-static", action="store_true", help="Descargar/procesar población INEI, IPC BCRP y límites IDEP")
    parser.add_argument("--build-json", action="store_true", help="Reconstruir JSON compactos desde CSVs")
    parser.add_argument("--rebuild-derived", action="store_true", help="Recalcular comparadores, promedios comparadores, indicador canon y JSONs desde CSVs")
    parser.add_argument("--verify-ca", action="store_true", help="Contrastar 2025 y 2026 contra Consulta Amigable")
    parser.add_argument("--force", action="store_true", help="Forzar redescarga aunque exista caché local")
    parser.add_argument("--skip-transferencias", action="store_true", help="Omitir descarga de Transferencias")
    parser.add_argument("--workers", type=int, default=1, help="Procesos paralelos locales para extracción de CSV")
    parser.add_argument("--log-file", help="Ruta opcional para guardar log de corrida")
    args = parser.parse_args(argv)

    setup_logging(Path(args.log_file) if args.log_file else None)

    try:
        if args.build_static:
            res = run_build_static()
            logger.info("Insumos estáticos listos: %s", res)

        if args.backfill:
            years = _parse_year_range(args.backfill)
            res = process_years(
                years=years,
                is_incremental=False,
                force_download=args.force,
                skip_transferencias=args.skip_transferencias,
                workers=args.workers,
            )
            logger.info("Backfill completado: %s", res["all_years"])

        if args.year:
            if args.year.lower() == "auto":
                years = _resolve_auto_years(DATA_PROCESSED_DIR)
            else:
                years = _parse_year_range(args.year)
            res = process_years(
                years=years,
                is_incremental=True,
                force_download=args.force,
                skip_transferencias=args.skip_transferencias,
                workers=args.workers,
            )
            logger.info("Corrida incremental completada: %s (corte=%s)", res["years_processed"], res["latest_cutoff"])

        if args.rebuild_derived:
            res = rebuild_derived_tables()
            logger.info("Tablas derivadas reconstruidas: comparadores=%s (%d JSONs)", res["comparadores"], res["json_files"])

        if args.build_json:
            sizes = build_all_json()
            logger.info("JSONs reconstruidos: %d archivos", len(sizes))

        if args.verify_ca:
            rep = verify_against_consulta_amigable()
            for c in rep["comparaciones"]:
                logger.info(
                    "VERIF %d %-15s | PIM DA=%s CA=%s (diff=%s) | DEV DA=%s CA=%s (diff=%s) | %s",
                    c["anio"],
                    c["gobierno"],
                    f"{c['da_pim']:,.2f}",
                    f"{c['ca_pim']:,.2f}",
                    f"{c['diff_pim']:+.2f}",
                    f"{c['da_devengado']:,.2f}",
                    f"{c['ca_devengado']:,.2f}",
                    f"{c['diff_devengado']:+.2f}",
                    "OK" if c["ok"] else "OBS",
                )
            if not rep["todo_ok"]:
                logger.warning("Algunas verificaciones tienen diferencia > S/ 1.00")

        if not any([args.build_static, args.backfill, args.year, args.rebuild_derived, args.build_json, args.verify_ca]):
            parser.print_help()
            return 1
        return 0
    except ValidationError as exc:
        logger.error("VALIDACIÓN FALLIDA (no se sobrescribió lo publicado): %s", exc)
        return 2
    except Exception as exc:
        logger.exception("Error inesperado en corrida: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
