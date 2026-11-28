"""Pruebas de la Panadería: porcentaje panadero, prefermentos, temperatura del agua, plan, edición, rutas y VR."""
import gzip
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import panaderia as P
import servidor_codex as app


class Calculo(unittest.TestCase):
    def test_escalado_y_porcentajes(self):
        pan = P.by_id("PAN-04")
        c = P.calcular(pan, piezas=2, pieza_g=900, merma_pct=0)
        self.assertAlmostEqual(c["masa_total_g"], 1800, delta=1)
        harina = c["harina_total_g"]
        agua = next(i for i in c["formula"] if i["nombre"] == "Agua")["g"]
        self.assertAlmostEqual(agua / harina, 0.58, places=2)
        self.assertAlmostEqual(sum(i["g"] for i in c["formula"]), 1800, delta=2)

    def test_prefermento_se_descuenta_de_la_masa_final(self):
        c = P.calcular(P.by_id("PAN-01"), piezas=6, pieza_g=350, merma_pct=2)
        pref = c["prefermento"]
        self.assertEqual(pref["tipo"], "poolish")
        harina, poolish = c["harina_total_g"], pref["ingredientes"][0]["g"]
        self.assertAlmostEqual(poolish, harina * 0.30, delta=1)
        # prefermento + masa final = fórmula completa
        self.assertAlmostEqual(sum(i["g"] for i in c["masa_final"]), c["masa_total_g"], delta=3)
        self.assertIn("Levadura seca activa", [i["nombre"] for i in P.calcular(P.by_id("PAN-01"), levadura="seca activa")["formula"]])

    def test_agua_y_friccion(self):
        self.assertEqual(P.agua_tmd(24, 20, 22, 12)["agua_c"], 18.0)
        self.assertEqual(P.agua_tmd(25, 20, 22, 12, 18)["factores"], 4)
        self.assertTrue(P.agua_tmd(24, 30, 30, 20)["aviso"])
        self.assertEqual(P.calibrar_friccion(24, 18, 20, 22)["friccion_c"], 12.0)

    def test_plan_y_retardo(self):
        plan = P.plan(P.by_id("PAN-02"), "08:00")
        self.assertEqual(plan[0]["inicio"], "08:00")
        self.assertTrue(any("frío" in s["paso"] for s in plan))
        with self.assertRaises(ValueError):
            P.plan(P.by_id("PAN-02"), "8h")


class Edicion(unittest.TestCase):
    def test_guardar_y_borrar(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(P, "DATA", Path(tmp) / "panes.json"):
            nuevo = {"nombre": "Pan de prueba", "harinas": [{"nombre": "Harina", "pct": 70}, {"nombre": "Integral", "pct": 30}],
                     "agua_pct": 70, "sal_pct": 2, "levadura": {"tipo": "fresca", "pct": 1}, "prefermento": {"tipo": "poolish", "harina_pct": 20},
                     "pieza_g": 500, "piezas": 2, "alergenos": ["gluten", "inventado"]}
            r = P.update({"accion": "guardar", "pan": nuevo})
            self.assertEqual(r["pan"]["id"], "PAN-11")
            self.assertEqual(r["pan"]["alergenos"], ["gluten"])
            with self.assertRaises(ValueError):
                P.update({"accion": "guardar", "pan": {**nuevo, "harinas": [{"nombre": "Harina", "pct": 80}]}})
            with self.assertRaises(ValueError):
                P.update({"accion": "guardar", "pan": {**nuevo, "prefermento": {"tipo": "biga", "harina_pct": 90}}})
            P.update({"accion": "borrar", "id": "PAN-11"})
            self.assertIsNone(P.by_id("PAN-11"))


class Rutas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.Handler.token = "token-pan"
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, body, token="token-pan"):
        return json.loads(urlopen(Request(self.base + "/api/panaderia", data=json.dumps(body).encode(), method="POST", headers={
            "Content-Type": "application/json", "X-Bobmoulds-Token": token, "Origin": "http://127.0.0.1:8765"}), timeout=10).read())

    def test_pagina_api_y_vr(self):
        page = urlopen(self.base + "/panaderia", timeout=10).read().decode("utf-8")
        self.assertIn('content="token-pan"', page)
        self.assertIn("porcentaje panadero", page)
        data = json.loads(urlopen(self.base + "/api/panaderia", timeout=10).read())
        self.assertGreaterEqual(len(data["panes"]), 10)
        out = self.post({"accion": "calcular", "id": "PAN-03", "piezas": 4, "pieza_g": 300, "inicio": "07:30"})
        self.assertEqual(out["prefermento"]["tipo"], "biga")
        self.assertEqual(out["plan"][0]["inicio"], "07:30")
        with self.assertRaises(HTTPError) as ctx:
            self.post({"accion": "calcular", "id": "PAN-03"}, token="malo")
        self.assertEqual(ctx.exception.code, 403)
        raw = urlopen(self.base + "/api/vr/datos", timeout=10).read()
        vr = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        pan = next(p for p in vr["panes"] if p["id"] == "PAN-01")
        self.assertEqual([c["nombre"] for c in pan["componentes"]], ["Poolish", "Masa final"])
        self.assertEqual(pan["pan"]["horno"]["temp"], 250)
        js = urlopen(self.base + "/vr/app.js", timeout=10).read().decode("utf-8")
        for name in ("function breadSteps", "type: 'amasar'", "s.type === 'elegir'", "function buildShelf", "function pickIngredient",
                     "function buildDeck", "if (s.type === 'pesar' && !s.picked) return null;", "if (p.recipe.pan && key === 'oven') key = 'deck';"):
            self.assertIn(name, js)


class EscuelaYProfesor(unittest.TestCase):
    def test_curso_y_corpus(self):
        import escuela
        import profesor
        course = next(c for c in escuela.courses()["cursos"] if c["id"] == "panaderia")
        self.assertTrue(any(l["tipo"] == "obrador" and l["ref"] == "PAN-01" for l in course["lecciones"]))
        passages, _ = profesor.corpus()
        self.assertTrue(any(p["id"] == "pan:PAN-01" for p in passages))
        src = P.sources()
        ids = {f["id"] for f in src["fuentes"]}
        self.assertTrue({"rd-308-2019", "codex-152", "bccampus-ingredientes", "calvert-2021"} <= ids)
        self.assertTrue(all(d["fuente"] in ids for d in src["datos_verificados"]))
        sal = profesor.search("cuánta sal puede llevar el pan común", {"tipo": "texto", "titulo": "x"})[0]
        self.assertIn("boe.es", sal["url"])
        hits = profesor.search("temperatura del agua fricción", {"tipo": "texto", "titulo": "x"})
        self.assertIn("Temperatura de masa y fricción", [h["titulo"] for h in hits])


if __name__ == "__main__":
    unittest.main()
