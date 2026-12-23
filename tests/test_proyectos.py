"""Pruebas unitarias y de integridad para la pestaña 6 (Proyectos):
agregación por CUI, clasificación de códigos genéricos, regla de alerta
y generación de JSON particionados < 1 MB.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from scraper.build_json import (
    _write_proyectos_partitioned,
    aggregate_proyectos,
    build_proyectos_tendencia,
    is_generic_cui,
    is_project_alert,
)
from scraper.config import DATA_PROCESSED_DIR, FOCAL_DEPARTMENTS
from scripts.build_site import build_site


class TestProyectosAggregationAndRules(unittest.TestCase):
    def test_is_generic_cui_rule(self) -> None:
        # Dentro de 2000xxx-2001xxx -> genérico
        for code in ("2000000", "2000032", "2000634", "2001621", "2001999", 2001621, " 2001621 "):
            self.assertTrue(is_generic_cui(code), f"{code} debería ser genérico")

        # Fuera de rango o inválido -> no genérico
        for code in ("1999999", "2002000", "2017492", "2400001", "2658446", "", None, "ABC", "200162A"):
            self.assertFalse(is_generic_cui(code), f"{code} no debería ser genérico")

    def test_aggregate_proyectos_merges_functions_and_preserves_edge_cases(self) -> None:
        raw = pd.DataFrame(
            [
                # Mismo gobierno × año × CUI en dos funciones: 15 (PIM 2M) y 18 (PIM 6M) -> gana 18
                {
                    "anio": 2026,
                    "dep_code": "08",
                    "gob_id": "GR_446",
                    "cui": "2500100",
                    "proyecto_nombre": "MEJORAMIENTO INTEGRAL MULTI-FUNCION",
                    "funcion_cod": "15",
                    "funcion_nombre": "TRANSPORTE",
                    "pim": 2_000_000.0,
                    "devengado": 500_000.0,
                },
                {
                    "anio": 2026,
                    "dep_code": "08",
                    "gob_id": "GR_446",
                    "cui": "2500100",
                    "proyecto_nombre": "MEJORAMIENTO INTEGRAL MULTI-FUNCION",
                    "funcion_cod": "18",
                    "funcion_nombre": "SANEAMIENTO",
                    "pim": 6_000_000.0,
                    "devengado": 1_500_000.0,
                },
                # CUI genérico 2001621 con una sola función
                {
                    "anio": 2026,
                    "dep_code": "08",
                    "gob_id": "GR_446",
                    "cui": "2001621",
                    "proyecto_nombre": "ESTUDIOS DE PRE-INVERSION",
                    "funcion_cod": "03",
                    "funcion_nombre": "PLANEAMIENTO",
                    "pim": 10_000_000.0,
                    "devengado": 2_000_000.0,
                },
                # Caso borde: PIM = 0 -> avance_pct debe quedar NaN (nunca 0%)
                {
                    "anio": 2026,
                    "dep_code": "08",
                    "gob_id": "M_301884",
                    "cui": "2500200",
                    "proyecto_nombre": "PROYECTO SIN PIM",
                    "funcion_cod": "22",
                    "funcion_nombre": "EDUCACION",
                    "pim": 0.0,
                    "devengado": 0.0,
                },
                # Caso borde: devengado > PIM (105,55 %) -> sin recortar a 100 %
                {
                    "anio": 2026,
                    "dep_code": "11",
                    "gob_id": "M_300989",
                    "cui": "2528108",
                    "proyecto_nombre": "LOSA DEPORTIVA SOBRE-EJECUTADA",
                    "funcion_cod": "21",
                    "funcion_nombre": "CULTURA Y DEPORTE",
                    "pim": 2_000_000.0,
                    "devengado": 2_111_000.0,
                },
                # Caso borde: devengado negativo (reversión contable) -> sin recortar a 0 %
                {
                    "anio": 2026,
                    "dep_code": "11",
                    "gob_id": "M_300988",
                    "cui": "2713982",
                    "proyecto_nombre": "REVERSION CONTABLE",
                    "funcion_cod": "15",
                    "funcion_nombre": "TRANSPORTE",
                    "pim": 10_000_000.0,
                    "devengado": -2_000_000.0,
                },
            ]
        )

        agg = aggregate_proyectos(raw)
        # 5 filas únicas (los dos registros de 2500100 se funden en 1)
        self.assertEqual(len(agg), 5)

        multi = agg[(agg["gob_id"] == "GR_446") & (agg["cui"] == "2500100")].iloc[0]
        self.assertAlmostEqual(float(multi["pim"]), 8_000_000.0)
        self.assertAlmostEqual(float(multi["devengado"]), 2_000_000.0)
        self.assertAlmostEqual(float(multi["avance_pct"]), 25.0)
        self.assertEqual(multi["funcion_cod"], "18")
        self.assertEqual(int(multi["n_funciones"]), 2)
        self.assertTrue(bool(multi["multi_funcion"]))
        self.assertFalse(bool(multi["generico"]))

        gen = agg[agg["cui"] == "2001621"].iloc[0]
        self.assertTrue(bool(gen["generico"]))
        self.assertEqual(int(gen["n_funciones"]), 1)
        self.assertFalse(bool(gen["multi_funcion"]))

        pim0 = agg[agg["cui"] == "2500200"].iloc[0]
        self.assertTrue(pd.isna(pim0["avance_pct"]))

        over = agg[agg["cui"] == "2528108"].iloc[0]
        self.assertAlmostEqual(float(over["avance_pct"]), 105.55)

        neg = agg[agg["cui"] == "2713982"].iloc[0]
        self.assertAlmostEqual(float(neg["avance_pct"]), -20.0)

    def test_alert_rule_defaults_boundaries_and_generics(self) -> None:
        # Frontera exacta por defecto: PIM >= 5M y avance < 50%
        self.assertTrue(is_project_alert(5_000_000.0, 2_499_999.99, generico=False))
        self.assertFalse(is_project_alert(5_000_000.0, 2_500_000.00, generico=False))
        self.assertFalse(is_project_alert(4_999_999.99, 0.0, generico=False))

        # Genéricos excluidos por defecto, incluidos solo si se habilita explícitamente
        self.assertFalse(is_project_alert(12_000_000.0, 1_000_000.0, generico=True))
        self.assertTrue(
            is_project_alert(12_000_000.0, 1_000_000.0, generico=True, incluir_genericos=True)
        )

        # Umbrales editables
        self.assertTrue(
            is_project_alert(
                2_000_000.0,
                500_000.0,
                generico=False,
                min_pim_soles=1_500_000.0,
                max_avance_pct=30.0,
            )
        )
        self.assertFalse(
            is_project_alert(
                2_000_000.0,
                700_000.0,
                generico=False,
                min_pim_soles=1_500_000.0,
                max_avance_pct=30.0,
            )
        )

        # Casos borde: PIM 0 nunca alerta (no es 0%); dev > PIM no alerta; dev < 0 con PIM alto sí alerta
        self.assertFalse(is_project_alert(0.0, 0.0, generico=False, min_pim_soles=0.0))
        self.assertFalse(is_project_alert(6_000_000.0, 6_500_000.0, generico=False))
        self.assertTrue(is_project_alert(11_253_636.0, -9_166_055.79, generico=False))

    def test_alert_threshold_proportional_to_year_fraction(self) -> None:
        # A mitad de año el umbral de 50 % pasa a 25 %
        self.assertTrue(is_project_alert(10_000_000.0, 2_400_000.0, fraccion_anio=0.5))
        self.assertFalse(is_project_alert(10_000_000.0, 2_600_000.0, fraccion_anio=0.5))
        # Año cerrado: umbral pleno
        self.assertTrue(is_project_alert(10_000_000.0, 4_900_000.0, fraccion_anio=1.0))

    def test_anio_inicio_marks_new_and_ongoing_projects(self) -> None:
        base = {"dep_code": "08", "gob_id": "GR_446", "proyecto_nombre": "X",
                "funcion_cod": "15", "funcion_nombre": "TRANSPORTE"}
        raw = pd.DataFrame(
            [
                {**base, "anio": 2023, "cui": "2600001", "pim": 1e6, "devengado": 0.0},
                {**base, "anio": 2024, "cui": "2600001", "pim": 2e6, "devengado": 5e5},
                {**base, "anio": 2026, "cui": "2600001", "pim": 9e6, "devengado": 1e6},
                {**base, "anio": 2026, "cui": "2600002", "pim": 9e6, "devengado": 1e6},
                {**base, "anio": 2025, "cui": "2600003", "pim": 3e6, "devengado": 0.0},
                {**base, "anio": 2026, "cui": "2600003", "pim": 9e6, "devengado": 0.0},
            ]
        )
        agg = aggregate_proyectos(raw).set_index(["cui", "anio"])
        # En curso: primer devengado en 2024 (2023 tuvo PIM sin devengado)
        self.assertEqual(int(agg.loc[("2600001", 2026), "anio_inicio"]), 2024)
        # El año en que empieza a devengar todavía es "nuevo"
        self.assertTrue(pd.isna(agg.loc[("2600001", 2024), "anio_inicio"]))
        # Sin devengado previo: nuevo, aunque haya tenido PIM antes
        self.assertTrue(pd.isna(agg.loc[("2600002", 2026), "anio_inicio"]))
        self.assertTrue(pd.isna(agg.loc[("2600003", 2026), "anio_inicio"]))

    def test_tendencia_counts_r18_projects_and_skips_department_total(self) -> None:
        base = {"dep_code": "08", "proyecto_nombre": "X", "funcion_cod": "15", "funcion_nombre": "TRANSPORTE"}
        raw = pd.DataFrame(
            [
                {**base, "anio": 2025, "gob_id": "GR_446", "cui": "2600001", "pim": 10e6, "devengado": 5e6,
                 "pim_r18": 4e6, "devengado_r18": 2e6},
                {**base, "anio": 2025, "gob_id": "GR_446", "cui": "2600002", "pim": 3e6, "devengado": 1e6,
                 "pim_r18": 0.0, "devengado_r18": 0.0},
                {**base, "anio": 2025, "gob_id": "M_300001", "cui": "2600003", "pim": 2e6, "devengado": 1e6,
                 "pim_r18": 2e6, "devengado_r18": 1e6},
            ]
        )
        resumen = pd.DataFrame(
            [
                {"gob_id": "GR_446", "anio": 2025, "dep_code": "08", "nivel": "R", "rubro18_pim": 8e6, "pim": 40e6},
                {"gob_id": "M_300001", "anio": 2025, "dep_code": "08", "nivel": "M", "rubro18_pim": 2.5e6, "pim": 5e6},
                {"gob_id": "M_300002", "anio": 2025, "dep_code": "08", "nivel": "M", "rubro18_pim": 1e6, "pim": 2e6},
                {"gob_id": "MDEP_08", "anio": 2025, "dep_code": "08", "nivel": "M_DEP", "rubro18_pim": 3.5e6, "pim": 7e6},
            ]
        )
        t = build_proyectos_tendencia(aggregate_proyectos(raw), resumen)
        self.assertEqual(t["por_gobierno"]["GR_446"], [[2025, 1, 4e6, 2e6, 8e6, 40e6]])
        # Gobierno sin proyectos con Rubro 18: n = 0 y PIM 0, con su Rubro 18 total
        self.assertEqual(t["por_gobierno"]["M_300002"], [[2025, 0, 0.0, 0.0, 1e6, 2e6]])
        self.assertNotIn("MDEP_08", t["por_gobierno"])
        self.assertEqual(t["por_region"]["08"], [[2025, 2, 6e6, 3e6, 11.5e6, 47e6]])

    def test_partitioned_writer_splits_when_over_limit(self) -> None:
        # Generar datos sintéticos de 6 gobiernos para forzar particionado con max_bytes pequeño
        rows = []
        for g_idx in range(6):
            for p_idx in range(10):
                rows.append(
                    {
                        "anio": 2026,
                        "dep_code": "08",
                        "gob_id": f"M_30000{g_idx}",
                        "cui": f"250{g_idx}{p_idx:03d}",
                        "proyecto_nombre": f"MEJORAMIENTO DE INFRAESTRUCTURA PUBLICA SECTOR {g_idx}-{p_idx} " * 3,
                        "funcion_cod": "15",
                        "funcion_nombre": "TRANSPORTE",
                        "pim": 1_000_000.0,
                        "devengado": 400_000.0,
                        "pim_r18": 600_000.0,
                        "devengado_r18": 200_000.0,
                    }
                )
        agg = aggregate_proyectos(pd.DataFrame(rows))
        with tempfile.TemporaryDirectory() as td:
            jdir = Path(td)
            sizes = _write_proyectos_partitioned(agg, json_dir=jdir, max_bytes=4_000)
            idx = json.loads((jdir / "proyectos" / "index.json").read_text(encoding="utf-8"))
            shards = idx["archivos"]["08_2026"]
            self.assertGreaterEqual(len(shards), 2)

            recovered_pairs: set[tuple[str, str]] = set()
            for fname in shards:
                p = jdir / "proyectos" / fname
                self.assertLessEqual(p.stat().st_size, 4_000)
                data = json.loads(p.read_text(encoding="utf-8"))
                for gid, plist in data["por_gobierno"].items():
                    for tup in plist:
                        recovered_pairs.add((gid, tup[0]))
            self.assertEqual(len(recovered_pairs), 60)
            self.assertIn("proyectos/index.json", sizes)


class TestProyectosProcessedIntegrity(unittest.TestCase):
    """Pruebas sobre los JSON reales de proyectos en data/processed/json/proyectos/."""

    def test_real_proyectos_json_sizes_uniqueness_and_totals(self) -> None:
        proj_csv = DATA_PROCESSED_DIR / "proyectos_focales.csv"
        proj_dir = DATA_PROCESSED_DIR / "json" / "proyectos"
        if not proj_csv.exists() or not proj_dir.exists():
            self.skipTest("data/processed/json/proyectos/ aún no generado")

        # Archivos obsoletos eliminados
        jdir = DATA_PROCESSED_DIR / "json"
        self.assertFalse((jdir / "cusco_proyectos_recientes.json").exists())
        self.assertFalse((jdir / "ica_proyectos_recientes.json").exists())

        # Ningún JSON de proyectos excede 1 MB
        json_files = list(proj_dir.glob("*.json"))
        self.assertGreater(len(json_files), 0)
        for p in json_files:
            self.assertLess(p.stat().st_size, 1_000_000, f"JSON de proyectos excede 1 MB: {p.name}")

        # Índice cubre 2012-2026 para Cusco (08) e Ica (11)
        index_data = json.loads((proj_dir / "index.json").read_text(encoding="utf-8"))
        archivos = index_data["archivos"]
        for dep in FOCAL_DEPARTMENTS:
            for yr in range(2012, 2027):
                key = f"{dep}_{yr}"
                self.assertIn(key, archivos, f"Falta {key} en proyectos/index.json")
                self.assertGreater(len(archivos[key]), 0)

        # Verificar unicidad (gob_id, cui) en 2026 Cusco y exactitud de totales 2025 para GR Cusco y Megantoni
        df_csv = pd.read_csv(
            proj_csv,
            dtype={"dep_code": str, "cui": str, "funcion_cod": str, "gob_id": str},
        )

        # 2026 Cusco: sin pares (gob_id, cui) duplicados entre shards
        seen_26: set[tuple[str, str]] = set()
        for fname in archivos["08_2026"]:
            payload = json.loads((proj_dir / fname).read_text(encoding="utf-8"))
            for gid, rows in payload["por_gobierno"].items():
                for tup in rows:
                    pair = (gid, tup[0])
                    self.assertNotIn(pair, seen_26, f"Par duplicado en 08_2026: {pair}")
                    seen_26.add(pair)

        # 2025 GR Cusco y M.D. Megantoni: suma exacta contra proyectos_focales.csv
        merged_08_25: dict[str, list] = {}
        for fname in archivos["08_2025"]:
            payload = json.loads((proj_dir / fname).read_text(encoding="utf-8"))
            merged_08_25.update(payload["por_gobierno"])

        # Los JSON traen solo proyectos con Rubro 18: r[4] = PIM R18, r[5] = devengado R18,
        # r[8] = PIM del proyecto con todas las fuentes
        self.assertEqual(index_data["cols"][4], "pim_r18")
        for gid in ("GR_446", "M_301884"):
            csv_sub = df_csv[(df_csv["anio"] == 2025) & (df_csv["gob_id"] == gid)]
            con_r18 = csv_sub.groupby("cui")[["pim_r18", "devengado_r18"]].sum()
            con_r18 = con_r18[(con_r18["pim_r18"] > 0) | (con_r18["devengado_r18"] != 0)]
            json_rows = merged_08_25[gid]
            self.assertEqual(len(json_rows), len(con_r18))
            self.assertAlmostEqual(sum(r[4] for r in json_rows), float(csv_sub["pim_r18"].sum()), places=1)
            self.assertAlmostEqual(sum(r[5] for r in json_rows), float(csv_sub["devengado_r18"].sum()), places=1)
            self.assertTrue(all(r[8] >= r[4] - 0.01 for r in json_rows))

    def test_build_site_copies_proyectos_json_and_keeps_initial_load_light(self) -> None:
        proj_dir = DATA_PROCESSED_DIR / "json" / "proyectos"
        if not proj_dir.exists():
            self.skipTest("data/processed/json/proyectos/ aún no generado")

        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "dist"
            stats = build_site(out_dir)
            self.assertTrue((out_dir / "data" / "json" / "proyectos" / "index.json").exists())
            self.assertTrue((out_dir / "data" / "json" / "proyectos" / "ica_2026.json").exists())
            self.assertLess(stats["initial_mb"], 3.0, "Carga inicial debe mantenerse <= 3 MB")

            # Enlaces al diseño con versión (?v=<huella del contenido>)
            from scripts.build_site import SITE_DIR, asset_version

            html = (out_dir / "index.html").read_text(encoding="utf-8")
            for rel, attr in (("styles.css", "href"), ("app.js", "src"), ("assets/echarts.min.js", "src")):
                v = asset_version(out_dir / rel)
                self.assertIn(f'{attr}="{rel}?v={v}"', html)
            # El index.html de site/ queda sin tocar
            self.assertNotIn("?v=", (SITE_DIR / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
