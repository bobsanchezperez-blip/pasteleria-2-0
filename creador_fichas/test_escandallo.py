"""Pruebas del escandallo (coste y PVP) y del registro de lotes para validar fichas."""
import base64
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import escandallo as e
import servidor_codex as app

JPEG = base64.b64encode(bytes.fromhex(
    "ffd8ffe000104a46494600010100000100010000ffdb004300080606070605080707070909080a0c140d0c0b0b0c1912130f141d1a1f1e1d1a1c1c20242e2720222c231c1c2837292c30313434341f27393d38323c2e333432ffc0000b080001000101011100ffc4001f0000010501010101010100000000000000000102030405060708090a0bffda0008010100003f00d2cf20ffd9")).decode()


class Temp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        import moldes_coste
        import obrador
        (base / "sin_moldes").mkdir()
        self.patches = [patch.object(e, "PRICES", base / "precios.json"), patch.object(e, "LOTS", base / "lotes.json"),
                        patch.object(e, "LOT_DIR", base / "lotes"), patch.object(moldes_coste, "CACHE", base / "stl.json"),
                        patch.object(obrador, "MOLD_DIR", base / "sin_moldes")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()


class Escandallo(Temp):
    def test_todas_las_fichas_tienen_precio_en_todos_sus_ingredientes(self):
        data = e.overview({})
        self.assertEqual(data["sin_asignar"], [])
        for identity, item in data["fichas"].items():
            self.assertEqual(item["sin_precio"], [], identity)
            self.assertGreater(item["coste_pieza"], 0)
            self.assertGreater(item["pvp"], item["pvp_sin_igic"])  # lleva IGIC
            self.assertGreater(item["pvp_sin_igic"], item["coste_pieza"])

    def test_reglas_de_asignacion(self):
        data = e.prices()
        cases = {"Agua para hidratar la gelatina": "agua", "Masa de gelatina 1:5": "masa_gelatina_5",
                 "Leche condensada azucarada": "leche_condensada", "Azúcar glas": "azucar_glas",
                 "Clara de huevo pasteurizada": "clara", "Manteca de cacao": "manteca_cacao",
                 "Puré de naranja sanguina colado": "pure_sanguina", "Nata 35 % MG, semimontada": "nata",
                 "Total teórico del lote, incluido margen de proceso": "total"}
        for name, key in cases.items():
            self.assertEqual(e.match(name, data), key, name)
        self.assertAlmostEqual(e.price_per_kg("masa_gelatina_5", data), e.price_per_kg("gelatina", data) / 6)

    def test_cambiar_precio_y_parametros_recalcula(self):
        recipe = e.recipes()[0]
        before = e.cost(recipe)["coste_pieza"]
        e.update_prices({"materias": {"azucar": {"precio": 50}}, "parametros": {"igic": 3}})
        after = e.cost(recipe)
        self.assertGreater(after["coste_pieza"], before)
        self.assertFalse(e.prices()["materias"]["azucar"]["orientativo"])
        self.assertAlmostEqual(after["pvp"], round(after["pvp_sin_igic"] * 1.03, 2), places=1)
        with self.assertRaises(ValueError):
            e.update_prices({"parametros": {"inventado": 1}})
        e.update_prices({"fichas": {recipe["id"]: {"mano_obra_min": 600}}})
        self.assertEqual(e.cost(recipe)["tiempos"]["mano_obra_min"], 600)
        e.update_prices({"fichas": {recipe["id"]: {"mano_obra_min": None}}})
        self.assertTrue(e.cost(recipe)["tiempos"]["auto"]["mano_obra_min"])

    def test_molde_se_amortiza(self):
        recipe = e.recipes()[0]
        with_mold = e.cost(recipe, molds={recipe["id"]: {"coste_silicona_eur": 25.0}})
        self.assertAlmostEqual(with_mold["por_pieza"]["molde"], 25.0 / e.DEFAULT_PARAMS["molde_usos"], places=3)


class Lotes(Temp):
    def test_lote_rendimiento_y_validacion(self):
        recipe = e.recipes()[0]
        identity = recipe["id"]
        template = e.measure_template(recipe)
        self.assertEqual(template[0]["clave"], "pieza")
        req = e.requirements(identity)
        self.assertFalse(req["puede_probada"])
        good = {"id": identity, "piezas_previstas": 8, "piezas_obtenidas": 8,
                "medidas": {"pieza": template[0]["objetivo"]}, "cata": {k: 5 for k in e.CATA},
                "fotos": ["data:image/jpeg;base64," + JPEG]}
        result = e.add_lot(good)
        self.assertTrue(result["requisitos"]["puede_probada"])
        self.assertFalse(result["requisitos"]["puede_liberada"])
        name = result["lote"]["fotos"][0]
        self.assertIsNotNone(e.photo_path(identity, name))
        self.assertIsNone(e.photo_path(identity, "../" + name))
        result = e.add_lot(dict(good, piezas_obtenidas=6))
        self.assertAlmostEqual(e.yield_factor(identity)[0], (1 + 0.75) / 2)
        self.assertFalse(result["requisitos"]["puede_liberada"])  # rendimiento < 90 %
        result = e.add_lot(good)
        result = e.add_lot(good)
        self.assertTrue(result["requisitos"]["puede_liberada"])
        cost = e.cost(recipe)
        self.assertEqual(cost["lotes_con_rendimiento"], 4)

    def test_rechaza_datos_malos(self):
        identity = e.recipes()[0]["id"]
        for bad in ({"id": "NO-EXISTE", "piezas_obtenidas": 1}, {"id": identity},
                    {"id": identity, "piezas_obtenidas": 2, "cata": {"sabor": 9}},
                    {"id": identity, "piezas_obtenidas": 2, "fotos": ["data:text/html;base64,PGI+"]}):
            with self.assertRaises(ValueError):
                e.add_lot(bad)


class Rutas(Temp):
    @classmethod
    def setUpClass(cls):
        app.Handler.token = "token-escandallo"
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, path, body, token="token-escandallo"):
        return urlopen(Request(self.base + path, data=json.dumps(body).encode(), method="POST",
                               headers={"Content-Type": "application/json", "X-Bobmoulds-Token": token,
                                        "Origin": "http://127.0.0.1:8765"}), timeout=15)

    def test_api_y_pagina(self):
        import gzip
        raw = urlopen(self.base + "/api/escandallo", timeout=15).read()
        data = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        self.assertIn("fichas", data)
        page = urlopen(self.base + "/escandallo", timeout=10).read().decode("utf-8")
        self.assertIn('content="token-escandallo"', page)
        self.assertIn("window.bobI18n", page)
        self.assertIn('id="tab-escandallo"', urlopen(self.base + "/catalogo", timeout=10).read().decode("utf-8"))
        with self.assertRaises(HTTPError) as ctx:
            self.post("/api/escandallo", {"parametros": {"igic": 3}}, token="malo")
        self.assertEqual(ctx.exception.code, 403)
        identity = e.recipes()[0]["id"]
        reply = json.loads(self.post("/api/lotes", {"id": identity, "piezas_obtenidas": 8, "cata": {k: 4 for k in e.CATA},
                                                     "fotos": ["data:image/jpeg;base64," + JPEG]}).read())
        photo = reply["lote"]["fotos"][0]
        self.assertEqual(urlopen(self.base + f"/lotes/{identity}/{photo}", timeout=5).headers["Content-Type"], "image/jpeg")
        lots = json.loads(urlopen(self.base + "/api/lotes?id=" + identity, timeout=5).read())
        self.assertEqual(len(lots["lotes"]), 1)


