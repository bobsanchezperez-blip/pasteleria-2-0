"""Formación · Mise en place: básico, edición, recetas, registro y rutas del servidor."""
import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "fichas"))
import mise_en_place as mp  # noqa: E402

RECETA = """Ingredientes
para el gazpacho
500 g de tomates
2 pimientos rojos
6 dientes de ajo
1 cs de perejil picado
Elaboración
Asa los tomates y el pimiento en el fogón hasta que la piel esté negra.
Tritura todo en una túrmix.
Pela y pica el ajo."""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = patch.object(mp, "STORE", Path(self.tmp.name) / "mise_en_place.json"); self.p.start()

    def tearDown(self):
        self.p.stop(); self.tmp.cleanup()


class Basico(Base):
    def test_tres_puestos_con_material_productos_y_tareas(self):
        d = mp.load()
        self.assertEqual(set(d["puestos"]), {"fria", "caliente", "postres"})
        for p in d["puestos"].values():
            for k in mp.TIPOS:
                self.assertGreater(len(p[k]), 3)
                self.assertEqual(len({x["id"] for x in p[k]}), len(p[k]))
            self.assertTrue(all(x["zona"] in mp.ZONAS for x in p["material"] + p["productos"]))

    def test_editar_y_limpiar(self):
        d = mp.save_station("fria", {"material": [{"nombre": "  Mandolina  ", "zona": "fria", "cantidad": "1"}, {"nombre": "", "zona": "fria"}, {"nombre": "Sopletes", "zona": "inventada"}],
                                     "tareas": [{"texto": "Picar cebollino", "tipo": "picar"}, {"texto": " "}]})
        mat = d["puestos"]["fria"]["material"]
        self.assertEqual([m["nombre"] for m in mat], ["Mandolina", "Sopletes"]); self.assertEqual(mat[1]["zona"], "estante")
        self.assertEqual(len(d["puestos"]["fria"]["tareas"]), 1)
        self.assertEqual(mp.load()["puestos"]["fria"]["material"][0]["nombre"], "Mandolina")   # queda guardado
        with self.assertRaises(ValueError):
            mp.save_station("barra", {})

    def test_volver_al_basico(self):
        mp.save_station("postres", {"material": []})
        self.assertEqual(mp.load()["puestos"]["postres"]["material"], [])
        self.assertGreater(len(mp.reset_station("postres")["puestos"]["postres"]["material"]), 3)


class Recetas(Base):
    def test_receta_genera_productos_tareas_y_material(self):
        d = mp.import_recipe({"puesto": "caliente", "origen": "texto", "texto": RECETA, "titulo": "Gazpacho"})
        nombres = [p["nombre"] for p in d["productos"]]
        self.assertEqual(nombres, ["Tomates", "Pimientos rojos", "Ajo", "Perejil picado"])   # «para el gazpacho» no es un producto
        self.assertEqual(d["productos"][0]["cantidad"], "500 g")
        tareas = [t["texto"] for t in d["tareas"]]
        self.assertIn("Picar perejil", tareas); self.assertIn("Pela y pica el ajo", tareas)
        mats = {m["nombre"]: m["zona"] for m in d["material"]}
        self.assertEqual(mats.get("Túrmix"), "fogones"); self.assertIn("Cuchillo y tabla de corte", mats)

    def test_anadir_y_quitar_receta(self):
        prop = mp.import_recipe({"puesto": "fria", "origen": "texto", "texto": RECETA})
        antes = len(mp.load()["puestos"]["fria"]["productos"])
        d = mp.add_recipe({"puesto": "fria", "titulo": "Gazpacho", **{k: prop[k] for k in mp.TIPOS}})
        rid = d["recetas"][0]["id"]
        self.assertEqual(len(d["puestos"]["fria"]["productos"]), antes + 4)
        self.assertTrue(all(x["receta"] == rid for x in d["puestos"]["fria"]["productos"][-4:]))
        d = mp.remove_recipe(rid)
        self.assertEqual(len(d["puestos"]["fria"]["productos"]), antes); self.assertEqual(d["recetas"], [])

    def test_ficha_propia_y_foto(self):
        d = mp.import_recipe({"puesto": "postres", "origen": "ficha", "id": "P20-01"})
        self.assertGreater(len(d["productos"]), 5); self.assertGreater(len(d["tareas"]), 3)

        class Done:
            returncode = 0
            stdout = json.dumps({"titulo": "Tarta", "ingredientes": ["200 g de harina", "100 g de mantequilla fundida"],
                                 "pasos": ["Tamiza la harina.", "Hornea a 180 °C durante 30 minutos."], "material": ["molde de 20 cm"]})
        import base64
        d = mp.import_recipe({"puesto": "postres", "origen": "archivo", "nombre": "foto.jpg", "datos": base64.b64encode(b"\xff\xd8 x").decode()}, runner=lambda c, t: Done())
        self.assertEqual(d["titulo"], "Tarta")
        self.assertIn("Fundir mantequilla", [t["texto"] for t in d["tareas"]])
        self.assertIn("Horno", [m["nombre"] for m in d["material"]]); self.assertIn("Molde de 20 cm", [m["nombre"] for m in d["material"]])


