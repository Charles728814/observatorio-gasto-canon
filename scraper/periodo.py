"""Periodos de referencia del observatorio (esquema mixto).

- Al día: lo del año en curso que no se compara con otros años (pastel, ranking de
  los 25 GR, pestañas por genérica, territorio, proyectos) usa la última fecha de
  la fuente MEF, porque en una misma fecha todos los datos son reales.
- Último mes cerrado: las comparaciones entre años (diferencia mensual, años
  anteriores del Resumen) usan el mes completo anterior a la fecha de la fuente,
  porque el MEF publica el devengado por mes y la misma fecha de un año pasado no
  se puede observar. La brecha por año del Resumen no lo usa: compara cada año
  consigo mismo (años anteriores al 31-12, año en curso al día).

En enero el último mes cerrado es diciembre del año anterior: el año nuevo no se
publica hasta el 1 de febrero (antes tendría solo unos días de ejecución).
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


def fecha_al_dia(fecha_fuente: str | None, anio: int) -> str:
    """Fecha «al día» del año `anio`: la de la fuente, o el 31-12 si el año ya terminó."""
    d = _parse_fecha(fecha_fuente)
    fin = date(anio, 12, 31)
    return min(d, fin).isoformat()


def fin_de_mes(anio: int, mes: int) -> str:
    """Fecha ISO del último día del mes (fecha de corte publicada del periodo)."""
    return date(anio, mes, calendar.monthrange(anio, mes)[1]).isoformat()
