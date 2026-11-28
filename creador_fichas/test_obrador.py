"""Pruebas del estado de ensayo, notas de lote y moldes vinculados."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import obrador
import servidor_codex as app

RECIPES = {"recetas": [{"id": "P20-07", "nombre": "Pera", "gramos_por_unidad": 44},
                       {"id": "P20-08", "nombre": "Cereza", "gramos_por_unidad": 200}]}


class ObradorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        (base / "moldes" / "P20_07").mkdir(parents=True)
        (base / "moldes" / "P20_07" / "original_master_40ml.stl").write_bytes(b"x")
        (base / "moldes" / "brócoli").mkdir()
        for name in ("patron_134ml.stl", "silicone_mold_293g.stl", "box_l.stl"):
            (base / "moldes" / "brócoli" / name).write_bytes(b"x")
        (base / "recetas.json").write_text(json.dumps(RECIPES), encoding="utf-8")
        self.patches = [patch.object(obrador, "MOLD_DIR", base / "moldes"),
                        patch.object(obrador, "RECETAS", base / "recetas.json"),
                        patch.object(obrador, "STATE", base / "estado.json")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.temp.cleanup()

    def test_lee_volumen_y_silicona_del_nombre_de_archivo(self):
        molds = {m["carpeta"]: m for m in obrador.scan_molds()}
        self.assertEqual(molds["P20_07"]["volumen_ml"], 40)
        self.assertIsNone(molds["P20_07"]["silicona_g"])
        self.assertEqual(molds["brócoli"]["silicona_g"], 293)
        self.assertEqual(molds["brócoli"]["coste_silicona"], round(293 * 42.65 / 2000, 2))
        self.assertEqual(molds["brócoli"]["archivos_stl"], 3)

    def test_vincula_por_nombre_y_avisa_si_no_encaja(self):
        view = obrador.view()["fichas"]
        self.assertEqual(view["P20-07"]["molde"]["carpeta"], "P20_07")
        self.assertEqual(view["P20-07"]["molde_modo"], "auto")
        self.assertEqual(view["P20-07"]["ajuste"]["nivel"], "ok")
        self.assertIsNone(view["P20-08"]["molde"])
        self.assertEqual(view["P20-08"]["estado"], "ensayo")

    def test_guarda_estado_nota_y_molde_manual(self):
        item = obrador.update({"id": "P20-08", "estado": "probada", "nota": "Peso real 198 g", "molde": "brócoli"})
        self.assertEqual(item["estado"], "probada")
        self.assertEqual(item["notas"][-1]["texto"], "Peso real 198 g")
        self.assertEqual(item["molde"]["carpeta"], "brócoli")
        self.assertEqual(item["molde_modo"], "manual")
        self.assertEqual(item["ajuste"]["nivel"], "revisar")
        item = obrador.update({"id": "P20-08", "molde": ""})
        self.assertIsNone(item["molde"])
        self.assertEqual(item["molde_modo"], "ninguno")
        item = obrador.update({"id": "P20-07", "molde": None})
        self.assertEqual(item["molde_modo"], "auto")

    def test_rechaza_datos_no_validos(self):
        for bad in ({"id": "P20-99", "estado": "probada"}, {"id": "P20-07", "estado": "vendida"},
                    {"id": "P20-07", "molde": "no-existe"}, {"id": "P20-07", "nota": "  "}, {"id": "../x"}):
            with self.assertRaises(ValueError):
                obrador.update(bad)

    def test_api_exige_token_y_guarda(self):
        app.Handler.token = "token-obrador"
        server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:" + str(server.server_port)
        origin = "http://" + app.HOST + ":" + str(app.PORT)
        try:
            data = json.loads(urlopen(base + "/api/obrador", timeout=5).read())
            self.assertIn("P20-07", data["fichas"])
            body = json.dumps({"id": "P20-07", "estado": "liberada"}).encode()
            with self.assertRaises(HTTPError) as denied:
                urlopen(Request(base + "/api/obrador/estado", data=body, method="POST",
                                headers={"Content-Type": "application/json", "Origin": origin}), timeout=5)
            self.assertEqual(denied.exception.code, 403)
            reply = json.loads(urlopen(Request(base + "/api/obrador/estado", data=body, method="POST", headers={
                "Content-Type": "application/json", "Origin": origin, "X-Bobmoulds-Token": "token-obrador"}), timeout=5).read())
            self.assertEqual(reply["ficha"]["estado"], "liberada")
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
