"""Pruebas del alta de ensayos en una réplica temporal del catálogo."""

import base64
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import catalogo


class CatalogoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        original = catalogo.FICHAS
        for name in ("recetas.json", "cartel_referencia.jpeg", "build.py"):
            shutil.copy2(original / name, root / name)
        if (original / "imagenes").exists():
            shutil.copytree(original / "imagenes", root / "imagenes")
        self.patchers = [
            patch.object(catalogo, "FICHAS", root),
            patch.object(catalogo, "RECETAS", root / "recetas.json"),
            patch.object(catalogo, "IMAGES", root / "imagenes"),
            patch.object(catalogo, "OUTPUTS", [root / name for name in (
                "FICHAS_PRODUCCION.html", "FICHAS_PRODUCCION_MOVIL.html", "FICHAS_PRODUCCION_MOVIL.zip")]),
        ]
        for item in self.patchers:
            item.start()
            self.addCleanup(item.stop)
        image = b"\x89PNG\r\n\x1a\n" + b"sample"
        self.raw = {
            "schema": "bobmoulds-ficha-v1", "id": "", "name": "Ensayo nuevo", "units": 8,
            "mold": "8 cavidades", "volume": 125, "flavor": "cacao", "finish": "Glaseado fino.", "assembly": "Montar y enfriar.",
            "checks": "Revisar corte.", "allergens": "leche", "storage": "", "notes": "",
            "images": [{"data": "data:image/png;base64," + base64.b64encode(image).decode(),
                        "name": "pieza.png", "caption": "Foto de prueba", "kind": "referencia"}],
            "components": [{"name": "Mousse", "g": 20, "flavor": "cacao", "color": "#633a2f",
                            "process": "Emulsionar.", "ingredients": [{"name": "nata", "g": 200}]}],
        }

    def test_agrega_sin_alterar_las_existentes_y_genera_vista_movil(self):
        before = json.loads(catalogo.RECETAS.read_text(encoding="utf-8"))["recetas"]
        result = catalogo.add(self.raw)
        self.assertTrue(result["id"].startswith("P20-"))
        recipes = json.loads(catalogo.RECETAS.read_text(encoding="utf-8"))["recetas"]
        self.assertEqual(recipes[:len(before)], before)
        self.assertEqual(len(recipes), len(before) + 1)
        self.assertEqual(recipes[-1]["estado"], "ENSAYO_NO_LIBERADO")
        self.assertIn(result["id"], catalogo.OUTPUTS[0].read_text(encoding="utf-8"))
        self.assertIn("data:image/png;base64,", catalogo.OUTPUTS[1].read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(list(catalogo.IMAGES.iterdir())), 1)
        self.assertFalse(catalogo.add(self.raw)["added"])
        self.raw["id"] = result["id"]
        self.assertFalse(catalogo.add(self.raw)["added"])
        self.assertEqual(len(json.loads(catalogo.RECETAS.read_text(encoding="utf-8"))["recetas"]), len(before) + 1)

    def test_rechaza_colision_y_formula_insuficiente(self):
        original = catalogo.RECETAS.read_bytes()
        self.raw["id"] = "P20-01"
        with self.assertRaisesRegex(ValueError, "código ya existe"):
            catalogo.add(self.raw)
        self.raw["id"] = ""
        self.raw["components"][0]["ingredients"][0]["g"] = 10
        with self.assertRaisesRegex(ValueError, "no cubre"):
            catalogo.add(self.raw)
        self.assertEqual(catalogo.RECETAS.read_bytes(), original)

    def test_carga_y_actualiza_la_misma_ficha_sin_duplicarla(self):
        before = len(json.loads(catalogo.RECETAS.read_text(encoding="utf-8"))["recetas"])
        created = catalogo.add(self.raw)
        loaded = catalogo.load(created["id"])
        self.assertEqual(loaded["name"], "Ensayo nuevo")
        self.assertEqual(loaded["images"][0]["caption"], "Foto de prueba")
        self.assertEqual(loaded["volume"], 125)
        self.assertEqual(loaded["finish"], "Glaseado fino.")
        loaded["name"] = "Ensayo corregido"
        loaded["checks"] = "Corte y peso revisados."
        result = catalogo.update(created["id"], loaded)
        self.assertTrue(result["updated"])
        recipes = json.loads(catalogo.RECETAS.read_text(encoding="utf-8"))["recetas"]
        self.assertEqual(len(recipes), before + 1)
        self.assertEqual(recipes[-1]["id"], created["id"])
        self.assertEqual(recipes[-1]["nombre"], "Ensayo corregido")
        self.assertEqual(recipes[-1]["volumen_ml"], 125)
        self.assertEqual(recipes[-1]["acabado"], "Glaseado fino.")
        self.assertIn("Ensayo corregido", catalogo.OUTPUTS[0].read_text(encoding="utf-8"))
        loaded["id"] = "P20-99"
        with self.assertRaisesRegex(ValueError, "cambiar el código"):
            catalogo.update(created["id"], loaded)

    def test_fichas_iniciales_cargan_recorte_y_se_actualizan_sin_duplicarse(self):
        before = json.loads(catalogo.RECETAS.read_text(encoding="utf-8"))["recetas"]
        loaded = catalogo.load("P20-01")
        self.assertTrue(loaded["images"][0]["data"].startswith("data:image/png;base64,"))
        self.assertIn("Recorte conceptual", loaded["images"][0]["caption"])
        loaded["name"] = "Miel y vainilla revisada"
        result = catalogo.update("P20-01", loaded)
        self.assertTrue(result["updated"])
        after = json.loads(catalogo.RECETAS.read_text(encoding="utf-8"))["recetas"]
        self.assertEqual(len(after), len(before))
        self.assertEqual(after[0]["id"], "P20-01")
        self.assertEqual(after[0]["nombre"], "Miel y vainilla revisada")
        self.assertEqual(after[1:], before[1:])

    def test_rollback_byte_a_byte_si_falla_generacion(self):
        original = catalogo.RECETAS.read_bytes()
        previous_images = set(catalogo.IMAGES.iterdir()) if catalogo.IMAGES.exists() else set()
        (catalogo.FICHAS / "build.py").write_text(
            "def check(): pass\ndef main(): raise RuntimeError('ensayo de fallo')\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "ensayo de fallo"):
            catalogo.add(self.raw)
        self.assertEqual(catalogo.RECETAS.read_bytes(), original)
        self.assertEqual(set(catalogo.IMAGES.iterdir()), previous_images)


if __name__ == "__main__":
    unittest.main()
