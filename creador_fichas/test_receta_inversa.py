"""Neurogastronomía · receta a la inversa: lectura de recetas y asociación con la enciclopedia de sabores."""
import base64
import io
import json
import sys
import threading
import unittest
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request, urlopen

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "fichas"))
import receta_inversa as ri  # noqa: E402

PAGINA = """<html><head><title>Tarta de prueba | Web</title>
<script type="application/ld+json">{"@context":"https://schema.org","@graph":[{"@type":"WebPage"},
{"@type":["Recipe"],"name":"Tarta de chocolate y frambuesa","recipeIngredient":["200 g de chocolate negro","150 g de mantequilla",
"100 g de frambuesas","3 huevos","1 pizca de sal"]}]}</script></head><body>texto de la receta que no se usa</body></html>"""


class FakeResponse(io.BytesIO):
    def __init__(self, body, url):
        super().__init__(body.encode("utf-8")); self._url = url
        self.headers = type("H", (), {"get_content_charset": lambda self: "utf-8"})()
    def geturl(self): return self._url
    def __enter__(self): return self
    def __exit__(self, *a): return False


class FakeOpener:
    def __init__(self, body): self.body = body; self.urls = []
    def open(self, request, timeout=0):
        self.urls.append(request.full_url); return FakeResponse(self.body, request.full_url)


class Lectura(unittest.TestCase):
    def test_nombre_limpio(self):
        self.assertEqual(ri.ingredient_name("150 g de azúcar"), "azúcar")
        self.assertEqual(ri.ingredient_name("2 tbsp unsalted butter, melted"), "unsalted butter")
        self.assertEqual(ri.ingredient_name("- ½ vaina de vainilla (opcional)"), "vaina de vainilla")
        self.assertEqual(ri.ingredient_name("250 ml de nata para montar"), "nata")

    def test_apartado_de_ingredientes(self):
        lines = ri.text_lines("Mi tarta\nIngredientes\n200 g harina\n3 huevos\nElaboración\nBatir los huevos con la canela")
        self.assertEqual(lines, ["200 g harina", "3 huevos"])

    def test_asociacion_con_la_enciclopedia(self):
        d = ri.from_text("100 g de chocolate negro\n2 fresas\nPara la crema:\n200 ml de nata\n50 g de azúcar\nxyzzy raro")
        by = {l["texto"]: l for l in d["lineas"]}
        self.assertEqual(by["100 g de chocolate negro"]["ingrediente"], "Chocolate negro")
        self.assertEqual(by["2 fresas"]["ingrediente"], "Fresa")
        self.assertTrue(by["Para la crema:"]["seccion"])
        self.assertEqual(by["50 g de azúcar"]["metodo"], "neutro")
        self.assertIsNone(by["xyzzy raro"]["idx"])
        self.assertGreaterEqual(d["encontrados"], 3)

    def test_ficha_propia(self):
        d = ri.from_sheet("P20-01")
        names = {l["ingrediente"] for l in d["lineas"] if l.get("ingrediente")}
        self.assertTrue({"Miel", "Vainilla", "Chocolate blanco"} <= names)

    def test_enlace_lee_solo_los_ingredientes_estructurados(self):
        opener = FakeOpener(PAGINA)
        with patch.object(ri, "_safe_host", lambda host: None):
            d = ri.from_url("https://recetas.example/tarta", opener)
        self.assertEqual(d["titulo"], "Tarta de chocolate y frambuesa")
        self.assertEqual(len([l for l in d["lineas"] if not l.get("seccion")]), 5)
        self.assertNotIn("texto de la receta", json.dumps(d))
        self.assertEqual(d["fuente"], "https://recetas.example/tarta")

    def test_enlace_sin_datos_de_receta(self):
        with patch.object(ri, "_safe_host", lambda host: None), self.assertRaises(ValueError):
            ri.from_url("https://recetas.example/x", FakeOpener("<html><title>x</title><p>nada</p></html>"))

    def test_no_lee_direcciones_locales_ni_esquemas_raros(self):
        for url in ("http://127.0.0.1:8765/api/vr/neuro", "http://localhost/", "file:///etc/passwd", "http://192.168.1.10/", "ftp://x.org/a"):
            with self.assertRaises(ValueError, msg=url):
                ri._check_url(url)

    def test_buscador_sin_clave_propone_el_navegador(self):
        with patch.dict("os.environ", {"BRAVE_SEARCH_API_KEY": ""}):
            r = ri.search("tarta sacher")
        self.assertTrue(r["sin_clave"]); self.assertIn("tarta+sacher", r["abrir"])

    def test_buscador_con_clave(self):
        body = json.dumps({"web": {"results": [{"title": "<strong>Tarta</strong> Sacher", "url": "https://a.example/sacher", "description": "La receta"}]}})
        with patch.dict("os.environ", {"BRAVE_SEARCH_API_KEY": "clave-de-prueba"}):
            r = ri.search("sacher", FakeOpener(body))
        self.assertEqual(r["resultados"][0]["titulo"], "Tarta Sacher")
        self.assertEqual(r["resultados"][0]["sitio"], "a.example")

    def test_documentos(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                       '<w:p><w:r><w:t>Ingredientes</w:t></w:r></w:p><w:p><w:r><w:t>100 g de frambuesas</w:t></w:r></w:p>'
                       '<w:p><w:r><w:t>50 g de chocolate negro</w:t></w:r></w:p></w:body></w:document>')
        d = ri.from_file("receta.docx", base64.b64encode(buf.getvalue()).decode())
        self.assertEqual({l["ingrediente"] for l in d["lineas"]}, {"Frambuesa", "Chocolate negro"})
        d = ri.from_file("receta.txt", base64.b64encode("2 fresas\n1 limón".encode()).decode())
        self.assertEqual(d["encontrados"], 2)
        pdf = b"%PDF-1.4\n1 0 obj<<>>stream\nBT /F1 12 Tf (200 g de frambuesas) Tj T* (100 g de chocolate negro) Tj ET\nendstream\n"
        d = ri.from_file("receta.pdf", base64.b64encode(pdf).decode())
        self.assertEqual({l["ingrediente"] for l in d["lineas"] if l.get("ingrediente")}, {"Frambuesa", "Chocolate negro"})
        with self.assertRaises(ValueError):
            ri.from_file("x.exe", base64.b64encode(b"MZ").decode())
        with self.assertRaises(ValueError):
            ri.from_file("x.docx", base64.b64encode(b"no es zip").decode())

    def test_foto_con_codex_simulado(self):
        class Done:
            returncode = 0
            stdout = json.dumps({"titulo": "Bizcocho", "ingredientes": ["200 g de harina", "100 g de almendra molida", "1 naranja"]})
        seen = {}
        def runner(cmd, prompt):
            seen["cmd"] = cmd; return Done()
        d = ri.from_file("foto.jpg", base64.b64encode(b"\xff\xd8\xff fake").decode(), runner)
        self.assertEqual(d["titulo"], "Bizcocho"); self.assertEqual(d["origen"], "imagen")
        self.assertIn("--sandbox", seen["cmd"]); self.assertIn("read-only", seen["cmd"])
        self.assertTrue(any(l.get("ingrediente") == "Almendra" for l in d["lineas"]))

    def test_envio_a_la_sala(self):
        r = ri.handle({"accion": "vr", "titulo": "Prueba", "indices": [3, 3, 1, -1, "x", True, 999999, 2, 5, 6, 7, 8]})
        self.assertEqual(r["indices"], [3, 1, 2, 5, 6, 7])
        self.assertEqual(ri.vr_recipe()["titulo"], "Prueba")
        with self.assertRaises(ValueError):
            ri.handle({"accion": "vr", "indices": []})


