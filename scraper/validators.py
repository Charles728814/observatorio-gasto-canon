"""Validaciones automáticas obligatorias antes de sobrescribir datos publicados."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd

from scraper.config import (
    FOCAL_DEPARTMENTS,
    MIN_FOCAL_MUNIS_CURRENT,
)

logger = logging.getLogger(__name__)


class ValidationError(RuntimeError):
    """Error de validación que impide sobrescribir los datos publicados."""


REQUIRED_RESUMEN_COLS = {
    "anio",
    "gob_id",
    "nivel",
    "tipo_gobierno",
    "codigo_mef",
    "ubigeo",
    "dep_code",
    "departamento",
    "nombre",
    "pia",
    "pim",
    "certificado",
    "devengado",
    "avance_pct",
    "inversion_devengado",
    "rubro18_devengado",
}

REQUIRED_PROMEDIOS_COLS = {
    "anio",
    "nivel",
    "n_gobiernos",
    "pia",
    "pim",
    "devengado",
    "avance_ponderado_pct",
    "avance_mediana_pct",
}

REQUIRED_FUNCION_COLS = {
    "anio",
    "nivel",
    "gob_id",
    "dep_code",
    "funcion_cod",
    "funcion_nombre",
    "pim",
    "devengado",
}

REQUIRED_GENERICA_COLS = {
    "anio",
    "nivel",
    "gob_id",
    "dep_code",
    "generica_cod",
    "generica_nombre",
    "pim",
    "devengado",
}

REQUIRED_FUENTE_RUBRO_COLS = {
    "anio",
    "nivel",
    "gob_id",
    "dep_code",
    "fuente_cod",
    "rubro_cod",
    "pim",
    "devengado",
}

REQUIRED_MENSUAL_COLS = {
    "anio",
    "nivel",
    "gob_id",
    "dep_code",
    "mes",
    "devengado_mes",
    "devengado_acumulado",
}


@dataclass
class ValidationSummary:
    year: int
    n_focal_munis: int
    n_grs: int
    total_pim_focal: float
    total_dev_focal: float
    checks_passed: list[str]


def _check_non_empty_and_columns(df: pd.DataFrame, required: set[str], name: str) -> None:
    if df is None or df.empty:
        raise ValidationError(f"Tabla '{name}' vacía")
    missing = required - set(df.columns)
    if missing:
        raise ValidationError(f"Columnas faltantes en '{name}': {sorted(missing)}")


def validate_year_tables(
    year: int,
    resumen: pd.DataFrame,
    promedios: pd.DataFrame,
    funcion: pd.DataFrame,
    generica: pd.DataFrame,
    fuente_rubro: pd.DataFrame,
    mensual: pd.DataFrame,
    prev_resumen: pd.DataFrame | None = None,
    is_current_year: bool = False,
    min_focal_munis: int = MIN_FOCAL_MUNIS_CURRENT,
) -> ValidationSummary:
    """Ejecuta todas las validaciones de la sección 6 del plan antes de publicar."""
    checks: list[str] = []

    # 1. Archivos/tablas no vacíos y columnas esperadas
    _check_non_empty_and_columns(resumen, REQUIRED_RESUMEN_COLS, "resumen_anual_gobiernos")
    _check_non_empty_and_columns(promedios, REQUIRED_PROMEDIOS_COLS, "promedios_nacionales")
    _check_non_empty_and_columns(funcion, REQUIRED_FUNCION_COLS, "gasto_funcion")
    _check_non_empty_and_columns(generica, REQUIRED_GENERICA_COLS, "gasto_generica")
    _check_non_empty_and_columns(fuente_rubro, REQUIRED_FUENTE_RUBRO_COLS, "gasto_fuente_rubro")
    _check_non_empty_and_columns(mensual, REQUIRED_MENSUAL_COLS, "devengado_mensual")
    checks.append("no_vacio_y_columnas")

    y_res = resumen[resumen["anio"] == year]
    if y_res.empty:
        raise ValidationError(f"Sin filas para el año {year} en resumen_anual_gobiernos")

    # 2. Presencia de los 25 Gobiernos Regionales regulares y de GR Cusco (446) y GR Ica (449)
    grs = y_res[(y_res["nivel"] == "R") & (y_res["tipo_gobierno"] == "GR")]
    if len(grs) < 25:
        raise ValidationError(f"Se esperaban 25 GR en {year}, se encontraron {len(grs)}")
    for gr_id in ("GR_446", "GR_449"):
        if gr_id not in set(grs["gob_id"]):
            raise ValidationError(f"Falta gobierno focal obligatorio {gr_id} en {year}")
    checks.append(f"grs_completos({len(grs)})")

    # 3. Municipalidades focales presentes
    # Nota: antes de 2021 existían menos distritos en Cusco (p. ej. Megantoni 2016,
    # 4 distritos de La Convención 2021). Para el año en curso (o >= 2022) exigir >= min_focal_munis.
    focal_munis = y_res[(y_res["nivel"] == "M") & (y_res["dep_code"].isin(FOCAL_DEPARTMENTS.keys()))]
    n_focal_munis = int(focal_munis["gob_id"].nunique())
    expected_min = min_focal_munis if (is_current_year or year >= 2022) else 150
    if n_focal_munis < expected_min:
        raise ValidationError(
            f"Municipalidades focales en {year}: {n_focal_munis} < mínimo esperado {expected_min}"
        )
    checks.append(f"munis_focales({n_focal_munis})")

    # 4. Totales positivos de PIM y devengado en gobiernos focales (GR + municipalidades)
    focal_all = y_res[(y_res["nivel"].isin(["R", "M"])) & (y_res["dep_code"].isin(FOCAL_DEPARTMENTS.keys())) & (y_res["tipo_gobierno"] != "MML")]
    total_pim = float(focal_all["pim"].sum())
    total_dev = float(focal_all["devengado"].sum())
    if total_pim <= 0:
        raise ValidationError(f"PIM total focal <= 0 en {year}: {total_pim}")
    if total_dev < 0:
        raise ValidationError(f"Devengado total focal negativo en {year}: {total_dev}")
    checks.append("totales_positivos")

    # 5. Reglas inter-corridas para el año en curso (si existe publicación previa de ese año)
    if prev_resumen is not None and not prev_resumen.empty:
        prev_y = prev_resumen[
            (prev_resumen["anio"] == year)
            & (prev_resumen["nivel"].isin(["R", "M"]))
            & (prev_resumen["dep_code"].isin(FOCAL_DEPARTMENTS.keys()))
            & (prev_resumen["tipo_gobierno"] != "MML")
        ]
        if not prev_y.empty:
            prev_pim = float(prev_y["pim"].sum())
            prev_dev = float(prev_y["devengado"].sum())
            if prev_pim > 0 and total_pim < prev_pim * 0.80:
                drop_pct = (1.0 - total_pim / prev_pim) * 100.0
                raise ValidationError(
                    f"Caída de PIM en {year} superior al 20% ({drop_pct:.2f}%): "
                    f"previo={prev_pim:,.2f}, nuevo={total_pim:,.2f}"
                )
            checks.append("pim_sin_caida_20pct")

            # El devengado acumulado no disminuye (tolerancia 1 sol por redondeo)
            if total_dev < prev_dev - 1.0:
                raise ValidationError(
                    f"Devengado acumulado disminuyó en {year}: "
                    f"previo={prev_dev:,.2f}, nuevo={total_dev:,.2f}"
                )
            checks.append("devengado_no_disminuye")

    logger.info("Validación %d OK: %s", year, ", ".join(checks))
    return ValidationSummary(
        year=year,
        n_focal_munis=n_focal_munis,
        n_grs=int(len(grs)),
        total_pim_focal=round(total_pim, 2),
        total_dev_focal=round(total_dev, 2),
        checks_passed=checks,
    )
