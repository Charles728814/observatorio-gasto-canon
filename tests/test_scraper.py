"""Pruebas unitarias y de validación del scraper del Observatorio del gasto subnacional."""

from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import pandas as pd

from scraper.config import DATA_PROCESSED_DIR, FOCAL_DEPARTMENTS, GR_PLIEGO_TO_DEP
from scraper.extract_year import classify_muni_type, extract_year_from_zip
from scraper.geo_idep import _simplify_geojson
from scraper.mef_client import MefDatosAbiertosClient
from scraper.validators import ValidationError, validate_year_tables


def _make_sample_gasto_zip(dest: Path, year: int = 2026) -> Path:
    """Construye un ZIP sintético con el esquema real de MEF Gasto-Devengado (73 cols), incluyendo casos borde."""
    headers = [
        "ANO_EJE",
        "NIVEL_GOBIERNO",
        "SECTOR",
        "PLIEGO",
        "PLIEGO_NOMBRE",
        "SEC_EJEC",
        "EJECUTORA",
        "EJECUTORA_NOMBRE",
        "DEPARTAMENTO_EJECUTORA",
        "DEPARTAMENTO_EJECUTORA_NOMBRE",
        "PROVINCIA_EJECUTORA",
        "PROVINCIA_EJECUTORA_NOMBRE",
        "DISTRITO_EJECUTORA",
        "DISTRITO_EJECUTORA_NOMBRE",
        "TIPO_ACT_PROY",
        "PRODUCTO_PROYECTO",
        "PRODUCTO_PROYECTO_NOMBRE",
        "FUNCION",
        "FUNCION_NOMBRE",
        "FUENTE_FINANCIAMIENTO",
        "FUENTE_FINANCIAMIENTO_NOMBRE",
        "RUBRO",
        "RUBRO_NOMBRE",
        "TIPO_TRANSACCION",
        "GENERICA",
        "GENERICA_NOMBRE",
        "MONTO_PIA",
        "MONTO_PIM",
        "MONTO_CERTIFICADO_ANUAL",
        "MONTO_COMPROMETIDO_ANUAL",
        "MONTO_DEVENGADO_ENERO",
        "MONTO_DEVENGADO_FEBRERO",
        "MONTO_DEVENGADO_MARZO",
        "MONTO_DEVENGADO_ABRIL",
        "MONTO_DEVENGADO_MAYO",
        "MONTO_DEVENGADO_JUNIO",
        "MONTO_DEVENGADO_JULIO",
        "MONTO_DEVENGADO_AGOSTO",
        "MONTO_DEVENGADO_SEPTIEMBRE",
        "MONTO_DEVENGADO_OCTUBRE",
        "MONTO_DEVENGADO_NOVIEMBRE",
        "MONTO_DEVENGADO_DICIEMBRE",
        "MONTO_DEVENGADO_ANUAL",
        "MONTO_GIRADO_ANUAL",
    ]
    rows = []

    def add_row(
        nivel,
        sector,
        pliego,
        pliego_nom,
        sec_ejec,
        ejec,
        ejec_nom,
        dep,
        prov,
        dist,
        tipo_ap,
        prod,
        prod_nom,
        func,
        func_nom,
        fuente,
        rubro,
        gen,
        pia,
        pim,
        dev_ene,
        dev_feb,
    ):
        dev_anual = dev_ene + dev_feb
        rows.append(
            [
                str(year),
                nivel,
                sector,
                pliego,
                pliego_nom,
                sec_ejec,
                ejec,
                ejec_nom,
                dep,
                "DEP",
                prov,
                "PROV",
                dist,
                "DIST",
                tipo_ap,
                prod,
                prod_nom,
                func,
                func_nom,
                fuente,
                "FUENTE",
                rubro,
                "RUBRO",
                "2",
                gen,
                "GEN",
                str(pia),
                str(pim),
                str(pim),
                str(dev_anual),
                str(dev_ene),
                str(dev_feb),
                "0",
                "0",
                "0",
                "0",
                "0",
                "0",
                "0",
                "0",
                "0",
                "0",
                str(dev_anual),
                str(dev_anual),
            ]
        )

    # 25 GR regulares
    for pliego, dep in GR_PLIEGO_TO_DEP.items():
        add_row(
            "R",
            "99",
            pliego,
            f"GOBIERNO REGIONAL {dep}",
            f"10{pliego}",
            "001",
            "SEDE CENTRAL",
            dep,
            "01",
            "01",
            "PROYECTO",
            "2500001",
            "OBRA PRUEBA",
            "15",
            "TRANSPORTE",
            "5",
            "18",
            "6",
            1000,
            2000,
            500,
            500,
        )

    # MML (pliego 465 - régimen especial, excluida del promedio nacional de GR)
    add_row(
        "R",
        "99",
        "465",
        "MUNICIPALIDAD METROPOLITANA DE LIMA",
        "1128",
        "001",
        "REGION LIMA METROPOLITANA",
        "15",
        "01",
        "01",
        "ACTIVIDAD",
        "3999999",
        "SIN PRODUCTO",
        "03",
        "PLANEAMIENTO",
        "1",
        "00",
        "3",
        100,
        100,
        10,
        10,
    )
    # Mancomunidad Regional (sector 98, pliego 001 -> debe excluirse)
    add_row(
        "R",
        "98",
        "001",
        "MANCOMUNIDAD REGIONAL DE LOS ANDES",
        "9999",
        "001",
        "MANCOMUNIDAD",
        "15",
        "01",
        "01",
        "ACTIVIDAD",
        "3999999",
        "SIN PRODUCTO",
        "03",
        "PLANEAMIENTO",
        "1",
        "00",
        "3",
        50,
        50,
        10,
        10,
    )

    # M.D. Megantoni (Cusco, con PIM > 0 y Rubro 18 + genérica 2.6)
    add_row(
        "M",
        "00",
        "",
        "",
        "301884",
        "080914",
        "MUNICIPALIDAD DISTRITAL DE MEGANTONI",
        "08",
        "09",
        "14",
        "PROYECTO",
        "2400001",
        "PROYECTO MEGANTONI",
        "18",
        "SANEAMIENTO",
        "5",
        "18",
        "6",
        500,
        1000,
        300,
        400,
    )
    # M.P. Pisco (Ica, caso borde con PIM 0 -> avance_pct debe ser NaN, nunca 0)
    add_row(
        "M",
        "00",
        "",
        "",
        "300995",
        "110501",
        "MUNICIPALIDAD PROVINCIAL DE PISCO",
        "11",
        "05",
        "01",
        "ACTIVIDAD",
        "3999999",
        "SIN PRODUCTO",
        "03",
        "PLANEAMIENTO",
        "5",
        "07",
        "3",
        0,
        0,
        0,
        0,
    )
    # Mancomunidad Municipal en Cusco (SEC_EJEC 350074 -> debe excluirse)
    add_row(
        "M",
        "00",
        "",
        "",
        "350074",
        "97074",
        "MANCOMUNIDAD MUNICIPAL INCA YANAHUARA",
        "08",
        "01",
        "06",
        "ACTIVIDAD",
        "3999999",
        "SIN PRODUCTO",
        "03",
        "PLANEAMIENTO",
        "5",
        "09",
        "3",
        100,
        100,
        50,
        0,
    )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)

    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{year}-Gasto-Devengado-Diario.csv", buf.getvalue().encode("utf-8"))
    return dest


