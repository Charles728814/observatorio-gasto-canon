"""Generación de archivos JSON compactos (carga diferida) para el dashboard estático."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from scraper.config import DATA_JSON_DIR, DATA_PROCESSED_DIR, FOCAL_DEPARTMENTS

logger = logging.getLogger(__name__)


def _clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convierte DataFrame a lista de dicts reemplazando NaN/Inf por None (JSON válido)."""
    if df.empty:
        return []
    # Usar to_json/loads garantiza null estándar para NaN y tipos nativos Python
    return json.loads(df.to_json(orient="records", force_ascii=False))


def _write_json(path: Path, payload: Any) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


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
        pd.read_csv(transf_path, dtype={"dep_code": str, "recurso_cod": str})
        if transf_path.exists()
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

    sizes: dict[str, int] = {}

    # 1. resumen_nacional.json: pestaña 1 (Resumen), pestaña 4 (Comparación), pestaña 5 (Tendencia agregada)
    res_agg = resumen[resumen["nivel"].isin(["R", "M_DEP"])].copy()
    sizes["resumen_nacional.json"] = _write_json(
        json_dir / "resumen_nacional.json",
        {
            "metadata": metadata,
            "comparadores": _clean_records(comparadores),
            "promedios_nacionales": _clean_records(promedios),
            "gobiernos_agregados": _clean_records(res_agg),
        },
    )

    # 2. catalogo_gobiernos.json: selector de gobiernos focales + correspondencia
    sizes["catalogo_gobiernos.json"] = _write_json(
        json_dir / "catalogo_gobiernos.json",
        {
            "gobiernos": _clean_records(corresp),
        },
    )

    # 3. tendencia_mensual_agregada.json: curva mensual de GR focales, M_DEP focales y comparadores GR
    comp_deps = set(comparadores[comparadores["es_comparador"] == True]["dep_code"].tolist()) | set(FOCAL_DEPARTMENTS.keys())
    mens_agg = mensual[(mensual["nivel"].isin(["R", "M_DEP"])) & (mensual["dep_code"].isin(comp_deps))].copy()
    sizes["tendencia_mensual_agregada.json"] = _write_json(
        json_dir / "tendencia_mensual_agregada.json",
        {"series": _clean_records(mens_agg)},
    )

    # 4. Archivos por región focal (carga diferida para Cusco e Ica)
    for dep_code, dep_name in FOCAL_DEPARTMENTS.items():
        slug = dep_name.lower()
        r_dep = resumen[resumen["dep_code"] == dep_code].copy()
        f_dep = funcion[funcion["dep_code"] == dep_code].copy()
        g_dep = generica[generica["dep_code"] == dep_code].copy()
        fr_dep = fuente_rubro[fuente_rubro["dep_code"] == dep_code].copy()
        m_dep = mensual[mensual["dep_code"] == dep_code].copy()
        t_dep = transf[transf["dep_code"] == dep_code].copy() if not transf.empty else pd.DataFrame()

        sizes[f"{slug}_resumen.json"] = _write_json(
            json_dir / f"{slug}_resumen.json",
            {
                "dep_code": dep_code,
                "departamento": dep_name,
                "resumen": _clean_records(r_dep),
                "transferencias_rubro18": _clean_records(t_dep),
            },
        )
        sizes[f"{slug}_cortes.json"] = _write_json(
            json_dir / f"{slug}_cortes.json",
            {
                "dep_code": dep_code,
                "departamento": dep_name,
                "funcion": _clean_records(f_dep),
                "generica": _clean_records(g_dep),
                "fuente_rubro": _clean_records(fr_dep),
            },
        )
        sizes[f"{slug}_mensual.json"] = _write_json(
            json_dir / f"{slug}_mensual.json",
            {
                "dep_code": dep_code,
                "departamento": dep_name,
                "mensual": _clean_records(m_dep),
            },
        )

        # Proyectos de los últimos 2 años en JSON separado por región (carga diferida pestaña 6)
        if not proyectos.empty:
            max_year = int(proyectos["anio"].max())
            p_recent = proyectos[
                (proyectos["dep_code"] == dep_code) & (proyectos["anio"] >= max_year - 1)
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
