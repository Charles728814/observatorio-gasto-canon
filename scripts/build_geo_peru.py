"""Genera data/processed/geo/peru_departamentos.geojson para el mapa de la pestaña Resumen.

Fuente: IDEP, capa oficial «Límite Departamental» (FeatureServer/3 de
DATOS_GEOESPACIALES/LÍMITES), pedida ya simplificada por el servidor
(maxAllowableOffset = 0,005 grados). Se añade el código INEI de departamento
(dep_code) y se descartan los polígonos sin nombre de departamento.

Uso:
    python scripts/build_geo_peru.py                 # descarga desde IDEP
    python scripts/build_geo_peru.py --desde x.json  # reutiliza una descarga previa
"""

from __future__ import annotations

import argparse
import json
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SALIDA = REPO_ROOT / "data" / "processed" / "geo" / "peru_departamentos.geojson"
IDEP_CAPA_DEP = (
    "https://www.idep.gob.pe/geoportal/rest/services/DATOS_GEOESPACIALES/"
    "L%C3%8DMITES/FeatureServer/3/query"
)

DEP_CODES = {
    "AMAZONAS": "01", "ANCASH": "02", "APURIMAC": "03", "AREQUIPA": "04",
    "AYACUCHO": "05", "CAJAMARCA": "06", "CALLAO": "07", "CUSCO": "08",
    "HUANCAVELICA": "09", "HUANUCO": "10", "ICA": "11", "JUNIN": "12",
    "LA LIBERTAD": "13", "LAMBAYEQUE": "14", "LIMA": "15", "LORETO": "16",
    "MADRE DE DIOS": "17", "MOQUEGUA": "18", "PASCO": "19", "PIURA": "20",
    "PUNO": "21", "SAN MARTIN": "22", "TACNA": "23", "TUMBES": "24",
    "UCAYALI": "25",
}


def _sin_tildes(txt: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", txt) if unicodedata.category(c) != "Mn"
    ).upper().strip()


def _redondear(obj, dec=4):
    if isinstance(obj, list):
        if obj and isinstance(obj[0], (int, float)):
            return [round(float(x), dec) for x in obj]
        return [_redondear(x, dec) for x in obj]
    return obj


def descargar() -> dict:
    params = {
        "where": "1=1",
        "outFields": "NOMBDEP",
        "outSR": "4326",
        "f": "geojson",
        "maxAllowableOffset": "0.005",
    }
    url = IDEP_CAPA_DEP + "?" + urllib.parse.urlencode(params)
    for intento in range(4):
        try:
            with urllib.request.urlopen(url, timeout=120) as resp:
                return json.load(resp)
        except Exception as exc:  # el IDEP falla a ratos
            print(f"  reintento {intento + 1}: {exc}")
            time.sleep(5)
    raise RuntimeError("No se pudo descargar la capa departamental del IDEP")


def construir(fuente: dict) -> dict:
    feats = []
    for f in fuente.get("features", []):
        nombre = (f.get("properties") or {}).get("NOMBDEP")
        if not nombre or not f.get("geometry"):
            continue
        code = DEP_CODES[_sin_tildes(nombre)]
        geom = dict(f["geometry"])
        geom["coordinates"] = _redondear(geom["coordinates"])
        feats.append(
            {
                "type": "Feature",
                "id": code,
                "properties": {"dep_code": code, "name": code, "departamento": nombre},
                "geometry": geom,
            }
        )
    feats.sort(key=lambda x: x["id"])
    if len(feats) != 25:
        raise ValueError(f"Se esperaban 25 departamentos y hay {len(feats)}")
    return {"type": "FeatureCollection", "name": "peru_departamentos", "features": feats}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--desde", help="GeoJSON de la capa 3 del IDEP ya descargado")
    args = ap.parse_args(argv)
    fuente = (
        json.loads(Path(args.desde).read_text(encoding="utf-8")) if args.desde else descargar()
    )
    salida = construir(fuente)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(salida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{SALIDA} | {len(salida['features'])} departamentos | {SALIDA.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
