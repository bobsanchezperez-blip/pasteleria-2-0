"""Sistema de diseño (Bloque 3): una sola hoja común, ESTILO_COMUN.css.

Estas pruebas fallan si una página vuelve a definir por su cuenta una variable o un
componente que ya está en la hoja común, o si pide un componente que no existe.
"""
import re
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

import servidor_codex as app

ROOT = Path(__file__).parent
COMUN = (ROOT / "ESTILO_COMUN.css").read_text(encoding="utf-8")
PAGINAS = sorted(ROOT.glob("*_LOCAL.html"))
TOKENS_BASE = {"#12100e": "--ground", "#1c1916": "--surface", "#26211d": "--raised", "#3a332c": "--line",
               "#f3ece4": "--text", "#b3a595": "--muted", "#d9a36c": "--gold"}


def reglas(css):
    """Reglas de primer nivel como [(selector, {propiedad: valor})]; salta comentarios y bloques @."""
    salida, i = [], 0
    while i < len(css):
        if css[i].isspace():
            i += 1
            continue
        if css.startswith("/*", i):
            i = css.index("*/", i) + 2
            continue
        abre = css.find("{", i)
        if abre < 0:
            break
        nivel, k = 1, abre + 1
        while k < len(css) and nivel:
            nivel += {"{": 1, "}": -1}.get(css[k], 0)
            k += 1
        selector, cuerpo = css[i:abre].strip(), css[abre + 1:k - 1]
        if not selector.startswith("@") and "{" not in cuerpo:
            props = {}
            for parte in re.split(r";(?![^()]*\))", cuerpo):
                nombre, _, valor = parte.partition(":")
                if nombre.strip():
                    props[nombre.strip().lower()] = re.sub(r"\s+", " ", valor.strip()).lower()
            salida.append((re.sub(r"\s*,\s*", ",", re.sub(r"\s+", " ", selector)), props))
        i = k
    return salida


def estilo(html):
    return re.search(r"<style>(.*?)</style>", html, re.S).group(1)


def componentes_comunes():
    """{componente: {selector: propiedades}} leído de la hoja común."""
    resultado = {}
    for selector, props in reglas(COMUN):
        nombres = set(re.findall(r':where\(\[data-ui~="([a-z0-9-]+)"\]\) ', selector))
        if len(nombres) == 1:
            limpio = re.sub(r':where\(\[data-ui~="[a-z0-9-]+"\]\) ', "", selector)
            resultado.setdefault(nombres.pop(), {})[limpio] = props
    return resultado


def variables_comunes():
    return dict(reglas(COMUN))[":root"]


class HojaComun(unittest.TestCase):
    def test_tiene_variables_y_componentes(self):
        variables = variables_comunes()
        for nombre in ("--ground", "--surface", "--line", "--text", "--muted", "--gold", "--ok", "--warn",
                       "--ensayo", "--probada", "--liberada", "--display", "--sans"):
            self.assertIn(nombre, variables)
        comunes = componentes_comunes()
        for nombre in ("base", "kicker", "titulo", "lead", "card", "btn", "campo", "pill", "estado", "msg", "tabla"):
            self.assertIn(nombre, comunes)
        self.assertIn("prefers-reduced-motion", COMUN)

    def test_los_componentes_no_suman_especificidad(self):
        # Todo componente va dentro de :where(): así cualquier regla de la página puede corregirlo.
        for selector, _ in reglas(COMUN):
            if selector != ":root":
                for parte in selector.split(","):
                    self.assertRegex(parte, r'^:where\(\[data-ui~="[a-z0-9-]+"\]\) \S', selector)

    def test_no_cierra_la_etiqueta_style(self):
        self.assertNotIn("</style", COMUN.lower())