class Registro(Base):
    def test_registro(self):
        d = mp.load(); ids = [x["id"] for k in mp.TIPOS for x in d["puestos"]["fria"][k]]
        r = mp.register({"puesto": "fria", "persona": "Ana", "hechos": ids + ["inventado"], "errores": 2, "segundos": 300})["registro"]
        self.assertTrue(r["completo"]); self.assertEqual(r["hechos"], len(ids)); self.assertEqual(r["errores"], 2)
        r = mp.register({"puesto": "fria", "hechos": ids[:3]})["registro"]
        self.assertFalse(r["completo"]); self.assertEqual(r["persona"], "Sin nombre")
        self.assertEqual(len(mp.load()["registro"]), 2)


class MiCocina(Base):
    def setUp(self):
        super().setUp()
        self.f = patch.object(mp, "FOTOS", Path(self.tmp.name) / "fotos"); self.f.start()

    def tearDown(self):
        self.f.stop(); super().tearDown()

    def codex(self, data):
        class Done:
            returncode = 0
            stdout = json.dumps(data)
        seen = {}
        def run(cmd, prompt):
            seen["cmd"] = cmd; return Done()
        return run, seen

    def test_fotos_a_distribucion(self):
        import base64
        lectura = {"ancho_m": 7, "fondo_m": 5, "notas": "No se ve la pared de detrás.", "elementos": [
            {"tipo": "fogones", "nombre": "Cocina 6 fuegos", "pared": "frente", "orden": 1, "ancho_m": 1.6},
            {"tipo": "bajo", "nombre": "Bajo-mostrador", "pared": "frente", "orden": 0, "ancho_m": 1.4},
            {"tipo": "bajo", "nombre": "Bajo-mostrador 2", "pared": "izquierda", "orden": 0, "ancho_m": 1.4},
            {"tipo": "fregadero", "nombre": "Fregadero", "pared": "derecha", "orden": 0, "ancho_m": 1.2},
            {"tipo": "nave", "nombre": "inventado", "pared": "frente", "orden": 3, "ancho_m": 1}]}
        run, seen = self.codex(lectura)
        fotos = [{"nombre": "frente.jpg", "datos": base64.b64encode(b"\xff\xd8 frente").decode()}, {"nombre": "izq.png", "datos": base64.b64encode(b"\x89PNG izq").decode()}]
        r = mp.handle({"accion": "cocina_fotos", "fotos": fotos}, runner=run)
        self.assertEqual(sum(1 for c in seen["cmd"] if c.startswith("--image=")), 2)
        self.assertIn("read-only", seen["cmd"])
        els = r["cocina"]["elementos"]
        self.assertEqual([e["nombre"] for e in els], ["Cocina 6 fuegos", "Bajo-mostrador", "Bajo-mostrador 2", "Fregadero"])   # el tipo desconocido se descarta
        self.assertEqual([e["zona"] for e in els], ["fogones", "refri_fria", "refri_caliente", None])
        self.assertEqual(len(r["cocina"]["fotos"]), 2); self.assertTrue(all(mp.photo_path(f) for f in r["cocina"]["fotos"]))
        zonas = {e["zona"] for e in r["plano"]["elementos"] if e.get("zona")}
        self.assertEqual(zonas, set(mp.ZONAS))   # lo que no se ve se añade
        self.assertTrue(any(e.get("anadido") for e in r["plano"]["elementos"]))

    def test_plano_dentro_de_la_sala_y_mirando_al_centro(self):
        c = mp.clean_kitchen({"ancho": 6, "fondo": 5, "manual": True, "elementos": [
            {"tipo": "fogones", "pared": "frente", "orden": 0}, {"tipo": "horno", "pared": "derecha", "orden": 0},
            {"tipo": "camara", "pared": "detras", "orden": 0}, {"tipo": "mesa", "pared": "izquierda", "orden": 0}]})
        plano = mp.kitchen_plan(c)
        rot = {e["pared"]: e["rot"] for e in plano["elementos"] if not e.get("anadido")}
        self.assertEqual(rot, {"frente": 0, "derecha": -90, "detras": 180, "izquierda": 90})
        for e in plano["elementos"]:
            self.assertLessEqual(abs(e["x"]), 3.0 + 1e-6); self.assertLessEqual(abs(e["z"]), 2.5 + 1e-6)

    def test_guardar_y_volver_a_la_tipo(self):
        d = mp.handle({"accion": "cocina_guardar", "cocina": {"ancho": 50, "fondo": 1, "elementos": [{"tipo": "fogones", "nombre": "Fuegos", "pared": "frente", "orden": 0, "ancho": 9, "zona": "fogones"}]}})
        self.assertEqual((d["cocina"]["ancho"], d["cocina"]["fondo"]), (12, 3.5))      # medidas acotadas
        self.assertEqual(d["cocina"]["elementos"][0]["ancho"], 4.0)
        self.assertIn("plano", mp.view())
        d = mp.handle({"accion": "cocina_restablecer"})
        self.assertNotIn("cocina", d); self.assertNotIn("plano", d)
        self.assertIsNone(mp.photo_path("../secreto.jpg"))


