"""Moldes · Bombón arquitectónico: rutas, política de contenido, archivos del motor 3D y geometría."""

import json
import re
import shutil
import subprocess
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import servidor_codex as app

ROOT = Path(__file__).resolve().parent


class Rutas(unittest.TestCase):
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
        req = Request(self.base + ruta, headers={"Accept-Encoding": "gzip"} if gzip else {})
        with urlopen(req, timeout=20) as r:
            return r.status, r.headers, r.read()

    def test_pagina_con_hoja_comun_y_permiso_para_webassembly(self):
        status, headers, body = self.get("/edificio")
        self.assertEqual(status, 200)
        html = body.decode("utf-8")
        self.assertEqual(html.count('<style id="estilo-comun">'), 1)
        self.assertIn("Bombón <em>arquitectónico</em>", html)
        csp = headers["Content-Security-Policy"]
        self.assertIn("script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'", csp)
        self.assertIn("default-src 'none'", csp)
        self.assertIn("connect-src 'self'", csp)
        # el navegador pide el contorno a OpenStreetMap y las fotos libres a Wikimedia; nada más
        conecta = re.search(r"connect-src ([^;]+)", csp).group(1).split()
        self.assertEqual(sorted(conecta), sorted(["'self'", "https://api.openstreetmap.org", "https://commons.wikimedia.org", "https://upload.wikimedia.org"]))

    def test_solo_esta_pagina_puede_ejecutar_webassembly(self):
        for ruta in ("/bombon", "/parametrico", "/catalogo", "/taller"):
            csp = self.get(ruta)[1]["Content-Security-Policy"]
            self.assertNotIn("wasm-unsafe-eval", csp, ruta)
            self.assertNotIn("openstreetmap", csp, ruta)

    def test_archivos_del_modulo_con_su_tipo(self):
        tipos = {"app.js": "text/javascript", "geometria.js": "text/javascript", "manifold.js": "text/javascript",
                 "OrbitControls.js": "text/javascript", "manifold.wasm": "application/wasm"}
        for nombre, tipo in tipos.items():
            status, headers, body = self.get("/edificio/" + nombre)
            self.assertEqual(status, 200, nombre)
            self.assertTrue(headers["Content-Type"].startswith(tipo), nombre)
            self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.get("/edificio/manifold.wasm")[2][:4], b"\0asm")
        self.assertEqual(self.get("/edificio/manifold.wasm", gzip=True)[1]["Content-Encoding"], "gzip")

    def test_no_sirve_otros_archivos(self):
        for ruta in ("/edificio/servidor_codex.py", "/edificio/../servidor_codex.py", "/edificio/x.js", "/edificio/APP.JS",
                     "/bombon_edificio/app.js", "/edificio/app.js/"):
            with self.assertRaises(HTTPError, msg=ruta) as e:
                self.get(ruta)
            self.assertIn(e.exception.code, (400, 404), ruta)

    def post(self, datos, token=True, origen=True):
        req = Request(self.base + "/api/edificio", data=json.dumps(datos).encode(), method="POST",
                      headers={"Content-Type": "application/json", **({"X-Bobmoulds-Token": "t" * 43} if token else {}),
                               **({"Origin": "http://127.0.0.1:8765"} if origen else {})})
        try:
            with urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read())
        except HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_analisis_automatico_exige_token_y_origen(self):
        self.assertEqual(self.post({"accion": "mapa"}, token=False)[0], 403)
        self.assertEqual(self.post({"accion": "mapa"}, origen=False)[0], 403)

    def test_analisis_automatico_valida_la_peticion(self):
        status, body = self.post({"accion": "borrar"})
        self.assertEqual(status, 400)
        status, body = self.post({"accion": "mapa", "lat": 999, "lon": 0})
        self.assertEqual(status, 400)
        self.assertIn("Coordenadas", body["error"])

    def test_el_modulo_usa_el_three_de_la_sala_vr(self):
        html = (ROOT / "BOMBON_EDIFICIO_LOCAL.html").read_text(encoding="utf-8")
        mapa = json.loads(re.search(r'<script type="importmap">(.*?)</script>', html, re.S).group(1))["imports"]
        self.assertEqual(mapa["three"], "/vr/three.module.js")
        for ruta in mapa.values():
            self.assertEqual(self.get(ruta)[0], 200, ruta)


class Catalogo(unittest.TestCase):
    def test_pestana_vista_y_acceso_desde_inicio(self):
        shell = (ROOT / "CATALOGO_LOCAL.html").read_text(encoding="utf-8")
        self.assertIn('id="tab-edificio" data-area="moldes"', shell)
        self.assertIn('id="view-edificio"', shell)
        self.assertIn('data-go="edificio"', shell)
        self.assertIn("load(edificioV,'/edificio')", shell)


