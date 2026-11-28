"""Pruebas del Taller de moldes: lectura STL/OBJ/GLB, revisión técnica, escala y MoldBoxer."""
import base64
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import obrador
import taller as t

V = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
F = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]


def cube(s=20.0):
    return np.array([[V[i] for i in f] for f in F], dtype=np.float64) * s


def stl_bytes(tris):
    out = b"\0" * 80 + struct.pack("<I", len(tris))
    for tri in tris:
        out += struct.pack("<12fH", 0, 0, 0, *tri.ravel(), 0)
    return out


def glb_bytes(s=1.0):
    pos = (np.array(V, dtype=np.float32) * s)[:, [0, 2, 1]] * np.array([1, 1, -1], dtype=np.float32)  # Y arriba
    idx = np.array(F, dtype=np.uint16).ravel()
    binary = pos.tobytes() + idx.tobytes()
    binary += b"\0" * (-len(binary) % 4)
    gltf = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
            "buffers": [{"byteLength": len(binary)}],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": pos.nbytes}, {"buffer": 0, "byteOffset": pos.nbytes, "byteLength": idx.nbytes}],
            "accessors": [{"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3"},
                          {"bufferView": 1, "componentType": 5123, "count": len(idx), "type": "SCALAR"}]}
    js = json.dumps(gltf).encode()
    js += b" " * (-len(js) % 4)
    body = struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(binary), 0x004E4942) + binary
    return b"glTF" + struct.pack("<II", 2, 12 + len(body)) + body


class Temp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        (base / "moldboxer").mkdir()
        self.patches = [patch.object(t, "DATA", base / "taller.json"), patch.object(t, "WORK", base / "taller"),
                        patch.object(obrador, "MOLD_DIR", base / "moldboxer"), patch.object(t, "BLENDER", base / "blender.exe")]
        for p in self.patches:
            p.start()
        self.base = base

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()


class Mallas(Temp):
    def test_formatos(self):
        a = t.analyse(t.read_stl(stl_bytes(cube())))
        self.assertAlmostEqual(a["volumen"], 8000, places=2)
        self.assertTrue(a["cerrada"])
        self.assertEqual(a["caja"], [20, 20, 20])
        self.assertGreater(a["base_pct"], 95)
        self.assertLess(a["retencion_pct"], 1)
        obj = "\n".join("v %g %g %g" % v for v in V) + "\n" + "\n".join("f %d %d %d %d" % q for q in
              [(1, 4, 3, 2), (5, 6, 7, 8), (1, 2, 6, 5), (2, 3, 7, 6), (3, 4, 8, 7), (4, 1, 5, 8)])
        self.assertAlmostEqual(t.analyse(t.read_obj(obj.encode()))["volumen"], 1.0, places=6)
        g = t.read_glb(glb_bytes())
        self.assertEqual(len(g), 12)

    def test_malla_abierta_y_escala(self):
        open_box = cube()[2:]
        a = t.analyse(open_box)
        self.assertFalse(a["cerrada"])
        self.assertTrue(any(c["nivel"] == "mal" for c in t.checks(a)))
        self.assertAlmostEqual(t.scale_for(t.analyse(cube(1)), {"alto_mm": 50}), 50)
        self.assertAlmostEqual(t.scale_for(t.analyse(cube(10)), {"volumen_ml": 8}), 2.0)


class Expediente(Temp):
    def test_flujo_completo(self):
        r = t.save({"nombre": "Drago canario", "ficha": "P20-09", "objetivo": {"alto_mm": 45}})
        key = r["id"]
        self.assertEqual(key, "drago_canario")
        info = t.upload({"id": key, "nombre_archivo": "drago.glb", "datos": base64.b64encode(glb_bytes()).decode()})
        self.assertEqual(info["z_arriba"], "y")            # GLB de Tripo: Y arriba → Z
        self.assertAlmostEqual(info["caja"][2], 45, places=3)
        self.assertAlmostEqual(info["volumen_ml"], round(45 ** 3 / 1000, 1))
        self.assertTrue(t.master_path(key).name.startswith("master_drago_canario_"))
        self.assertTrue(t.preview_path(key).is_file())
        view = t.overview()["expedientes"][key]
        self.assertEqual(view["estado"], "revisado")
        info = t.review(key, escala=2.0)
        self.assertAlmostEqual(info["caja"][0], 2.0, places=3)
        calls = []
        with self.assertRaises(ValueError):
            t.open_moldboxer(key, popen=lambda *a, **k: calls.append(a), system="posix")
        t.BLENDER.write_bytes(b"x")
        out = t.open_moldboxer(key, popen=lambda *a, **k: calls.append(a), system="nt")
        self.assertIn("--python", calls[0][0])
        self.assertTrue(Path(out["exportar_en"]).is_dir())
        (Path(out["exportar_en"]) / "mold_box_part_01.stl").write_bytes(stl_bytes(cube()))
        self.assertEqual(t.overview()["expedientes"][key]["estado"], "moldboxer")
        with self.assertRaises(ValueError):
            t.upload({"id": key, "nombre_archivo": "x.exe", "datos": "AAAA"})
        with self.assertRaises(ValueError):
            t.save({"nombre": ""})

    def test_moldes_existentes_se_importan(self):
        folder = obrador.MOLD_DIR / "nublo_rana"
        folder.mkdir()
        (folder / "original_master_50ml.stl").write_bytes(stl_bytes(cube()))
        (folder / "mold_box_part_01.stl").write_bytes(stl_bytes(cube()))
        items = t.overview()["expedientes"]
        self.assertEqual(items["mbx_nublo_rana"]["estado"], "moldboxer")
        self.assertTrue(t.preview_path("mbx_nublo_rana").is_file())
        self.assertIsNone(t.preview_path("../x"))



class Rutas(Temp):
    def test_pagina_y_api(self):
        import threading
        from urllib.request import Request, urlopen
        from urllib.error import HTTPError
        import servidor_codex as app
        app.Handler.token = "token-taller"
        server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:" + str(server.server_port)
        try:
            with urlopen(base + "/taller", timeout=10) as r:
                page = r.read().decode("utf-8")
                self.assertIn("script-src 'self'", r.headers["Content-Security-Policy"])
            self.assertIn("/vr/three.module.js", page)
            self.assertIn('id="tab-taller"', urlopen(base + "/catalogo", timeout=10).read().decode("utf-8"))
            self.assertIn("expedientes", json.loads(urlopen(base + "/api/taller", timeout=10).read()))
            def post(body, token="token-taller"):
                return urlopen(Request(base + "/api/taller", data=json.dumps(body).encode(), method="POST",
                                       headers={"Content-Type": "application/json", "X-Bobmoulds-Token": token,
                                                "Origin": "http://127.0.0.1:8765"}), timeout=20)
            key = json.loads(post({"accion": "guardar", "nombre": "Prueba ruta", "objetivo": {"alto_mm": 30}}).read())["id"]
            info = json.loads(post({"accion": "subir", "id": key, "nombre_archivo": "p.stl",
                                    "datos": base64.b64encode(stl_bytes(cube())).decode()}).read())
            self.assertAlmostEqual(info["caja"][2], 30, places=2)
            self.assertEqual(urlopen(base + f"/taller/vista/{key}.stl", timeout=10).headers["Content-Type"], "model/stl")
            with self.assertRaises(HTTPError) as ctx:
                post({"accion": "guardar", "nombre": "x"}, token="malo")
            self.assertEqual(ctx.exception.code, 403)
            with self.assertRaises(HTTPError) as ctx:
                post({"accion": "inventada"})
            self.assertEqual(ctx.exception.code, 400)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
