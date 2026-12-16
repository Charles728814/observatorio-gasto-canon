"""Generación de archivos JSON compactos y particionados (carga diferida) para el dashboard estático."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from scraper.config import (
    COMPARATORS_END_YEAR,
    COMPARATORS_START_YEAR,
    DATA_JSON_DIR,
    DATA_PROCESSED_DIR,
    FOCAL_DEPARTMENTS,
)
from scraper.transferencias import classify_transferencias_canon

logger = logging.getLogger(__name__)


def _clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convierte DataFrame a lista de dicts reemplazando NaN/Inf por None (JSON válido)."""
    if df.empty:
        return []
    return json.loads(df.to_json(orient="records", force_ascii=False))


def _write_json(path: Path, payload: Any) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def _compact_mensual_map(df: pd.DataFrame) -> dict[str, dict[str, list[float]]]:
    """Convierte devengado_mensual a mapa compacto {gob_id: {anio: [m1..m12 acumulado]}}."""
    out: dict[str, dict[str, list[float]]] = {}
    if df.empty:
        return out
    ordered = df.sort_values(["gob_id", "anio", "mes"])
    for (gob_id, anio), grp in ordered.groupby(["gob_id", "anio"], sort=False):
        arr = [0.0] * 12
        for r in grp.itertuples(index=False):
            idx = int(r.mes) - 1
            if 0 <= idx < 12:
                arr[idx] = round(float(r.devengado_acumulado), 2)
        out.setdefault(str(gob_id), {})[str(int(anio))] = arr
    return out


