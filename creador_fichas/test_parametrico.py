"""Pruebas del generador paramétrico: geometría en Node (si existe) y rutas de la web."""
import shutil
import subprocess
import unittest
from pathlib import Path

import servidor_codex as app

ROOT = Path(__file__).resolve().parent


class Generador(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node no disponible")
    def test_geometria_estanca_y_volumen(self):
        r = subprocess.run(["node", str(ROOT / "test_parametrico_gen.js")], capture_output=True, text=True, cwd=ROOT, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("ok", r.stdout)


class Pagina(unittest.TestCase):
    def test_pagina_y_script_existen(self):
        self.assertTrue(app.PARAMETRIC_HTML.exists())
        html = app.PARAMETRIC_HTML.read_text(encoding="utf-8")
        self.assertIn("/parametrico/gen.js", html)
        self.assertNotIn("http://", html)
        self.assertNotIn("innerHTML", html)


if __name__ == "__main__":
    unittest.main()
