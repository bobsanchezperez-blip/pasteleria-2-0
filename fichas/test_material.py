"""Pruebas del glosario de material."""
import unittest

import build
import material


class MaterialTests(unittest.TestCase):
    def test_glosario_coherente(self):
        d = material.data()
        cats = {c["id"] for c in d["categorias"]}
        self.assertGreaterEqual(len(d["material"]), 60)
        for m in d["material"]:
            self.assertIn(m["categoria"], cats)
            self.assertIn(m["nivel"], d["niveles"])
            self.assertTrue(m["fuentes"])
            for s in m["fuentes"]:
                self.assertIn(s, d["fuentes"])

    def test_detecta_material_por_tecnica(self):
        recipe = {"nombre": "Prueba", "componentes": [{"nombre": "Glaseado espejo", "proceso": "Calentar a 85 °C, emulsionar con túrmix y aplicar a 30 °C.",
                                                       "ingredientes": [["Chocolate", 100]]}]}
        ids = [m["id"] for m in material.for_recipe(recipe)]
        for expected in ("bascula", "termometro", "turmix", "cazo_azucar"):
            self.assertIn(expected, ids)
        self.assertNotIn("impresora3d", ids)

    def test_cada_ficha_lista_su_material(self):
        html = "".join(build.page(r, i) for i, r in enumerate(build.DATA["recetas"]))
        self.assertEqual(html.count('class="tools-needed"'), len(build.DATA["recetas"]))


if __name__ == "__main__":
    unittest.main()
