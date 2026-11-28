import base64
import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import servidor_codex as app


PNG = b"\x89PNG\r\n\x1a\n" + b"sample"
IMAGE = "data:image/png;base64," + base64.b64encode(PNG).decode("ascii")
PROPOSAL = {
    "name": "Ensayo de cacao",
    "flavor_profile": "cacao y fruta",
    "components": [{
        "name": "Mousse de cacao", "flavor": "cacao", "texture": "aireado",
        "color": "#633a2f", "g_per_unit": 20,
        "ingredients": [{"name": "nata", "g": 200}],
        "process": "Emulsionar y enfriar."
    }],
    "assembly": "Montar y congelar.",
    "controls": "Comprobar peso y corte.",
    "allergens": "leche",
    "uncertainties": ["Volumen del molde no verificado."]
}


class GeneracionTests(unittest.TestCase):
    def test_imagen_valida_y_tipo_falso(self):
        self.assertEqual(app.decode_image(IMAGE), (PNG, "png"))
        with self.assertRaises(ValueError):
            app.decode_image("data:image/jpeg;base64," + base64.b64encode(PNG).decode("ascii"))

    def test_pesos_propuestos_y_formula_insuficiente(self):
        self.assertEqual(app.validate_proposal(json.loads(json.dumps(PROPOSAL)), 8)["name"], "Ensayo de cacao")
        bad = json.loads(json.dumps(PROPOSAL))
        bad["components"][0]["ingredients"][0]["g"] = 10
        with self.assertRaises(ValueError):
            app.validate_proposal(bad, 8)

    def test_codex_usa_imagen_temporal_solo_lectura_y_sin_sesion(self):
        seen = {}

        def fake_run(command, **kwargs):
            image_arg = next(item for item in command if item.startswith("--image="))
            from pathlib import Path
            path = Path(image_arg.split("=", 1)[1])
            self.assertEqual(path.read_bytes(), PNG)
            seen["path"] = path
            self.assertIn("--ephemeral", command)
            self.assertEqual(command[command.index("--sandbox") + 1], "read-only")
            self.assertEqual(command[-1], "-")
            self.assertNotIn("cacao y fruta", " ".join(command))
            return SimpleNamespace(returncode=0, stdout=json.dumps(PROPOSAL))

        with patch.object(app.shutil, "which", return_value="codex"), patch.object(app.subprocess, "run", side_effect=fake_run):
            result = app.run_codex(PNG, "png", {"units": 8, "flavor": "cacao y fruta", "name": "", "mold": ""})
        self.assertEqual(result["name"], "Ensayo de cacao")
        self.assertFalse(seen["path"].exists())

    def test_sabor_vacio_pide_propuesta_automatica(self):
        def fake_run(command, **kwargs):
            self.assertIn("proponer automáticamente", kwargs["input"])
            return SimpleNamespace(returncode=0, stdout=json.dumps(PROPOSAL))

        with patch.object(app.shutil, "which", return_value="codex"), patch.object(app.subprocess, "run", side_effect=fake_run):
            result = app.run_codex(PNG, "png", {"units": 8, "flavor": "", "name": "", "mold": ""})
        self.assertEqual(result["flavor_profile"], "cacao y fruta")

    def test_http_local_requiere_token_y_devuelve_propuesta(self):
        app.Handler.token = "token-de-ensayo"
        app.Handler.generator = staticmethod(lambda image, suffix, request: PROPOSAL)
        server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base = "http://127.0.0.1:" + str(server.server_port)
        try:
            page = urlopen(base + "/", timeout=3).read().decode("utf-8")
            self.assertIn('content="token-de-ensayo"', page)
            self.assertIn('token===("__GENERATOR_"+"TOKEN__")', page)
            self.assertIn('id="target-weight"', page)
            self.assertIn('id="volume"', page)
            self.assertIn("scaleIngredients(after/before)", page)
            self.assertNotIn('location.hostname!=="127.0.0.1"', page)
            self.assertIn('class="brand-home" href="/catalogo" target="_top"', page)
            catalog = urlopen(base + "/catalogo", timeout=15).read().decode("utf-8")
            self.assertIn('id="tab-indice"', catalog)
            for area in ('inicio', 'produccion', 'panaderia', 'conocimiento', 'formacion', 'gestion', 'moldes'):
                self.assertIn('data-area="' + area + '"', catalog)
            self.assertIn('id="view-inicio"', catalog)
            self.assertNotIn('__CATALOG_COUNT__', catalog)
            self.assertIn("bobmoulds-go-home", catalog)
            self.assertIn("background:var(--ground)", catalog)  # el fondo oscuro viene de la hoja común
            self.assertIn("--ground:#12100E", catalog)
            self.assertIn(b"bob-home", urlopen(base + "/vr/i18n.js", timeout=15).read())
            self.assertIn('id="tab-glosario"', catalog)
            self.assertIn("+ Crear ficha", catalog)
            self.assertNotIn('src="/fichas"', catalog)  # las fichas y sus fotos se cargan al entrar, no al abrir la portada
            self.assertIn("load(catalog,'/fichas')", catalog)
            self.assertIn('id="view-latest"', catalog)
            self.assertIn("bobmoulds-open-index", catalog)
            self.assertNotIn("__CATALOG_COUNT__", catalog)
            index = urlopen(base + "/indice", timeout=15).read().decode("utf-8")
            expected = json.loads((app.CATALOG_ROOT / "recetas.json").read_text(encoding="utf-8"))["recetas"]
            self.assertEqual(index.count('class="card"'), len(expected))
            self.assertEqual(index.count('class="edit"'), len(expected))
            for recipe in expected:
                self.assertIn('href="/fichas#' + recipe["id"] + '"', index)
            self.assertIn('href="/cartel_referencia.jpeg"', index)
            self.assertIn('src="/imagenes/', index)
            self.assertIn("bobmoulds-open-sheet", index)
            self.assertIn("Sumario ilustrado", index)
            self.assertIn('id="search"', index)
            self.assertIn('data-without="gluten"', index)
            self.assertEqual(index.count('data-allergens="'), len(expected))
            self.assertIn("piezas · ", index)
            self.assertNotIn("__CARDS_LEFT__", index)
            sheets = urlopen(base + "/fichas", timeout=15).read().decode("utf-8")
            self.assertIn('id="back-index"', sheets)
            self.assertIn('class="scale-input"', sheets)
            self.assertEqual(sheets.count('class="scaler"'), len(expected))
            self.assertIn('id="previous-sheet"', sheets)
            self.assertIn('id="next-sheet"', sheets)
            self.assertIn('id="edit-sheet"', sheets)
            self.assertIn("bobmoulds-edit-sheet", sheets)
            glossary = urlopen(base + "/glosario", timeout=15).read().decode("utf-8")
            glossary_data = json.loads(app.GLOSSARY_DATA.read_text(encoding="utf-8"))["terminos"]
            self.assertEqual(glossary.count('class="term"'), len(glossary_data))
            self.assertIn("Mousse", glossary)
            self.assertIn("Modern French Pastry", glossary)
            self.assertIn("bobmoulds-open-sheet", glossary)
            self.assertEqual(glossary.count('class="method"'), len(glossary_data))
            self.assertIn("Ver método completo", glossary)
            self.assertIn("Cantidades originales del catálogo", glossary)
            self.assertIn("Cantidad original", glossary)
            self.assertIn("Aplicación:", glossary)
            self.assertIn("Cantidades de referencia externa", glossary)
            self.assertIn("Referencia publicada, no fórmula validada por BrainSpark", glossary)
            self.assertIn("Cantidad publicada", glossary)
            self.assertIn("https://www.cordonbleu.edu/", glossary)
            self.assertIn("Cantidades publicadas en el libro", glossary)
            self.assertIn("Marianne Magnier", glossary)
            self.assertIn("Página impresa 150", glossary)
            self.assertIn("300 g de sirope de arce", glossary)
            self.assertIn("P20-06", urlopen(base + "/fichas", timeout=15).read().decode("utf-8"))
            body = json.dumps({"image": IMAGE, "units": 8}).encode("utf-8")
            headers = {"Content-Type": "application/json", "Origin": "http://127.0.0.1:8765"}
            with self.assertRaises(HTTPError) as rejected:
                urlopen(Request(base + "/api/generate", body, headers, method="POST"), timeout=3)
            self.assertEqual(rejected.exception.code, 403)
            headers["X-Bobmoulds-Token"] = app.Handler.token
            response = urlopen(Request(base + "/api/generate", body, headers, method="POST"), timeout=3)
            self.assertEqual(json.loads(response.read())["proposal"]["name"], "Ensayo de cacao")
            import catalogo
            with patch.object(catalogo, "load", return_value={"id": "P20-07"}):
                item = urlopen(Request(base + "/api/catalog/item?id=P20-07",
                                       headers={"X-Bobmoulds-Token": app.Handler.token}), timeout=3)
                self.assertEqual(json.loads(item.read())["item"]["id"], "P20-07")
            with patch.object(catalogo, "add", return_value={"id": "P20-07", "added": True}), \
                 patch.object(catalogo, "update", return_value={"id": "P20-07", "updated": True}):
                saved = urlopen(Request(base + "/api/catalog/add", body, headers, method="POST"), timeout=3)
                self.assertEqual(json.loads(saved.read())["id"], "P20-07")
                updated = urlopen(Request(base + "/api/catalog/update", body, headers, method="POST"), timeout=3)
                self.assertTrue(json.loads(updated.read())["updated"])
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
