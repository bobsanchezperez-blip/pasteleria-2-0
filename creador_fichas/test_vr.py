"""Pruebas de las rutas de la experiencia VR para Oculus Quest."""
import gzip
import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

import servidor_codex as app


class VRTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.Handler.token = "token-vr"
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_pagina_y_scripts_con_csp_propia(self):
        page = urlopen(self.base + "/vr", timeout=5)
        self.assertIn("script-src 'self'", page.headers["Content-Security-Policy"])
        html = page.read().decode("utf-8")
        self.assertIn('content="token-vr"', html)
        self.assertIn('src="/vr/app.js"', html)
        for name in ("app.js", "three.module.js"):
            reply = urlopen(self.base + "/vr/" + name, timeout=5)
            self.assertTrue(reply.headers["Content-Type"].startswith("text/javascript"))
            self.assertGreater(len(reply.read()), 1000)

    def test_datos_incluyen_todas_las_fichas(self):
        raw = urlopen(self.base + "/api/vr/datos", timeout=15).read()
        data = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        recipes = json.loads((app.CATALOG_ROOT / "recetas.json").read_text(encoding="utf-8"))["recetas"]
        self.assertEqual(len(data["fichas"]), len(recipes))
        self.assertIn("componentes", data["fichas"][0])
        for info in data["piezas"].values():
            self.assertTrue(info["url"].startswith("/vr/moldes/"))

    def test_maridaje_y_datos_vr(self):
        page = urlopen(self.base + "/maridaje", timeout=15).read().decode("utf-8")
        recipes = json.loads((app.CATALOG_ROOT / "recetas.json").read_text(encoding="utf-8"))["recetas"]
        self.assertEqual(page.count('class="sheet-card"'), len(recipes))
        self.assertNotIn("__DATA__", page)
        self.assertIn("Explorar un ingrediente", page)
        self.assertIn('id="tab-maridaje"', urlopen(self.base + "/catalogo", timeout=15).read().decode("utf-8"))
        self.assertIn("Aplica criterios de maridaje", app.pairing_hint("mango"))

    def test_combinar_y_flavordb(self):
        from unittest.mock import patch
        from urllib.parse import quote
        from urllib.request import Request
        reply = json.loads(urlopen(self.base + "/api/maridaje/combinar?i=" + quote("chocolate negro") + "&i=naranja", timeout=15).read())
        self.assertEqual(reply["parejas"][0]["veredicto"], "si")
        auto = json.loads(urlopen(self.base + "/api/maridaje/combinar?auto=1&i=" + quote("Azúcar") + "&i=" + quote("Puré de mango")
                                  + "&i=" + quote("Puré de maracuyá") + "&i=Gelatina", timeout=15).read())
        self.assertEqual([i["escrito"] for i in auto["ingredientes"]], ["Mango", "Maracuyá"])
        with self.assertRaises(HTTPError):
            urlopen(self.base + "/api/maridaje/combinar?i=fresa", timeout=5)
        self.assertIn("estado", json.loads(urlopen(self.base + "/api/flavordb/estado", timeout=5).read()))
        origin = "http://" + app.HOST + ":" + str(app.PORT)
        with self.assertRaises(HTTPError):
            urlopen(Request(self.base + "/api/flavordb/sincronizar", data=b"{}", method="POST",
                            headers={"Content-Type": "application/json", "Origin": origin}), timeout=5)
        flavordb = app.flavordb_module()
        with patch.object(flavordb, "start_sync", return_value={"estado": "descargando"}) as started:
            reply = json.loads(urlopen(Request(self.base + "/api/flavordb/sincronizar", data=b"{}", method="POST", headers={
                "Content-Type": "application/json", "Origin": origin, "X-Bobmoulds-Token": "token-vr"}), timeout=5).read())
        self.assertEqual(reply["estado"], "descargando")
        started.assert_called_once()
        page = urlopen(self.base + "/maridaje", timeout=15).read().decode("utf-8")
        self.assertIn('content="token-vr"', page)
        self.assertIn("Comprobación con FlavorDB2", page)

    def test_pestana_material(self):
        page = urlopen(self.base + "/material", timeout=15).read().decode("utf-8")
        self.assertIn("Glosario de", page)
        self.assertNotIn("__DATA__", page)
        self.assertIn("P20-01", page)
        self.assertIn('id="tab-material"', urlopen(self.base + "/catalogo", timeout=15).read().decode("utf-8"))

    def test_obrador_virtual(self):
        page = urlopen(self.base + "/vr", timeout=5).read().decode("utf-8")
        self.assertIn('data-mode="obrador"', page)
        script = urlopen(self.base + "/vr/app.js", timeout=5).read().decode("utf-8")
        for needle in ("function buildObrador", "function practiceSteps", "function evaluate", "selectend"):
            self.assertIn(needle, script)
        self.assertIn('id="tab-obrador"', urlopen(self.base + "/catalogo", timeout=15).read().decode("utf-8"))

    def test_no_sirve_rutas_fuera_de_vr(self):
        for path in ("/vr/moldes/../servidor_codex.py", "/vr/obrador.py", "/vr/moldes/X.stl"):
            with self.assertRaises(HTTPError):
                urlopen(self.base + path, timeout=5)



class ManosSinMandos(unittest.TestCase):
    def test_manos_pellizco_y_ventanas(self):
        from pathlib import Path
        here = Path(__file__).resolve().parent / "vr"
        app = (here / "app.js").read_text(encoding="utf-8")
        self.assertIn("'hand-tracking'", app)
        self.assertIn("renderer.xr.getHand(i)", app)
        self.assertIn("function updateHands()", app)
        self.assertIn("else if (target.userData.grabbable) { grab(p); p.selectGrab = !!p.grabbed; }", app)
        self.assertIn("Para mover una ventana, pellizca", (here / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