@unittest.skipUnless(shutil.which("node"), "Node.js no está instalado: se omite la prueba de geometría")
class Geometria(unittest.TestCase):
    def test_hotel_puntagrande_es_un_solido_cerrado(self):
        script = (
            "const M=(await import('./bombon_edificio/manifold.js')).default;"
            "const g=await import('./bombon_edificio/geometria.js');"
            "const w=await M();w.setup();const m=g.construir(w,g.PRESET_PUNTAGRANDE);"
            "const r=g.resumen(m);console.log(JSON.stringify({tam:r.tam,vol:r.volumen,genus:r.genus,stl:g.stlBinario(g.malla(m)).byteLength}));"
        )
        out = subprocess.run(["node", "--input-type=module", "-e", script], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr)
        r = json.loads(out.stdout.strip().splitlines()[-1])
        self.assertEqual(r["genus"], 0)                    # sin agujeros pasantes
        self.assertAlmostEqual(r["vol"], 8.78, delta=0.15)  # cm³, igual que el modelo validado en Python
        self.assertAlmostEqual(r["tam"][0], 50.7, delta=1.0)
        self.assertGreater(r["stl"], 84)

    def test_fachada_desde_una_foto_es_un_solido_cerrado(self):
        # Solo se ve la fachada: su silueta es el contorno del bombón y la fachada su cara superior
        script = (
            "const M=(await import('./bombon_edificio/manifold.js')).default;"
            "const g=await import('./bombon_edificio/geometria.js');const w=await M();w.setup();"
            "const det={contorno:[[0.05,0.85],[0.95,0.85],[0.95,0.30],[0.62,0.32],[0.55,0.15],[0.25,0.13],[0.18,0.25],[0.05,0.24]],"
            "huecos:[{u:0.1,v:0.35,w:0.05,h:0.12,tipo:'ventana'},{u:0.45,v:0.6,w:0.06,h:0.25,tipo:'puerta'},{u:0.33,v:0.16,w:0.12,h:0.05,tipo:'cartel'}]};"
            "const f=g.fachadaDesdeFoto(det,1106,620,{alto_m:8.3});"
            "const m=g.construir(w,{modo:'fachada',escala:40/f.ancho,planta:f.planta,elementos:f.elementos,fachada:{grosor:7},rebajeHuecos:0.8,relieveElementos:0.5,base:{tipo:'ninguna'}});"
            "const r=g.resumen(m);console.log(JSON.stringify({tam:r.tam,genus:r.genus,alto:f.alto,tipos:f.elementos.map(e=>e.tipo)}));"
        )
        out = subprocess.run(["node", "--input-type=module", "-e", script], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr)
        r = json.loads(out.stdout.strip().splitlines()[-1])
        self.assertEqual(r["genus"], 0)
        self.assertAlmostEqual(r["tam"][0], 40, delta=0.2)          # lado mayor pedido
        self.assertAlmostEqual(r["tam"][2], 7.5, delta=0.1)         # grosor + relieve del cartel
        self.assertAlmostEqual(r["alto"], 8.3, delta=0.05)          # la silueta mide lo que mide la fachada
        self.assertEqual(r["tipos"], ["hueco", "hueco", "relieve"])  # el cartel sale en relieve

    def test_detalles_siempre_dan_un_solido_cerrado(self):
        # textura de piedra/ladrillo, marcos, volúmenes y perfil sacado de la silueta, en varias plantas (también muy agudas)
        script = (
            "const M=(await import('./bombon_edificio/manifold.js')).default;const g=await import('./bombon_edificio/geometria.js');"
            "const w=await M();w.setup();const fallos=[];"
            "const plantas=[null,[[0,0],[12,0],[12,4],[5,4],[5,9],[0,9]],[[0,0],[20,0],[2,6]],[[0,0],[0,6],[14,6],[14,0]]];"
            "for(const sem of [1,7])for(const pl of plantas)for(const tipo of ['piedra','ladrillo']){"
            "const Q=JSON.parse(JSON.stringify(g.PRESET_PUNTAGRANDE));if(pl){Q.planta=pl;Q.salientes=[];Q.elementos=[]}"
            "Q.textura={tipo,semilla:sem};Q.elementos.forEach(e=>{if(e.tipo==='hueco'&&e.alto>1)e.marco=0.12});"
            "const r=g.resumen(g.construir(w,Q));if(r.genus!==0)fallos.push([sem,tipo,JSON.stringify(pl)])}"
            "const det={material:'piedra',contorno:[[0.05,0.85],[0.95,0.85],[0.95,0.3],[0.6,0.32],[0.55,0.15],[0.25,0.13],[0.05,0.24]],"
            "huecos:[{u:0.1,v:0.35,w:0.05,h:0.12,tipo:'ventana',marco:true},{u:0.45,v:0.6,w:0.06,h:0.25,tipo:'puerta',marco:false}],"
            "detalles:[{tipo:'saliente',nivel:2,contorno:[[0.3,0.85],[0.5,0.85],[0.5,0.55],[0.3,0.55]]},{tipo:'zocalo',nivel:1,contorno:[[0.05,0.85],[0.95,0.85],[0.95,0.8],[0.05,0.8]]}]};"
            "const f=g.fachadaDesdeFoto(det,1106,620,{alto_m:8.3});"
            "const rf=g.resumen(g.construir(w,{modo:'fachada',escala:40/f.ancho,planta:f.planta,elementos:f.elementos,planos:f.planos,textura:f.textura,fachada:{grosor:7},rebajeHuecos:0.8,relieveElementos:0.5,base:{tipo:'ninguna'}}));"
            "const perfil=g.perfilDesdeSilueta(det,1106,620,[-10,0],[10,0]);"
            "console.log(JSON.stringify({fallos,fachada:rf.genus,planos:f.planos.length,textura:f.textura&&f.textura.tipo,alto:Math.max(...perfil.map(p=>p.h)),bajo:Math.min(...perfil.map(p=>p.h))}));"
        )
        out = subprocess.run(["node", "--input-type=module", "-e", script], cwd=ROOT, capture_output=True, text=True, timeout=300)
        self.assertEqual(out.returncode, 0, out.stderr)
        r = json.loads(out.stdout.strip().splitlines()[-1])
        self.assertEqual(r["fallos"], [])
        self.assertEqual(r["fachada"], 0)
        self.assertEqual((r["planos"], r["textura"]), (2, "piedra"))
        self.assertGreater(r["alto"], r["bajo"] + 1)      # el perfil recoge el tramo alto de la silueta


if __name__ == "__main__":
    unittest.main()