def build_all_json(
    processed_dir: Path = DATA_PROCESSED_DIR,
    json_dir: Path = DATA_JSON_DIR,
) -> dict[str, int]:
    """Construye los JSON compactos desde los CSV de data/processed/."""
    resumen = pd.read_csv(
        processed_dir / "resumen_anual_gobiernos.csv",
        dtype={"codigo_mef": str, "ubigeo": str, "dep_code": str},
    )
    promedios = pd.read_csv(processed_dir / "promedios_nacionales.csv")
    prom_comp_path = processed_dir / "promedios_comparadores.csv"
    prom_comp = pd.read_csv(prom_comp_path) if prom_comp_path.exists() else pd.DataFrame()
    comparadores = pd.read_csv(
        processed_dir / "comparadores_canon.csv", dtype={"dep_code": str}
    )
    corresp = pd.read_csv(
        processed_dir / "correspondencia_mef_ubigeo.csv",
        dtype={"codigo_mef": str, "ejecutora_mef": str, "ubigeo_inei": str, "dep_code": str},
    )
    funcion = pd.read_csv(
        processed_dir / "gasto_funcion.csv",
        dtype={"dep_code": str, "funcion_cod": str},
    )
    generica = pd.read_csv(
        processed_dir / "gasto_generica.csv",
        dtype={"dep_code": str, "generica_cod": str},
    )
    fuente_rubro = pd.read_csv(
        processed_dir / "gasto_fuente_rubro.csv",
        dtype={"dep_code": str, "fuente_cod": str, "rubro_cod": str},
    )
    mensual = pd.read_csv(
        processed_dir / "devengado_mensual.csv",
        dtype={"dep_code": str},
    )

    transf_path = processed_dir / "transferencias_rubro18.csv"
    transf = (
        classify_transferencias_canon(
            pd.read_csv(transf_path, dtype={"dep_code": str, "recurso_cod": str})
        )
        if transf_path.exists()
        else pd.DataFrame()
    )

    transf_dep_path = processed_dir / "transferencias_rubro18_departamental.csv"
    transf_dep = (
        classify_transferencias_canon(
            pd.read_csv(transf_dep_path, dtype={"dep_code": str, "recurso_cod": str})
        )
        if transf_dep_path.exists()
        else pd.DataFrame()
    )

    proj_path = processed_dir / "proyectos_focales.csv"
    proyectos = (
        pd.read_csv(proj_path, dtype={"dep_code": str, "cui": str, "funcion_cod": str})
        if proj_path.exists()
        else pd.DataFrame()
    )

    meta_path = processed_dir / "metadata.json"
    metadata = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    # Limpiar monolitos heredados (reemplazados por cortes/{slug}_{anio}.json)
    for stale in ("cusco_cortes.json", "ica_cortes.json"):
        stale_path = json_dir / stale
        if stale_path.exists():
            stale_path.unlink()

    sizes: dict[str, int] = {}

    # 1. resumen_nacional.json (carga inicial ligera: pestaña 1 Resumen + pestaña 4 Comparación)
    agg_cols = [
        "anio",
        "gob_id",
        "nivel",
        "dep_code",
        "departamento",
        "es_focal",
        "es_regimen_especial",
        "pia",
        "pim",
        "certificado",
        "devengado",
        "avance_pct",
        "inversion_pim",
        "inversion_devengado",
        "participacion_inversion_pct",
        "rubro18_pim",
        "rubro18_devengado",
        "peso_rubro18_pct",
        "canon_regalias_focam_acreditado",
        "canon_regalias_focam_per_capita",
        "poblacion",
        "gasto_per_capita",
        "pim_const_2025",
        "devengado_const_2025",
        "gasto_per_capita_const_2025",
        "avance_mediana_muni_pct",
        "num_municipalidades",
    ]
    res_agg = resumen[resumen["nivel"].isin(["R", "M_DEP"])].copy()
    res_agg = res_agg[[c for c in agg_cols if c in res_agg.columns]]

    # Desglose departamental de "Canon, regalías y FOCAM (transferencias)" para Cusco e Ica por año y concepto,
    # y acumulado 2012-2025 por departamento y grupo de concepto.
    transf_focal_anual: list[dict[str, Any]] = []
    transf_dep_acum: list[dict[str, Any]] = []
    if not transf_dep.empty:
        td_canon = transf_dep[transf_dep["es_canon_regalias_focam"]].copy()
        td_foc = td_canon[td_canon["dep_code"].isin(FOCAL_DEPARTMENTS.keys())]
        if not td_foc.empty:
            grp_foc = (
                td_foc.groupby(
                    ["anio", "dep_code", "nivel", "recurso_cod", "concepto_nombre", "concepto_grupo"],
                    as_index=False,
                )["monto_acreditado"]
                .sum()
            )
            grp_foc["monto_acreditado"] = grp_foc["monto_acreditado"].round(2)
            transf_focal_anual = _clean_records(grp_foc)

        td_1225 = td_canon[
            (td_canon["anio"] >= COMPARATORS_START_YEAR)
            & (td_canon["anio"] <= COMPARATORS_END_YEAR)
        ]
        if not td_1225.empty:
            grp_acum = (
                td_1225.groupby(["dep_code", "concepto_grupo"], as_index=False)[
                    "monto_acreditado"
                ]
                .sum()
            )
            grp_acum["monto_acreditado"] = grp_acum["monto_acreditado"].round(2)
            transf_dep_acum = _clean_records(grp_acum)

    sizes["resumen_nacional.json"] = _write_json(
        json_dir / "resumen_nacional.json",
        {
            "metadata": metadata,
            "comparadores": _clean_records(comparadores),
            "promedios_nacionales": _clean_records(promedios),
            "promedios_comparadores": _clean_records(prom_comp),
            "gobiernos_agregados": _clean_records(res_agg),
            "transferencias_canon_focal_anual": transf_focal_anual,
            "transferencias_canon_dep_2012_2025": transf_dep_acum,
        },
    )

    # 2. catalogo_gobiernos.json (selector de gobiernos focales + correspondencia)
    cat_cols = [
        "gob_id",
        "nivel",
        "tipo_gobierno",
        "codigo_mef",
        "ubigeo_inei",
        "dep_code",
        "departamento",
        "provincia",
        "distrito",
        "nombre_normalizado",
        "primer_anio",
        "ultimo_anio",
        "nota",
    ]
    corresp_compact = corresp[[c for c in cat_cols if c in corresp.columns]]
    sizes["catalogo_gobiernos.json"] = _write_json(
        json_dir / "catalogo_gobiernos.json",
        {
            "gobiernos": _clean_records(corresp_compact),
        },
    )

    # 3. tendencia_mensual_agregada.json (compacto: curva mensual acumulada GR y M_DEP)
    comp_deps = set(
        comparadores[comparadores["es_comparador"] == True]["dep_code"].astype(str).str.zfill(2)
    ) | set(FOCAL_DEPARTMENTS.keys())
    mens_agg = mensual[
        (mensual["nivel"].isin(["R", "M_DEP"]))
        & (mensual["dep_code"].astype(str).str.zfill(2).isin(comp_deps))
    ].copy()
    sizes["tendencia_mensual_agregada.json"] = _write_json(
        json_dir / "tendencia_mensual_agregada.json",
        {"series": _compact_mensual_map(mens_agg)},
    )

    # 4. Archivos por región focal (carga diferida para Cusco e Ica)
    res_reg_cols = [
        "anio",
        "gob_id",
        "nivel",
        "pia",
        "pim",
        "certificado",
        "devengado",
        "avance_pct",
        "inversion_pim",
        "inversion_devengado",
        "participacion_inversion_pct",
        "rubro18_pim",
        "rubro18_devengado",
        "peso_rubro18_pct",
        "canon_regalias_focam_acreditado",
        "canon_regalias_focam_per_capita",
        "poblacion",
        "gasto_per_capita",
        "pim_per_capita",
        "pim_const_2025",
        "devengado_const_2025",
        "gasto_per_capita_const_2025",
    ]

    for dep_code, dep_name in FOCAL_DEPARTMENTS.items():
        slug = dep_name.lower()
        r_dep = resumen[resumen["dep_code"] == dep_code].copy()
        r_dep = r_dep[[c for c in res_reg_cols if c in r_dep.columns]]
        m_dep = mensual[mensual["dep_code"] == dep_code].copy()

        sizes[f"{slug}_resumen.json"] = _write_json(
            json_dir / f"{slug}_resumen.json",
            {
                "dep_code": dep_code,
                "departamento": dep_name,
                "resumen": _clean_records(r_dep),
            },
        )
        sizes[f"{slug}_mensual.json"] = _write_json(
            json_dir / f"{slug}_mensual.json",
            {
                "dep_code": dep_code,
                "departamento": dep_name,
                "series": _compact_mensual_map(m_dep),
            },
        )

        # Cortes particionados por región y año: cortes/{slug}_{anio}.json (< 600 KB c/u)
        f_dep = funcion[funcion["dep_code"] == dep_code].copy()
        g_dep = generica[generica["dep_code"] == dep_code].copy()
        fr_dep = fuente_rubro[fuente_rubro["dep_code"] == dep_code].copy()
        t_dep = transf[transf["dep_code"] == dep_code].copy() if not transf.empty else pd.DataFrame()

        all_years = sorted(int(y) for y in r_dep["anio"].unique())
        for yr in all_years:
            fy = f_dep[f_dep["anio"] == yr][
                ["gob_id", "funcion_cod", "funcion_nombre", "pim", "devengado"]
            ].rename(columns={"funcion_cod": "c", "funcion_nombre": "n", "devengado": "dev"})
            gy = g_dep[g_dep["anio"] == yr][
                ["gob_id", "generica_cod", "generica_nombre", "pim", "devengado"]
            ].rename(columns={"generica_cod": "c", "generica_nombre": "n", "devengado": "dev"})
            fry = fr_dep[fr_dep["anio"] == yr][
                [
                    "gob_id",
                    "fuente_cod",
                    "fuente_nombre",
                    "rubro_cod",
                    "rubro_nombre",
                    "pim",
                    "devengado",
                    "es_rubro18",
                ]
            ].rename(
                columns={
                    "fuente_cod": "fc",
                    "fuente_nombre": "fn",
                    "rubro_cod": "rc",
                    "rubro_nombre": "rn",
                    "devengado": "dev",
                    "es_rubro18": "r18",
                }
            )
            if not t_dep.empty:
                ty = t_dep[t_dep["anio"] == yr][
                    [
                        "gob_id",
                        "recurso_cod",
                        "concepto_nombre",
                        "concepto_grupo",
                        "es_canon_regalias_focam",
                        "monto_acreditado",
                    ]
                ].rename(
                    columns={
                        "recurso_cod": "rc",
                        "concepto_nombre": "cn",
                        "concepto_grupo": "cg",
                        "es_canon_regalias_focam": "crf",
                        "monto_acreditado": "ma",
                    }
                )
            else:
                ty = pd.DataFrame()

            rel_name = f"cortes/{slug}_{yr}.json"
            sizes[rel_name] = _write_json(
                json_dir / rel_name,
                {
                    "dep_code": dep_code,
                    "anio": yr,
                    "funcion": _clean_records(fy),
                    "generica": _clean_records(gy),
                    "fuente_rubro": _clean_records(fry),
                    "transferencias": _clean_records(ty),
                },
            )

        # Proyectos recientes (carga diferida pestaña 6, opcional)
        if not proyectos.empty:
            max_year = int(proyectos["anio"].max())
            p_recent = proyectos[
                (proyectos["dep_code"] == dep_code) & (proyectos["anio"] >= max_year - 1)
            ][
                ["anio", "gob_id", "cui", "proyecto_nombre", "funcion_nombre", "pim", "devengado", "avance_pct"]
            ].copy()
            sizes[f"{slug}_proyectos_recientes.json"] = _write_json(
                json_dir / f"{slug}_proyectos_recientes.json",
                {
                    "dep_code": dep_code,
                    "departamento": dep_name,
                    "anios": sorted(int(y) for y in p_recent["anio"].unique()),
                    "proyectos": _clean_records(p_recent),
                },
            )

    total_mb = sum(sizes.values()) / 1e6
    logger.info("JSONs generados en %s (%d archivos, %.2f MB total)", json_dir, len(sizes), total_mb)
    return sizes
