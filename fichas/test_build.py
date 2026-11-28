"""Pruebas de los ayudantes de presentación de build.py (no cambian datos)."""
import unittest

import build


class HelpersTests(unittest.TestCase):
    def test_display_name(self):
        self.assertEqual(build.display_name("naranja sanguina, frambuesa;"), "Naranja sanguina, frambuesa")
        self.assertEqual(build.display_name("Lima y pistacho"), "Lima y pistacho")

    def test_grams_format(self):
        self.assertEqual(build.fmt(12.5), "12,5")
        self.assertEqual(build.fmt(10), "10")
        self.assertEqual(build.fmt(2535), "2.535")
        self.assertEqual(build.fmt(343), "343")

    def test_allergens_are_conservative(self):
        keys = [k for k, _ in build.allergens("leche, huevo, trigo/gluten; puede contener soja y trazas de cacahuete")]
        self.assertEqual(keys, ["gluten", "huevo", "leche", "soja", "cacahuete"])
        self.assertIn("cascara", [k for k, _ in build.allergens("pistacho")])

    def test_empty_mould_and_file_caption_hidden(self):
        self.assertEqual(build.finish_text("Por validar en obrador. Molde declarado: "), "Por validar en obrador.")
        self.assertEqual(build.caption({"tipo": "Referencia visual", "descripcion": "abc_def_123.png"}), "Referencia visual")
        self.assertEqual(build.caption({"tipo": "Foto del lote", "descripcion": "Corte a 24 h"}), "Foto del lote · Corte a 24 h")

    def test_every_sheet_has_scaler_and_scalable_grams(self):
        html = "".join(build.page(r, i) for i, r in enumerate(build.DATA["recetas"]))
        self.assertEqual(html.count('class="scale-input"'), len(build.DATA["recetas"]))
        self.assertNotIn("Molde declarado: </p>", html)


if __name__ == "__main__":
    unittest.main()
