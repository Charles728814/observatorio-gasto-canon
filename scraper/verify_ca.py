"""Verificación contra Consulta Amigable (MEF) para GR Cusco, GR Ica, M.D. Megantoni y M.P. Pisco."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from scraper.config import CONSULTA_AMIGABLE_URL, DATA_PROCESSED_DIR
from scraper.http_client import PoliteHttpClient

logger = logging.getLogger(__name__)

CA_BASE_DIR = "https://apps5.mineco.gob.pe/transparencia/Navegador/"

BENCHMARK_TARGETS = [
    {"gob_id": "GR_446", "label": "GR Cusco", "nivel": "R", "code": "446", "dep": "08"},
    {"gob_id": "GR_449", "label": "GR Ica", "nivel": "R", "code": "449", "dep": "11"},
    {"gob_id": "M_301884", "label": "M.D. Megantoni", "nivel": "M", "code": "301884", "dep": "08"},
    {"gob_id": "M_300995", "label": "M.P. Pisco", "nivel": "M", "code": "300995", "dep": "11"},
]


def _extract_form_fields(html: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for name in ("__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION"):
        m = re.search(rf'id="{name}"\s+value="([^"]*)"', html)
        if m:
            fields[name] = m.group(1)
    return fields


def _extract_action(html: str, default: str) -> str:
    m = re.search(r'<form[^>]+action="([^"]+)"', html)
    if not m:
        return CA_BASE_DIR + default
    action = m.group(1).replace("&amp;", "&")
    if action.startswith("http"):
        return action
    return CA_BASE_DIR + action.lstrip("/")


def _parse_ca_rows(html: str) -> tuple[list[dict[str, Any]], str]:
    rows: list[dict[str, Any]] = []
    for m in re.finditer(
        r'<input\s+type="radio"\s+name="grp1"\s+value="([^"]+)"\s+aria-label="([^"]+)"',
        html,
        re.S | re.I,
    ):
        val = m.group(1)
        label = re.sub(r"\s+", " ", m.group(2)).strip()
        parts = val.split("/")
        rows.append(
            {
                "code": parts[0].strip(),
                "pia": float(parts[1]) if len(parts) > 1 and parts[1] else 0.0,
                "pim": float(parts[2]) if len(parts) > 2 and parts[2] else 0.0,
                "devengado": float(parts[5]) if len(parts) > 5 and parts[5] else 0.0,
                "certificado": float(parts[7]) if len(parts) > 7 and parts[7] else 0.0,
                "label": label,
                "raw_val": val,
            }
        )
    # Fecha de actualización declarada por Consulta Amigable
    date_str = ""
    for m in re.finditer(r'ctl00_CPH1_Lbl[^"]*"[^>]*>([^<]+)', html):
        txt = m.group(1).strip()
        if re.search(r"202\d", txt):
            date_str = txt
            break
    return rows, date_str


def query_consulta_amigable_year(
    year: int,
    http: PoliteHttpClient | None = None,
) -> dict[str, Any]:
    """Consulta PIM y devengado en Consulta Amigable para los 4 gobiernos de referencia."""
    client = http or PoliteHttpClient(polite_pause=0.6)
    r1 = client.get(
        CONSULTA_AMIGABLE_URL,
        params={"_uhc": "yes", "0": "", "1": "", "y": str(year), "ap": "ActProy"},
    )
    rows1, ca_date = _parse_ca_rows(r1.text)
    post_url1 = _extract_action(r1.text, f"Navegar_7.aspx?_uhc=yes&0=&1=&y={year}&ap=ActProy")

    results: dict[str, dict[str, float]] = {}

    # 1. Gobiernos Regionales (R -> Sector 99 -> Pliego)
    r_row = next(x for x in rows1 if x["code"] == "R")
    r_sec = client.post(
        post_url1,
        data={
            **_extract_form_fields(r1.text),
            "ctl00$CPH1$DrpYear": str(year),
            "ctl00$CPH1$DrpActProy": "ActProy",
            "grp1": r_row["raw_val"],
            "ctl00$CPH1$BtnSector": "Sector",
        },
    )
    rows_sec, _ = _parse_ca_rows(r_sec.text)
    s99 = next(x for x in rows_sec if x["code"] == "99")
    r_pli = client.post(
        _extract_action(r_sec.text, "Navegar_7.aspx"),
        data={
            **_extract_form_fields(r_sec.text),
            "ctl00$CPH1$DrpYear": str(year),
            "ctl00$CPH1$DrpActProy": "ActProy",
            "grp1": s99["raw_val"],
            "ctl00$CPH1$BtnPliego": "Pliego",
        },
    )
    rows_pli, _ = _parse_ca_rows(r_pli.text)
    for row in rows_pli:
        if row["code"] in ("446", "449"):
            results[f"GR_{row['code']}"] = {
                "pia": row["pia"],
                "pim": row["pim"],
                "devengado": row["devengado"],
            }

    # 2. Municipalidades (M -> SubTipo M -> Departamento -> Municipalidad)
    m_row = next(x for x in rows1 if x["code"] == "M")
    r_sub = client.post(
        post_url1,
        data={
            **_extract_form_fields(r1.text),
            "ctl00$CPH1$DrpYear": str(year),
            "ctl00$CPH1$DrpActProy": "ActProy",
            "grp1": m_row["raw_val"],
            "ctl00$CPH1$BtnSubTipoGobierno": "Gob.Loc./Mancom.",
        },
    )
    rows_sub, _ = _parse_ca_rows(r_sub.text)
    muni_sub = next(x for x in rows_sub if x["code"] == "M")
    r_dep = client.post(
        _extract_action(r_sub.text, "Navegar_7.aspx"),
        data={
            **_extract_form_fields(r_sub.text),
            "ctl00$CPH1$DrpYear": str(year),
            "ctl00$CPH1$DrpActProy": "ActProy",
            "grp1": muni_sub["raw_val"],
            "ctl00$CPH1$BtnDepartamento": "Departamento",
        },
    )
    rows_dep, _ = _parse_ca_rows(r_dep.text)
    dep_action = _extract_action(r_dep.text, "Navegar_7.aspx")
    dep_fields = _extract_form_fields(r_dep.text)

    for dep_code, target_sec in (("08", "301884"), ("11", "300995")):
        d_row = next(x for x in rows_dep if x["code"] == dep_code)
        r_mu = client.post(
            dep_action,
            data={
                **dep_fields,
                "ctl00$CPH1$DrpYear": str(year),
                "ctl00$CPH1$DrpActProy": "ActProy",
                "grp1": d_row["raw_val"],
                "ctl00$CPH1$BtnMunicipalidad": "Municipalidad",
            },
        )
        rows_mu, _ = _parse_ca_rows(r_mu.text)
        for row in rows_mu:
            if row["code"] == target_sec:
                results[f"M_{target_sec}"] = {
                    "pia": row["pia"],
                    "pim": row["pim"],
                    "devengado": row["devengado"],
                }

    return {"year": year, "ca_fecha_actualizacion": ca_date, "gobiernos": results}


def verify_against_consulta_amigable(
    years: list[int] | None = None,
    processed_dir: Path = DATA_PROCESSED_DIR,
    http: PoliteHttpClient | None = None,
) -> dict[str, Any]:
    """Contrasta data/processed/resumen_anual_gobiernos.csv contra Consulta Amigable."""
    target_years = years or [2025, 2026]
    df = pd.read_csv(
        processed_dir / "resumen_anual_gobiernos.csv",
        dtype={"codigo_mef": str, "ubigeo": str, "dep_code": str},
    )
    consulted_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    comparisons: list[dict[str, Any]] = []
    ca_dates: dict[int, str] = {}

    for year in target_years:
        ca = query_consulta_amigable_year(year, http=http)
        ca_dates[year] = ca["ca_fecha_actualizacion"]
        for t in BENCHMARK_TARGETS:
            gid = t["gob_id"]
            sub = df[(df["anio"] == year) & (df["gob_id"] == gid)]
            if sub.empty:
                raise ValueError(f"Falta {gid} para {year} en resumen_anual_gobiernos.csv")
            da_pim = float(sub["pim"].iloc[0])
            da_dev = float(sub["devengado"].iloc[0])
            ca_vals = ca["gobiernos"].get(gid)
            if not ca_vals:
                raise ValueError(f"Consulta Amigable no devolvió {gid} para {year}")
            ca_pim = float(ca_vals["pim"])
            ca_dev = float(ca_vals["devengado"])
            diff_pim = round(da_pim - ca_pim, 2)
            diff_dev = round(da_dev - ca_dev, 2)
            comparisons.append(
                {
                    "anio": year,
                    "gob_id": gid,
                    "gobierno": t["label"],
                    "da_pim": round(da_pim, 2),
                    "ca_pim": round(ca_pim, 2),
                    "diff_pim": diff_pim,
                    "da_devengado": round(da_dev, 2),
                    "ca_devengado": round(ca_dev, 2),
                    "diff_devengado": diff_dev,
                    "ok": abs(diff_pim) <= 1.0 and abs(diff_dev) <= 1.0,
                }
            )

    report = {
        "fecha_consulta_utc": consulted_at,
        "ca_fechas_actualizacion": ca_dates,
        "todo_ok": all(c["ok"] for c in comparisons),
        "comparaciones": comparisons,
    }
    out_path = processed_dir / "verificacion_consulta_amigable.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("Verificación contra Consulta Amigable guardada en %s (todo_ok=%s)", out_path, report["todo_ok"])
    return report
