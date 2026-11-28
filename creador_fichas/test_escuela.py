"""Pruebas de la Escuela: cursos con lecciones y consultoría con presupuesto."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import escuela as s
import servidor_codex as app

MOLDS = {"moldes": {"M1": {"coste_molde": 10.0, "packaging": 1.5, "pvp_sin_igic": 28.75, "precio_venta": None}},
         "parametros_molde": {"margen_molde": 60, "fallos_pct": 10, "silicona_eur_kg": 21.33, "colada_min": 30,
                              "packaging_molde": 1.5, "diseno_min": 90, "postprocesado_min": 30},
         "maquinas": [{"potencia_w": 150, "precio_eur": 650, "vida_horas": 5000, "mantenimiento_eur_h": 0.05}],
         "filamentos": {"pla": {"precio_kg": 20}}}
GENERAL = {"coste_hora": 15, "kwh": 0.22, "igic": 7}


class Temp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = patch.object(s, "DATA", Path(self.tmp.name, "escuela.json"))
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()


class Cursos(Temp):
    def test_cursos_de_partida_completos(self):
        data = s.courses()
        self.assertGreaterEqual(len(data["cursos"]), 4)
        for course in data["cursos"]:
            self.assertTrue(course["lecciones"])
            for lesson in course["lecciones"]:
                self.assertNotIn("aviso", lesson, (course["id"], lesson))
        tecnica = next(l for c in data["cursos"] for l in c["lecciones"] if l["tipo"] == "tecnica")
        self.assertTrue(tecnica["definicion"])
        material = next(l for c in data["cursos"] for l in c["lecciones"] if l["tipo"] == "material")
        self.assertTrue(material["material"])

    def test_crear_editar_y_borrar_curso(self):
        recipe = s.courses()["referencias"]["fichas"][0]["id"]
        result = s.save_course({"titulo": "Curso de prueba", "nivel": "Avanzado", "horas": 3,
                                "lecciones": [{"tipo": "tecnica", "ref": "Mousse"}, {"tipo": "obrador", "ref": recipe},
                                              {"tipo": "texto", "titulo": "Intro", "contenido": "Hola", "puntos": ["a", ""]}]})
        course = next(c for c in s.courses()["cursos"] if c["id"] == result["id"])
        self.assertEqual(len(course["lecciones"]), 3)
        self.assertEqual(course["lecciones"][2]["puntos"], ["a"])
        s.save_course({"id": result["id"], "titulo": "Curso renombrado", "lecciones": []})
        self.assertEqual(next(c for c in s.courses()["cursos"] if c["id"] == result["id"])["titulo"], "Curso renombrado")
        s.save_course({"borrar": result["id"]})
        self.assertFalse(any(c["id"] == result["id"] for c in s.courses()["cursos"]))
        for bad in ({"titulo": ""}, {"titulo": "x", "lecciones": [{"tipo": "tecnica", "ref": "No existe"}]},
                    {"titulo": "x", "lecciones": [{"tipo": "raro"}]}, {"titulo": "x", "lecciones": [{"tipo": "texto"}]}):
            with self.assertRaises(ValueError):
                s.save_course(bad)


class Consultoria(Temp):
    def test_presupuesto(self):
        project = {"moldes_existentes": [{"carpeta": "M1", "unidades": 2}], "moldes_nuevos": [{"nombre": "Drago", "unidades": 3}],
                   "horas_consultoria": 4, "talleres": [{"titulo": "Taller", "horas": 4, "alumnos": 8}], "desplazamiento_km": 50}
        rates = dict(s.DEFAULT_RATES)
        q = s.quote(project, rates, MOLDS, GENERAL)
        concepts = [l["concepto"] for l in q["lineas"]]
        self.assertEqual(len(q["lineas"]), 7)
        self.assertIn("Consultoría y asesoría", concepts)
        self.assertEqual(q["lineas"][0]["importe"], 57.5)  # 2 × 28,75
        self.assertAlmostEqual(q["subtotal"], sum(l["importe"] for l in q["lineas"]), places=2)
        self.assertAlmostEqual(q["total"], round(q["subtotal"] * 1.07, 2), places=1)
        self.assertGreater(q["margen_pct"], 0)

    def test_guardar_proyecto(self):
        r = s.save_project({"proyecto": {"cliente": "Hotel", "horas_consultoria": 2, "entregables": [{"texto": "Planos"}, {"texto": " "}]}})
        data = s.consulting(MOLDS, GENERAL)
        project = data["proyectos"][0]
        self.assertEqual(project["id"], r["id"])
        self.assertEqual(len(project["entregables"]), 1)
        self.assertEqual(project["presupuesto"]["subtotal"], 2 * s.DEFAULT_RATES["tarifa_hora"])
        s.save_project({"tarifas": {"tarifa_hora": 50}})
        self.assertEqual(s.consulting(MOLDS, GENERAL)["proyectos"][0]["presupuesto"]["subtotal"], 100)
        with self.assertRaises(ValueError):
            s.save_project({"proyecto": {"cliente": ""}})
        s.save_project({"borrar": r["id"]})
        self.assertEqual(s.consulting(MOLDS, GENERAL)["proyectos"], [])


class Rutas(Temp):
    @classmethod
    def setUpClass(cls):
        app.Handler.token = "token-escuela"
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_rutas(self):
        import gzip
        page = urlopen(self.base + "/escuela", timeout=10).read().decode("utf-8")
        self.assertIn('content="token-escuela"', page)
        raw = urlopen(self.base + "/api/escuela", timeout=10).read()
        self.assertIn("cursos", json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw))
        with self.assertRaises(HTTPError) as ctx:
            urlopen(self.base + "/api/consultoria", timeout=10)
        self.assertEqual(ctx.exception.code, 403)
        self.assertIn('id="tab-escuela"', urlopen(self.base + "/catalogo", timeout=10).read().decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
