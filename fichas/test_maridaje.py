"""Pruebas del motor de maridaje (foodpairing)."""
import unittest

import build
import maridaje as m


class MaridajeTests(unittest.TestCase):
    def test_base_coherente(self):
        kb = m.kb()
        ids = {i["id"] for i in kb["ingredientes"]}
        for c in kb["clasicos"]:
            self.assertIn(c["a"], ids)
            self.assertIn(c["b"], ids)
        for i in kb["ingredientes"]:
            for comp in i["compuestos"]:
                self.assertIn(comp, kb["compuestos"])

    def test_detecta_sin_confundir_chocolates_ni_manteca_de_cacao(self):
        found = m.detect("Manteca de cacao, chocolate blanco 35 %, ralladura de lima, pasta de pistacho, puré de maracuyá")
        self.assertEqual(found, ["chocolate_blanco", "lima", "pistacho", "maracuya"])
        self.assertEqual(m.detect("Cobertura de chocolate con leche"), ["chocolate_leche"])
        self.assertEqual(m.detect("Limadura de molde"), [])

    def test_puentes_y_clasicos(self):
        self.assertIn("cinamato de metilo", m.shared("fresa", "albahaca"))
        self.assertEqual(m.pair_reason("chocolate_negro", "naranja")["principio"], "tradicion")
        self.assertEqual(m.pair_reason("fresa", "tomate")["principio"], "aroma")

    def test_analisis_de_una_ficha(self):
        recipe = {"nombre": "Mango y maracuyá", "capas": [{"nombre": "Mousse de mango"}, {"nombre": "Crujiente de coco"}],
                  "componentes": [{"nombre": "Mousse", "ingredientes": [["Puré de mango", 200], ["Nata", 150], ["Chocolate blanco", 80]]},
                                  {"nombre": "Gel", "ingredientes": [["Puré de maracuyá", 120], ["Azúcar", 40]]}]}
        a = m.analyze(recipe)
        self.assertEqual(a["principales"][:2], ["Mango", "Maracuyá"])
        self.assertIn("Tropical", a["dominantes"])
        self.assertTrue(any(c["texto"].startswith("Mismo mundo tropical") for c in a["clasicos"]))
        self.assertIn("Crujiente", a["texturas"])
        self.assertTrue(a["sugerencias"])
        self.assertIn("<svg", m.wheel_svg(a["familias"]))

    def test_cada_ficha_tiene_seccion_de_maridaje(self):
        html = "".join(build.page(r, i) for i, r in enumerate(build.DATA["recetas"]))
        self.assertEqual(html.count('class="pairing"'), len(build.DATA["recetas"]))


if __name__ == "__main__":
    unittest.main()