class TestScraperExtractionAndValidation(unittest.TestCase):
    def test_classify_muni_type(self) -> None:
        self.assertEqual(classify_muni_type("MUNICIPALIDAD PROVINCIAL DE PISCO", "110501"), "MP")
        self.assertEqual(classify_muni_type("MUNICIPALIDAD DISTRITAL DE MEGANTONI", "080914"), "MD")
        self.assertEqual(classify_muni_type("MUNICIPALIDAD DE CUSCO", "080101"), "MP")

    def test_cutoff_date_parser(self) -> None:
        self.assertEqual(
            MefDatosAbiertosClient._parse_cutoff_date("2026-12-15 10:23:47"),
            "2026-12-15",
        )
        self.assertEqual(
            MefDatosAbiertosClient._parse_cutoff_date("Tue, 15 Dec 2026 15:01:42 GMT"),
            "2026-12-15",
        )

    def test_extract_year_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            zp = _make_sample_gasto_zip(Path(td) / "2026-Gasto-Devengado-Diario.zip", 2026)
            ext = extract_year_from_zip(zp, 2026)

            res = ext.resumen_gobiernos
            # Mancomunidad Regional (001) y Municipal (350074) excluidas
            self.assertNotIn("GR_001", set(res["gob_id"]))
            self.assertNotIn("M_350074", set(res["gob_id"]))

            # MML presente pero marcada como régimen especial y excluida de promedios GR (n=25)
            mml = res[res["gob_id"] == "GR_465"]
            self.assertEqual(len(mml), 1)
            self.assertTrue(bool(mml["es_regimen_especial"].iloc[0]))
            prom_gr = ext.promedios_nacionales[ext.promedios_nacionales["nivel"] == "R"].iloc[0]
            self.assertEqual(int(prom_gr["n_gobiernos"]), 25)

            # Megantoni: PIM=1000, Dev=700, Avance=70%, Inversión=100%, Rubro 18=100%
            meg = res[res["gob_id"] == "M_301884"].iloc[0]
            self.assertEqual(meg["tipo_gobierno"], "MD")
            self.assertAlmostEqual(float(meg["avance_pct"]), 70.0)
            self.assertAlmostEqual(float(meg["participacion_inversion_pct"]), 100.0)
            self.assertAlmostEqual(float(meg["peso_rubro18_pct"]), 100.0)

            # Pisco (sintético PIM=0): avance_pct debe ser NaN (nunca 0%)
            pis = res[res["gob_id"] == "M_300995"].iloc[0]
            self.assertEqual(pis["tipo_gobierno"], "MP")
            self.assertTrue(pd.isna(pis["avance_pct"]))

            # Curva mensual acumulada de Megantoni: mes 1 = 300, mes 2 = 700
            m_meg = ext.devengado_mensual[ext.devengado_mensual["gob_id"] == "M_301884"].sort_values("mes")
            self.assertEqual(len(m_meg), 12)
            self.assertAlmostEqual(float(m_meg.iloc[0]["devengado_acumulado"]), 300.0)
            self.assertAlmostEqual(float(m_meg.iloc[1]["devengado_acumulado"]), 700.0)

            # Proyectos focales: incluye GR Cusco, GR Ica y Megantoni
            self.assertIn("2400001", set(ext.proyectos_focales["cui"]))

    def test_validation_rejects_pim_drop_dev_decrease_and_missing_munis(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            zp = _make_sample_gasto_zip(Path(td) / "2026-Gasto-Devengado-Diario.zip", 2026)
            ext = extract_year_from_zip(zp, 2026)

            # 1. Falla porque solo hay 2 municipalidades focales (< 155)
            with self.assertRaises(ValidationError):
                validate_year_tables(
                    2026,
                    ext.resumen_gobiernos,
                    ext.promedios_nacionales,
                    ext.gasto_funcion,
                    ext.gasto_generica,
                    ext.gasto_fuente_rubro,
                    ext.devengado_mensual,
                    is_current_year=True,
                    min_focal_munis=155,
                )

            # 2. Con min_focal_munis=2 pasa inicialmente
            ok = validate_year_tables(
                2026,
                ext.resumen_gobiernos,
                ext.promedios_nacionales,
                ext.gasto_funcion,
                ext.gasto_generica,
                ext.gasto_fuente_rubro,
                ext.devengado_mensual,
                is_current_year=True,
                min_focal_munis=2,
            )
            self.assertEqual(ok.n_focal_munis, 2)

            # 3. Caída de PIM > 20% frente a corrida previa -> ValidationError
            prev_higher_pim = ext.resumen_gobiernos.copy()
            prev_higher_pim["pim"] = prev_higher_pim["pim"] * 2.0
            with self.assertRaises(ValidationError):
                validate_year_tables(
                    2026,
                    ext.resumen_gobiernos,
                    ext.promedios_nacionales,
                    ext.gasto_funcion,
                    ext.gasto_generica,
                    ext.gasto_fuente_rubro,
                    ext.devengado_mensual,
                    prev_resumen=prev_higher_pim,
                    is_current_year=True,
                    min_focal_munis=2,
                )

            # 4. Disminución de devengado acumulado -> ValidationError
            prev_higher_dev = ext.resumen_gobiernos.copy()
            prev_higher_dev["devengado"] = prev_higher_dev["devengado"] + 500.0
            with self.assertRaises(ValidationError):
                validate_year_tables(
                    2026,
                    ext.resumen_gobiernos,
                    ext.promedios_nacionales,
                    ext.gasto_funcion,
                    ext.gasto_generica,
                    ext.gasto_fuente_rubro,
                    ext.devengado_mensual,
                    prev_resumen=prev_higher_dev,
                    is_current_year=True,
                    min_focal_munis=2,
                )

            # 5. Archivo vacío -> ValidationError
            with self.assertRaises(ValidationError):
                validate_year_tables(
                    2026,
                    pd.DataFrame(),
                    ext.promedios_nacionales,
                    ext.gasto_funcion,
                    ext.gasto_generica,
                    ext.gasto_fuente_rubro,
                    ext.devengado_mensual,
                    min_focal_munis=2,
                )

    def test_geojson_simplification(self) -> None:
        raw = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {
                        "UBIGEO": "080914",
                        "NOMBDEP": "CUSCO",
                        "NOMBPROV": "LA CONVENCION",
                        "NOMBDIST": "MEGANTONI",
                        "CAPITAL": "CAMISEA",
                        "FUENTE": "INEI",
                    },
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [
                                [-73.0, -11.5],
                                [-72.5, -11.50001],
                                [-72.0, -11.5],
                                [-72.0, -12.0],
                                [-73.0, -12.0],
                                [-73.0, -11.5],
                            ]
                        ],
                    },
                }
            ],
        }
        simp = _simplify_geojson(raw, tolerance=0.001)
        self.assertEqual(len(simp["features"]), 1)
        self.assertEqual(simp["features"][0]["properties"]["ubigeo"], "080914")
        # Punto intermedio casi colineal simplificado
        ring = simp["features"][0]["geometry"]["coordinates"][0]
        self.assertLessEqual(len(ring), 5)