if __name__ == "__main__":
    unittest.main()


class Moldes(Temp):
    def test_mide_stl_y_calcula_coste_del_molde(self):
        import struct
        import moldes_coste as mc
        import obrador

        def cube(path, s):
            v = [(0, 0, 0), (s, 0, 0), (s, s, 0), (0, s, 0), (0, 0, s), (s, 0, s), (s, s, s), (0, s, s)]
            faces = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
            with open(path, "wb") as handle:
                handle.write(b"\0" * 80 + struct.pack("<I", len(faces)))
                for a, b, c in faces:
                    handle.write(struct.pack("<12fH", 0, 0, 0, *v[a], *v[b], *v[c], 0))

        base = Path(self.tmp.name, "moldboxer")
        (base / "M1").mkdir(parents=True)
        cube(base / "M1" / "original_master_8ml.stl", 20)
        cube(base / "M1" / "mold_box.stl", 40)
        cube(base / "M1" / "silicone_mold_50g.stl", 30)
        metrics = mc.stl_metrics(base / "M1" / "mold_box.stl")
        self.assertAlmostEqual(metrics["volumen_cm3"], 64.0, places=2)
        self.assertAlmostEqual(metrics["area_cm2"], 96.0, places=1)
        self.assertEqual(mc._python_metrics(base / "M1" / "mold_box.stl", 12)["volumen_cm3"], 64.0)
        with patch.object(obrador, "MOLD_DIR", base), patch.object(mc, "CACHE", Path(self.tmp.name, "stl.json")):
            mc.analyse(wait=True)
            data = e.prices()
            view = mc.overview(data, data["parametros"])["moldes"]["M1"]
            self.assertEqual(len(view["piezas"]), 2)          # el silicone_mold no se imprime
            self.assertEqual(view["silicona_g"], 50)          # del nombre del archivo
            self.assertGreater(view["juego_impreso"]["filamento"], 0)
            self.assertGreater(view["pvp"], view["coste_molde"])
            e.update_prices({"moldes": {"M1": {"gramos": 500, "horas": 20, "precio_venta": 25}},
                             "maquinas": [{"nombre": "Bambu P1S", "precio_eur": 700, "vida_horas": 7000, "potencia_w": 110,
                                           "mantenimiento_eur_h": 0.04, "velocidad_g_h": 20}]})
            data = e.prices()
            view = mc.overview(data, data["parametros"])["moldes"]["M1"]
            self.assertEqual(view["gramos"], 500)
            self.assertEqual(view["maquina"], "bambu_p1s")
            self.assertAlmostEqual(view["juego_impreso"]["maquina"], 20 * (700 / 7000 + 0.04) * 1.1, places=2)
            with self.assertRaises(ValueError):
                e.update_prices({"moldes": {"NO_EXISTE": {"gramos": 1}}})
            with self.assertRaises(ValueError):
                e.update_prices({"maquinas": []})
