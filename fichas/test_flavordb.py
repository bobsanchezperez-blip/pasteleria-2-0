"""Pruebas de la conexión con FlavorDB2, con un servidor simulado (sin red)."""
import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

import flavordb as f
import maridaje


def molecule(pid, name, profile):
    return {"pubchem_id": pid, "common_name": name, "flavor_profile": profile}


FAKE = {
    1: {"entity_alias_readable": "Strawberry", "entity_alias_synonyms": "Strawberry, Strawberries", "category_readable": "Fruit",
        "molecules": [molecule(10, "Furaneol", "caramel@sweet@strawberry"), molecule(11, "Methyl cinnamate", "balsamic@fruity"),
                      molecule(12, "Linalool", "floral@citrus"), molecule(13, "Hexanal", "green@grass")]},
    2: {"entity_alias_readable": "Basil", "entity_alias_synonyms": "Basil", "category_readable": "Herb",
        "molecules": [molecule(11, "Methyl cinnamate", "balsamic@fruity"), molecule(12, "Linalool", "floral@citrus"), molecule(14, "Eugenol", "clove@spicy")]},
    3: {"entity_alias_readable": "Cocoa", "entity_alias_synonyms": "Cocoa, Cacao", "category_readable": "Plant",
        "molecules": [molecule(20, "2,3-Dimethylpyrazine", "cocoa@roasted@nutty")]},
    4: {"entity_alias_readable": "Orange", "entity_alias_synonyms": "Orange, Sweet Orange", "category_readable": "Fruit",
        "molecules": [molecule(12, "Linalool", "floral@citrus"), molecule(21, "Limonene", "citrus@orange")]},
    6: {"entity_alias_readable": "Passion Fruit", "entity_alias_synonyms": "Passion Fruit", "category_readable": "Fruit",
        "molecules": [molecule(30, "Ethyl hexanoate", "fruity@sweet")]},
}


class FakeReply(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_open(request, timeout=0):
    ident = int(request.full_url.rsplit("=", 1)[1])
    if ident not in FAKE:
        raise urllib.error.HTTPError(request.full_url, 404, "Not found", {}, None)
    return FakeReply(json.dumps(FAKE[ident]).encode())


class FlavorDBTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.cache = patch.object(f, "CACHE", Path(self.temp.name) / "flavordb2.json")
        self.cache.start()
        f._INDEX.clear()
        f._INDEX["stamp"] = None
        f.STATUS["estado"] = "inactivo"
        f.sync(max_id=8, pause=0, opener=fake_open)

    def tearDown(self):
        self.cache.stop()
        self.temp.cleanup()

    def test_descarga_reducida_y_reanudable(self):
        data = json.loads(f.CACHE.read_text(encoding="utf-8"))
        self.assertEqual(sorted(data["entidades"]), ["1", "2", "3", "4", "6"])
        self.assertEqual(data["moleculas"]["12"]["perfil"], ["floral", "citrus"])
        self.assertEqual(f.status()["entidades"], 5)
        self.assertEqual(f.STATUS["estado"], "listo")
        calls = []
        f.sync(max_id=8, pause=0, opener=lambda r, timeout=0: calls.append(r) or fake_open(r))
        self.assertEqual(calls, [])  # ya descargado: no repite peticiones

    def test_busca_en_espanol_y_con_texto_de_receta(self):
        self.assertEqual(f.resolve("Fresa")["nombre"], "Strawberry")
        self.assertEqual(f.resolve("Puré de maracuyá 100 %")["nombre"], "Passion Fruit")
        self.assertEqual(f.resolve("cacao en polvo")["nombre"], "Cocoa")
        self.assertEqual(f.resolve("Basil")["nombre"], "Basil")
        self.assertFalse(f.resolve("Gelatina")["encontrado"])

    def test_combinan_por_aroma_compartido_y_por_clasico(self):
        r = f.combine(["fresa", "albahaca"], maridaje)
        pair = r["parejas"][0]
        self.assertEqual(pair["compartidas"], 2)
        self.assertEqual(pair["veredicto"], "si")
        self.assertIn("floral", pair["notas_comunes"])
        r = f.combine(["chocolate negro", "naranja"], maridaje)
        self.assertEqual(r["parejas"][0]["principio"], "tradicion")
        self.assertEqual(r["parejas"][0]["veredicto"], "si")
        r = f.combine(["cacao", "fresa", "albahaca"], maridaje)
        self.assertEqual(len(r["parejas"]), 3)
        self.assertIn(r["conjunto"], ("si", "probable", "posible", "arriesgado"))

    def test_sin_copia_lo_dice(self):
        f.CACHE.unlink()
        f._INDEX["stamp"] = None
        r = f.combine(["fresa", "albahaca"], maridaje)
        self.assertFalse(r["copia"])
        self.assertEqual(r["parejas"][0]["veredicto"], "si")  # la base propia sigue respondiendo (clásico de aroma)

    def test_sin_conexion_deja_error_claro(self):
        f.CACHE.unlink()
        f._INDEX["stamp"] = None
        f.STATUS["estado"] = "inactivo"
        def offline(request, timeout=0):
            raise urllib.error.URLError("sin red")
        with patch.object(f.time, "sleep"):
            f.sync(max_id=20, pause=0, opener=offline)
        self.assertEqual(f.STATUS["estado"], "error")
        self.assertIn("Sin conexión", f.STATUS["error"])


if __name__ == "__main__":
    unittest.main()