class TestProcessedDataIntegrity(unittest.TestCase):
    """Pruebas sobre los datos reales publicados en data/processed/ (si ya existen)."""

    def test_processed_outputs_integrity(self) -> None:
        res_path = DATA_PROCESSED_DIR / "resumen_anual_gobiernos.csv"
        if not res_path.exists():
            self.skipTest("data/processed/resumen_anual_gobiernos.csv aún no generado")

        df = pd.read_csv(res_path, dtype={"codigo_mef": str, "ubigeo": str, "dep_code": str})
        years = sorted(df["anio"].unique().tolist())
        self.assertEqual(years, list(range(2012, 2027)))

        # 159 municipalidades focales en 2026 (116 Cusco + 43 Ica)
        m2026 = df[(df["anio"] == 2026) & (df["nivel"] == "M") & (df["dep_code"].isin(FOCAL_DEPARTMENTS))]
        self.assertEqual(m2026["gob_id"].nunique(), 159)
        self.assertEqual(m2026[m2026["dep_code"] == "08"]["gob_id"].nunique(), 116)
        self.assertEqual(m2026[m2026["dep_code"] == "11"]["gob_id"].nunique(), 43)

        # Ningún archivo en data/processed/ > 50 MB
        for p in DATA_PROCESSED_DIR.rglob("*"):
            if p.is_file():
                self.assertLess(
                    p.stat().st_size,
                    50 * 1024 * 1024,
                    f"Archivo excede 50 MB: {p}",
                )

        # GeoJSON Cusco e Ica < 3 MB y con 116 / 43 distritos
        for slug, expected in (("cusco", 116), ("ica", 43)):
            gp = DATA_PROCESSED_DIR / "geo" / f"{slug}_distritos.geojson"
            self.assertTrue(gp.exists(), f"Falta {gp}")
            self.assertLess(gp.stat().st_size, 3 * 1024 * 1024)
            gj = json.loads(gp.read_text(encoding="utf-8"))
            self.assertEqual(len(gj["features"]), expected)

        # Comparadores: exactamente 10 departamentos, excluidos Cusco e Ica
        comp = pd.read_csv(DATA_PROCESSED_DIR / "comparadores_canon.csv", dtype={"dep_code": str})
        selected = comp[comp["es_comparador"] == True]
        self.assertEqual(len(selected), 10)
        self.assertFalse(set(selected["dep_code"]) & set(FOCAL_DEPARTMENTS.keys()))


if __name__ == "__main__":
    unittest.main()