class PubChemFalso:
    """Respuestas de PubChem simuladas: ácido ascórbico (sin olor) y vainillina (molécula de aroma de la base)."""
    def __init__(self):
        self.urls = []
        self.data = {
            "/rest/pug/compound/name/ascorbic%20acid/cids/JSON": {"IdentifierList": {"CID": [54670067]}},
            "/rest/pug/compound/cid/54670067/property/Title,MolecularFormula/JSON": {"PropertyTable": {"Properties": [{"Title": "Ascorbic Acid", "MolecularFormula": "C6H8O6"}]}},
            "/rest/pug_view/data/compound/54670067/JSON?heading=Odor": {"Record": {"Section": [{"Information": [{"Value": {"StringWithMarkup": [{"String": "Odorless"}]}}]}]}},
            "/rest/pug_view/data/compound/54670067/JSON?heading=Taste": {"Record": {"Section": [{"Information": [{"Value": {"StringWithMarkup": [{"String": "Pleasant, sharp, acidic taste"}]}}]}]}},
            "/rest/pug/compound/name/vanillin/cids/JSON": {"IdentifierList": {"CID": [1183]}},
            "/rest/pug/compound/cid/1183/property/Title,MolecularFormula/JSON": {"PropertyTable": {"Properties": [{"Title": "Vanillin", "MolecularFormula": "C8H8O3"}]}},
            "/rest/pug_view/data/compound/1183/JSON?heading=Odor": {"Record": {"Section": [{"Information": [{"Value": {"StringWithMarkup": [{"String": "Pleasant aromatic vanilla odor"}]}}]}]}},
        }
    def open(self, request, timeout=0):
        from urllib.error import HTTPError
        url = request.full_url; self.urls.append(url)
        path = url.replace("https://pubchem.ncbi.nlm.nih.gov", "")
        if path not in self.data:
            raise HTTPError(url, 404, "PUGREST.NotFound", {}, None)
        return FakeResponse(json.dumps(self.data[path]), url)


