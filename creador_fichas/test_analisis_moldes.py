"""Moldes · Análisis de moldes: ruta, política de contenido, pestaña y cálculos (silicona y termoformado)."""

import json
import shutil
import struct
import subprocess
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

import servidor_codex as app

ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "ANALISIS_MOLDES_LOCAL.html"


def calc_module() -> str:
    """El bloque de funciones puras de la página, entre los marcadores >>> CALC y <<< CALC."""
    html = PAGE.read_text(encoding="utf-8")
    return html.split("// >>> CALC", 1)[1].split("\n", 1)[1].split("// <<< CALC", 1)[0]


def cube_stl(size: float) -> bytes:
    """Cubo cerrado en STL binario, apoyado en z = 0."""
    s = size
    v = [(0, 0, 0), (s, 0, 0), (s, s, 0), (0, s, 0), (0, 0, s), (s, 0, s), (s, s, s), (0, s, s)]
    faces = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
             (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    out = bytearray(b"\0" * 80) + struct.pack("<I", len(faces))
    for f in faces:
        out += struct.pack("<3f", 0, 0, 0)
        for i in f:
            out += struct.pack("<3f", *v[i])
        out += b"\0\0"
    return bytes(out)


class Pagina(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.Handler.token = "t" * 43
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, ruta):
        with urlopen(Request(self.base + ruta), timeout=20) as r:
            return r.status, r.headers, r.read()

    def test_pagina_servida_con_csp_local(self):
        status, headers, body = self.get("/analisis")
        self.assertEqual(status, 200)
        html = body.decode("utf-8")
        self.assertIn("Análisis de moldes", html)
        self.assertIn("import * as THREE from '/vr/three.module.js'", html)
        csp = headers["Content-Security-Policy"]
        self.assertIn("script-src 'self' 'unsafe-inline'", csp)
        self.assertNotIn("wasm-unsafe-eval", csp)
        self.assertIn("connect-src 'self';", csp)
        propia = PAGE.read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")
        self.assertNotIn("http://", propia)  # sin recursos externos
        self.assertNotIn("https://", propia)

    def test_pestana_en_el_area_moldes(self):
        html = (ROOT / "CATALOGO_LOCAL.html").read_text(encoding="utf-8")
        self.assertIn('id="tab-analisis" data-area="moldes"', html)
        self.assertIn('id="view-analisis"', html)
        self.assertIn("load(analisisV,'/analisis')", html)
        self.assertIn('data-go="analisis"', html)


@unittest.skipUnless(shutil.which("node"), "sin node")
class Calculos(unittest.TestCase):
    def run_js(self, code: str) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "calc.mjs").write_text(calc_module(), encoding="utf-8")
            (Path(tmp) / "cubo.stl").write_bytes(cube_stl(10))
            (Path(tmp) / "t.mjs").write_text("import fs from 'fs';import * as C from './calc.mjs';\n" + code, encoding="utf-8")
            out = subprocess.run(["node", "t.mjs"], cwd=tmp, capture_output=True, text=True, timeout=60)
            self.assertEqual(out.returncode, 0, out.stderr)
            return json.loads(out.stdout)

    def test_cubo_cerrado_de_1_ml(self):
        r = self.run_js("const b=fs.readFileSync('cubo.stl');const s=C.parseSTL(b.buffer.slice(b.byteOffset,b.byteOffset+b.length));"
                        "const r=await C.analyze(s.pos,s.n);console.log(JSON.stringify(r));")
        self.assertAlmostEqual(r["volume"], 1.0, places=4)
        self.assertEqual(r["topo"]["open"], 0)
        self.assertEqual(r["topo"]["euler"], 2)
        self.assertEqual(r["topo"]["bodies"], 1)
        self.assertAlmostEqual(r["basePct"], 100, places=3)

    def test_silicona_del_molde_de_tres_canas(self):
        # Lo que daba MoldBoxer: 251 cm³ a 1,12 g/ml = 281 g; con un 10 % extra, unos 155 g de A y de B.
        r = self.run_js("console.log(JSON.stringify(C.silicone({vol:251,dens:1.12,extra:10,mode:'peso',a:1,b:1,cvol:65,cn:3,cdens:1})))")
        self.assertAlmostEqual(r["net"], 281.12, places=2)
        self.assertAlmostEqual(r["A"], 154.6, places=1)
        self.assertAlmostEqual(r["B"], 154.6, places=1)
        self.assertEqual(r["casting"]["ml"], 195)

    def test_canas_de_120_por_lamina(self):
        # Vaquform DT2 (280 × 200), margen 10: a 12 mm caben 2 × 5; con separación = altura (18,6 mm), 2 × 4.
        r = self.run_js("const p={l:120,w:23.7,h:23.3,keep:80,margin:10,need:40,X:280,Y:200,print:250};"
                        "console.log(JSON.stringify([C.layout({...p,gapMode:'manual',gap:12}).best.count,C.layout({...p,gapMode:'auto',gap:0}).best.count,C.layout({...p,gapMode:'auto',gap:0}).sheets]))")
        self.assertEqual(r, [10, 8, 5])

    def test_vista_previa_de_la_plancha(self):
        # Pieza aproximada de 120 × 23,7 × 23,3 al 80 %: la cavidad más honda es base (3) + 80 % de 23,3 = 21,6 mm
        r = self.run_js("const p={l:120,w:23.7,h:23.3,keep:80,margin:10,gapMode:'auto',gap:0,need:40,X:280,Y:200,print:250};"
                        "const L=C.layout(p),pc=C.pieceSynthetic(p.l,p.w,p.h,p.keep,0.5),m=C.sheetModel(L,p,pc,{base:3,thick:2,sheetX:330,sheetY:250});"
                        "console.log(JSON.stringify({nx:m.nx,ny:m.ny,depth:m.depth,cav:m.cavMl}))")
        self.assertEqual((r["nx"], r["ny"]), (661, 501))
        self.assertAlmostEqual(r["depth"], 3 + 0.8 * 23.3, delta=0.1)
        self.assertGreater(r["cav"], 30)
        self.assertLess(r["cav"], 50)


if __name__ == "__main__":
    unittest.main()
