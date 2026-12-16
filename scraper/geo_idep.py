"""Descarga y simplificación de límites distritales (IDEP) para Cusco e Ica."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from shapely.geometry import mapping, shape

from scraper.config import DATA_GEO_DIR, DATA_RAW_DIR, FOCAL_DEPARTMENTS, IDEP_LIMITES_URL
from scraper.http_client import PoliteHttpClient

logger = logging.getLogger(__name__)

MAX_GEOJSON_BYTES = 3 * 1024 * 1024  # < 3 MB por región según plan


def _round_coords(obj: Any, decimals: int = 5) -> Any:
    if isinstance(obj, (list, tuple)):
        if obj and isinstance(obj[0], (int, float)):
            return [round(float(x), decimals) for x in obj]
        return [_round_coords(item, decimals) for item in obj]
    return obj


def _simplify_geojson(
    geojson: dict[str, Any],
    tolerance: float = 0.0015,
    decimals: int = 5,
) -> dict[str, Any]:
    features = []
    for feat in geojson.get("features", []):
        props = feat.get("properties") or {}
        geom_raw = feat.get("geometry")
        if not geom_raw:
            continue
        geom = shape(geom_raw)
        if not geom.is_valid:
            geom = geom.buffer(0)
        simp = geom.simplify(tolerance, preserve_topology=True)
        if simp.is_empty:
            simp = geom
        geom_dict = mapping(simp)
        geom_dict["coordinates"] = _round_coords(geom_dict["coordinates"], decimals=decimals)
        ubigeo = str(props.get("UBIGEO", "")).strip().zfill(6)
        features.append(
            {
                "type": "Feature",
                "id": ubigeo,
                "properties": {
                    "ubigeo": ubigeo,
                    "departamento": str(props.get("NOMBDEP", "")).strip(),
                    "provincia": str(props.get("NOMBPROV", "")).strip(),
                    "distrito": str(props.get("NOMBDIST", "")).strip(),
                    "capital": str(props.get("CAPITAL", "")).strip(),
                    "fuente": str(props.get("FUENTE", "INEI/IDEP")).strip(),
                },
                "geometry": geom_dict,
            }
        )
    features.sort(key=lambda f: f["properties"]["ubigeo"])
    return {
        "type": "FeatureCollection",
        "name": geojson.get("name", "limites_distritales"),
        "features": features,
    }


def fetch_and_simplify_boundaries(
    http: PoliteHttpClient | None = None,
    raw_dir: Path = DATA_RAW_DIR,
    geo_dir: Path = DATA_GEO_DIR,
    tolerance: float = 0.0015,
) -> dict[str, dict[str, Any]]:
    """Descarga límites distritales de Cusco (08) e Ica (11) desde IDEP y los simplifica."""
    client = http or PoliteHttpClient()
    raw_dir.mkdir(parents=True, exist_ok=True)
    geo_dir.mkdir(parents=True, exist_ok=True)

    summary: dict[str, dict[str, Any]] = {}
    for dep_code, dep_name in FOCAL_DEPARTMENTS.items():
        slug = dep_name.lower()
        raw_path = raw_dir / f"idep_{slug}_distritos_raw.geojson"
        if not raw_path.exists() or raw_path.stat().st_size == 0:
            params = {
                "where": f"UBIGEO LIKE '{dep_code}%'",
                "outFields": "UBIGEO,NOMBDEP,NOMBPROV,NOMBDIST,CAPITAL,FUENTE",
                "outSR": "4326",
                "f": "geojson",
            }
            resp = client.get(IDEP_LIMITES_URL, params=params, timeout=120)
            raw_data = resp.json()
            if not raw_data.get("features"):
                raise ValueError(f"IDEP devolvió 0 polígonos para {dep_name} ({dep_code})")
            raw_path.write_text(
                json.dumps(raw_data, ensure_ascii=False), encoding="utf-8"
            )
        else:
            raw_data = json.loads(raw_path.read_text(encoding="utf-8"))

        # Ajustar tolerancia progresivamente si excediera el límite de 3 MB
        tol = tolerance
        out_path = geo_dir / f"{slug}_distritos.geojson"
        while True:
            simplified = _simplify_geojson(raw_data, tolerance=tol, decimals=5)
            simplified["name"] = f"{slug}_distritos"
            serialized = json.dumps(simplified, ensure_ascii=False, separators=(",", ":"))
            size_bytes = len(serialized.encode("utf-8"))
            if size_bytes <= MAX_GEOJSON_BYTES or tol >= 0.02:
                out_path.write_text(serialized, encoding="utf-8")
                break
            tol *= 1.5

        summary[dep_code] = {
            "departamento": dep_name,
            "path": str(out_path),
            "distritos": len(simplified["features"]),
            "size_bytes": size_bytes,
            "tolerance_deg": tol,
        }
        logger.info(
            "GeoJSON %s: %d distritos, %.1f KB (tol=%.4f)",
            dep_name,
            len(simplified["features"]),
            size_bytes / 1024,
            tol,
        )
    return summary
