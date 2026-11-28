"""Móvil, rendimiento y accesibilidad (Bloque 4): una prueba por regla."""
import gzip
import json
import re
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

import servidor_codex as app

ROOT = Path(__file__).parent
FICHAS = ROOT.parent / "fichas"
sys.path.insert(0, str(FICHAS))
RUTAS = ("/catalogo", "/fichas", "/indice", "/glosario", "/maridaje", "/material", "/escandallo", "/escuela",
         "/etiquetas", "/taller", "/panaderia", "/macarons", "/parametrico", "/")


class Servidor(unittest.TestCase):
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

    def pedir(self, ruta, comprimido=False):
        headers = {"Accept-Encoding": "gzip"} if comprimido else {}
        return urlopen(Request(self.base + ruta, headers=headers), timeout=20)

    def pagina(self, ruta):
        return self.pedir(ruta).read().decode("utf-8")

    # --- Peso
    def test_las_paginas_viajan_comprimidas_si_el_navegador_lo_admite(self):
        for ruta in RUTAS:
            plano = self.pedir(ruta)
            self.assertIsNone(plano.headers["Content-Encoding"], ruta)
            cuerpo = plano.read()
            respuesta = self.pedir(ruta, comprimido=True)
            self.assertEqual(respuesta.headers["Content-Encoding"], "gzip", ruta)
            self.assertEqual(respuesta.headers["Vary"], "Accept-Encoding", ruta)
            crudo = respuesta.read()
            self.assertEqual(len(crudo), int(respuesta.headers["Content-Length"]), ruta)
            self.assertEqual(gzip.decompress(crudo), cuerpo, ruta)
            self.assertLess(len(crudo), len(cuerpo) * 0.6, ruta)

    def test_three_js_viaja_comprimido(self):
        plano = self.pedir("/vr/three.module.js").read()
        respuesta = self.pedir("/vr/three.module.js", comprimido=True)
        self.assertEqual(respuesta.headers["Content-Encoding"], "gzip")
        crudo = respuesta.read()
        self.assertEqual(gzip.decompress(crudo), plano)
        self.assertLess(len(crudo), 400_000)
        self.assertEqual(self.pedir("/vr/three.module.js", comprimido=True).read(), crudo)  # segunda vez: de la caché

    def test_ninguna_pagina_comprimida_pasa_de_150_kb(self):
        for ruta in RUTAS:
            self.assertLess(len(self.pedir(ruta, comprimido=True).read()), 150_000, ruta)

    def test_las_fotos_se_guardan_en_el_navegador(self):
        foto = sorted((FICHAS / "imagenes").iterdir())[0].name
        for ruta, esperado in (("/imagenes/" + foto, "max-age=31536000, immutable"), ("/cartel_referencia.jpeg", "no-store")):
            respuesta = self.pedir(ruta)
            respuesta.read()
            self.assertEqual(respuesta.headers["Cache-Control"], esperado, ruta)
        self.assertEqual(self.pedir("/catalogo").headers["Cache-Control"], "no-store")

    def test_la_portada_no_carga_las_fichas_ni_sus_fotos(self):
        portada = self.pagina("/catalogo")
        self.assertNotIn('src="/fichas"', portada)
        self.assertNotIn("<img", portada)
        self.assertIn("if(which==='catalogo' && !catalog.getAttribute('src'))load(catalog,'/fichas')", portada)

    def test_las_fotos_de_las_fichas_se_cargan_al_mostrarse(self):
        fotos = re.findall(r"<img[^>]*>", self.pagina("/fichas"))
        self.assertGreater(len(fotos), 10)
        for foto in fotos:
            self.assertIn('loading="lazy"', foto)

    # --- Accesibilidad
    def test_ninguna_foto_tiene_un_nombre_de_archivo_como_texto_alternativo(self):
        for ruta in ("/fichas", "/indice"):
            for foto in re.findall(r"<img[^>]*>", self.pagina(ruta)):
                alt = re.search(r'alt="([^"]*)"', foto)
                self.assertIsNotNone(alt, foto[:80])
                self.assertTrue(alt.group(1).strip(), foto[:80])
                self.assertNotRegex(alt.group(1), r"(?i)\.(png|jpe?g|webp)$")

    def test_aria_selected_solo_en_pestanas(self):
        for ruta in RUTAS:
            for etiqueta in re.findall(r"<[a-z]+[^>]*aria-selected=[^>]*>", self.pagina(ruta).split("<script")[0]):
                self.assertIn('role="tab"', etiqueta, ruta + " " + etiqueta[:90])

    def test_las_zonas_con_desplazamiento_se_alcanzan_con_el_teclado(self):
        for ruta in ("/material", "/escandallo", "/etiquetas", "/escuela", "/panaderia"):
            for etiqueta in re.findall(r'<div class="(?:tablewrap|table-wrap|stage)"[^>]*>', self.pagina(ruta)):
                self.assertIn('tabindex="0"', etiqueta, ruta)
                self.assertIn("aria-label=", etiqueta, ruta)

    def test_el_texto_de_cada_capa_se_lee_sobre_su_color(self):
        import build

        def luminancia(hexa):
            partes = [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in partes]
            return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

        capas = re.findall(r'<div class="layer" style="--layer:#([0-9a-fA-F]{6})(?:;color:#([0-9a-f]{3}))?">', self.pagina("/fichas"))
        self.assertGreater(len(capas), 50)
        for fondo, tinta in capas:
            texto = {"": "241b14", "fff": "ffffff", "000": "000000"}[tinta]
            a, b = sorted((luminancia(fondo), luminancia(texto)), reverse=True)
            self.assertGreaterEqual((a + 0.05) / (b + 0.05), 4.5, fondo)
            self.assertEqual(build.layer_ink("#" + fondo), ";color:#" + tinta if tinta else "")

    # --- Móvil
    def test_el_catalogo_tiene_menu_plegable_en_movil(self):
        portada = self.pagina("/catalogo")
        self.assertIn('id="menu-btn" aria-expanded="false"', portada)
        self.assertIn(".tabs:not(.menu-open) .areas", portada)
        self.assertIn("function closeMenu()", portada)

    def test_lo_que_se_pulsa_mide_44_px_en_pantallas_tactiles(self):
        comun = (ROOT / "ESTILO_COMUN.css").read_text(encoding="utf-8")
        self.assertRegex(comun, r"@media\(pointer:coarse\)\{[^@]*button[^@]*min-height:44px")
        self.assertIn("min-height:44px", (ROOT / "i18n" / "i18n.js").read_text(encoding="utf-8"))
        for ruta in ("/catalogo", "/fichas", "/glosario", "/indice", "/maridaje", "/material"):
            self.assertIn("@media(pointer:coarse)", self.pagina(ruta), ruta)

    def test_el_glosario_pliega_las_fichas_relacionadas_sin_perder_ninguna(self):
        pagina = self.pagina("/glosario")
        terminos = json.loads((ROOT / "glosario.json").read_text(encoding="utf-8"))["terminos"]
        recetas = {str(r["id"]) for r in json.loads((FICHAS / "recetas.json").read_text(encoding="utf-8"))["recetas"]}
        enlaces = sum(1 for t in terminos for ficha in t.get("fichas", []) if ficha in recetas)
        self.assertEqual(pagina.count('class="sheet-link"'), enlaces)
        self.assertEqual(pagina.count('<article class="term"'), len(terminos))
        self.assertEqual(pagina.count('<details class="method">'), len(terminos))
        for bloque in re.findall(r'<details class="related-fold"><summary>En el catálogo · (\d+) fichas</summary><div class="related">(.*?)</div>', pagina):
            self.assertEqual(int(bloque[0]), bloque[1].count('class="sheet-link"'))
            self.assertGreater(int(bloque[0]), 3)


class Recetario(unittest.TestCase):
    def test_build_y_recetario_llevan_los_mismos_cambios(self):
        # FICHAS_PRODUCCION.html se parcheó a mano; build.py debe generar lo mismo la próxima vez.
        for archivo in ("FICHAS_PRODUCCION.html", "build.py"):
            texto = (FICHAS / archivo).read_text(encoding="utf-8")
            for marca in ('loading="lazy" decoding="async"', "@media(pointer:coarse){.toolbar button", "addEventListener('beforeprint'"):
                self.assertIn(marca, texto, archivo + ": " + marca)


if __name__ == "__main__":
    unittest.main()
