"""Bombón arquitectónico · análisis automático: sin red real (todas las respuestas externas son simuladas)."""

import io
import json
import math
import subprocess
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlsplit

import edificio_auto as ea

JPG = "data:image/jpeg;base64," + __import__("base64").b64encode(b"\xff\xd8\xff" + b"0" * 4000).decode()
LAT, LON = 27.797073, -17.99205


class Respuesta(io.BytesIO):
    def __init__(self, body: bytes, tipo: str):
        super().__init__(body)
        self.headers = {"Content-Type": tipo}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def overpass(*anillos, tags=None):
    elementos = []
    for i, anillo in enumerate(anillos):
        geom = [{"lat": LAT + dy / 6378137 * 180 / math.pi, "lon": LON + dx / (6378137 * math.cos(math.radians(LAT))) * 180 / math.pi}
                for dx, dy in anillo]
        elementos.append({"type": "way", "id": 100 + i, "tags": (tags or [{}] * len(anillos))[i] | {"building": "yes"},
                          "geometry": geom + geom[:1]})
    return json.dumps({"elements": elementos}).encode()


class Geometria(unittest.TestCase):
    def test_proyeccion_local_en_metros(self):
        x, y = ea.a_metros(LAT + 0.0001, LON + 0.0001, LAT, LON)
        self.assertAlmostEqual(y, 11.13, delta=0.05)
        self.assertAlmostEqual(x, 11.13 * math.cos(math.radians(LAT)), delta=0.05)

    def test_contornos_ordenados_el_que_contiene_el_punto_primero(self):
        lejos = [(30, 30), (40, 30), (40, 40), (30, 40)]
        hotel = [(-10, -2), (6, -2), (11, 3), (-10, 3)]
        cands = ea.contornos(json.loads(overpass(lejos, hotel, tags=[{}, {"name": "Hotel", "building:levels": "2", "height": "7 m"}])), LAT, LON)
        self.assertEqual(cands[0]["nombre"], "Hotel")
        self.assertTrue(cands[0]["contiene_punto"])
        self.assertEqual(cands[0]["plantas"], 2)
        self.assertEqual(cands[0]["altura_m"], 7.0)
        self.assertEqual(len(cands[0]["planta"]), 4)          # sin el punto de cierre repetido
        self.assertAlmostEqual(cands[0]["planta"][1][0], 6, delta=0.05)
        self.assertAlmostEqual(cands[0]["area_m2"], 92.5, delta=1)

    def test_relacion_con_anillo_exterior(self):
        datos = {"elements": [{"type": "relation", "id": 1, "tags": {"building": "yes"}, "members": [
            {"role": "outer", "geometry": [{"lat": LAT, "lon": LON}, {"lat": LAT, "lon": LON + 0.0002},
                                          {"lat": LAT + 0.0002, "lon": LON + 0.0002}, {"lat": LAT, "lon": LON}]},
            {"role": "inner", "geometry": [{"lat": LAT, "lon": LON}]}]}]}
        self.assertEqual(len(ea.contornos(datos, LAT, LON)), 1)

    def test_vista_aerea_cubre_los_metros_pedidos(self):
        q = parse_qs(urlsplit(ea.url_aerea(LAT, LON, 120, 1024)).query)
        x0, y0, x1, y1 = map(float, q["bbox"][0].split(","))
        self.assertAlmostEqual((x1 - x0) * math.cos(math.radians(LAT)), 120, delta=0.1)
        self.assertEqual(q["size"], ["1024,1024"])
        self.assertEqual(q["bboxSR"], ["3857"])


