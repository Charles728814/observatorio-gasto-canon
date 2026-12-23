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
    DEFAULT_ALERT_MAX_AVANCE_PCT,
    DEFAULT_ALERT_MIN_PIM_MILLONES,
    FOCAL_DEPARTMENTS,
    GENERIC_CUI_MAX,
    GENERIC_CUI_MIN,
    MAX_PROYECTOS_JSON_BYTES,
)
from scraper.transferencias import classify_transferencias_canon

logger = logging.getLogger(__name__)

# Los JSON de proyectos del sitio traen solo los proyectos con Rubro 18 (canon y afines):
# pim_r18 y devengado_r18 son la parte financiada con ese rubro; pim_total, el PIM del
# proyecto con todas las fuentes. anio_inicio se calcula con el devengado de todas las fuentes.
PROYECTOS_JSON_COLS = [
    "cui",
    "nombre",
    "funcion_cod",
    "n_funciones",
    "pim_r18",
    "devengado_r18",
    "generico",
    "anio_inicio",
    "pim_total",
]


def is_generic_cui(cui: Any) -> bool:
    """Clasifica si un código CUI corresponde a un código genérico SIAF (2000xxx-2001xxx).

    En el catálogo SIAF-MEF, los códigos del rango 2000000-2001999 agrupan partidas
    genéricas institucionales o transversales (como 2001621 'Estudios de pre-inversión',
    2000634 'Fortalecimiento institucional', 2000270 'Gestión de proyectos') y no un
    proyecto individual de inversión.
    """
    if cui is None or pd.isna(cui):
        return False
    s = str(cui).strip()
    if not s.isdigit():
        return False
    num = int(s)
    return GENERIC_CUI_MIN <= num <= GENERIC_CUI_MAX


def is_project_alert(
    pim: float | None,
    devengado: float | None,
    *,
    generico: bool = False,
    min_pim_soles: float = DEFAULT_ALERT_MIN_PIM_MILLONES * 1_000_000.0,
    max_avance_pct: float = DEFAULT_ALERT_MAX_AVANCE_PCT,
    incluir_genericos: bool = False,
    fraccion_anio: float = 1.0,
) -> bool:
    """Evalúa la alerta 'PIM alto con devengado bajo' sobre un proyecto agregado.

    Reglas:
    - Excluye códigos genéricos por defecto (salvo ``incluir_genericos=True``).
    - Requiere ``pim > 0`` y ``pim >= min_pim_soles`` (PIM 0 es 'sin dato', nunca 0 %).
    - Dispara alerta cuando ``(devengado / pim) * 100 < max_avance_pct * fraccion_anio``.
      ``fraccion_anio`` es la parte del año transcurrida a la fecha de corte (1 en años
      cerrados): el umbral es proporcional a la fecha, igual que en el sitio.
    """
    if generico and not incluir_genericos:
        return False
    if pim is None or devengado is None or pd.isna(pim) or pd.isna(devengado):
        return False
    pim_f = float(pim)
    dev_f = float(devengado)
    if pim_f <= 0.0 or pim_f < float(min_pim_soles):
        return False
    avance_pct = (dev_f / pim_f) * 100.0
    return avance_pct < float(max_avance_pct) * float(fraccion_anio)


