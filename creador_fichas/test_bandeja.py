"""Pruebas de la bandeja de bombones: matriz, separación, carpeta de modelos y registro en el Taller."""
import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import bandeja as B
import taller as T


def cubo(lado=10.0, alto=5.0):
    x, y, z = lado / 2, lado / 2, alto
    v = np.array([[-x, -y, 0], [x, -y, 0], [x, y, 0], [-x, y, 0], [-x, -y, z], [x, -y, z], [x, y, z], [-x, y, z]], float)
    f = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    return v[np.array(f)]


def stl_b64(tris, tmp):
    p = Path(tmp) / "x.stl"
    T.write_stl(p, tris)
    return base64.b64encode(p.read_bytes()).decode()


class Matriz(unittest.TestCase):
    def test_posiciones_y_separacion(self):
        out, info = B.tile(cubo(10, 5), 2, 3, 4)
        self.assertEqual(len(out), 12 * 6)
        self.assertEqual(info["bandeja_mm"], [38.0, 24.0, 5.0])          # 3x10 + 2x4  ·  2x10 + 1x4
        low, high = out.reshape(-1, 3).min(0), out.reshape(-1, 3).max(0)
        self.assertAlmostEqual(low[0], -19.0); self.assertAlmostEqual(high[0], 19.0)
        self.assertAlmostEqual(low[2], 0.0)
        # el hueco entre dos piezas contiguas es exactamente la separación: 10 mm de pieza + 4 mm de hueco
        xs = sorted({round(float(v), 3) for v in out[:, :, 0].ravel()})
        self.assertEqual(xs, [-19.0, -9.0, -5.0, 5.0, 9.0, 19.0])
        a = T.analyse(out)
        self.assertAlmostEqual(a["volumen"], 6 * 500, delta=1)

    def test_una_pieza_no_cambia(self):
        out, info = B.tile(cubo(), 1, 1, 10)
        self.assertEqual(info["bandeja_mm"], [10.0, 10.0, 5.0])
        self.assertEqual(len(out), 12)


class Carpeta(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        root = Path(self.tmp)
        self.patches = [patch.object(B, "MODELOS", root / "modelos_3d"), patch.object(B, "INDICE", root / "modelos_3d" / "indice.json"),
                        patch.object(T, "WORK", root / "taller"), patch.object(T, "DATA", root / "taller_moldes.json")]
        for p in self.patches:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in self.patches])

    def req(self, **kw):
        base = {"nombre": "Bombón espiral", "filas": 3, "columnas": 4, "separacion": 6, "stl": stl_b64(cubo(25, 15), self.tmp),
                "parametros": {"forma": "redonda", "diametro": 25, "logoMask": [1, 2]}}
        base.update(kw)
        return base

    def test_crea_carpeta_archivos_y_expediente(self):
        r = B.crear(self.req())
        folder = Path(r["carpeta"])
        self.assertTrue(folder.is_dir())
        names = sorted(p.name for p in folder.iterdir())
        self.assertIn("parametros.json", names)
        self.assertTrue(any(n.startswith("bandeja_3x4_6mm") for n in names), names)
        self.assertTrue(any(n.startswith("pieza_") for n in names))
        self.assertEqual(r["cavidades"], 12)
        self.assertEqual(r["bandeja_mm"], [4 * 25 + 3 * 6, 3 * 25 + 2 * 6, 15.0])
        meta = json.loads((folder / "parametros.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["matriz"]["separacion_mm"], 6)
        self.assertNotIn("logoMask", meta["parametros"])
        indice = B.listar()["modelos"]
        self.assertEqual(indice[0]["cavidades"], 12)
        self.assertTrue((B.MODELOS / "LEEME.txt").exists())
        # el Taller tiene el máster listo para MoldBoxer
        exp = T._load()["expedientes"][r["taller_id"]]
        self.assertEqual(exp["revision"]["caja"], r["bandeja_mm"])
        self.assertIsNotNone(T.master_path(r["taller_id"]))
        self.assertEqual(exp["estado"], "revisado")

    def test_no_pisa_otra_carpeta(self):
        a, b = B.crear(self.req()), B.crear(self.req())
        self.assertNotEqual(a["carpeta"], b["carpeta"])

    def test_abre_moldboxer_si_se_pide(self):
        llamadas = []
        r = B.crear(self.req(), abrir=lambda k: llamadas.append(k) or {"exportar_en": "C:/x"})
        self.assertEqual(llamadas, [r["taller_id"]])
        self.assertEqual(r["moldboxer"], "abierto")
        r2 = B.crear(self.req(nombre="otro"), abrir=lambda k: (_ for _ in ()).throw(ValueError("sin Blender")))
        self.assertIn("no se pudo abrir", r2["moldboxer"])

    def test_validaciones(self):
        for kw in ({"filas": 0}, {"columnas": 21}, {"separacion": -1}, {"filas": 11, "columnas": 10}, {"nombre": ""}, {"stl": "@@"}):
            with self.assertRaises(ValueError, msg=str(kw)):
                B.crear(self.req(**kw))
        abierta = cubo()[:-2]
        with self.assertRaises(ValueError):
            B.crear(self.req(stl=stl_b64(abierta, self.tmp)))

    def test_aviso_separacion_corta(self):
        self.assertTrue(B.crear(self.req(separacion=2))["avisos"])
        self.assertFalse(B.crear(self.req(separacion=6, nombre="b"))["avisos"])

    def test_guardar_pieza_sola(self):
        r = B.guardar_modelo({"nombre": "Tarta rosco", "stl": stl_b64(cubo(), self.tmp), "parametros": {"forma": "rosco"}})
        self.assertEqual(r["archivos"][0][:6], "pieza_")
        self.assertTrue(r["cerrada"])


if __name__ == "__main__":
    unittest.main()
