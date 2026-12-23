"""Construye el paquete estático del Observatorio en dist/ (o ruta indicada)
reproduciendo exactamente la estructura de despliegue en GitHub Pages:

    <out>/          <- copia de site/
    <out>/data/     <- copia de data/processed/

Uso local:
    python scripts/build_site.py
    python -m http.server 8000 --directory dist --bind 127.0.0.1
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = REPO_ROOT / "site"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
DEFAULT_OUT = REPO_ROOT / "dist"

# Archivos de diseño que index.html enlaza con versión en la URL (?v=<huella>), para que
# el navegador descargue la versión nueva tras cada publicación en lugar de usar su copia.
VERSIONED_ASSETS = ("styles.css", "app.js", "assets/echarts.min.js")


def asset_version(path: Path) -> str:
    """Huella corta del contenido del archivo: cambia solo si cambia el archivo."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def version_asset_links(out_dir: Path) -> dict[str, str]:
    """Agrega ?v=<huella> a los enlaces de VERSIONED_ASSETS en out_dir/index.html."""
    index = out_dir / "index.html"
    html = index.read_text(encoding="utf-8")
    versions: dict[str, str] = {}
    for rel in VERSIONED_ASSETS:
        asset = out_dir / rel
        if not asset.exists():
            continue
        v = asset_version(asset)
        for attr in ("href", "src"):
            old = f'{attr}="{rel}"'
            if old in html:
                html = html.replace(old, f'{attr}="{rel}?v={v}"')
                versions[rel] = v
    index.write_text(html, encoding="utf-8")
    return versions


def build_site(out_dir: Path = DEFAULT_OUT) -> dict[str, float]:
    """Arma el sitio estático en out_dir y devuelve el peso estimado de la carga inicial."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Copiar site/ -> out_dir/
    for item in SITE_DIR.iterdir():
        dst = out_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dst)
        else:
            shutil.copy2(item, dst)

    # 1b. Versionar los enlaces al diseño (evita que el navegador muestre una versión vieja)
    version_asset_links(out_dir)

    # 2. Copiar data/processed/ -> out_dir/data/
    data_dst = out_dir / "data"
    shutil.copytree(PROCESSED_DIR, data_dst)

    # Calcular peso de los activos de carga inicial (pestaña 1)
    initial_files = [
        out_dir / "index.html",
        out_dir / "styles.css",
        out_dir / "app.js",
        out_dir / "assets" / "echarts.min.js",
        out_dir / "assets" / "logo_ge.svg",
        out_dir / "assets" / "favicon_ge_192.png",
        data_dst / "json" / "resumen_nacional.json",
        data_dst / "json" / "catalogo_gobiernos.json",
    ]
    initial_bytes = sum(p.stat().st_size for p in initial_files if p.exists())
    total_bytes = sum(p.stat().st_size for p in out_dir.rglob("*") if p.is_file())
    return {
        "initial_mb": round(initial_bytes / (1024 * 1024), 3),
        "initial_kb": round(initial_bytes / 1024, 1),
        "total_mb": round(total_bytes / (1024 * 1024), 2),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Construir sitio estático del Observatorio")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="Directorio de salida (por defecto: dist)")
    args = parser.parse_args(argv)

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = REPO_ROOT / out_path
    stats = build_site(out_path)
    print(
        f"Sitio generado en {out_path} | "
        f"Carga inicial: {stats['initial_kb']} KB ({stats['initial_mb']} MB) | "
        f"Paquete completo: {stats['total_mb']} MB"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