def aggregate_proyectos(proyectos: pd.DataFrame) -> pd.DataFrame:
    """Agrega proyectos_focales.csv a exactamente una fila por gobierno × año × CUI.

    - Suma ``pim`` y ``devengado`` entre todas las funciones de un mismo CUI.
    - Cuando un CUI tiene más de una función, conserva ``funcion_cod`` y
      ``funcion_nombre`` de la función con mayor PIM (desempate: mayor devengado,
      luego menor ``funcion_cod``) y registra ``n_funciones`` y ``multi_funcion``.
    - Calcula ``avance_pct = devengado / pim * 100`` sin recortar valores > 100 % ni
      negativos; si ``pim <= 0`` queda ``NaN`` (nunca 0 %).
    - Clasifica ``generico`` mediante ``is_generic_cui``.
    - ``anio_inicio``: primer año (desde 2012, cualquier gobierno de Cusco o Ica) con
      devengado > 0 en ese CUI, solo si es anterior al año de la fila; si no hubo
      devengado antes, queda ``NaN`` (proyecto nuevo en ese año).
    """
    cols_out = [
        "anio",
        "dep_code",
        "gob_id",
        "cui",
        "proyecto_nombre",
        "funcion_cod",
        "funcion_nombre",
        "n_funciones",
        "multi_funcion",
        "pim",
        "devengado",
        "avance_pct",
        "generico",
        "anio_inicio",
        "pim_r18",
        "devengado_r18",
    ]
    if proyectos is None or proyectos.empty:
        return pd.DataFrame(columns=cols_out)

    df = proyectos.copy()
    df["anio"] = pd.to_numeric(df["anio"], errors="coerce").astype("Int64")
    df = df.dropna(subset=["anio"]).copy()
    df["anio"] = df["anio"].astype(int)
    df["dep_code"] = df["dep_code"].astype(str).str.strip().str.zfill(2)
    df["gob_id"] = df["gob_id"].astype(str).str.strip()
    df["cui"] = df["cui"].astype(str).str.strip()
    df["proyecto_nombre"] = df["proyecto_nombre"].fillna("").astype(str).str.strip()
    df["funcion_cod"] = df["funcion_cod"].fillna("").astype(str).str.strip().str.zfill(2)
    df["funcion_nombre"] = df["funcion_nombre"].fillna("").astype(str).str.strip()
    df["pim"] = pd.to_numeric(df["pim"], errors="coerce").fillna(0.0)
    df["devengado"] = pd.to_numeric(df["devengado"], errors="coerce").fillna(0.0)
    for col in ("pim_r18", "devengado_r18"):
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0) if col in df.columns else 0.0

    # Primero sumar por (anio, dep_code, gob_id, cui, funcion_cod) por si llegara repetida
    # la misma función, para determinar con exactitud la función de mayor PIM total.
    by_func = (
        df.groupby(
            ["anio", "dep_code", "gob_id", "cui", "funcion_cod"],
            as_index=False,
        )
        .agg(
            proyecto_nombre=("proyecto_nombre", "first"),
            funcion_nombre=("funcion_nombre", "first"),
            pim=("pim", "sum"),
            devengado=("devengado", "sum"),
            pim_r18=("pim_r18", "sum"),
            devengado_r18=("devengado_r18", "sum"),
        )
    )
    by_func = by_func.sort_values(
        ["anio", "dep_code", "gob_id", "cui", "pim", "devengado", "funcion_cod"],
        ascending=[True, True, True, True, False, False, True],
    )

    agg = (
        by_func.groupby(["anio", "dep_code", "gob_id", "cui"], as_index=False, sort=False)
        .agg(
            proyecto_nombre=("proyecto_nombre", "first"),
            funcion_cod=("funcion_cod", "first"),
            funcion_nombre=("funcion_nombre", "first"),
            n_funciones=("funcion_cod", "nunique"),
            pim=("pim", "sum"),
            devengado=("devengado", "sum"),
            pim_r18=("pim_r18", "sum"),
            devengado_r18=("devengado_r18", "sum"),
        )
    )
    agg["pim"] = agg["pim"].round(2)
    agg["pim_r18"] = agg["pim_r18"].round(2)
    agg["devengado_r18"] = agg["devengado_r18"].round(2)
    agg["devengado"] = agg["devengado"].round(2)
    agg["n_funciones"] = agg["n_funciones"].astype(int)
    agg["multi_funcion"] = agg["n_funciones"] > 1
    agg["avance_pct"] = (
        (agg["devengado"] / agg["pim"].where(agg["pim"] > 0.0)) * 100.0
    ).round(2)
    agg["generico"] = agg["cui"].map(is_generic_cui)
    primer_dev = agg[agg["devengado"] > 0].groupby("cui")["anio"].min()
    inicio = agg["cui"].map(primer_dev)
    agg["anio_inicio"] = inicio.where(inicio < agg["anio"])

    agg = agg.sort_values(
        ["anio", "dep_code", "gob_id", "pim", "devengado", "cui"],
        ascending=[True, True, True, False, False, True],
    ).reset_index(drop=True)
    return agg[cols_out]


