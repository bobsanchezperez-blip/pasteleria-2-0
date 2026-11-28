"""Pruebas de la puerta Wi-Fi de las Quest (vr/servidor_red.py): solo lectura salvo el profesor."""
import json
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import profesor as p
import servidor_codex as app

sys.path.insert(0, str(Path(__file__).resolve().parent / "vr"))
import servidor_red as red  # noqa: E402


class PuertaWifi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.Handler.token = "token-real"
        cls.back = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.back.serve_forever, daemon=True).start()
        cls.patch = patch.object(red, "BACKEND", ("127.0.0.1", cls.back.server_port)); cls.patch.start()
        red._REAL["token"] = ""
        cls.front = red.ThreadingHTTPServer(("127.0.0.1", 0), red.Handler)  # sin TLS en la prueba
        threading.Thread(target=cls.front.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:" + str(cls.front.server_port)

    @classmethod
    def tearDownClass(cls):
        for s in (cls.front, cls.back):
            s.shutdown(); s.server_close()
        cls.patch.stop()

    def post(self, path, data, ctype="application/json", extra=None):
        h = {"Content-Type": ctype, "X-Bobmoulds-Token": "red"}; h.update(extra or {})
        return urlopen(Request(self.base + path, data=data, method="POST", headers=h), timeout=10)

    def test_pagina_sin_token_real_y_avatar(self):
        page = urlopen(self.base + "/vr", timeout=10).read().decode("utf-8")
        self.assertNotIn("token-real", page)
        self.assertIn('content="red"', page)
        glb = urlopen(self.base + "/vr/avatar/profesor.glb", timeout=10)
        self.assertEqual(glb.read(4), b"glTF")

    def test_profesor_si_edicion_no(self):
        with patch.object(p, "speak", lambda text, lang="es": b"RIFFxxxxWAVE"):
            self.assertEqual(self.post("/api/profesor/voz", b'{"texto":"Hola","idioma":"es"}').read(), b"RIFFxxxxWAVE")
        with patch.object(p, "listen", lambda audio, ct, lang="es": "hola " + lang):
            out = json.loads(self.post("/api/profesor/escucha", b"\x1aE", "audio/webm", {"X-Idioma": "fr"}).read())
            self.assertEqual(out["texto"], "hola fr")
        with self.assertRaises(HTTPError) as ctx:
            self.post("/api/fichas", b"{}")
        self.assertEqual(ctx.exception.code, 403)


if __name__ == "__main__":
    unittest.main()
