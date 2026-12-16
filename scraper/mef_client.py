"""Cliente del Portal de Datos Abiertos del MEF (Gasto Devengado y Transferencias)."""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

from scraper.config import (
    DATA_RAW_DIR,
    MEF_DATASET_GASTO_DEV,
    MEF_DATASET_TRANSFERENCIAS,
    MEF_FILES_BASE,
    MEF_REST_BASE,
)
from scraper.http_client import PoliteHttpClient

logger = logging.getLogger(__name__)


@dataclass
class MefResourceInfo:
    year: int
    dataset: str
    resource_id: str
    filename: str
    zip_url: str
    cutoff_date: str  # YYYY-MM-DD (fecha de corte declarada por la fuente)
    last_modified_raw: str


class MefDatosAbiertosClient:
    """Descubre URLs vigentes y fechas de corte desde la API REST de Datos Abiertos MEF."""

    def __init__(self, http: PoliteHttpClient | None = None) -> None:
        self.http = http or PoliteHttpClient()
        self._token = str(uuid.uuid4())
        self._catalog_cache: dict[str, list[dict[str, Any]]] = {}

    def _rest_headers(self) -> dict[str, str]:
        return {"Token": self._token, "Content-Type": "application/json"}

    def list_dataset_resources(self, dataset_slug: str) -> list[dict[str, Any]]:
        if dataset_slug in self._catalog_cache:
            return self._catalog_cache[dataset_slug]
        url = f"{MEF_REST_BASE}/PortalWebDatasetDetalle/v1.0/getDatasetDetalle"
        resp = self.http.post(
            url,
            json={"dataset": dataset_slug},
            headers=self._rest_headers(),
        )
        data = resp.json()
        resources = data.get("resources", [])
        if not resources:
            raise ValueError(f"Sin recursos en el catálogo MEF para {dataset_slug}")
        self._catalog_cache[dataset_slug] = resources
        return resources

    def get_resource_last_modified(self, dataset_slug: str, resource_id: str) -> str:
        url = f"{MEF_REST_BASE}/PortalWebRecursoDetalle/v1.0/getRecursoDetalle"
        try:
            resp = self.http.post(
                url,
                json={"dataset": dataset_slug, "id_recurso": resource_id},
                headers=self._rest_headers(),
            )
            detail = resp.json().get("resource_detail", {})
            return str(detail.get("resource_last_modified") or "").strip()
        except Exception as exc:
            logger.warning("No se pudo leer detalle del recurso %s: %s", resource_id, exc)
            return ""

    @staticmethod
    def _parse_cutoff_date(last_modified_raw: str) -> str:
        """Extrae YYYY-MM-DD de timestamp MEF ('YYYY-MM-DD HH:MM:SS') o HTTP Last-Modified."""
        raw = (last_modified_raw or "").strip()
        m = re.match(r"(\d{4}-\d{2}-\d{2})", raw)
        if m:
            return m.group(1)
        if raw:
            try:
                dt = parsedate_to_datetime(raw)
                return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")
            except Exception:
                pass
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    def resolve_gasto_resource(self, year: int) -> MefResourceInfo:
        """Resuelve el ZIP de Gasto Devengado para un año (prefiere Diario si coexiste)."""
        try:
            resources = self.list_dataset_resources(MEF_DATASET_GASTO_DEV)
            candidates = []
            prefix = f"{year}-Gasto-Devengado"
            for res in resources:
                title = str(res.get("resource_title") or res.get("resource") or "")
                zip_url = str(res.get("resource_download_url_zip") or "")
                if title.startswith(prefix) and zip_url.endswith(".zip"):
                    candidates.append(res)
            if candidates:
                # Preferir el archivo Diario si existe (año en curso o cierre reciente),
                # luego el consolidado anual ({year}-Gasto-Devengado.csv), luego Mensual.
                def _rank(item: dict[str, Any]) -> int:
                    t = str(item.get("resource_title") or "")
                    if "Diario" in t:
                        return 0
                    if t == f"{year}-Gasto-Devengado.csv":
                        return 1
                    return 2

                chosen = sorted(candidates, key=_rank)[0]
                rid = str(chosen.get("resource_id") or "")
                zip_url = str(chosen["resource_download_url_zip"])
                fname = zip_url.rsplit("/", 1)[-1]
                lm_raw = self.get_resource_last_modified(MEF_DATASET_GASTO_DEV, rid) if rid else ""
                return MefResourceInfo(
                    year=year,
                    dataset=MEF_DATASET_GASTO_DEV,
                    resource_id=rid,
                    filename=fname,
                    zip_url=zip_url,
                    cutoff_date=self._parse_cutoff_date(lm_raw),
                    last_modified_raw=lm_raw,
                )
        except Exception as exc:
            logger.warning("Fallo al consultar catálogo MEF (%s); usando patrón directo", exc)

        # Respaldo determinístico si la API de catálogo fallase
        for fname in (f"{year}-Gasto-Devengado-Diario.zip", f"{year}-Gasto-Devengado.zip"):
            url = f"{MEF_FILES_BASE}/{fname}"
            try:
                h = self.http.head(url)
                lm_raw = h.headers.get("Last-Modified", "")
                return MefResourceInfo(
                    year=year,
                    dataset=MEF_DATASET_GASTO_DEV,
                    resource_id="",
                    filename=fname,
                    zip_url=url,
                    cutoff_date=self._parse_cutoff_date(lm_raw),
                    last_modified_raw=lm_raw,
                )
            except Exception:
                continue
        raise FileNotFoundError(f"No se encontró archivo MEF Gasto-Devengado para {year}")

    def resolve_transferencias_resource(self, year: int) -> MefResourceInfo:
        """Resuelve el ZIP de Transferencias para un año."""
        try:
            resources = self.list_dataset_resources(MEF_DATASET_TRANSFERENCIAS)
            target = f"{year}-Transferencias.csv"
            for res in resources:
                title = str(res.get("resource_title") or res.get("resource") or "")
                zip_url = str(res.get("resource_download_url_zip") or "")
                if title == target and zip_url.endswith(".zip"):
                    rid = str(res.get("resource_id") or "")
                    fname = zip_url.rsplit("/", 1)[-1]
                    lm_raw = self.get_resource_last_modified(MEF_DATASET_TRANSFERENCIAS, rid) if rid else ""
                    return MefResourceInfo(
                        year=year,
                        dataset=MEF_DATASET_TRANSFERENCIAS,
                        resource_id=rid,
                        filename=fname,
                        zip_url=zip_url,
                        cutoff_date=self._parse_cutoff_date(lm_raw),
                        last_modified_raw=lm_raw,
                    )
        except Exception as exc:
            logger.warning("Fallo catálogo transferencias (%s); usando patrón directo", exc)

        fname = f"{year}-Transferencias.zip"
        url = f"{MEF_FILES_BASE}/{fname}"
        h = self.http.head(url)
        lm_raw = h.headers.get("Last-Modified", "")
        return MefResourceInfo(
            year=year,
            dataset=MEF_DATASET_TRANSFERENCIAS,
            resource_id="",
            filename=fname,
            zip_url=url,
            cutoff_date=self._parse_cutoff_date(lm_raw),
            last_modified_raw=lm_raw,
        )

    def available_gasto_years(self) -> list[int]:
        """Devuelve la lista ordenada de años disponibles en Gasto-Devengado."""
        resources = self.list_dataset_resources(MEF_DATASET_GASTO_DEV)
        years: set[int] = set()
        for res in resources:
            title = str(res.get("resource_title") or "")
            m = re.match(r"^(\d{4})-Gasto-Devengado", title)
            if m:
                years.add(int(m.group(1)))
        return sorted(years)

    def download_gasto_zip(
        self,
        year: int,
        raw_dir: Path = DATA_RAW_DIR,
        force: bool = False,
    ) -> tuple[Path, MefResourceInfo]:
        info = self.resolve_gasto_resource(year)
        dest = raw_dir / info.filename
        path, meta = self.http.download_file(info.zip_url, dest, force=force)
        if not info.last_modified_raw and meta.get("last_modified"):
            info.last_modified_raw = meta["last_modified"]
            info.cutoff_date = self._parse_cutoff_date(meta["last_modified"])
        return path, info

    def download_transferencias_zip(
        self,
        year: int,
        raw_dir: Path = DATA_RAW_DIR,
        force: bool = False,
    ) -> tuple[Path, MefResourceInfo]:
        info = self.resolve_transferencias_resource(year)
        dest = raw_dir / info.filename
        path, meta = self.http.download_file(info.zip_url, dest, force=force)
        if not info.last_modified_raw and meta.get("last_modified"):
            info.last_modified_raw = meta["last_modified"]
            info.cutoff_date = self._parse_cutoff_date(meta["last_modified"])
        return path, info
