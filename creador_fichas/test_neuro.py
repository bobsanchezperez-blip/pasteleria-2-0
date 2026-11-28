"""Pruebas del simulador VR de neurogastronomía: datos, cálculo (JavaScript = Python), rutas y puertas."""
import gzip
import json
import random
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import neuro
import portal_compartido as portal
import servidor_codex as app

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "vr"))
import servidor_red as red  # noqa: E402

FICHAS = ROOT.parent / "fichas"
if str(FICHAS) not in sys.path:
    sys.path.insert(0, str(FICHAS))
import flavordb  # noqa: E402
import maridaje  # noqa: E402

RUNNER = """
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
const [core, dataFile, combosFile] = process.argv.slice(2);
const C = await import(pathToFileURL(core).href);
const P = C.prepare(JSON.parse(fs.readFileSync(dataFile, 'utf8')));
const combos = JSON.parse(fs.readFileSync(combosFile, 'utf8'));
process.stdout.write(JSON.stringify(combos.map((c) => {
  const r = C.combine(P, c);
  return { conjunto: r.conjunto, puentes: r.puentes_total || 0, parejas: r.parejas.map((p) => ({ v: p.veredicto, c: p.compartidas, n: p.nivel, t: p.veredicto_texto, clasico: !!p.clasico })) };
})));
"""


class Datos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = neuro.data()
        cls.items = cls.data["ingredientes"]

    def test_toda_la_enciclopedia_esta_en_la_despensa(self):
        flavor = flavordb.load_cache()
        self.assertGreaterEqual(len(self.items), len(flavor["entidades"]))
        self.assertEqual(len(self.data["moleculas"]), len(flavor["moleculas"]))
        self.assertEqual([i["i"] for i in self.items], list(range(len(self.items))))

    def test_referencias_validas_y_sin_inventar_moleculas(self):
        flavor = flavordb.load_cache()
        total = len(self.data["moleculas"])
        groups = {g["id"] for g in self.data["grupos"]}
        kb = maridaje.kb()
        for item in self.items:
            self.assertIn(item["c"], groups)
            self.assertTrue(all(0 <= m < total for m in item["m"]))
            if item["l"]:
                info = kb["by_id"][item["l"]]
                self.assertEqual((item["g"], item["f"], item["k"]), (info["gustos"], info["familias"], info["compuestos"]))
        names = {m["nombre"] for m in flavor["moleculas"].values()}
        self.assertTrue(all(m["n"] in names for m in self.data["moleculas"]))

    def test_los_ingredientes_de_pasteleria_estan_y_los_que_solo_tiene_la_base_propia_se_marcan(self):
        by_name = {i["n"]: i for i in self.items}
        for name in ("Fresa", "Chocolate negro", "Naranja", "Frambuesa", "Café", "Vainilla", "Almendra"):
            self.assertIn(name, by_name)
            self.assertTrue(by_name[name]["m"], name)
        for name in ("Yuzu", "Haba tonka"):
            self.assertIn(name, by_name)
            self.assertEqual(by_name[name]["m"], [], name)
            self.assertTrue(by_name[name]["k"], name)
        # Lavanda: FlavorDB2 la tiene como «Lavendar»; con el nombre en español se une a la base propia
        self.assertTrue(by_name["Lavanda"]["m"] and by_name["Lavanda"]["f"] and by_name["Lavanda"]["k"])

    def test_lleva_la_advertencia_del_food_pairing(self):
        self.assertIn("no garantiza", self.data["nota"])
        self.assertIn("flavordb2", self.data["fuente"])

    def test_cabe_en_un_envio_razonable(self):
        raw = json.dumps(self.data, ensure_ascii=False, separators=(",", ":")).encode()
        self.assertLess(len(gzip.compress(raw)), 150_000)


