"""Pruebas de idiomas (en, zh, fr) y del traductor automático de fichas nuevas."""
import gzip
import io
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request, urlopen

import servidor_codex as app
import traductor

PH = re.compile(r"\{(?:\d+|x|y)\}")


class Reply(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class Diccionarios(unittest.TestCase):
    def test_tres_idiomas_con_marcadores_intactos(self):
        sizes = []
        for lang in ("en", "zh", "fr", "ko", "ja"):
            data = json.loads((app.I18N_ROOT / f"{lang}.json").read_text(encoding="utf-8"))
            sizes.append(len(data))
            for key, value in data.items():
                self.assertTrue(value.strip(), (lang, key))
                self.assertEqual(sorted(PH.findall(key)), sorted(PH.findall(value)), (lang, key, value))
            self.assertEqual(data.get("Pastelería"), "Pastelería")  # la marca no se traduce
        self.assertGreater(min(sizes), 4000)

    def test_fichas_actuales_traducidas(self):
        recipes = json.loads(traductor.RECETAS.read_text(encoding="utf-8"))["recetas"]
        strings = []
        for recipe in recipes:
            strings += traductor.recipe_strings(recipe)
        missing = traductor.pending(list(dict.fromkeys(strings)))
        # Toleramos pocas (fichas añadidas después: las traduce traductor.py)
        for lang, items in missing.items():
            self.assertLess(len(items), 60, (lang, items[:5]))


class Traductor(unittest.TestCase):
    def test_traduce_lo_pendiente_y_respeta_el_tope(self):
        recipe = {"id": "T-01", "nombre": "Tarta de prueba inventada", "componentes": [
            {"nombre": "Crema de ensayo", "proceso": "Calentar a 85 °C. Enfriar a 30 °C.", "ingredientes": [["Ingrediente raro", 10]]}]}
        strings = traductor.recipe_strings(recipe)
        self.assertIn("Calentar a {0} °C.", strings)

        def opener(request, timeout):
            body = json.loads(request.data)
            items = json.loads(body["messages"][1]["content"])
            out = {k: "[" + v + "]" for k, v in items.items()}
            return Reply(json.dumps({"choices": [{"message": {"content": json.dumps(out)}}],
                                     "usage": {"prompt_tokens": 100, "completion_tokens": 100}}).encode())

        with tempfile.TemporaryDirectory() as tmp, patch.object(traductor, "I18N", Path(tmp)), \
                patch.dict("os.environ", {"OPENAI_API_KEY": "sk-prueba"}):
            result = traductor.translate(strings, opener=opener, log=lambda *_: None)
            self.assertEqual(result["traducidos"], len(strings) * len(traductor.LANGS))
            saved = json.loads(Path(tmp, "auto_fr.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["Calentar a {0} °C."], "[Calentar a {0} °C.]")
            self.assertEqual(traductor.translate(strings, opener=opener)["pendientes"], 0)

    def test_sin_clave_no_gasta(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(traductor, "I18N", Path(tmp)), \
                patch.dict("os.environ", {"OPENAI_API_KEY": ""}):
            result = traductor.translate(["Texto nuevo sin traducir"], opener=lambda *a, **k: 1 / 0)
        self.assertIn("OPENAI_API_KEY", result["error"])


class Rutas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.Handler.token = "token-i18n"
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_diccionario_y_script(self):
        raw = urlopen(Request(self.base + "/i18n/zh.json", headers={"Accept-Encoding": "gzip"}), timeout=10).read()
        data = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        self.assertIn("Obrador", data)
        raw = urlopen(Request(self.base + "/i18n/ko.json", headers={"Accept-Encoding": "gzip"}), timeout=10).read()
        ko = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        self.assertRegex(ko["Obrador"], "[\uac00-\ud7af]")  # coreano (hangul)
        ja = json.loads(urlopen(self.base + "/i18n/ja.json", timeout=10).read())
        self.assertRegex(ja["Obrador"], "[\u3040-\u30ff\u4e00-\u9fff]")  # japonés
        with self.assertRaises(Exception):
            urlopen(self.base + "/i18n/de.json", timeout=5)
        js = urlopen(self.base + "/vr/i18n.js", timeout=5)
        self.assertTrue(js.headers["Content-Type"].startswith("text/javascript"))
        self.assertIn(b"bobI18n", js.read())

    def test_paginas_llevan_selector_y_traductor(self):
        page = urlopen(self.base + "/catalogo", timeout=15).read().decode("utf-8")
        self.assertIn('id="pref-lang"', page)
        self.assertIn('id="pref-units"', page)
        for path in ("/catalogo", "/indice", "/maridaje", "/material", "/"):
            self.assertIn("window.bobI18n", urlopen(self.base + path, timeout=15).read().decode("utf-8"), path)
        vr = urlopen(self.base + "/vr", timeout=5).read().decode("utf-8")
        self.assertIn('src="/vr/i18n.js"', vr)


if __name__ == "__main__":
    unittest.main()