class Identificar(unittest.TestCase):
    def setUp(self):
        self.which = mock.patch.object(ea.shutil, "which", return_value="codex")
        self.which.start()

    def tearDown(self):
        self.which.stop()

    def correr(self, salida, code=0):
        llamadas = []

        def runner(cmd, **kw):
            llamadas.append((cmd, kw))
            return subprocess.CompletedProcess(cmd, code, stdout=json.dumps(salida), stderr="")
        return llamadas, runner

    def test_codex_con_busqueda_web_y_esquema(self):
        salida = {"identificado": True, "nombre": "Hotel Puntagrande", "direccion": "Las Puntas", "municipio": "La Frontera",
                  "pais": "España", "lat": LAT, "lon": LON, "confianza": 0.9, "plantas": 2, "altura_m": 7.5, "tejado": "plano",
                  "descripcion": "", "fuentes": [{"titulo": "Web", "url": "https://hotelpuntagrande.com"}, {"titulo": "x", "url": "javascript:alert(1)"}],
                  "busqueda_videos": "Hotel Puntagrande dron", "dudas": ""}
        llamadas, runner = self.correr(salida)
        r = ea.identificar({"imagen": JPG, "pista": "El Hierro"}, runner=runner)
        cmd, kw = llamadas[0]
        self.assertIn('web_search="live"', cmd)
        self.assertIn("--output-schema", cmd)
        self.assertIn("read-only", cmd)
        self.assertIn("El Hierro", kw["input"])
        self.assertTrue(r["identificado"])
        self.assertEqual(r["fuentes"], [{"titulo": "Web", "url": "https://hotelpuntagrande.com"}])   # sin enlaces peligrosos

    def test_sin_coordenadas_no_cuenta_como_identificado(self):
        _, runner = self.correr({"identificado": True, "nombre": "X", "lat": None, "lon": None, "confianza": 0.4, "fuentes": []})
        self.assertFalse(ea.identificar({"imagen": JPG}, runner=runner)["identificado"])

    def test_solo_con_el_nombre_del_edificio(self):
        llamadas, runner = self.correr({"identificado": True, "nombre": "Hotel Puntagrande", "lat": LAT, "lon": LON,
                                        "confianza": 0.8, "fuentes": []})
        r = ea.identificar({"edificio": "Hotel Puntagrande, El Hierro"}, runner=runner)
        cmd, kw = llamadas[0]
        self.assertFalse(any(c.startswith("--image") for c in cmd))
        self.assertIn("«Hotel Puntagrande, El Hierro»", kw["input"])
        self.assertIn("No hay foto", kw["input"])
        self.assertTrue(r["identificado"])

    def test_nombre_y_foto_la_foto_confirma(self):
        llamadas, runner = self.correr({"identificado": True, "nombre": "X", "lat": LAT, "lon": LON, "confianza": 0.8, "fuentes": []})
        ea.identificar({"edificio": "Hotel Puntagrande", "imagen": JPG}, runner=runner)
        cmd, kw = llamadas[0]
        self.assertTrue(any(c.startswith("--image") for c in cmd))
        self.assertIn("confirmar que es ese", kw["input"])

    def test_sin_foto_ni_nombre(self):
        with self.assertRaisesRegex(ValueError, "escribe qué edificio es"):
            ea.identificar({}, runner=None)

    def test_rechaza_fotos_que_no_son_imagen(self):
        for mala in ("", "data:text/html;base64,PGI+", "data:image/jpeg;base64,@@@"):
            with self.assertRaises(ValueError):
                ea.identificar({"imagen": mala}, runner=None)

    def test_error_de_codex(self):
        _, runner = self.correr({}, code=1)
        with self.assertRaises(RuntimeError):
            ea.identificar({"imagen": JPG}, runner=runner)


