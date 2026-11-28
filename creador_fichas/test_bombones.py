"""Moldes · Diseña tu bombón: guardar, listar, reabrir y borrar diseños (fichas/bombones/)."""
import base64
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bombones

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 64).decode()
JPG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff" + b"0" * 64).decode()


def pedido(**cambios):
    d = {"accion": "guardar", "nombre": "Turrón con logo", "forma": "barrita", "hmax": 7.5, "ancho_mm": 50, "alto_mm": 16,
         "ml_bombon": 4.2, "cavidades": 4, "disposicion": {"cols": 2, "rows": 2, "px": 56, "py": 22}, "molde": "Molde de 4 cavidades",
         "ajustes": {"forma": "barrita", "relieve": 1.4, "cav": 4, "completo": True, "origen": "imagen", "giro": 1, "acabado": "oro",
                     "pat_trama": "brick", "malicioso": "<script>"},
         "hm": PNG, "preview": JPG, "imagen": PNG}
    d.update(cambios)
    return d


class Bombones(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = mock.patch.object(bombones, "DIR", Path(self.tmp.name) / "bombones")
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def test_guarda_lista_y_conserva_la_imagen_y_los_ajustes(self):
        out = bombones.handle(pedido())
        self.assertTrue(out["nuevo"])
        d = bombones.listar()[0]
        self.assertEqual(d["nombre"], "Turrón con logo")
        self.assertEqual(d["imagen"], "imagen.png")
        self.assertEqual(d["ajustes"]["acabado"], "oro")
        self.assertTrue(d["ajustes"]["completo"])
        self.assertNotIn("malicioso", d["ajustes"])
        self.assertIsNotNone(bombones.archivo(out["id"], "relieve.png"))
        self.assertIsNone(bombones.archivo(out["id"], "../datos.json"))

    def test_guardar_otra_vez_actualiza_el_mismo_diseno(self):
        cid = bombones.handle(pedido())["id"]
        out = bombones.handle(pedido(id=cid, nombre="Turrón v2", imagen=JPG))
        self.assertFalse(out["nuevo"])
        self.assertEqual(len(bombones.listar()), 1)
        self.assertEqual(bombones.listar()[0]["imagen"], "imagen.jpg")

    def test_generativo_sin_imagen(self):
        cid = bombones.handle(pedido(imagen=None, forma="redondo", cavidades=1, disposicion={"cols": 1, "rows": 1, "px": 0, "py": 0}))["id"]
        self.assertIsNone(bombones.listar()[0]["imagen"])
        bombones.handle({"accion": "borrar", "id": cid})
        self.assertEqual(bombones.listar(), [])

    def test_caracola_parametrica_guarda_sus_medidas(self):
        bombones.handle(pedido(imagen=None, forma="contorno", cavidades=1, disposicion={"cols": 1, "rows": 1, "px": 0, "py": 0},
                               ajustes={"origen": "caracola", "car_radio": 20, "car_alto": 30, "car_largo": 30, "car_relieve": 2,
                                        "car_giro": 15, "car_draft": 10, "car_draftrel": 5, "car_alto_malo": 1}))
        a = bombones.listar()[0]["ajustes"]
        self.assertEqual(a["origen"], "caracola")
        self.assertEqual((a["car_radio"], a["car_alto"], a["car_relieve"], a["car_giro"]), (20, 30, 2, 15))
        self.assertNotIn("car_alto_malo", a)

    def test_rechaza_lo_que_no_cuadra(self):
        for malo in (pedido(forma="cubo"), pedido(cavidades=7), pedido(disposicion={"cols": 1, "rows": 1, "px": 0, "py": 0}),
                     pedido(hm="data:image/png;base64,AAAA"), pedido(hmax=99)):
            with self.assertRaises(ValueError):
                bombones.handle(malo)
        with self.assertRaises(ValueError):
            bombones.handle({"accion": "borrar", "id": "../../fichas"})


if __name__ == "__main__":
    unittest.main()
