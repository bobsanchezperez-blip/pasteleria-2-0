"""Pruebas de las etiquetas: ingredientes por peso, alérgenos, QUID, nutrición y guardado."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import escandallo as e
import etiquetas as t
import servidor_codex as app


class Temp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.patches = [patch.object(t, "DATA", base / "etiquetas.json"), patch.object(e, "PRICES", base / "precios.json"),
                        patch.object(e, "LOTS", base / "lotes.json")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def label(self, identity="P20-01"):
        return t.overview()["fichas"][identity]


class Etiqueta(Temp):
    def test_todas_las_fichas_tienen_etiqueta_completa(self):
        data = t.overview()
        self.assertEqual(len(data["alergenos"]), 14)
        for identity, item in data["fichas"].items():
            weights = [r["g"] for r in item["ingredientes"]]
            self.assertEqual(weights, sorted(weights, reverse=True), identity)
            self.assertEqual(item["sin_asignar"], [], identity)
            self.assertGreater(item["nutricion_cobertura"], 90, identity)
            self.assertTrue(100 < item["nutricion"]["kcal"] < 600, identity)
            self.assertIn("leche", item["alergenos"], identity)

    def test_miel_y_vainilla(self):
        item = self.label()
        self.assertEqual(item["alergenos"], ["gluten", "huevo", "soja", "leche", "frutos_cascara"])
        self.assertIn("soja", item["revisar"]["faltan_en_ficha"])  # la ficha no lo dice, el chocolate sí lo lleva
        self.assertEqual({r["clave"] for r in item["ingredientes"] if r["quid"]}, {"miel", "vainilla"})
        self.assertAlmostEqual(item["peso_pieza_calculado"], 114, delta=2)
        self.assertNotIn("agua", [r["clave"] for r in item["ingredientes"]][:1])
        self.assertTrue(any(word == "leche" and bold for word, bold in item["ingredientes_trozos"]))
        self.assertEqual(item["caducidad"] > item["elaboracion"], True)

    def test_redondeo_nutricional(self):
        self.assertEqual(t._round("grasas", 0.3), "<0,5")
        self.assertEqual(t._round("grasas", 4.26), "4,3")
        self.assertEqual(t._round("grasas", 19.6), "20")
        self.assertEqual(t._round("saturadas", 0.05), "<0,1")
        self.assertEqual(t._round("sal", 0.183), "0,18")
        self.assertEqual(t._round("sal", 1.26), "1,3")
        self.assertEqual(t._round("sal", 0.01), "0")

    def test_guardar_cambia_la_etiqueta(self):
        t.update({"materias": {"miel": {"alergenos": ["sulfitos"], "composicion": "miel de flores",
                                        "nutricion": {"kcal": 300, "grasas": 0, "saturadas": 0, "hidratos": 80, "azucares": 80, "proteinas": 0, "sal": 0}}},
                  "fichas": {"P20-01": {"denominacion": "Tarta de miel", "vida_util_dias": 5, "trazas": ["cacahuete"], "quid": ["miel"],
                                        "descongelado": False, "peso_neto": 120}},
                  "empresa": {"razon_social": "Obrador Bob"}})
        item = self.label()
        self.assertIn("sulfitos", item["alergenos"])
        self.assertEqual(item["trazas"], ["cacahuete"])
        self.assertEqual(item["denominacion"], "Tarta de miel")
        self.assertEqual(item["peso_neto"], 120)
        self.assertEqual([r["clave"] for r in item["ingredientes"] if r["quid"]], ["miel"])
        self.assertIn("miel de flores", item["ingredientes_texto"])
        self.assertFalse(t.overview()["materias"]["miel"]["orientativo"])
        self.assertEqual(t.overview()["empresa"]["razon_social"], "Obrador Bob")
        t.update({"fichas": {"P20-01": {"quid": None}}})
        self.assertEqual({r["clave"] for r in self.label()["ingredientes"] if r["quid"]}, {"miel", "vainilla"})
        for bad in ({"materias": {"inventada": {}}}, {"fichas": {"NO-EXISTE": {}}}, {"empresa": {"x": 1}},
                    {"materias": {"miel": {"alergenos": ["chocolate"]}}},
                    {"materias": {"miel": {"nutricion": {"grasas": 5, "saturadas": 9}}}},
                    {"fichas": {"P20-01": {"vida_util_dias": 9999}}}, {"fichas": {"P20-01": {"quid": ["nope"]}}}):
            with self.assertRaises(ValueError):
                t.update(bad)


class Referencias(Temp):
    def test_productos_de_marca(self):
        refs = t.references()["productos"]
        self.assertGreater(len(refs), 150)
        ids = [p["id"] for p in refs]
        self.assertEqual(len(ids), len(set(ids)))
        for p in refs:
            self.assertTrue(set(p.get("alergenos") or []) <= set(t.ALERGENOS), p["id"])
            if p.get("nutricion"):
                n = p["nutricion"]
                self.assertLessEqual(n["saturadas"], n["grasas"] + 0.05, p["id"])
                self.assertLessEqual(n["azucares"], n["hidratos"] + 0.05, p["id"])
        brands = {p["marca"] for p in refs}
        self.assertTrue({"Valrhona", "Callebaut", "Cacao Barry", "Sosa", "Les Vergers Boiron"} <= brands)
        guanaja = next(p for p in refs if p["producto"].startswith("Guanaja"))
        self.assertEqual(guanaja["materia"], "choco_negro")
        t.update({"materias": {"choco_negro": {"producto_ref": guanaja["id"], "composicion": guanaja["composicion"],
                                               "alergenos": guanaja["alergenos"], "trazas": guanaja["trazas"], "nutricion": guanaja["nutricion"]}}})
        self.assertEqual(t.overview()["materias"]["choco_negro"]["producto_ref"], guanaja["id"])
        with self.assertRaises(ValueError):
            t.update({"materias": {"choco_negro": {"producto_ref": "no_existe"}}})


class Rutas(Temp):
    @classmethod
    def setUpClass(cls):
        app.Handler.token = "token-etiquetas"
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, body, token="token-etiquetas"):
        return urlopen(Request(self.base + "/api/etiquetas", data=json.dumps(body).encode(), method="POST",
                               headers={"Content-Type": "application/json", "X-Bobmoulds-Token": token,
                                        "Origin": "http://127.0.0.1:8765"}), timeout=15)

    def test_api_y_pagina(self):
        import gzip
        raw = urlopen(self.base + "/api/etiquetas", timeout=15).read()
        data = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        self.assertIn("P20-01", data["fichas"])
        page = urlopen(self.base + "/etiquetas", timeout=10).read().decode("utf-8")
        self.assertIn('content="token-etiquetas"', page)
        self.assertIn("window.bobI18n", page)
        self.assertIn('id="tab-etiquetas"', urlopen(self.base + "/catalogo", timeout=10).read().decode("utf-8"))
        with self.assertRaises(HTTPError) as ctx:
            self.post({"empresa": {"razon_social": "x"}}, token="malo")
        self.assertEqual(ctx.exception.code, 403)
        self.assertTrue(json.loads(self.post({"empresa": {"razon_social": "Obrador"}}).read())["ok"])


if __name__ == "__main__":
    unittest.main()