class Mapa(unittest.TestCase):
    def test_contorno_de_la_api_de_osm_y_aerea_por_teselas(self):
        # la API principal de OSM devuelve nodos y vías sueltos; Esri solo sirve teselas de 256 px
        d = lambda dx, dy: (LAT + dy / 6378137 * 180 / math.pi, LON + dx / (6378137 * math.cos(math.radians(LAT))) * 180 / math.pi)
        pts = [d(-10, -2), d(6, -2), d(11, 3), d(-10, 3)]
        api = {"elements": [{"type": "node", "id": i + 1, "lat": la, "lon": lo} for i, (la, lo) in enumerate(pts)]
               + [{"type": "way", "id": 50, "nodes": [1, 2, 3, 4, 1], "tags": {"building": "yes", "name": "Hotel", "building:levels": "2"}},
                  {"type": "way", "id": 51, "nodes": [1, 2], "tags": {"highway": "path"}}]}
        pedidas = []

        def opener(req, timeout):
            pedidas.append(req.full_url)
            if "map.json" in req.full_url:
                return Respuesta(json.dumps(api).encode(), "application/json")
            self.assertIn("/MapServer/tile/", req.full_url)
            return Respuesta(b"\xff\xd8" + b"1" * 3000, "image/jpeg")
        r = ea.mapa({"lat": LAT, "lon": LON, "lado_m": 160}, opener=opener)
        self.assertEqual([c["nombre"] for c in r["edificios"]], ["Hotel"])
        self.assertEqual(r["edificios"][0]["plantas"], 2)
        self.assertFalse(any("interpreter" in u for u in pedidas))        # Overpass solo si falla la API
        a = r["aerea"]
        self.assertEqual(len(a["teselas"]), len([u for u in pedidas if "/tile/" in u]))
        self.assertAlmostEqual(a["ancho_px"] * a["m_por_px"], 160, delta=1)   # cubre los metros pedidos
        self.assertLessEqual(a["ancho_px"] / 256, 5.5)
        xs = {t["x"] for t in a["teselas"]}; ys = {t["y"] for t in a["teselas"]}
        self.assertLessEqual(min(xs) * 256, a["origen_px"][0])
        self.assertGreaterEqual((max(xs) + 1) * 256, a["origen_px"][0] + a["ancho_px"])
        self.assertLessEqual(min(ys) * 256, a["origen_px"][1])

    def test_relacion_multipoligono_se_une_en_un_anillo(self):
        tramos = [[{"lat": 0, "lon": 0}, {"lat": 0, "lon": 1}], [{"lat": 1, "lon": 1}, {"lat": 0, "lon": 1}], [{"lat": 1, "lon": 1}, {"lat": 0, "lon": 0}]]
        anillo = ea.unir_tramos(tramos)
        self.assertEqual(len(anillo), 4)
        self.assertEqual(anillo[0], anillo[-1])

    def test_error_de_certificado_explica_como_arreglarlo(self):
        import ssl
        import urllib.error

        def opener(req, timeout):
            raise urllib.error.URLError(ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED]"))
        with self.assertRaisesRegex(RuntimeError, "certifi"):
            ea._get("https://commons.wikimedia.org/w/api.php", opener)

    def test_sin_red_devuelve_avisos_no_error(self):
        def opener(req, timeout):
            raise OSError("sin red")
        r = ea.mapa({"lat": LAT, "lon": LON}, opener=opener)
        self.assertEqual(r["edificios"], [])
        self.assertIsNone(r["aerea"])
        self.assertGreaterEqual(len(r["avisos"]), 2)
        self.assertTrue(any("sin red" in a for a in r["avisos"]))          # el motivo real llega al usuario

    def test_coordenadas_invalidas(self):
        for mal in ({}, {"lat": 200, "lon": 0}, {"lat": 0, "lon": 0}, {"lat": "a", "lon": 1}):
            with self.assertRaises(ValueError):
                ea.mapa(mal, opener=None)


class Medios(unittest.TestCase):
    def test_fotos_libres_de_commons_con_autor_y_licencia(self):
        api = {"query": {"pages": {
            "1": {"index": 1, "title": "File:Hotel.jpg", "imageinfo": [{"mime": "image/jpeg", "thumburl": "https://upload.wikimedia.org/a.jpg",
                  "descriptionurl": "https://commons.wikimedia.org/wiki/File:Hotel.jpg",
                  "extmetadata": {"Artist": {"value": "<a href='x'>Ana</a>"}, "LicenseShortName": {"value": "CC BY-SA 4.0"}}}]},
            "2": {"index": 2, "title": "File:Raro.jpg", "imageinfo": [{"mime": "image/jpeg", "thumburl": "https://evil.example/a.jpg"}]},
            "3": {"index": 3, "title": "File:Dron.webm", "imageinfo": [{"mime": "video/webm", "url": "https://upload.wikimedia.org/v.webm", "duration": 60}]}}}}

        def opener(req, timeout):
            if "api.php" in req.full_url:
                return Respuesta(json.dumps(api).encode(), "application/json")
            self.assertTrue(req.full_url.startswith("https://upload.wikimedia.org/"))
            return Respuesta(b"\xff\xd8" + b"2" * 3000, "image/jpeg")
        r = ea.medios({"nombre": "Hotel Puntagrande", "municipio": "El Hierro"}, opener=opener,
                      extraer=lambda url, dur: [{"segundo": 6, "imagen": "data:image/jpeg;base64,AA"}])
        self.assertEqual(len(r["fotos"]), 1)
        self.assertEqual(r["fotos"][0]["autor"], "Ana")
        self.assertEqual(r["fotos"][0]["licencia"], "CC BY-SA 4.0")
        self.assertEqual(len(r["videos"]), 1)
        self.assertEqual(len(r["videos"][0]["fotogramas"]), 1)