def _write_proyectos_partitioned(
    proyectos_agg: pd.DataFrame,
    json_dir: Path,
    max_bytes: int = MAX_PROYECTOS_JSON_BYTES,
) -> dict[str, int]:
    """Escribe JSONs compactos de proyectos por región y año bajo json_dir/proyectos/.

    Si una combinación región × año supera ``max_bytes`` (~900 KB), la reparte en
    partes equilibradas por gobierno (``{slug}_{anio}_p1.json``, ``_p2.json``, ...)
    para garantizar que ningún archivo supere ~1 MB. Registra el mapa en
    ``proyectos/index.json``.
    """
    proj_dir = json_dir / "proyectos"
    if proj_dir.exists():
        for old_file in proj_dir.glob("*.json"):
            old_file.unlink()
    proj_dir.mkdir(parents=True, exist_ok=True)

    sizes: dict[str, int] = {}
    archivos_map: dict[str, list[str]] = {}

    for dep_code, dep_name in FOCAL_DEPARTMENTS.items():
        slug = dep_name.lower()
        p_dep = proyectos_agg[proyectos_agg["dep_code"] == dep_code]
        if p_dep.empty:
            continue
        for yr in sorted(int(y) for y in p_dep["anio"].unique()):
            py = p_dep[p_dep["anio"] == yr]
            # Solo proyectos con Rubro 18 (PIM o devengado de ese rubro)
            py = py[(py["pim_r18"] > 0) | (py["devengado_r18"] != 0)]
            by_gob: dict[str, list[list[Any]]] = {}
            for gob_id, grp in py.groupby("gob_id", sort=True):
                by_gob[str(gob_id)] = [
                    [
                        str(r.cui),
                        str(r.proyecto_nombre),
                        str(r.funcion_cod),
                        int(r.n_funciones),
                        round(float(r.pim_r18), 2),
                        round(float(r.devengado_r18), 2),
                        1 if bool(r.generico) else 0,
                        None if pd.isna(r.anio_inicio) else int(r.anio_inicio),
                        round(float(r.pim), 2),
                    ]
                    for r in grp.itertuples(index=False)
                ]

            base_payload = {
                "dep_code": dep_code,
                "anio": yr,
                "cols": PROYECTOS_JSON_COLS,
                "por_gobierno": by_gob,
            }
            raw_bytes = len(
                json.dumps(base_payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            )
            key = f"{dep_code}_{yr}"

            if raw_bytes <= max_bytes or len(by_gob) <= 1:
                fname = f"{slug}_{yr}.json"
                rel_name = f"proyectos/{fname}"
                sizes[rel_name] = _write_json(proj_dir / fname, base_payload)
                archivos_map[key] = [fname]
            else:
                # Particionar gobiernos en lotes equilibrados <= max_bytes
                overhead = len(
                    json.dumps(
                        {"dep_code": dep_code, "anio": yr, "cols": PROYECTOS_JSON_COLS, "por_gobierno": {}},
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode("utf-8")
                )
                gob_sizes = [
                    (
                        gid,
                        len(
                            json.dumps({gid: rows}, ensure_ascii=False, separators=(",", ":")).encode(
                                "utf-8"
                            )
                        ),
                    )
                    for gid, rows in by_gob.items()
                ]
                # Ordenar gobiernos de mayor a menor peso y asignar al lote más liviano (LPT)
                n_parts = max(2, (raw_bytes + max_bytes - 1) // max_bytes)
                while True:
                    buckets: list[dict[str, list[list[Any]]]] = [{} for _ in range(n_parts)]
                    bucket_bytes = [overhead] * n_parts
                    for gid, gsz in sorted(gob_sizes, key=lambda x: x[1], reverse=True):
                        idx = min(range(n_parts), key=lambda i: bucket_bytes[i])
                        buckets[idx][gid] = by_gob[gid]
                        bucket_bytes[idx] += gsz
                    if max(bucket_bytes) <= max_bytes or n_parts >= len(by_gob):
                        break
                    n_parts += 1

                shard_names: list[str] = []
                for idx, b_map in enumerate(buckets, start=1):
                    if not b_map:
                        continue
                    fname = f"{slug}_{yr}_p{idx}.json"
                    rel_name = f"proyectos/{fname}"
                    payload = {
                        "dep_code": dep_code,
                        "anio": yr,
                        "parte": idx,
                        "total_partes": len([b for b in buckets if b]),
                        "cols": PROYECTOS_JSON_COLS,
                        "por_gobierno": dict(sorted(b_map.items())),
                    }
                    sizes[rel_name] = _write_json(proj_dir / fname, payload)
                    shard_names.append(fname)
                archivos_map[key] = shard_names

    index_payload = {
        "cols": PROYECTOS_JSON_COLS,
        "regla_generico": (
            f"CUI numérico en rango {GENERIC_CUI_MIN}-{GENERIC_CUI_MAX} "
            "(códigos genéricos 2000xxx-2001xxx del catálogo SIAF-MEF)"
        ),
        "alerta_defecto": {
            "pim_min_millones": DEFAULT_ALERT_MIN_PIM_MILLONES,
            "avance_max_pct": DEFAULT_ALERT_MAX_AVANCE_PCT,
            "incluir_genericos": False,
        },
        "fuente": "Rubro 18 (canon y sobrecanon, regalías, renta de aduanas y participaciones)",
        "archivos": archivos_map,
    }
    sizes["proyectos/index.json"] = _write_json(proj_dir / "index.json", index_payload)
    return sizes


def _clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convierte DataFrame a lista de dicts reemplazando NaN/Inf por None (JSON válido)."""
    if df.empty:
        return []
    return json.loads(df.to_json(orient="records", force_ascii=False))


PROYECTOS_TENDENCIA_COLS = ["anio", "n", "pim_r18", "devengado_r18", "rubro18_pim", "pim"]


def build_proyectos_tendencia(proyectos_agg: pd.DataFrame, resumen: pd.DataFrame) -> dict[str, Any]:
    """Serie anual de proyectos con Rubro 18 por gobierno y por región (pestaña 6).

    n = CUI con PIM del Rubro 18 > 0. rubro18_pim y pim (todas las fuentes) vienen del
    resumen anual, para calcular el % del Rubro 18 en proyectos y el % del PIM total.
    """
    deps = list(FOCAL_DEPARTMENTS.keys())
    c = proyectos_agg[(proyectos_agg["pim_r18"] > 0) | (proyectos_agg["devengado_r18"] != 0)]
    g = (
        c.assign(con_pim=(c["pim_r18"] > 0).astype(int))
        .groupby(["gob_id", "anio"], as_index=False)
        .agg(dep_code=("dep_code", "first"), n=("con_pim", "sum"),
             pim_r18=("pim_r18", "sum"), devengado_r18=("devengado_r18", "sum"))
    )
    r = resumen.copy()
    r["dep_code"] = r["dep_code"].astype(str).str.zfill(2)
    r = r[r["dep_code"].isin(deps) & r["nivel"].isin(["R", "M"])][["gob_id", "anio", "dep_code", "rubro18_pim", "pim"]]
    m = r.merge(g, on=["gob_id", "anio"], how="outer", suffixes=("", "_p"))
    m["dep_code"] = m["dep_code"].fillna(m["dep_code_p"])
    m = m.drop(columns=["dep_code_p"])
    for col in ("n", "pim_r18", "devengado_r18"):
        m[col] = m[col].fillna(0)
    m = m.sort_values(["gob_id", "anio"])

    def rows(df: pd.DataFrame) -> list[list[Any]]:
        out = []
        for t in df.itertuples(index=False):
            out.append([
                int(t.anio), int(t.n), round(float(t.pim_r18), 2), round(float(t.devengado_r18), 2),
                None if pd.isna(t.rubro18_pim) else round(float(t.rubro18_pim), 2),
                None if pd.isna(t.pim) else round(float(t.pim), 2),
            ])
        return out

    por_gobierno = {gid: rows(df) for gid, df in m.groupby("gob_id", sort=True)}
    reg = (
        m.groupby(["dep_code", "anio"], as_index=False)
        .agg(n=("n", "sum"), pim_r18=("pim_r18", "sum"), devengado_r18=("devengado_r18", "sum"),
             rubro18_pim=("rubro18_pim", lambda x: x.sum(min_count=1)), pim=("pim", lambda x: x.sum(min_count=1)))
    )
    por_region = {dep: rows(df.sort_values("anio")) for dep, df in reg.groupby("dep_code")}
    return {
        "cols": PROYECTOS_TENDENCIA_COLS,
        "fuente": "Rubro 18 (canon y sobrecanon, regalías, renta de aduanas y participaciones)",
        "por_gobierno": por_gobierno,
        "por_region": por_region,
    }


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

    # Limpiar monolitos heredados (cortes monolíticos y proyectos_recientes obsoletos)
    for stale in (
        "cusco_cortes.json",
        "ica_cortes.json",
        "cusco_proyectos_recientes.json",
        "ica_proyectos_recientes.json",
    ):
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

    # 3b. avance_gr_mensual.json: curva acumulada y PIM anual de los 25 GR
    #     (pestaña Resumen: avance al mismo periodo, promedio simple nacional,
    #     GR de mayor y de menor avance).
    mens_gr = mensual[mensual["nivel"] == "R"].copy()
    pim_gr: dict[str, dict[str, float]] = {}
    dep_gr: dict[str, str] = {}
    for (gob_id, anio), grp in mens_gr.groupby(["gob_id", "anio"]):
        pim_gr.setdefault(str(gob_id), {})[str(int(anio))] = round(
            float(grp["pim_anual"].iloc[0]), 2
        )
        dep_gr[str(gob_id)] = str(grp["dep_code"].iloc[0]).zfill(2)
    sizes["avance_gr_mensual.json"] = _write_json(
        json_dir / "avance_gr_mensual.json",
        {"series": _compact_mensual_map(mens_gr), "pim": pim_gr, "dep_code": dep_gr},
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

        # (Los proyectos particionados por región y año se escriben en proyectos/ al final)

    # 5. Proyectos particionados por región y año (pestaña 6, carga diferida, < 1 MB c/u)
    if not proyectos.empty:
        proyectos_agg = aggregate_proyectos(proyectos)
        proj_sizes = _write_proyectos_partitioned(proyectos_agg, json_dir=json_dir)
        sizes.update(proj_sizes)
        sizes["proyectos_canon_tendencia.json"] = _write_json(
            json_dir / "proyectos_canon_tendencia.json",
            build_proyectos_tendencia(proyectos_agg, resumen),
        )

    total_mb = sum(sizes.values()) / 1e6
    logger.info("JSONs generados en %s (%d archivos, %.2f MB total)", json_dir, len(sizes), total_mb)
    return sizes