class Servidor(Base):
    @classmethod
    def setUpClass(cls):
        import servidor_codex as app
        app.Handler.token = "t" * 43
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()

    def post(self, path, body, token="t" * 43):
        req = Request(self.base + path, data=json.dumps(body).encode(), method="POST",
                      headers={"Content-Type": "application/json", "Origin": "http://127.0.0.1:8765", "X-Bobmoulds-Token": token})
        return json.loads(urlopen(req, timeout=20).read())

    def test_pagina_pestana_y_datos(self):
        self.assertIn("Mise en <em>place</em>", urlopen(self.base + "/mise", timeout=20).read().decode())
        shell = urlopen(self.base + "/catalogo", timeout=20).read().decode()
        self.assertIn('id="tab-mise"', shell); self.assertIn("'/mise'", shell)
        d = json.loads(urlopen(self.base + "/api/mise", timeout=20).read()); self.assertIn("caliente", d["puestos"])
        self.assertIn(b"createMise", urlopen(self.base + "/vr/mise.js", timeout=20).read())

    def test_escrituras(self):
        d = self.post("/api/mise", {"accion": "guardar", "puesto": "fria", "listas": {"tareas": [{"texto": "Revisar cuchillos"}]}})
        self.assertEqual(d["puestos"]["fria"]["tareas"][0]["texto"], "Revisar cuchillos")
        r = self.post("/api/mise/registro", {"accion": "registrar", "puesto": "fria", "persona": "Luis", "hechos": []})
        self.assertFalse(r["registro"]["completo"])
        with self.assertRaises(HTTPError) as e:   # la ruta de las gafas sólo registra
            self.post("/api/mise/registro", {"accion": "guardar", "puesto": "fria", "listas": {}})
        self.assertEqual(e.exception.code, 400)
        with self.assertRaises(HTTPError) as e:
            self.post("/api/mise", {"accion": "guardar", "puesto": "fria", "listas": {}}, token="malo")
        self.assertEqual(e.exception.code, 403)


class PuertaVR(unittest.TestCase):
    def test_rutas_de_la_puerta(self):
        sys.path.insert(0, str(ROOT / "vr"))
        import servidor_red as red
        self.assertTrue(red.ALLOWED.match("/vr/mise.js")); self.assertTrue(red.ALLOWED.match("/api/mise"))
        self.assertIn("/api/mise/registro", red.MISE)


if __name__ == "__main__":
    unittest.main()