class Internet(unittest.TestCase):
    def test_nombre_quimico(self):
        self.assertEqual(ri.chemical_name("ácido ascórbico"), "ascorbic acid")
        self.assertEqual(ri.chemical_name("metilcelulosa"), "methylcellulose")
        self.assertEqual(ri.chemical_name("2 g de goma xantana"), "xanthan gum")

    def test_pubchem(self):
        fake = PubChemFalso()
        with patch.object(ri.time, "sleep", lambda s: None):
            r = ri.handle({"accion": "internet", "nombres": ["ácido ascórbico", "vainillina", "metilcelulosa"]}, opener=fake)
        a, v, m = r["resultados"]
        self.assertTrue(a["encontrado"]); self.assertEqual(a["aroma"], "sin olor"); self.assertEqual(a["sabor"], ["Pleasant, sharp, acidic taste"])
        self.assertEqual(a["url"], "https://pubchem.ncbi.nlm.nih.gov/compound/54670067")
        self.assertEqual(v["aroma"], "con olor")
        if "1183" in (ri.__dict__.get("flavordb") or __import__("flavordb")).load_cache()["moleculas"]:
            self.assertIn("en_base", v); self.assertGreater(v["en_base"]["ingredientes"], 0)
        self.assertFalse(m["encontrado"]); self.assertIn("PubChem no lo registra", m["motivo"])
        self.assertTrue(all(u.startswith("https://pubchem.ncbi.nlm.nih.gov/") for u in fake.urls))

    def test_limite_de_consultas(self):
        fake = PubChemFalso()
        with patch.object(ri.time, "sleep", lambda s: None):
            r = ri.lookup_internet(["x%d" % k for k in range(30)], fake)
        self.assertEqual(len(r["resultados"]), 12)


class InformePdf(unittest.TestCase):
    def test_pdf_con_navegador_simulado(self):
        seen = {}
        def runner(cmd):
            seen["cmd"] = cmd
            html = Path(cmd[-1].replace("file://", "").lstrip("/") if False else __import__("urllib.parse").parse.unquote(__import__("urllib.parse").parse.urlsplit(cmd[-1]).path))
            seen["html"] = Path(html.as_posix().lstrip("/") if sys.platform == "win32" else html).read_text(encoding="utf-8")
            out = next(c for c in cmd if c.startswith("--print-to-pdf="))[len("--print-to-pdf="):]
            Path(out).write_bytes(b"%PDF-1.7\n" + b"x" * 600)
        pdf = ri.make_pdf('<!doctype html><html><body onload="robar()"><h1>Análisis</h1><script>alert(1)</script></body></html>', runner)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIn("--headless=new", seen["cmd"])
        self.assertNotIn("<script", seen["html"]); self.assertNotIn("onload", seen["html"]); self.assertIn("Análisis", seen["html"])

    def test_rechaza_lo_que_no_es_un_informe(self):
        with self.assertRaises(ValueError):
            ri.make_pdf("hola", lambda cmd: None)

    def test_nombre_de_archivo(self):
        self.assertEqual(ri.pdf_name("Análisis: Tarta/de manzana"), "analisis_tarta_de_manzana.pdf")
        self.assertEqual(ri.pdf_name(""), "analisis.pdf")

    def test_huevo_no_es_egg_roll(self):
        d = ri.from_text("2 huevos\n1 huevo pasteurizado")
        self.assertTrue(all(l["metodo"] == "neutro" and l["idx"] is None for l in d["lineas"]))


class Alternativas(unittest.TestCase):
    def test_sepia_o_calamar(self):
        d = ri.from_text("300 g de sepia o calamar\n200 ml de leche o bien nata\n100 g de harina o maicena")
        rows = d["lineas"]
        self.assertEqual([r["ingrediente"] for r in rows[:2]], ["Sepia", "Calamar"])
        self.assertEqual(rows[0]["grupo"], rows[1]["grupo"]); self.assertFalse(rows[0]["alternativa"]); self.assertTrue(rows[1]["alternativa"])
        self.assertEqual(rows[1]["texto"], "o calamar")
        self.assertEqual([r["ingrediente"] for r in rows[2:4]], ["Leche", "Nata"])
        self.assertEqual(rows[4]["metodo"], "neutro"); self.assertNotIn("grupo", rows[4])


class Servidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import servidor_codex as app
        cls.app = app
        app.Handler.token = "t" * 43
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()

    def test_pagina_y_pestana(self):
        html = urlopen(self.base + "/neurogastronomia", timeout=20).read().decode("utf-8")
        self.assertIn("Receta a la <em>inversa</em>", html)
        self.assertIn("/vr/neuro_core.js", html)
        shell = urlopen(self.base + "/catalogo", timeout=20).read().decode("utf-8")
        self.assertIn('id="tab-neuro"', shell); self.assertIn("'/neurogastronomia'", shell)

    def test_receta_para_la_sala_es_de_lectura(self):
        r = json.loads(urlopen(self.base + "/api/vr/neuro/receta", timeout=20).read())
        self.assertIsInstance(r, dict)

    def test_api_exige_token(self):
        req = Request(self.base + "/api/neuro/receta", data=b'{"accion":"fichas"}', method="POST",
                      headers={"Content-Type": "application/json", "Origin": "http://127.0.0.1:8765"})
        with self.assertRaises(Exception):
            urlopen(req, timeout=20)


if __name__ == "__main__":
    unittest.main()
