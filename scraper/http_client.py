"""Cliente HTTP con reintentos, backoff exponencial, pausas corteses y caché en disco."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import requests

from scraper.config import (
    BACKOFF_SECONDS,
    DOWNLOAD_TIMEOUT,
    HTTP_TIMEOUT,
    MAX_RETRIES,
    POLITE_PAUSE_SECONDS,
    USER_AGENT,
)

logger = logging.getLogger(__name__)


class PoliteHttpClient:
    """Envoltorio sobre requests.Session con reintentos y descarga atómica."""

    def __init__(
        self,
        user_agent: str = USER_AGENT,
        max_retries: int = MAX_RETRIES,
        backoff_seconds: float = BACKOFF_SECONDS,
        polite_pause: float = POLITE_PAUSE_SECONDS,
    ) -> None:
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.polite_pause = polite_pause

    def request(
        self,
        method: str,
        url: str,
        timeout: int = HTTP_TIMEOUT,
        **kwargs: Any,
    ) -> requests.Response:
        last_exc: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.session.request(method, url, timeout=timeout, **kwargs)
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(
                        f"HTTP {resp.status_code} en {url}", response=resp
                    )
                resp.raise_for_status()
                if self.polite_pause > 0:
                    time.sleep(self.polite_pause)
                return resp
            except (requests.RequestException, requests.HTTPError) as exc:
                last_exc = exc
                if attempt == self.max_retries:
                    break
                wait = self.backoff_seconds * (2 ** (attempt - 1))
                logger.warning(
                    "Reintento %s/%s para %s tras error (%s); esperando %.1fs",
                    attempt,
                    self.max_retries,
                    url,
                    exc,
                    wait,
                )
                time.sleep(wait)
        assert last_exc is not None
        raise last_exc

    def get(self, url: str, timeout: int = HTTP_TIMEOUT, **kwargs: Any) -> requests.Response:
        return self.request("GET", url, timeout=timeout, **kwargs)

    def post(self, url: str, timeout: int = HTTP_TIMEOUT, **kwargs: Any) -> requests.Response:
        return self.request("POST", url, timeout=timeout, **kwargs)

    def head(self, url: str, timeout: int = HTTP_TIMEOUT, **kwargs: Any) -> requests.Response:
        return self.request("HEAD", url, timeout=timeout, **kwargs)

    def download_file(
        self,
        url: str,
        dest: Path,
        force: bool = False,
        timeout: int = DOWNLOAD_TIMEOUT,
    ) -> tuple[Path, dict[str, str]]:
        """Descarga un archivo de forma atómica con caché basada en tamaño/presencia."""
        dest.parent.mkdir(parents=True, exist_ok=True)
        meta: dict[str, str] = {}

        if dest.exists() and not force and dest.stat().st_size > 0:
            try:
                h = self.head(url, timeout=HTTP_TIMEOUT)
                remote_size = int(h.headers.get("Content-Length", "0") or 0)
                meta["last_modified"] = h.headers.get("Last-Modified", "")
                meta["etag"] = h.headers.get("ETag", "")
                if remote_size == 0 or dest.stat().st_size == remote_size:
                    logger.info("Usando caché local: %s (%d bytes)", dest.name, dest.stat().st_size)
                    return dest, meta
                logger.info(
                    "Archivo remoto cambió (%d != %d bytes); redescargando %s",
                    remote_size,
                    dest.stat().st_size,
                    dest.name,
                )
            except requests.RequestException as exc:
                logger.warning("HEAD falló para %s (%s); se usa caché local", url, exc)
                return dest, meta

        tmp_path = dest.with_suffix(dest.suffix + ".part")
        last_exc: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                t0 = time.time()
                with self.session.get(url, stream=True, timeout=timeout) as resp:
                    if resp.status_code in (429, 500, 502, 503, 504):
                        raise requests.HTTPError(
                            f"HTTP {resp.status_code} en {url}", response=resp
                        )
                    resp.raise_for_status()
                    meta["last_modified"] = resp.headers.get("Last-Modified", "")
                    meta["etag"] = resp.headers.get("ETag", "")
                    expected = int(resp.headers.get("Content-Length", "0") or 0)
                    written = 0
                    with open(tmp_path, "wb") as fh:
                        for chunk in resp.iter_content(chunk_size=1024 * 1024):
                            if chunk:
                                fh.write(chunk)
                                written += len(chunk)
                    if expected > 0 and written != expected:
                        raise IOError(
                            f"Descarga incompleta de {dest.name}: {written} != {expected}"
                        )
                tmp_path.replace(dest)
                dt = time.time() - t0
                logger.info(
                    "Descargado %s (%.2f MB en %.1fs)",
                    dest.name,
                    written / 1e6,
                    dt,
                )
                if self.polite_pause > 0:
                    time.sleep(self.polite_pause)
                return dest, meta
            except (requests.RequestException, IOError) as exc:
                last_exc = exc
                if tmp_path.exists():
                    tmp_path.unlink(missing_ok=True)
                if attempt == self.max_retries:
                    break
                wait = self.backoff_seconds * (2 ** (attempt - 1))
                logger.warning(
                    "Reintento descarga %s/%s para %s (%s); esperando %.1fs",
                    attempt,
                    self.max_retries,
                    dest.name,
                    exc,
                    wait,
                )
                time.sleep(wait)
        assert last_exc is not None
        raise last_exc
