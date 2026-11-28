"""Moldes · Disco de piedra con relieve: ruta, política de contenido, módulos y geometría estanca."""

import json
import shutil
import subprocess
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

import servidor_codex as app

ROOT = Path(__file__).resolve().parent


class Disco(unittest.TestCase):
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

    def get(self, ruta, gzip=False):
        with urlopen(Request(self.base + ruta, headers={"Accept-Encoding": "gzip"} if gzip else {}), timeout=20) as r:
            return r.status, r.headers, r.read()

    def test_pagina_con_token_y_csp_sin_red_externa(self):
        status, headers, body = self.get("/disco")
        self.assertEqual(status, 200)
        html = body.decode("utf-8")
        self.assertIn("Disco de piedra con relieve", html)
        self.assertIn('name="bobmoulds-token"', html)
        self.assertIn('src="/disco/app.js"', html)
        csp = headers["Content-Security-Policy"]
        self.assertIn("script-src 'self' 'unsafe-inline'", csp)
        self.assertNotIn("wasm-unsafe-eval", csp)
        self.assertIn("connect-src 'self';", csp)

    def test_modulos_servidos(self):
        for nombre in ("app.js", "geometria.js"):
            status, headers, body = self.get("/disco/" + nombre)
            self.assertEqual(status, 200)
            self.assertTrue(headers["Content-Type"].startswith("text/javascript"))
            self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
            self.assertGreater(len(body), 1000)
            # como lo pide el navegador (comprimido): debe llegar entero y descomprimir bien
            status, headers, body = self.get("/disco/" + nombre, gzip=True)
            self.assertEqual(status, 200)
            self.assertEqual(headers.get("Content-Encoding"), "gzip")
            import gzip as gz
            self.assertIn(b"export" if nombre == "geometria.js" else b"import", gz.decompress(body))

    def test_pestana_en_moldes(self):
        html = (ROOT / "CATALOGO_LOCAL.html").read_text(encoding="utf-8")
        self.assertIn('id="tab-disco" data-area="moldes"', html)
        self.assertIn('id="view-disco"', html)
        self.assertIn("load(discoV,'/disco')", html)
        self.assertIn('data-go="disco"', html)

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_geometria_estanca(self):
        guion = """
import * as G from './disco_relieve/geometria.js';
const w=200,h=150,rgba=new Uint8ClampedArray(w*h*4);
for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=4*(y*w+x),d=((x-100)/60)**2+((y-75)/40)**2<1;
 rgba[i]=d?80:210;rgba[i+1]=d?55:212;rgba[i+2]=d?40:215;rgba[i+3]=255;}
const m=G.mascara(rgba,w,h,{});let n=0;for(const v of m)n+=v;
const H=G.campoRelieve(rgba,w,h,m,{});
const out={};
for(const [d,base,rel,prop] of [[48,5,3,0.8],[30,3,1,0.5],[70,8,6,0.9]]){
 const malla=G.construyeDisco(H,w,h,m,{diametro:d,ovalo:0.96,base,relieve:rel,proporcion:prop,textura:1,radioBorde:0.8,paso:0.4});
 out[d]={estanca:G.esEstanca(malla),...G.medidas(malla),ancho:malla.info.ancho};
}
// forma del bombón: contorno de la foto (sin recorte) y silueta del motivo
const ms=G.mascara(rgba,w,h,{modo:'sin'}),Hs=G.campoRelieve(rgba,w,h,ms,{});
const f=G.construyeDisco(Hs,w,h,ms,{forma:'foto',diametro:40,esquina:2,base:5,relieve:2,proporcion:1,textura:1,radioBorde:0.8,paso:0.4});
const si=G.construyeDisco(H,w,h,m,{forma:'silueta',diametro:40,margen:2,base:5,relieve:2,textura:1,radioBorde:0.8,paso:0.4});
out.foto={estanca:G.esEstanca(f),...G.medidas(f),ancho_total:f.info.ancho_total,alto_total:f.info.alto_total};
out.silueta={estanca:G.esEstanca(si),...G.medidas(si),ancho_total:si.info.ancho_total,alto_total:si.info.alto_total};
console.log(JSON.stringify({n,out}));
"""
        r = subprocess.run(["node", "--input-type=module", "-e", guion], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        res = json.loads(r.stdout)
        self.assertAlmostEqual(res["n"], 3.1416 * 60 * 40, delta=300)
        for d, base, rel, prop in ((48, 5, 3, 0.8), (30, 3, 1, 0.5), (70, 8, 6, 0.9)):
            o = res["out"][str(d)]
            self.assertTrue(o["estanca"], d)
            self.assertGreater(o["volumen_mm3"], 0)
            self.assertGreater(o["altura_mm"], base + rel * 0.8)
            self.assertLess(o["altura_mm"], base + rel + 1.0)
            self.assertAlmostEqual(o["ancho"], d * prop, delta=0.5)
        foto, sil = res["out"]["foto"], res["out"]["silueta"]
        self.assertTrue(foto["estanca"]); self.assertTrue(sil["estanca"])
        self.assertAlmostEqual(foto["ancho_total"], 40, delta=0.5)        # el lado mayor mide lo pedido
        self.assertAlmostEqual(foto["alto_total"], 40 * 150 / 200, delta=0.5)  # y conserva la proporción de la foto
        self.assertAlmostEqual(sil["ancho_total"], 40, delta=0.6)
        self.assertAlmostEqual(sil["alto_total"], 36 * 80 / 120 + 4, delta=0.8)  # silueta 120×80 px + 2 mm de margen
        self.assertLess(sil["volumen_mm3"], foto["volumen_mm3"])


if __name__ == "__main__":
    unittest.main()
