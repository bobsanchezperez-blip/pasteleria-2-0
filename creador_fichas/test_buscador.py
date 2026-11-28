import json
import re
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

import buscador
import servidor_codex as app

ROOT = Path(__file__).parent


class Indice(unittest.TestCase):
    def setUp(self):
        self.datos = buscador.indice()

    def test_incluye_todas_las_fichas_y_terminos_sin_inventar(self):
        recetas = json.loads(buscador.RECETAS.read_text(encoding="utf-8"))["recetas"]
        terminos = json.loads(buscador.GLOSARIO.read_text(encoding="utf-8"))["terminos"]
        self.assertEqual([f["id"] for f in self.datos["fichas"]], [str(r["id"]) for r in recetas])
        self.assertEqual([f["titulo"] for f in self.datos["fichas"]], [str(r["nombre"]) for r in recetas])
        self.assertEqual([t["titulo"] for t in self.datos["glosario"]], [str(t["termino"]) for t in terminos])
        self.assertTrue(self.datos["cursos"])

    def test_no_expone_formulas_ni_rutas(self):
        self.assertFalse(str(ROOT) in json.dumps(self.datos, ensure_ascii=False))
        for grupo in self.datos.values():
            for entrada in grupo:
                self.assertLessEqual(set(entrada), {"id", "titulo", "detalle", "texto"})
                self.assertLessEqual(len(entrada["texto"]), buscador.MAX_TEXTO)

    def test_busca_sin_tildes_ni_mayusculas_y_por_codigo(self):
        primera = self.datos["fichas"][0]
        self.assertIn(primera, buscador.buscar(self.datos, primera["id"].lower())["fichas"])
        self.assertIn(primera, buscador.buscar(self.datos, buscador.normalizar(primera["titulo"]).upper())["fichas"])
        self.assertTrue(buscador.buscar(self.datos, "bizcocho")["glosario"])
        vacio = buscador.buscar(self.datos, "zzzz-no-existe")
        self.assertEqual([len(v) for v in vacio.values()], [0, 0, 0])
        self.assertEqual(buscador.buscar(self.datos, "   ")["fichas"], [])

    def test_limite_por_grupo(self):
        self.assertLessEqual(len(buscador.buscar(self.datos, "a", limite=3)["glosario"]), 3)


class Web(unittest.TestCase):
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

    def test_api_buscar(self):
        datos = json.loads(urlopen(self.base + "/api/buscar", timeout=10).read())
        self.assertEqual(sorted(datos), ["cursos", "fichas", "glosario"])
        self.assertEqual(datos, buscador.indice())

    def test_catalogo_tiene_buscador_y_rutas_propias(self):
        page = urlopen(self.base + "/catalogo", timeout=15).read().decode("utf-8")
        self.assertIn('id="gsearch"', page)
        self.assertIn('role="combobox"', page)
        self.assertIn("/api/buscar", page)
        self.assertIn("window.addEventListener('popstate',route)", page)
        self.assertIn("history.pushState", page)
        self.assertIn('class="skip"', page)
        # Las vistas se cargan sin añadir entradas al historial: sólo load() asigna .src
        script = page[page.index("function load(frame,url)"):]
        self.assertEqual(len(re.findall(r"\.src=", script)), 2)

    def test_portada_orienta_y_hay_migas_de_pan(self):
        page = urlopen(self.base + "/catalogo", timeout=15).read().decode("utf-8")
        self.assertIn("Empieza aquí", page)
        self.assertIn('id="recent"', page)
        self.assertIn('<nav class="crumbs" id="crumbs" aria-label="Migas de pan" hidden>', page)
        for destino in re.findall(r'data-go="([a-z]+)"', page):
            self.assertIn('id="tab-' + destino + '"', page, destino)
        self.assertNotIn("bobmoulds-ocultar\" content", page)  # en local no se oculta nada

    def test_cada_ruta_tiene_su_pestana_y_su_vista(self):
        shell = (ROOT / "CATALOGO_LOCAL.html").read_text(encoding="utf-8")
        tabs = set(re.findall(r'id="tab-([a-z]+)"', shell))
        views = set(re.findall(r'id="view-([a-z]+)"', shell)) - {"inicio", "latest"}
        self.assertEqual(tabs, views)

    def test_glosario_acepta_busqueda_en_la_direccion(self):
        page = urlopen(self.base + "/glosario?q=bizcocho", timeout=15).read().decode("utf-8")
        self.assertIn("URLSearchParams(location.search).get('q')", page)

    def test_todas_las_paginas_respetan_movimiento_reducido(self):
        for path in ("/catalogo", "/indice", "/glosario", "/maridaje", "/material", "/escandallo", "/escuela",
                     "/etiquetas", "/taller", "/panaderia", "/macarons", "/parametrico", "/"):
            page = urlopen(self.base + path, timeout=15).read().decode("utf-8")
            self.assertIn("prefers-reduced-motion", page, path)


if __name__ == "__main__":
    unittest.main()