class Videos(unittest.TestCase):
    def test_solo_descarga_los_creative_commons(self):
        resultados = [
            {"title": "Dron libre", "webpage_url": "https://www.youtube.com/watch?v=aaa", "channel": "A", "duration": 90,
             "license": "Creative Commons Attribution license (reuse allowed)"},
            {"title": "Dron normal", "webpage_url": "https://www.youtube.com/watch?v=bbb", "channel": "B", "duration": 60},
        ]
        descargas = []

        def runner(cmd, **kw):
            if "--dump-json" in cmd:
                self.assertTrue(cmd[-1].startswith("ytsearch8:"))
                return subprocess.CompletedProcess(cmd, 0, stdout="\n".join(map(json.dumps, resultados)), stderr="")
            descargas.append(cmd[-1])
            destino = cmd[cmd.index("-o") + 1].replace("%(ext)s", "mp4")
            with open(destino, "wb") as f:
                f.write(b"video")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        with mock.patch.object(ea.shutil, "which", side_effect=lambda n: n):
            r = ea.videos({"nombre": "Hotel Puntagrande", "municipio": "El Hierro"}, runner=runner,
                          extraer=lambda ruta, dur: [{"segundo": 10, "imagen": "data:image/jpeg;base64,AA"}] * 3)
        self.assertEqual(descargas, ["https://www.youtube.com/watch?v=aaa"])
        libres = [v for v in r["videos"] if v["libre"]]
        self.assertEqual(len(libres), 1)
        self.assertEqual(len(libres[0]["fotogramas"]), 3)
        self.assertEqual([v for v in r["videos"] if not v["libre"]][0]["fotogramas"], [])

    def test_sin_yt_dlp_explica_como_instalarlo(self):
        with mock.patch.object(ea.shutil, "which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "winget install yt-dlp"):
                ea.videos({"nombre": "Hotel"}, runner=None)

    def test_la_consulta_no_puede_inyectar_opciones(self):
        vistos = []

        def runner(cmd, **kw):
            vistos.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        with mock.patch.object(ea.shutil, "which", side_effect=lambda n: n):
            ea.videos({"consulta": "--exec calc.exe; rm -rf"}, runner=runner)
        self.assertTrue(vistos[0][-1].startswith("ytsearch8:"))
        self.assertNotIn(";", vistos[0][-1])


class Vistas(unittest.TestCase):
    def test_clasifica_y_valida_la_fachada(self):
        salida = {"vistas": [
            {"indice": 0, "vista": "frontal", "es_este_edificio": True, "calidad": 0.9, "nota": "",
             "fachada": {"contorno": [[0.05, 0.85], [0.95, 0.85], [1.4, 0.3], [0.5, 0.1]],
                         "huecos": [{"u": 0.1, "v": 0.4, "w": 0.05, "h": 0.1, "tipo": "ventana"}, {"u": 0.2, "v": 0.2, "w": 0, "h": 0.1, "tipo": "x"}],
                         "ancho_m": 18, "alto_m": None}},
            {"indice": 1, "vista": "superior", "es_este_edificio": True, "calidad": 0.7, "nota": "", "fachada": {"contorno": [[0, 0]]}},
            {"indice": 7, "vista": "frontal", "es_este_edificio": True, "calidad": 1, "nota": "", "fachada": None},
            {"indice": 0, "vista": "otra", "es_este_edificio": False, "calidad": 0, "nota": "", "fachada": None}]}
        llamadas = []

        def runner(cmd, **kw):
            llamadas.append((cmd, kw))
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(salida), stderr="")
        with mock.patch.object(ea.shutil, "which", return_value="codex"):
            r = ea.vistas({"imagenes": [JPG, JPG], "nombre": "Hotel Puntagrande", "plantas": 2}, runner=runner)
        cmd, kw = llamadas[0]
        self.assertEqual(sum(c.startswith("--image=") for c in cmd), 2)
        self.assertIn("plantas: 2", kw["input"])
        self.assertNotIn('web_search="live"', cmd)           # revisar fotos no necesita internet
        self.assertEqual([v["indice"] for v in r["vistas"]], [0, 1])   # sin índices inventados ni repetidos
        f = r["vistas"][0]["fachada"]
        self.assertEqual(f["contorno"][2], [1.0, 0.3])        # recortado a la imagen
        self.assertEqual(len(f["huecos"]), 1)                 # sin huecos vacíos
        self.assertEqual(f["ancho_m"], 18)
        self.assertIsNone(r["vistas"][1]["fachada"])          # solo las frontales llevan fachada
        self.assertIsNone(r["vistas"][0]["centro"])           # el centro solo se pide en las vistas superiores

    def test_detalles_marcos_y_material(self):
        salida = {"vistas": [{"indice": 0, "vista": "frontal", "es_este_edificio": True, "calidad": 0.9, "nota": "", "fachada": {
            "contorno": [[0.05, 0.85], [0.95, 0.85], [0.95, 0.3], [0.05, 0.3]],
            "huecos": [{"u": 0.1, "v": 0.4, "w": 0.05, "h": 0.1, "tipo": "ventana", "marco": True}],
            "detalles": [{"tipo": "saliente", "contorno": [[0.3, 0.85], [0.5, 0.85], [0.5, 0.55], [0.3, 0.55]], "nivel": 7},
                         {"tipo": "cornisa", "contorno": [[0.1, 0.3], [0.1, 0.3], [0.1, 0.3]], "nivel": 1},   # sin área
                         {"tipo": "torre", "contorno": [[0, 0], [1, 0], [1, 1]], "nivel": 1}],                # tipo inventado
            "material": "piedra", "ancho_m": None, "alto_m": None}}]}
        with mock.patch.object(ea.shutil, "which", return_value="codex"):
            r = ea.vistas({"imagenes": [JPG]}, runner=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(salida), stderr=""))
        f = r["vistas"][0]["fachada"]
        self.assertTrue(f["huecos"][0]["marco"])
        self.assertEqual([d["tipo"] for d in f["detalles"]], ["saliente"])
        self.assertEqual(f["detalles"][0]["nivel"], 3)          # nivel acotado a 1–3
        self.assertEqual(f["material"], "piedra")

    def test_el_esquema_pide_detalles_y_material(self):
        props = ea.ESQUEMA_VISTAS["properties"]["vistas"]["items"]["properties"]["fachada"]["anyOf"][1]["properties"]
        self.assertIn("detalles", props)
        self.assertIn("material", props)
        self.assertIn("marco", props["huecos"]["items"]["required"])

    def test_centro_del_edificio_en_la_vista_superior(self):
        salida = {"vistas": [{"indice": 0, "vista": "superior", "es_este_edificio": True, "calidad": 0.8, "nota": "",
                              "centro": {"u": 0.62, "v": 1.4}, "fachada": None}]}
        with mock.patch.object(ea.shutil, "which", return_value="codex"):
            r = ea.vistas({"imagenes": [JPG]}, runner=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(salida), stderr=""))
        self.assertEqual(r["vistas"][0]["centro"], {"u": 0.62, "v": 1.0})
        self.assertIn("centro", ea.ESQUEMA_VISTAS["properties"]["vistas"]["items"]["required"])

    def test_sin_imagenes(self):
        for mal in ({}, {"imagenes": []}, {"imagenes": "x"}):
            with self.assertRaises(ValueError):
                ea.vistas(mal, runner=None)


class Acciones(unittest.TestCase):
    def test_accion_desconocida(self):
        for mal in ({"accion": "borrar"}, [], {"accion": "__init__"}):
            with self.assertRaises(ValueError):
                ea.handle(mal)

    def test_contrastar_usa_brainspark(self):
        preguntas = []
        r = ea.contrastar({"nombre": "Hotel Puntagrande", "municipio": "La Frontera"},
                          investigar=lambda q: preguntas.append(q) or {"respuesta": "ok", "fuentes": []})
        self.assertEqual(r["respuesta"], "ok")
        self.assertIn("Hotel Puntagrande", preguntas[0])


if __name__ == "__main__":
    unittest.main()
