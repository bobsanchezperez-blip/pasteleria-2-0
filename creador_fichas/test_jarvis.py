"""BrainSpark como asistente (modo JARVIS): contexto de la página, respuesta en JSON y acciones validadas."""
import io
import json
import unittest

import jarvis

VISTA = {"seccion": "bombon", "titulo": "Diseña tu bombón", "texto": "Diseña tu bombón",
         "secciones": [{"id": "bombon", "nombre": "Diseña tu bombón"}, {"id": "parametrico", "nombre": "Tarta paramétrica"}],
         "controles": [{"k": "rl-cav", "tipo": "lista", "etiqueta": "Molde: número de cavidades", "valor": "1 cavidad", "opciones": ["1 cavidad", "6 cavidades"]},
                       {"k": "rl-car-relieve", "tipo": "numero", "etiqueta": "Sobrerrelieve", "valor": "2", "min": "0.5", "max": "4"},
                       {"k": "malo key!", "tipo": "boton", "etiqueta": "x"}]}


class Respuesta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener_que_responde(texto, guardar=None, investiga=None):
    def opener(req, timeout=0):
        data = json.loads(req.data)
        if guardar is not None:
            guardar.append((req.full_url, data))
        if req.full_url.endswith("/api/pasteleria/investiga"):
            return Respuesta(json.dumps(investiga or {"ok": False, "error": "sin red"}).encode())
        return Respuesta(json.dumps({"answer": texto}).encode())
    return opener


class Jarvis(unittest.TestCase):
    def test_el_mensaje_lleva_lo_que_hay_en_pantalla(self):
        msg, claves, secciones = jarvis.build_message("pon 6 cavidades", VISTA, [{"yo": "hola", "bs": "Hola"}])
        self.assertIn("rl-cav [lista] «Molde: número de cavidades» = 1 cavidad", msg)
        self.assertIn("(de 0.5 a 4)", msg)
        self.assertIn("Usuario: pon 6 cavidades", msg)
        self.assertEqual(claves, {"rl-cav", "rl-car-relieve"})
        self.assertEqual(secciones, {"bombon", "parametrico"})

    def test_acciones_validas_y_descarta_las_inventadas(self):
        texto = 'Claro. ```json\n{"di": "Pongo 6 cavidades y abro la tarta.", "acciones": [' \
                '{"tipo": "poner", "control": "rl-cav", "valor": "6 cavidades"}, {"tipo": "poner", "control": "no-existe", "valor": 1},' \
                '{"tipo": "navegar", "seccion": "parametrico"}, {"tipo": "navegar", "seccion": "hackeo"},' \
                '{"tipo": "temporizador", "segundos": 300, "etiqueta": "bizcocho"}, {"tipo": "borrar_todo"}]}\n```'
        out = jarvis.ask({"texto": "pon 6 cavidades", "vista": VISTA}, opener=opener_que_responde(texto))
        self.assertEqual(out["di"], "Pongo 6 cavidades y abro la tarta.")
        self.assertEqual([a["tipo"] for a in out["acciones"]], ["poner", "navegar", "temporizador"])

    def test_si_responde_en_prosa_lo_dice_sin_acciones(self):
        out = jarvis.ask({"texto": "¿qué es un sablé?", "vista": VISTA}, opener=opener_que_responde("Un **sablé** es una masa quebrada."))
        self.assertEqual(out, {"di": "Un sablé es una masa quebrada.", "acciones": []})

    def test_usa_la_ruta_corta_con_sistema_y_frase(self):
        enviados = []
        jarvis.ask({"texto": "pon 6 cavidades", "vista": VISTA}, opener=opener_que_responde('{"di": "Vale", "acciones": []}', enviados))
        url, data = enviados[0]
        self.assertTrue(url.endswith("/api/pasteleria/asistente"))
        self.assertEqual(data["mensaje"], "pon 6 cavidades")
        self.assertIn("rl-cav", data["sistema"])

    def test_si_brainspark_no_tiene_la_ruta_usa_el_chat(self):
        import urllib.error
        enviados = []

        def opener(req, timeout=0):
            enviados.append(req.full_url)
            if req.full_url.endswith("/api/pasteleria/asistente"):
                raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)
            return Respuesta(json.dumps({"answer": '{"di": "Hecho", "acciones": []}'}).encode())
        self.assertEqual(jarvis.ask({"texto": "hola", "vista": VISTA}, opener=opener)["di"], "Hecho")
        self.assertTrue(enviados[-1].endswith("/api/chat"))

    def test_investigar_responde_con_fuentes(self):
        fuente = {"ok": True, "answer": "Unos 25 €/kg [1].", "fuentes": [{"n": 1, "titulo": "Tienda", "url": "https://t.example/p"}]}
        out = jarvis.ask({"texto": "¿a cuánto está el pistacho?", "vista": VISTA},
                         opener=opener_que_responde('{"di": "Lo busco.", "acciones": [{"tipo": "investigar", "pregunta": "precio pistacho kg"}]}', investiga=fuente))
        self.assertEqual(out["di"], "Unos 25 €/kg [1].")
        self.assertEqual(out["fuentes"][0]["url"], "https://t.example/p")
        self.assertEqual(out["acciones"], [])

    def test_sin_texto_o_sin_brainspark(self):
        with self.assertRaises(ValueError):
            jarvis.ask({"texto": "  ", "vista": VISTA})

        def caido(req, timeout=0):
            raise OSError("apagado")
        with self.assertRaises(RuntimeError):
            jarvis.ask({"texto": "hola", "vista": VISTA}, opener=caido)


if __name__ == "__main__":
    unittest.main()
