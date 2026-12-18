"""Periodo de análisis: el observatorio trabaja solo con meses cerrados.

Si la fuente MEF tiene fecha de corte 2026-12-01, el último mes completo es
noviembre de 2026: el devengado del año en curso se suma de enero a noviembre
y diciembre queda fuera hasta la actualización del 1 de enero. En enero, el
último mes cerrado es diciembre del año anterior, así que el año nuevo no se
publica hasta el 1 de febrero.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timezone


def _parse_fecha(fecha_fuente: str | None) -> date:
    try:
        return date.fromisoformat(str(fecha_fuente or "")[:10])
    except ValueError:
        return datetime.now(timezone.utc).date()


def ultimo_mes_cerrado(fecha_fuente: str | None) -> tuple[int, int]:
    """(año, mes) del último mes completo antes de la fecha de corte de la fuente."""
    d = _parse_fecha(fecha_fuente)
    if d.month == 1:
        return d.year - 1, 12
    return d.year, d.month - 1


def mes_cerrado_del_anio(fecha_fuente: str | None, anio: int) -> int:
    """Meses cerrados (0 a 12) del año `anio` según la fecha de corte de su archivo MEF."""
    y, m = ultimo_mes_cerrado(fecha_fuente)
    if y > anio:
        return 12
    if y < anio:
        return 0
    return m


def fin_de_mes(anio: int, mes: int) -> str:
    """Fecha ISO del último día del mes (fecha de corte publicada del periodo)."""
    return date(anio, mes, calendar.monthrange(anio, mes)[1]).isoformat()