class CalculoJavaScript(unittest.TestCase):
    """neuro_core.js (lo que corre en las gafas) debe dar lo mismo que fichas/flavordb.py (lo que usa el catálogo)."""

    def test_mismas_parejas_y_veredictos_que_el_servidor(self):
        data = neuro.data()
        items = data["ingredientes"]
        pastry = [i for i in items if i["c"] == "pasteleria"]
        rnd = random.Random(7)
        combos = [[i["i"] for i in rnd.sample(pastry, rnd.choice([2, 2, 3, 4, 5]))] for _ in range(80)]
        # combinaciones clásicas, para que el camino «clásico» se compruebe seguro
        by_name = {i["n"]: i["i"] for i in items}
        combos += [[by_name["Chocolate negro"], by_name["Naranja"]], [by_name["Chocolate negro"], by_name["Frambuesa"], by_name["Café"]]]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "d.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            (tmp / "c.json").write_text(json.dumps(combos), encoding="utf-8")
            (tmp / "run.mjs").write_text(RUNNER, encoding="utf-8")
            run = subprocess.run(["node", str(tmp / "run.mjs"), str(ROOT / "vr" / "neuro_core.js"), str(tmp / "d.json"), str(tmp / "c.json")],
                                 capture_output=True, text=True, timeout=120)
            self.assertEqual(run.returncode, 0, run.stderr)
            js = json.loads(run.stdout)
        checked = classic = 0
        for combo, got in zip(combos, js):
            names = [items[i]["n"] for i in combo]
            py = flavordb.combine(names, maridaje)
            # el servidor puede resolver un nombre escrito a mano por aproximación; el simulador usa solo coincidencias exactas
            if any(f.get("aproximado") or (not f.get("encontrado") and items[i]["m"]) or (f.get("encontrado") and f["nombre"] != items[i]["en"])
                   for f, i in zip(py["ingredientes"], combo)):
                continue
            checked += 1
            self.assertEqual(len(py["parejas"]), len(got["parejas"]))
            for expected, actual in zip(py["parejas"], got["parejas"]):
                self.assertEqual((expected["veredicto"], expected["compartidas"], expected["nivel"]), (actual["v"], actual["c"], actual["n"]), names)
                self.assertEqual(expected["veredicto_texto"].split("(")[0], actual["t"].split("(")[0], names)
                classic += bool(expected.get("clasico"))
                self.assertEqual(bool(expected.get("clasico")), actual["clasico"], names)
            self.assertEqual(py.get("conjunto"), got["conjunto"], names)
            if py["puentes"]:
                sets = [set(flavordb.load_cache()["entidades"][f["id"]]["moleculas"]) for f in py["ingredientes"]]
                self.assertEqual(len(set.intersection(*sets)), got["puentes"], names)
        self.assertGreaterEqual(checked, 60)
        self.assertGreaterEqual(classic, 2)


class Rutas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.Handler.token = "token-neuro"
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_datos_y_codigo_se_sirven(self):
        raw = urlopen(self.base + "/api/vr/neuro", timeout=20).read()
        data = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        self.assertGreater(len(data["ingredientes"]), 600)
        for name in ("neuro.js", "neuro_core.js"):
            reply = urlopen(self.base + "/vr/" + name, timeout=5)
            self.assertTrue(reply.headers["Content-Type"].startswith("text/javascript"))
            self.assertIn("script-src 'self'", reply.headers["Content-Security-Policy"])
            self.assertGreater(len(reply.read()), 1000)
        with self.assertRaises(HTTPError):
            urlopen(self.base + "/vr/neuro.py", timeout=5)

    def test_la_pagina_vr_ofrece_el_modo_y_la_app_lo_conoce(self):
        page = urlopen(self.base + "/vr", timeout=5).read().decode("utf-8")
        self.assertIn('data-mode="neuro"', page)
        code = urlopen(self.base + "/vr/app.js", timeout=5).read().decode("utf-8")
        self.assertIn("import { createNeuro } from './neuro.js'", code)
        self.assertIn("['neuro', 'Neuro']", code)
        self.assertIn("onDrop", code)

    def test_puerta_vr_y_portal(self):
        for path in ("/api/vr/neuro", "/vr/neuro.js", "/vr/neuro_core.js"):
            self.assertTrue(red.ALLOWED.match(path), path)
            self.assertTrue(portal.can_read(path), path)
        self.assertFalse(red.ALLOWED.match("/api/vr/neuro2"))
        self.assertFalse(red.ALLOWED.match("/vr/neuro.py"))
        # por el túnel, el código es público y la enciclopedia exige estar en una sala (igual que /api/vr/datos)
        self.assertTrue(red.LIBRES_TUNEL.match("/vr/neuro.js") and red.LIBRES_TUNEL.match("/vr/neuro_core.js"))
        self.assertFalse(red.LIBRES_TUNEL.match("/api/vr/neuro"))
        self.assertNotIn("vr_neuro", "".join(portal.hidden_views()))


class Escena(unittest.TestCase):
    def test_javascript_sin_errores_de_sintaxis(self):
        for name in ("neuro.js", "neuro_core.js", "app.js"):
            run = subprocess.run(["node", "--check", str(ROOT / "vr" / name)], capture_output=True, text=True, timeout=60)
            self.assertEqual(run.returncode, 0, name + ": " + run.stderr)



