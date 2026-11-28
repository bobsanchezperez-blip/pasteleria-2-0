"""Pruebas del profesor virtual: fuentes contrastadas, puente con BrainSpark y progreso."""
import io
import json
import tempfile
import threading
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import profesor as p
import servidor_codex as app


class FakeResponse(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Temp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = patch.object(p, "PROGRESS", Path(self.tmp.name, "progreso.json"))
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()


class Fuentes(Temp):
    def test_corpus_solo_contrastado(self):
        passages, _ = p.corpus()
        kinds = {x["id"].split(":")[0] for x in passages}
        self.assertTrue({"ficha", "glosario", "metodo", "material", "marca"} <= kinds)
        self.assertNotIn("maridaje", kinds)   # compuestos orientativos: fuera
        self.assertNotIn("magnier", kinds)    # OCR sin verificar: fuera
        for x in passages:
            self.assertTrue(x["origen"], x["id"])

    def test_busqueda_por_leccion_y_pregunta(self):
        hits = p.search("", {"tipo": "tecnica", "ref": "Gelatina hidratada", "titulo": "Gelatina hidratada"})
        self.assertIn("glosario:Gelatina hidratada", [h["id"] for h in hits[:3]])
        hits = p.search("temperatura del cremoso de miel")
        self.assertTrue(hits[0]["id"].startswith("ficha:P20-01"))
        self.assertLessEqual(len(hits), p.MAX_SOURCES)


class Puente(Temp):
    def test_envia_fuentes_a_brainspark_y_guarda_progreso(self):
        sent = {}

        def opener(req, timeout=0):
            sent.update(json.loads(req.data))
            return FakeResponse(json.dumps({"ok": True, "modo": "corregir", "texto": "Bien [F1].", "veredicto": "correcta", "puntos": 9,
                                            "fuentes": [{"id": "F1", "ref": sent["fuentes"][0]["id"], "titulo": "x", "origen": "y"}],
                                            "citas": [{"id": "F1", "ref": sent["fuentes"][0]["id"], "titulo": "x", "origen": "y"}]}).encode())
        lesson = {"tipo": "tecnica", "ref": "Mousse", "titulo": "Mousse"}
        out = p.ask({"modo": "corregir", "leccion": lesson, "curso": "entremets", "respuesta_alumno": "Se aligera con nata",
                     "examen": {"pregunta": "¿Qué es una mousse?", "respuesta_correcta": "Preparación aireada"}}, opener=opener)
        self.assertEqual(sent["producto"], "pasteleria_2_0")
        self.assertTrue(sent["fuentes"])
        self.assertTrue(out["citas"][0]["texto"])  # el texto de la fuente vuelve para mostrarlo
        prog = p.progress("yo")["entremets"]["tecnica:Mousse"]
        self.assertEqual((prog["intentos"], prog["mejor"], prog["aciertos"]), (1, 9, 1))

    def test_sin_brainspark_no_improvisa(self):
        def down(req, timeout=0):
            raise urllib.error.URLError("refused")
        out = p.ask({"modo": "libre", "pregunta": "¿cómo hidrato la gelatina?"}, opener=down)
        self.assertEqual(out["motivo"], "brainspark_offline")
        self.assertIn("literalmente", out["texto"])
        out = p.ask({"modo": "libre", "pregunta": "zzzz qwerty"}, opener=down)
        self.assertIn("No tengo datos contrastados", out["texto"])
        with self.assertRaises(ValueError):
            p.ask({"modo": "libre", "pregunta": " "}, opener=down)


class Voz(Temp):
    def test_hablar_y_escuchar(self):
        sent = {}

        def opener(req, timeout=0):
            sent["url"], sent["data"], sent["ct"] = req.full_url, req.data, req.headers.get("Content-type")
            if req.full_url.endswith("/api/profesor/voz"):
                return FakeResponse(b"RIFF....WAVE")
            return FakeResponse(json.dumps({"ok": True, "texto": "¿A qué temperatura glaseo?"}).encode())
        self.assertEqual(p.speak("Calienta a 82 °C [F1].", "es", opener=opener), b"RIFF....WAVE")
        self.assertEqual(json.loads(sent["data"])["idioma"], "es")
        self.assertEqual(p.listen(b"audio", "audio/webm", "es", opener=opener), "¿A qué temperatura glaseo?")
        self.assertIn("idioma=es", sent["url"])
        self.assertEqual(sent["ct"], "audio/webm")

        def no_voice(req, timeout=0):
            raise urllib.error.HTTPError(req.full_url, 415, "x", {}, io.BytesIO(b'{"error":"solo es"}'))
        with self.assertRaises(ValueError):
            p.speak("Hello", "en", opener=no_voice)

        def down(req, timeout=0):
            raise urllib.error.URLError("refused")
        with self.assertRaises(RuntimeError):
            p.speak("Hola", "es", opener=down)
        with self.assertRaises(RuntimeError):
            p.listen(b"x", "audio/webm", "es", opener=down)

    def test_comentar_usa_la_ficha(self):
        sent = {}

        def opener(req, timeout=0):
            sent.update(json.loads(req.data))
            return FakeResponse(json.dumps({"ok": True, "modo": "comentar", "texto": "x [F1].", "fuentes": [], "citas": []}).encode())
        p.ask({"modo": "comentar", "pregunta": "Calienta a 82 °C (Cremoso de miel): 91 °C para un objetivo de 82 °C.",
               "leccion": {"tipo": "ficha", "ref": "P20-01", "titulo": "Cremoso de miel"}}, opener=opener)
        self.assertEqual(sent["modo"], "comentar")
        self.assertTrue(sent["fuentes"][0]["id"].startswith("ficha:P20-01"))


class Rutas(Temp):
    @classmethod
    def setUpClass(cls):
        app.Handler.token = "token-profesor"
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_rutas(self):
        with patch.object(p, "status", lambda: {"ok": False, "url": "x"}):
            data = json.loads(urlopen(self.base + "/api/profesor/estado", timeout=10).read())
        self.assertIn("progreso", data)
        page = urlopen(self.base + "/escuela", timeout=10).read().decode("utf-8")
        self.assertIn('id="tutor"', page)
        with self.assertRaises(HTTPError) as ctx:
            urlopen(Request(self.base + "/api/profesor", data=b'{"modo":"libre","pregunta":"x"}', method="POST",
                            headers={"Content-Type": "application/json", "X-Bobmoulds-Token": "malo",
                                     "Origin": "http://127.0.0.1:8765"}), timeout=10)
        self.assertEqual(ctx.exception.code, 403)

    def test_rutas_de_voz(self):
        def post(path, data, ctype, extra=None):
            headers = {"Content-Type": ctype, "X-Bobmoulds-Token": "token-profesor", "Origin": "http://127.0.0.1:8765"}
            headers.update(extra or {})
            return urlopen(Request(self.base + path, data=data, method="POST", headers=headers), timeout=10)
        with patch.object(p, "speak", lambda text, lang="es": b"RIFFxxxxWAVE"):
            r = post("/api/profesor/voz", b'{"texto":"Hola","idioma":"es"}', "application/json")
            self.assertEqual(r.headers["Content-Type"], "audio/wav")
            self.assertEqual(r.read(), b"RIFFxxxxWAVE")
        with patch.object(p, "listen", lambda audio, ct, lang="es": "hola " + lang + " " + ct):
            out = json.loads(post("/api/profesor/escucha", b"\x1aE\xdf\xa3", "audio/webm", {"X-Idioma": "fr"}).read())
            self.assertEqual(out["texto"], "hola fr audio/webm")
        page = urlopen(self.base + "/vr", timeout=10).read().decode("utf-8")
        self.assertIn('id="pref-voz"', page)
        js = urlopen(self.base + "/vr/app.js", timeout=10).read().decode("utf-8")
        for name in ("function buildAvatar", "function loadGLB", "avatarPoint(st.glow)", "onSelect: () => profListen()", "/vr/avatar/profesor.glb"):
            self.assertIn(name, js)
        glb = urlopen(self.base + "/vr/avatar/profesor.glb", timeout=10)
        self.assertEqual(glb.headers["Content-Type"], "model/gltf-binary")
        self.assertEqual(glb.read(4), b"glTF")


if __name__ == "__main__":
    unittest.main()