class Paginas(unittest.TestCase):
    def test_once_paginas_y_el_catalogo_usan_la_hoja_comun(self):
        con = [p.name for p in PAGINAS if re.search(r'<html lang="es" data-ui="[^"]*">', p.read_text(encoding="utf-8"))]
        self.assertEqual(len(con), 18, con)  # + Neurogastronomía, Mise en place, Diseña tu bombón, Bombón arquitectónico, Disco con relieve y Análisis de moldes
        self.assertNotIn("data-ui", (ROOT / "CREADOR_FICHAS.html").read_text(encoding="utf-8")[:300])  # tema claro propio

    def test_cada_pagina_pide_solo_componentes_que_existen(self):
        comunes = componentes_comunes()
        for pagina in PAGINAS:
            pedidos = re.search(r'data-ui="([^"]*)"', pagina.read_text(encoding="utf-8")).group(1).split()
            for nombre in pedidos:
                self.assertIn(nombre, comunes, pagina.name)
            self.assertEqual(len(pedidos), len(set(pedidos)), pagina.name)

    def test_ninguna_pagina_redefine_una_variable_comun(self):
        variables = variables_comunes()
        for pagina in PAGINAS:
            for selector, props in reglas(estilo(pagina.read_text(encoding="utf-8"))):
                if selector == ":root":
                    repetidas = sorted(set(props) & set(variables))
                    self.assertEqual(repetidas, [], pagina.name + ": estas variables ya están en ESTILO_COMUN.css")

    def test_ninguna_pagina_repite_un_componente_que_ya_ha_pedido(self):
        comunes = componentes_comunes()
        for pagina in PAGINAS:
            html = pagina.read_text(encoding="utf-8")
            pedidos = re.search(r'data-ui="([^"]*)"', html).group(1).split()
            propias = reglas(estilo(html))
            for nombre in pedidos:
                for selector, comun in comunes[nombre].items():
                    for propio_selector, propias_props in propias:
                        if propio_selector == selector:
                            iguales = sorted(k for k, v in propias_props.items() if comun.get(k) == v)
                            self.assertEqual(iguales, [], f"{pagina.name}: {selector} repite lo que ya da el componente «{nombre}»")

    def test_el_catalogo_toma_los_colores_de_las_variables(self):
        css = estilo((ROOT / "CATALOGO_LOCAL.html").read_text(encoding="utf-8")).lower()
        for color, variable in TOKENS_BASE.items():
            self.assertNotIn(color, css, f"usa var({variable}) en lugar de {color}")

    def test_no_se_enlazan_hojas_externas(self):
        # La política de contenido sólo permite estilos dentro de la página: la hoja común se inserta, no se enlaza.
        for pagina in PAGINAS + [ROOT / "CREADOR_FICHAS.html"]:
            self.assertNotIn('rel="stylesheet"', pagina.read_text(encoding="utf-8"), pagina.name)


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

    def pagina(self, ruta):
        return urlopen(self.base + ruta, timeout=20).read().decode("utf-8")

    def test_inserta_la_hoja_comun_una_vez_y_delante_del_estilo_de_la_pagina(self):
        for ruta in ("/catalogo", "/indice", "/glosario", "/maridaje", "/material", "/escandallo", "/escuela",
                     "/etiquetas", "/taller", "/panaderia", "/macarons", "/parametrico"):
            html = self.pagina(ruta)
            self.assertEqual(html.count('<style id="estilo-comun">'), 1, ruta)
            self.assertLess(html.index('<style id="estilo-comun">'), html.index("<style>"), ruta)
            self.assertIn("--ground:#12100E", html, ruta)
            self.assertLess(html.index('<style id="estilo-comun">'), html.index("</head>"), ruta)

    def test_no_la_inserta_donde_no_se_pide(self):
        for ruta in ("/", "/fichas"):
            self.assertNotIn("estilo-comun", self.pagina(ruta), ruta)

    def test_sin_la_hoja_la_pagina_se_sirve_igual(self):
        original = app.COMMON_CSS
        try:
            app.COMMON_CSS = ROOT / "no_existe.css"
            self.assertNotIn("estilo-comun", self.pagina("/escandallo"))
        finally:
            app.COMMON_CSS = original


class Impresion(unittest.TestCase):
    def test_desde_una_ficha_se_imprime_solo_esa_ficha(self):
        regla = "@media print{body:not(.print-all) [hidden]{display:none!important}"
        marca = "document.body.classList.toggle('print-all',!reading)"
        fichas = ROOT.parent / "fichas"
        for archivo in ("build.py", "FICHAS_PRODUCCION.html"):
            texto = (fichas / archivo).read_text(encoding="utf-8")
            self.assertIn(regla, texto, archivo)
            self.assertIn(marca, texto, archivo)


if __name__ == "__main__":
    unittest.main()