class VentanasMovibles(unittest.TestCase):
    def test_las_ventanas_se_pueden_mover_y_recolocar(self):
        js = (Path(__file__).resolve().parent / "vr" / "neuro.js").read_text(encoding="utf-8")
        self.assertIn("grabbable: true, home: root, onDrop: (m) => dropPanel(m)", js)
        self.assertIn("'Recolocar ventanas'", js)
        self.assertIn("function placePanels()", js)
        app = (Path(__file__).resolve().parent / "vr" / "app.js").read_text(encoding="utf-8")
        self.assertIn("createNeuro({ THREE, camera,", app)


class NombresEnEspanol(unittest.TestCase):
    def test_flavordb_en_espanol_sin_cambiar_los_datos(self):
        import neuro
        d = neuro.build()
        items = d["ingredientes"]
        traducidos = [i for i in items if i["en"] and i["n"] != i["en"]]
        self.assertGreater(len(traducidos), 600)                      # casi todo FlavorDB2 en español
        self.assertTrue(all(i["en"] for i in traducidos))             # el nombre original se conserva
        self.assertEqual(len({i["n"].casefold() for i in items}), len(items))   # sin nombres repetidos
        nombres = {i["en"]: i["n"] for i in items if i["en"]}
        self.assertEqual(nombres.get("Avocado"), "Aguacate")
        self.assertEqual(nombres.get("Sweet Potato"), "Boniato")
        self.assertFalse(any("_det" in i for i in items))


class SalaProfesional(unittest.TestCase):
    def test_arbol_venn_rueda_y_notas_en_espanol(self):
        js = (Path(__file__).resolve().parent / "vr" / "neuro.js").read_text(encoding="utf-8")
        for marca in ("function drawArbol", "ÁRBOL DE MARIDAJE", "function socios(", "function venn(", "RUEDA DE AROMAS DEL CUENCO", "MOLÉCULAS QUE LOS UNEN", "const ARC_N"):
            self.assertIn(marca, js)
        import neuro
        palabras = {w for m in neuro.build()["moleculas"] for w in m["w"]}
        for ingles in ("odorless", "onion", "vegetable", "soap", "potato", "mushroom"):
            self.assertNotIn(ingles, palabras)


class AmpliacionFooDB(unittest.TestCase):
    def test_foodb_amplia_sin_tocar_flavordb2(self):
        crudo, ampliado = flavordb.load_cache(raw=True), flavordb.load_cache()
        extra = json.loads(flavordb.FOODB.read_text(encoding="utf-8"))
        self.assertIn("licencia", extra); self.assertIn("bloque genérico", extra["filtro"])
        self.assertEqual(len(ampliado["entidades"]) - len(crudo["entidades"]), len(extra["nuevos"]))
        self.assertTrue(all(k.startswith("foodb:") for k in extra["nuevos"]))
        self.assertFalse(any(k.startswith("foodb:") for k in crudo["entidades"]))          # la copia de FlavorDB2 sigue pura
        for ident, keys in extra["enriquecer"].items():
            self.assertIn(ident, crudo["entidades"])
            self.assertTrue(set(keys) <= set(ampliado["entidades"][ident]["moleculas"]))
            self.assertTrue(all(k in ampliado["moleculas"] for k in keys))
        self.assertTrue(all(m["perfil"] for m in extra["moleculas_nuevas"].values()))       # toda molécula nueva trae su olor
        import neuro
        nombres = {i["n"] for i in neuro.build()["ingredientes"]}
        for es in ("Sandía", "Piñón", "Pera asiática (nashi)", "Manzanilla romana"):
            self.assertIn(es, nombres)


if __name__ == "__main__":
    unittest.main()


class ChocolateYCaramelo(unittest.TestCase):
    """Regresión: al completarse en FlavorDB2 la entidad «Chocolate» (13 moléculas), el chocolate negro sigue siendo Cocoa
    y «Caramelo» de la base propia no desaparece aunque Toffee o Dulce de leche se asocien a él."""

    def test_chocolate_negro_es_cacao_y_caramelo_existe(self):
        import neuro
        items = {i["n"]: i for i in neuro.data()["ingredientes"] if i["c"] == "pasteleria"}
        self.assertEqual(items["Chocolate negro"]["en"], "Cocoa")
        self.assertGreater(len(items["Chocolate negro"]["m"]), 200)
        self.assertIn("Caramelo", items)
