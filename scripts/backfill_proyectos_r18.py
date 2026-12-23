"""Rehace solo proyectos_focales.csv para los años pedidos, con las columnas del Rubro 18.

Descarga (o reutiliza) el ZIP de gasto del MEF de cada año, extrae el corte de proyectos
con ``extract_year_from_zip`` (que ahora incluye ``pim_r18`` y ``devengado_r18``) y
reemplaza en el CSV solo las filas de ese año. No toca ninguna otra tabla.

Control de regresión: para cada año compara, por gobierno, el PIM y el devengado de todas
las fuentes contra la versión anterior del CSV y lo registra en el log. En años cerrados la
diferencia debería ser casi nula.

Uso:
    PYTHONPATH=. python -P scripts/backfill_proyectos_r18.py 2012-2025 --workers 3
"""

from __future__ import annotations

import argparse
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from scraper.config import DATA_PROCESSED_DIR, DATA_RAW_DIR
from scraper.extract_year import extract_year_from_zip
from scraper.http_client import PoliteHttpClient
from scraper.mef_client import MefDatosAbiertosClient

logger = logging.getLogger("backfill_r18")
CSV_NAME = "proyectos_focales.csv"


def _parse_years(spec: str) -> list[int]:
    if "-" in spec:
        a, b = spec.split("-", 1)
        return list(range(int(a), int(b) + 1))
    return [int(spec)]


def _extract(args: tuple[int, str]) -> tuple[int, pd.DataFrame]:
    year, zip_path = args
    ext = extract_year_from_zip(Path(zip_path), year)
    return year, ext.proyectos_focales


def _regression(old: pd.DataFrame, new: pd.DataFrame, year: int) -> None:
    cols = ["pim", "devengado"]
    o = old[old["anio"] == year].groupby("gob_id")[cols].sum()
    n = new.groupby("gob_id")[cols].sum()
    j = o.join(n, lsuffix="_old", rsuffix="_new", how="outer").fillna(0.0)
    d_pim = (j["pim_new"] - j["pim_old"]).abs()
    d_dev = (j["devengado_new"] - j["devengado_old"]).abs()
    logger.info(
        "Regresión %d: %d gobiernos (antes %d, ahora %d) | PIM total antes %.2f M, ahora %.2f M | "
        "máx. dif. por gobierno: PIM %.2f, devengado %.2f soles | filas antes %d, ahora %d",
        year,
        len(j),
        len(o),
        len(n),
        o["pim"].sum() / 1e6,
        n["pim"].sum() / 1e6,
        d_pim.max() if len(j) else 0.0,
        d_dev.max() if len(j) else 0.0,
        int((old["anio"] == year).sum()),
        len(new),
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("years", help="Año o rango, p. ej. 2012-2025")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--keep-zips", action="store_true", help="No borrar los ZIP descargados")
    ap.add_argument("--log-file", default=None)
    args = ap.parse_args(argv)

    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if args.log_file:
        handlers.append(logging.FileHandler(args.log_file, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s", handlers=handlers)

    years = _parse_years(args.years)
    csv_path = DATA_PROCESSED_DIR / CSV_NAME
    old = pd.read_csv(csv_path, dtype={"cui": str, "dep_code": str, "funcion_cod": str})

    mef = MefDatosAbiertosClient(http=PoliteHttpClient())
    zips: dict[int, Path] = {}
    for y in years:
        zp, info = mef.download_gasto_zip(y, raw_dir=DATA_RAW_DIR, force=False)
        logger.info("ZIP %d listo: %s (fuente al %s)", y, zp.name, info.cutoff_date)
        zips[y] = zp

    results: dict[int, pd.DataFrame] = {}
    if args.workers > 1:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for y, df in pool.map(_extract, [(y, str(zips[y])) for y in years]):
                results[y] = df
                logger.info("Extraído %d: %d filas de proyectos", y, len(df))
    else:
        for y in years:
            _, df = _extract((y, str(zips[y])))
            results[y] = df
            logger.info("Extraído %d: %d filas de proyectos", y, len(df))

    merged = old[~old["anio"].isin(years)].copy()
    for y in years:
        _regression(old, results[y], y)
        merged = pd.concat([merged, results[y]], ignore_index=True)
    merged = merged.sort_values(["anio", "nivel", "gob_id", "cui", "funcion_cod"]).reset_index(drop=True)
    for col in ("pim_r18", "devengado_r18"):
        if col in merged.columns:
            merged[col] = merged[col].fillna(0.0)

    tmp = csv_path.with_suffix(".csv.tmp")
    merged.to_csv(tmp, index=False, encoding="utf-8")
    tmp.replace(csv_path)
    logger.info("Escrito %s: %d filas, años %s", csv_path.name, len(merged), sorted(merged["anio"].unique().tolist()))

    if not args.keep_zips:
        anio_actual = pd.Timestamp.today().year
        for y, zp in zips.items():
            if y < anio_actual:
                zp.unlink(missing_ok=True)
                logger.info("ZIP %d borrado (caché)", y)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
