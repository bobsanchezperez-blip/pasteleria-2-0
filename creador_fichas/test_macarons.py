"""Pruebas de Macarons: solo elaboraciones completas, sin enlaces, rutas y página."""
import unittest

import macarons as M
import servidor_codex as app


class Datos(unittest.TestCase):
    def test_recetas_completas(self):
        o = M.overview()
        self.assertEqual(o["total"], len(o["recetas"]))
        self.assertGreaterEqual(o["total"], 6)
        for r in o["recetas"]:
            M.validar(r)
            self.assertGreaterEqual(len(r["componentes"]), 2, r["nombre"])
            self.assertEqual(r["estado"], "ENSAYO_NO_LIBERADO")
            self.assertGreater(r["total_g"], 300)

    def test_ids_unicos(self):
        ids = [r["id"] for r in M.recetas()]
        self.assertEqual(len(ids), len(set(ids)))

    def test_sin_enlaces_ni_wikipedia(self):
        texto = M.DATA.read_text(encoding="utf-8").lower()
        for malo in ("http://", "https://", "www.", "wikipedia"):
            self.assertNotIn(malo, texto)

    def test_receta_incompleta_se_rechaza(self):
        r = dict(M.recetas()[0])
        r["componentes"] = [{"nombre": "x", "ingredientes": [], "proceso": ""}]
        with self.assertRaises(ValueError):
            M.validar(r)


class Pagina(unittest.TestCase):
    def test_pagina_sin_enlaces(self):
        html = app.MACARONS_HTML.read_text(encoding="utf-8")
        self.assertIn("/api/macarons", html)
        self.assertNotIn("innerHTML", html)
        self.assertNotIn("href=", html)


if __name__ == "__main__":
    unittest.main()


class VR(unittest.TestCase):
    def test_formato_ficha_vr(self):
        for r in M.recetas():
            v = M.vr_recipe(r)
            self.assertEqual(v["id"], r["id"])
            self.assertEqual(len(v["capas"]), 3)
            self.assertGreater(v["gramos_por_unidad"], 10)
            self.assertTrue(all(c["proceso"] and c["ingredientes"] for c in v["componentes"]))
            self.assertNotIn("pan", v)
