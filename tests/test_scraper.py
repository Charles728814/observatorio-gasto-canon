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

from scraper.config import (
    CANON_REGALIAS_FOCAM_RECURSOS,
    DATA_PROCESSED_DIR,
    DEPARTMENTS,
    FOCAL_DEPARTMENTS,
    GR_PLIEGO_TO_DEP,
)
from scraper.extract_year import classify_muni_type, extract_year_from_zip
from scraper.geo_idep import _simplify_geojson
from scraper.periodo import fecha_al_dia, fin_de_mes, mes_cerrado_del_anio, ultimo_mes_cerrado
from scraper.mef_client import MefDatosAbiertosClient
from scraper.run import _attach_population_and_deflator, _build_comparadores, _build_promedios_comparadores
from scraper.transferencias import (
    USECOLS_TRANSF,
    classify_transferencias_canon,
    extract_transferencias_year,
    is_canon_regalias_focam_code,
)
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

    def test_periodo_solo_meses_cerrados(self) -> None:
        # Archivo MEF del 01-12-2026 -> último mes cerrado: noviembre de 2026
        self.assertEqual(ultimo_mes_cerrado("2026-12-01"), (2026, 11))
        self.assertEqual(ultimo_mes_cerrado("2026-12-17"), (2026, 11))
        self.assertEqual(mes_cerrado_del_anio("2026-12-01", 2026), 11)
        # 1 de enero: se cierra el año anterior completo y el nuevo aún no se publica
        self.assertEqual(ultimo_mes_cerrado("2027-01-01"), (2026, 12))
        self.assertEqual(mes_cerrado_del_anio("2027-01-01", 2026), 12)
        self.assertEqual(mes_cerrado_del_anio("2027-01-01", 2027), 0)
        self.assertEqual(mes_cerrado_del_anio("2027-02-01", 2027), 1)
        # Años cerrados siempre completos
        self.assertEqual(mes_cerrado_del_anio("2026-12-01", 2025), 12)
        self.assertEqual(fin_de_mes(2026, 11), "2026-11-30")
        self.assertEqual(fin_de_mes(2028, 2), "2028-02-29")
        # Fecha al día: la de la fuente, o el 31-12 si el año ya terminó
        self.assertEqual(fecha_al_dia("2026-12-17", 2026), "2026-12-17")
        self.assertEqual(fecha_al_dia("2027-01-05", 2026), "2026-12-31")

    def test_extract_year_corta_meses_no_cerrados(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            zp = _make_sample_gasto_zip(Path(td) / "2026-Gasto-Devengado-Diario.zip", 2026)
            ext = extract_year_from_zip(zp, 2026, mes_corte=1)
            # Megantoni: enero 300, febrero 400 -> con corte en enero, devengado = 300 (30 % de 1000)
            meg = ext.resumen_gobiernos[ext.resumen_gobiernos["gob_id"] == "M_301884"].iloc[0]
            self.assertAlmostEqual(float(meg["devengado"]), 300.0)
            self.assertAlmostEqual(float(meg["avance_pct"]), 30.0)
            # La curva mensual solo trae los meses cerrados
            m_meg = ext.devengado_mensual[ext.devengado_mensual["gob_id"] == "M_301884"]
            self.assertEqual(sorted(m_meg["mes"].unique().tolist()), [1])
            self.assertEqual(int(ext.devengado_mensual["mes"].max()), 1)
            # Proyectos y genérica usan el mismo devengado recortado
            proj = ext.proyectos_focales[ext.proyectos_focales["cui"] == "2400001"]
            self.assertAlmostEqual(float(proj["devengado"].sum()), 300.0)
            gen = ext.gasto_generica[ext.gasto_generica["gob_id"] == "M_301884"]
            self.assertAlmostEqual(float(gen["devengado"].sum()), 300.0)
            with self.assertRaises(ValueError):
                extract_year_from_zip(zp, 2026, mes_corte=0)

    def test_transferencias_solo_meses_cerrados(self) -> None:
        base = {c: "" for c in USECOLS_TRANSF}
        base.update(
            ANO_PRC="2026", TIPO_ENTIDAD="R", PLIEGO="446", SEC_EJEC="", EJECUTORA_NOMBRE="GR CUSCO",
            DEPARTAMENTO_EJECUTORA="08", RUBRO="18", RUBRO_NOMBRE="CANON", RECURSO="010",
            RECURSO_NOMBRE="CANON GASIFERO", MONTO_AUTORIZADO="0",
        )
        rows = [dict(base, MES_PRC=str(m), MONTO_ACREDITADO=str(100 * m)) for m in (10, 11, 12)]
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=USECOLS_TRANSF)
        w.writeheader()
        w.writerows(rows)
        with tempfile.TemporaryDirectory() as td:
            zp = Path(td) / "2026-Transferencias.zip"
            with zipfile.ZipFile(zp, "w") as zf:
                zf.writestr("2026-Transferencias.csv", buf.getvalue().encode("utf-8"))
            tf_all, _ = extract_transferencias_year(zp, 2026)
            tf_nov, td_nov = extract_transferencias_year(zp, 2026, mes_corte=11)
        self.assertAlmostEqual(float(tf_all["monto_acreditado"].sum()), 3300.0)
        # Con noviembre como último mes cerrado, diciembre (1200) queda fuera
        self.assertAlmostEqual(float(tf_nov["monto_acreditado"].sum()), 2100.0)
        self.assertAlmostEqual(float(td_nov["monto_acreditado"].sum()), 2100.0)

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

    def test_comparadores_exclude_renta_de_aduanas_callao(self) -> None:
        """Garantiza que Callao no pueda entrar al top 10 por renta de aduanas, participaciones ni fondos."""
        # Verificar filtro de códigos excluidos vs incluidos
        for excluded in ("352", "507", "892", "395", "292", "876", "667", "529", "524", "459", "695", "407"):
            self.assertFalse(is_canon_regalias_focam_code(excluded), f"Código {excluded} debería quedar excluido")
        for included in ("090", "363", "232", "353", "556", "230", "231", "355", "354", "406", "208", "733", "209"):
            self.assertTrue(is_canon_regalias_focam_code(included), f"Código {included} debería incluirse")

        # Construir resumen sintético de 13 departamentos (Cusco, Ica, Callao + 10 mineros/gasíferos)
        dep_list = ["08", "11", "07", "02", "04", "20", "23", "18", "13", "06", "15", "03", "21"]
        res_rows = []
        transf_rows = []
        for idx, dep in enumerate(dep_list):
            res_rows.append(
                {
                    "anio": 2024,
                    "nivel": "R",
                    "dep_code": dep,
                    "departamento": DEPARTMENTS[dep],
                    "es_regimen_especial": False,
                    "rubro18_devengado": 9_000_000_000.0 if dep == "07" else 500_000_000.0,
                    "rubro18_pim": 9_500_000_000.0 if dep == "07" else 600_000_000.0,
                    "devengado": 10_000_000_000.0,
                }
            )
            if dep == "07":
                # Callao: S/ 7 500 M en Renta de Aduanas + Plan de Incentivos + FONCOR, solo S/ 10 M en canon pesquero
                transf_rows.extend(
                    [
                        {"anio": 2024, "dep_code": "07", "nivel": "R", "recurso_cod": "352", "recurso_nombre": "RENTA DE ADUANAS", "monto_acreditado": 7_500_000_000.0},
                        {"anio": 2024, "dep_code": "07", "nivel": "M", "recurso_cod": "507", "recurso_nombre": "PLAN DE INCENTIVOS", "monto_acreditado": 1_200_000_000.0},
                        {"anio": 2024, "dep_code": "07", "nivel": "R", "recurso_cod": "892", "recurso_nombre": "FONCOR", "monto_acreditado": 800_000_000.0},
                        {"anio": 2024, "dep_code": "07", "nivel": "R", "recurso_cod": "231", "recurso_nombre": "CANON PESQUERO", "monto_acreditado": 10_000_000.0},
                    ]
                )
            else:
                transf_rows.append(
                    {
                        "anio": 2024,
                        "dep_code": dep,
                        "nivel": "R",
                        "recurso_cod": "090",
                        "recurso_nombre": "CANON MINERO",
                        "monto_acreditado": float((20 - idx) * 100_000_000.0),
                    }
                )

        df_res = pd.DataFrame(res_rows)
        df_td = pd.DataFrame(transf_rows)

        # Sin transferencias debe fallar (nunca volver al Rubro 18 completo)
        with self.assertRaises(ValidationError):
            _build_comparadores(df_res, pd.DataFrame())

        comp = _build_comparadores(df_res, df_td)
        selected = comp[comp["es_comparador"] == True]
        self.assertEqual(len(selected), 10)
        self.assertNotIn("07", set(selected["dep_code"]))
        self.assertNotIn("08", set(selected["dep_code"]))
        self.assertNotIn("11", set(selected["dep_code"]))

        callao = comp[comp["dep_code"] == "07"].iloc[0]
        self.assertAlmostEqual(float(callao["canon_regalias_focam_2012_2025"]), 10_000_000.0)
        self.assertAlmostEqual(float(callao["renta_aduanas_2012_2025"]), 7_500_000_000.0)
        self.assertFalse(bool(callao["es_comparador"]))

    def test_gr_lima_and_national_gr_exclude_lima_metro_population(self) -> None:
        """Verifica que GR Lima y promedio nacional GR usen población sin provincia de Lima (1501),
        mientras el agregado municipal de Lima (MDEP_15) y el promedio municipal nacional usan la total.
        """
        with tempfile.TemporaryDirectory() as td:
            pdir = Path(td)
            # Población sintética 2017 (sin 1501) y 2026 (con 1501)
            pd.DataFrame(
                [
                    {"dep_code": "00", "departamento": "PERU", "anio": 2017, "poblacion": 31_000_000, "poblacion_gr": None},
                    {"dep_code": "00", "departamento": "PERU", "anio": 2026, "poblacion": 34_660_114, "poblacion_gr": 24_090_020},
                    {"dep_code": "15", "departamento": "LIMA", "anio": 2017, "poblacion": 9_939_885, "poblacion_gr": None},
                    {"dep_code": "15", "departamento": "LIMA", "anio": 2026, "poblacion": 11_618_679, "poblacion_gr": 1_048_585},
                    {"dep_code": "08", "departamento": "CUSCO", "anio": 2017, "poblacion": 1_300_000, "poblacion_gr": 1_300_000},
                    {"dep_code": "08", "departamento": "CUSCO", "anio": 2026, "poblacion": 1_414_000, "poblacion_gr": 1_414_000},
                ]
            ).to_csv(pdir / "poblacion_departamental.csv", index=False)

            res = pd.DataFrame(
                [
                    {"anio": 2026, "gob_id": "GR_463", "nivel": "R", "dep_code": "15", "ubigeo": "", "es_regimen_especial": False, "pim": 2_600_000_000.0, "devengado": 2_231_014_000.0},
                    {"anio": 2017, "gob_id": "GR_463", "nivel": "R", "dep_code": "15", "ubigeo": "", "es_regimen_especial": False, "pim": 1_400_000_000.0, "devengado": 1_257_280_000.0},
                    {"anio": 2026, "gob_id": "MDEP_15", "nivel": "M_DEP", "dep_code": "15", "ubigeo": "", "es_regimen_especial": False, "pim": 11_300_000_000.0, "devengado": 8_958_788_000.0},
                    {"anio": 2026, "gob_id": "GR_446", "nivel": "R", "dep_code": "08", "ubigeo": "", "es_regimen_especial": False, "pim": 4_000_000_000.0, "devengado": 3_527_200_000.0},
                ]
            )
            prom = pd.DataFrame(
                [
                    {"anio": 2026, "nivel": "R", "pim": 68_000_000_000.0, "devengado": 60_020_140_000.0},
                    {"anio": 2017, "nivel": "R", "pim": 30_000_000_000.0, "devengado": 26_000_000_000.0},
                    {"anio": 2026, "nivel": "M", "pim": 61_000_000_000.0, "devengado": 43_412_920_000.0},
                ]
            )
            res_out, prom_out = _attach_population_and_deflator(res, prom, pdir)

            gr_lima_26 = res_out[(res_out["gob_id"] == "GR_463") & (res_out["anio"] == 2026)].iloc[0]
            self.assertEqual(int(gr_lima_26["poblacion"]), 1_048_585)
            self.assertGreater(float(gr_lima_26["gasto_per_capita"]), 2000.0)

            gr_lima_17 = res_out[(res_out["gob_id"] == "GR_463") & (res_out["anio"] == 2017)].iloc[0]
            self.assertTrue(pd.isna(gr_lima_17["poblacion"]))
            self.assertTrue(pd.isna(gr_lima_17["gasto_per_capita"]))

            mdep_lima_26 = res_out[(res_out["gob_id"] == "MDEP_15") & (res_out["anio"] == 2026)].iloc[0]
            self.assertEqual(int(mdep_lima_26["poblacion"]), 11_618_679)

            prom_r_26 = prom_out[(prom_out["nivel"] == "R") & (prom_out["anio"] == 2026)].iloc[0]
            self.assertEqual(int(prom_r_26["poblacion"]), 24_090_020)
            self.assertGreater(float(prom_r_26["gasto_per_capita"]), 2400.0)

            prom_r_17 = prom_out[(prom_out["nivel"] == "R") & (prom_out["anio"] == 2017)].iloc[0]
            self.assertTrue(pd.isna(prom_r_17["poblacion"]))

            prom_m_26 = prom_out[(prom_out["nivel"] == "M") & (prom_out["anio"] == 2026)].iloc[0]
            self.assertEqual(int(prom_m_26["poblacion"]), 34_660_114)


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

        # Comparadores: exactamente 10 departamentos, excluidos Cusco, Ica y Callao (renta de aduanas)
        comp = pd.read_csv(DATA_PROCESSED_DIR / "comparadores_canon.csv", dtype={"dep_code": str})
        selected = comp[comp["es_comparador"] == True]
        self.assertEqual(len(selected), 10)
        self.assertFalse(set(selected["dep_code"]) & set(FOCAL_DEPARTMENTS.keys()))
        self.assertNotIn("07", set(selected["dep_code"]), "Callao no debe entrar por renta de aduanas")
        self.assertIn("canon_regalias_focam_2012_2025", comp.columns)
        # Orden estricto descendente por canon_regalias_focam_2012_2025
        vals = comp["canon_regalias_focam_2012_2025"].tolist()
        self.assertEqual(vals, sorted(vals, reverse=True))

        # Promedios de comparadores presentes y con 10 departamentos
        prom_comp_path = DATA_PROCESSED_DIR / "promedios_comparadores.csv"
        self.assertTrue(prom_comp_path.exists())
        prom_comp = pd.read_csv(prom_comp_path)
        self.assertTrue((prom_comp["n_departamentos"] == 10).all())

        # Indicador canon_regalias_focam_acreditado presente y positivo en GR y MDEP focales
        self.assertIn("canon_regalias_focam_acreditado", df.columns)
        for gid in ("GR_446", "GR_449", "MDEP_08", "MDEP_11"):
            val = float(df[(df["anio"] == 2026) & (df["gob_id"] == gid)]["canon_regalias_focam_acreditado"].iloc[0])
            self.assertGreater(val, 0.0, f"{gid} debería tener transferencias canon/regalías/FOCAM > 0 en 2026")

        # Esquema mixto: la curva mensual del año en curso llega al mes de la fecha al día,
        # y el último mes cerrado declarado es anterior o igual
        meta = json.loads((DATA_PROCESSED_DIR / "metadata.json").read_text(encoding="utf-8"))
        mes_cerrado = meta.get("mes_cerrado_ultimo_anio")
        if mes_cerrado is not None:
            mens = pd.read_csv(DATA_PROCESSED_DIR / "devengado_mensual.csv")
            cur = mens[mens["anio"] == int(meta["anio_en_curso"])]
            mes_al_dia = int(str(meta["fecha_corte_ultimo_anio"])[5:7])
            self.assertEqual(int(cur["mes"].max()), 12)
            self.assertLessEqual(int(mes_cerrado), mes_al_dia)

        # Carga inicial de JSONs (resumen_nacional + catalogo_gobiernos) bien por debajo de 1,5 MB
        # y sin cortes monolíticos (> 1 MB)
        jdir = DATA_PROCESSED_DIR / "json"
        init_bytes = (
            (jdir / "resumen_nacional.json").stat().st_size
            + (jdir / "catalogo_gobiernos.json").stat().st_size
        )
        self.assertLess(init_bytes, 1_500_000, f"JSON inicial pesa {init_bytes/1e6:.2f} MB")
        for cp in (jdir / "cortes").glob("*.json"):
            self.assertLess(cp.stat().st_size, 1_000_000, f"Corte excede 1 MB: {cp.name}")
        self.assertFalse((jdir / "cusco_cortes.json").exists())
        self.assertFalse((jdir / "ica_cortes.json").exists())

    def test_no_gr_per_capita_below_500_in_2020_2026(self) -> None:
        """Falla si el gasto per cápita de algún Gobierno Regional regular queda por debajo
        de S/ 500 (o vacío) en 2020-2026, y verifica los denominadores de GR Lima y nacional GR.
        """
        res_path = DATA_PROCESSED_DIR / "resumen_anual_gobiernos.csv"
        prom_path = DATA_PROCESSED_DIR / "promedios_nacionales.csv"
        if not res_path.exists() or not prom_path.exists():
            self.skipTest("data/processed/ aún no generado")

        df = pd.read_csv(res_path, dtype={"codigo_mef": str, "ubigeo": str, "dep_code": str})
        gr_2020_2026 = df[
            (df["nivel"] == "R")
            & (~df["es_regimen_especial"].fillna(False))
            & (df["anio"] >= 2020)
            & (df["anio"] <= 2026)
        ]
        self.assertEqual(len(gr_2020_2026), 25 * 7)
        self.assertFalse(
            gr_2020_2026["gasto_per_capita"].isna().any(),
            "Ningún GR regular puede tener gasto_per_capita vacío en 2020-2026",
        )
        below = gr_2020_2026[gr_2020_2026["gasto_per_capita"] < 500.0]
        self.assertTrue(
            below.empty,
            f"GR con gasto per cápita < S/ 500 en 2020-2026:\n"
            f"{below[['anio', 'gob_id', 'departamento', 'poblacion', 'gasto_per_capita']].to_string()}",
        )

        # GR Lima (Pliego 463) usa Lima Provincias (~1,05 M en 2026), nunca Lima departamento (~11,6 M)
        gr_lima_26 = gr_2020_2026[(gr_2020_2026["gob_id"] == "GR_463") & (gr_2020_2026["anio"] == 2026)].iloc[0]
        self.assertLess(int(gr_lima_26["poblacion"]), 1_500_000)
        self.assertGreater(float(gr_lima_26["gasto_per_capita"]), 1_800.0)

        # Promedio nacional GR (2026) excluye provincia de Lima (1501) del denominador (~24,09 M, no ~34,66 M)
        prom = pd.read_csv(prom_path)
        prom_r_26 = prom[(prom["nivel"] == "R") & (prom["anio"] == 2026)].iloc[0]
        prom_m_26 = prom[(prom["nivel"] == "M") & (prom["anio"] == 2026)].iloc[0]
        self.assertLess(int(prom_r_26["poblacion"]), int(prom_m_26["poblacion"]) - 9_000_000)
        self.assertGreater(float(prom_r_26["gasto_per_capita"]), 2_200.0)

        # En 2012-2017 (sin serie provincial INEI), GR_463 y promedio nacional GR quedan sin dato (sin interpolar)
        gr_lima_pre = df[(df["gob_id"] == "GR_463") & (df["anio"] <= 2017)]
        self.assertTrue(gr_lima_pre["gasto_per_capita"].isna().all())
        prom_r_pre = prom[(prom["nivel"] == "R") & (prom["anio"] <= 2017)]
        self.assertTrue(prom_r_pre["gasto_per_capita"].isna().all())
        # Mientras GR Cusco y GR Ica sí mantienen su serie completa 2012-2026
        gr_foc = df[df["gob_id"].isin(["GR_446", "GR_449"])]
        self.assertFalse(gr_foc["gasto_per_capita"].isna().any())


if __name__ == "__main__":
    unittest.main()
