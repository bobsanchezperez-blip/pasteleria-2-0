"""Reglas de seguridad del Bloque 1: una prueba por regla.

- Servidor local (servidor_codex): sólo responde a su nombre local y comprueba quién escribe antes de leer.
- Portal compartido: qué ve una cuenta de lectura, qué puede hacer un editor remoto, límites y cabeceras.
"""
import gzip
import http.client
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

import portal_compartido as portal
import servidor_codex as app

TOKEN = "t" * 43
RUTA_PRIVADA = "C:\\Users\\alguien\\Downloads\\moldboxer"


def pedir(port, method, path, headers=None, body=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        return response.status, {k.lower(): v for k, v in response.getheaders()}, response.read()
    finally:
        conn.close()


class ServidorLocal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.Handler.token = TOKEN
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.port = cls.server.server_port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_rechaza_un_host_ajeno_en_lectura(self):
        for path in ("/catalogo", "/api/escandallo", "/api/buscar", "/fichas"):
            status, _, body = pedir(self.port, "GET", path, {"Host": "web-maliciosa.example:" + str(self.port)})
            self.assertEqual(status, 403, path)
            self.assertNotIn(TOKEN.encode(), body)

    def test_acepta_su_nombre_local(self):
        for host in ("127.0.0.1", "localhost", "LOCALHOST"):
            status, _, _ = pedir(self.port, "GET", "/api/buscar", {"Host": host + ":" + str(self.port)})
            self.assertEqual(status, 200, host)
        self.assertEqual(pedir(self.port, "GET", "/api/buscar", {"Host": "127.0.0.1:1"})[0], 403)

    def test_rechaza_un_host_ajeno_en_escritura(self):
        origin = "http://" + app.HOST + ":" + str(app.PORT)
        # Se usa un cálculo de Panadería: aunque la regla fallase, esta petición no guarda nada en el proyecto.
        status, _, _ = pedir(self.port, "POST", "/api/panaderia", {
            "Host": "web-maliciosa.example", "Origin": origin, "X-Bobmoulds-Token": TOKEN,
            "Content-Type": "application/json"}, b'{"accion": "agua"}')
        self.assertEqual(status, 403)

    def test_comprueba_origen_y_token_antes_de_leer_el_cuerpo(self):
        # Anuncia 100 MB y no envía nada: si el servidor esperase el cuerpo, la petición no terminaría.
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.putrequest("POST", "/api/taller")
            conn.putheader("Content-Type", "application/json")
            conn.putheader("Content-Length", "100000000")
            conn.putheader("Origin", "http://otra-web.example")
            conn.endheaders()
            self.assertEqual(conn.getresponse().status, 403)
        finally:
            conn.close()


class Trasero(BaseHTTPRequestHandler):
    """Servidor local de mentira: devuelve lo que devolvería el real, con datos privados reconocibles."""
    escrituras = []
    relleno = ""

    def log_message(self, *args):
        return

    def responder(self, payload, content_type, comprimir=False):
        if comprimir:
            payload = gzip.compress(payload)
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        if comprimir:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = self.path.split("?")[0]
        obrador = {"fichas": {"P20-01": {"estado": "ensayo", "notas": [{"texto": "nota interna"}]}}, "moldes": [],
                   "carpeta_moldes": RUTA_PRIVADA, "estados": {}, "silicona_eur_g": 0.02}
        if path == "/api/obrador":
            self.responder(json.dumps(obrador).encode(), "application/json; charset=utf-8", comprimir=True)
        elif path == "/api/vr/datos":
            self.responder(json.dumps({"fichas": [], "obrador": obrador}).encode(), "application/json; charset=utf-8")
        elif path.startswith("/api/"):
            self.responder(b'{"dato": "coste privado"}', "application/json; charset=utf-8")
        else:
            page = '<html><head><meta name="bobmoulds-token" content="' + TOKEN + '"></head><body><!--__PROFILE_CONTROL__-->ok' + Trasero.relleno + '</body></html>'
            self.responder(page.encode(), "text/html; charset=utf-8")

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        Trasero.escrituras.append((self.path, body))
        self.responder(b'{"ok": true}', "application/json; charset=utf-8")


class Portal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.store = portal.AccessStore(Path(cls.tmp.name) / "access.sqlite3")
        for name, role in (("jefa", "admin"), ("edita", "editor"), ("visita", "viewer")):
            cls.store.create_user(name, "clave-larga-de-" + name, role)
        cls.back = ThreadingHTTPServer(("127.0.0.1", 0), Trasero)
        threading.Thread(target=cls.back.serve_forever, daemon=True).start()
        cls.patch = patch.object(portal, "BACKEND_PORT", cls.back.server_port)
        cls.patch.start()
        portal.PortalHandler.store = cls.store
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), portal.PortalHandler)
        cls.port = cls.server.server_port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()
        cls.back.shutdown(); cls.back.server_close()
        cls.patch.stop()
        cls.store.db.close()
        cls.tmp.cleanup()

    def setUp(self):
        portal.PortalHandler.failures = portal.Limiter()
        portal.PortalHandler.requests = portal.Limiter()
        Trasero.escrituras.clear()

    def sesion(self, name):
        user = self.store.authenticate(name, "clave-larga-de-" + name)
        return "bm_session=" + self.store.create_session(user["id"])[0]

    def get(self, path, cookie=None, headers=None):
        h = dict(headers or {})
        if cookie:
            h["Cookie"] = cookie
        return pedir(self.port, "GET", path, h)

    def post_json(self, path, cookie, data):
        return pedir(self.port, "POST", path, {"Cookie": cookie, "Content-Type": "application/json"}, json.dumps(data).encode())

    def login(self, name, password, ip=None):
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        if ip:
            headers["CF-Connecting-IP"] = ip
        return pedir(self.port, "POST", "/auth/login", headers, urlencode({"username": name, "password": password}).encode())[0]

    # --- Sin sesión no se ve nada
    def test_sin_sesion_todo_redirige_al_acceso(self):
        for path in ("/catalogo", "/fichas", "/api/vr/datos", "/api/escandallo", "/imagenes/" + "a" * 64 + ".jpg"):
            status, headers, body = self.get(path)
            self.assertEqual(status, 303, path)
            self.assertTrue(headers["location"].startswith("/login"))
            self.assertEqual(body, b"")

    # --- Cuenta de lectura
    def test_lectura_no_recibe_el_token_del_servidor(self):
        cookie = self.sesion("visita")
        for path in ("/catalogo", "/fichas", "/escuela", "/etiquetas", "/vr", "/panaderia", "/macarons"):
            status, _, body = self.get(path, cookie)
            self.assertEqual(status, 200, path)
            self.assertNotIn(TOKEN.encode(), body, path)
            self.assertIn(b'name="bobmoulds-token" content=""', body, path)

    def test_lectura_recibe_la_lista_de_vistas_que_no_puede_abrir(self):
        self.assertEqual(portal.hidden_views(), ["analisis", "bombon", "crear", "disco", "edificio", "escandallo", "mise", "neuro", "parametrico", "taller"])
        body = self.get("/catalogo", self.sesion("visita"))[2]
        self.assertIn(b'<meta name="bobmoulds-ocultar" content="analisis,bombon,crear,disco,edificio,escandallo,mise,neuro,parametrico,taller">', body)
        self.assertNotIn(b"bobmoulds-ocultar", self.get("/catalogo", self.sesion("edita"))[2])
        self.assertNotIn(b"bobmoulds-ocultar", self.get("/glosario", self.sesion("visita"))[2])

    def test_cada_vista_del_catalogo_tiene_su_ruta_en_el_portal(self):
        import re
        shell = (Path(__file__).parent / "CATALOGO_LOCAL.html").read_text(encoding="utf-8")
        self.assertEqual(set(portal.VIEW_PATHS), set(re.findall(r'id="tab-([a-z]+)"', shell)))

    def test_edicion_si_recibe_el_token_porque_lo_necesita_para_guardar(self):
        self.assertIn(TOKEN.encode(), self.get("/catalogo", self.sesion("edita"))[2])

    def test_lectura_no_ve_rutas_del_pc_ni_costes_ni_notas(self):
        cookie = self.sesion("visita")
        for path in ("/api/obrador", "/api/vr/datos"):
            status, headers, body = self.get(path, cookie)
            self.assertEqual(status, 200, path)
            self.assertNotIn("content-encoding", headers)
            data = json.loads(body)
            view = data["obrador"] if path == "/api/vr/datos" else data
            self.assertNotIn("carpeta_moldes", view)
            self.assertNotIn("silicona_eur_g", view)
            self.assertEqual(view["fichas"]["P20-01"]["notas"], [])
            self.assertEqual(view["fichas"]["P20-01"]["estado"], "ensayo")
            self.assertNotIn(b"moldboxer", body)
            self.assertNotIn(b"nota interna", body)

    def test_lectura_solo_abre_su_lista(self):
        cookie = self.sesion("visita")
        for path in ("/api/buscar", "/glosario", "/api/panaderia", "/api/macarons", "/i18n/en.json", "/vr/app.js"):
            self.assertEqual(self.get(path, cookie)[0], 200, path)
        for path in ("/api/escandallo", "/api/lotes", "/api/consultoria", "/api/taller", "/api/modelos", "/escandallo",
                     "/taller", "/parametrico", "/CREADOR_FICHAS.html", "/api/catalog/item?id=P20-01",
                     "/api/cerebro/estado", "/api/profesor/estado", "/api/escuelaX", "/vrx", "/catalogo2"):
            status, _, body = self.get(path, cookie)
            self.assertEqual(status, 403, path)
            self.assertNotIn(b"coste privado", body, path)

    def test_lectura_no_puede_escribir(self):
        cookie = self.sesion("visita")
        for path in ("/api/escandallo", "/api/catalog/add", "/api/obrador/estado", "/api/taller", "/api/panaderia"):
            self.assertEqual(self.post_json(path, cookie, {"accion": "guardar"})[0], 403, path)
        for action in ("borrar", None, "CALCULAR"):
            self.assertEqual(self.post_json("/api/panaderia", cookie, {"accion": action, "id": "x"})[0], 403, action)
        self.assertEqual(pedir(self.port, "POST", "/api/panaderia", {"Cookie": cookie, "Content-Type": "application/json"}, b"[1]")[0], 403)
        self.assertEqual(Trasero.escrituras, [])

    def test_lectura_puede_usar_la_calculadora_de_pan_sin_tener_el_token(self):
        cookie = self.sesion("visita")
        portal._BACKEND["token"] = ""
        for action in portal.CALC_ACTIONS:
            self.assertEqual(self.post_json("/api/panaderia", cookie, {"accion": action, "id": "x"})[0], 200, action)
        self.assertEqual(len(Trasero.escrituras), 3)
        self.assertEqual(portal._BACKEND["token"], TOKEN)  # lo lee el portal en el PC; a la visita no le llega
        self.assertNotIn(TOKEN.encode(), self.get("/panaderia", cookie)[2])

    # --- Editor remoto
    def test_editor_no_puede_abrir_programas_en_el_pc(self):
        cookie = self.sesion("edita")
        self.assertEqual(self.post_json("/api/taller", cookie, {"accion": "moldboxer", "id": "x"})[0], 403)
        self.assertEqual(self.post_json("/api/bandeja", cookie, {"accion": "bandeja", "abrir_moldboxer": True})[0], 403)
        self.assertEqual(pedir(self.port, "POST", "/api/taller", {"Cookie": cookie, "Content-Type": "application/json"}, b"no es json")[0], 403)
        self.assertEqual(Trasero.escrituras, [])

    def test_editor_si_puede_guardar_y_crear(self):
        cookie = self.sesion("edita")
        self.assertEqual(self.post_json("/api/taller", cookie, {"accion": "guardar"})[0], 200)
        self.assertEqual(self.post_json("/api/bandeja", cookie, {"accion": "bandeja", "abrir_moldboxer": False})[0], 200)
        self.assertEqual(self.post_json("/api/catalog/add", cookie, {"nombre": "x"})[0], 200)
        self.assertEqual(len(Trasero.escrituras), 3)

    def test_administrador_si_puede_abrir_moldboxer(self):
        self.assertEqual(self.post_json("/api/taller", self.sesion("jefa"), {"accion": "moldboxer", "id": "x"})[0], 200)

    def test_nadie_habla_con_brainspark_por_el_portal(self):
        for name in ("jefa", "edita"):
            self.assertEqual(self.post_json("/api/cerebro/preguntar", self.sesion(name), {"pregunta": "hola"})[0], 403)
        self.assertEqual(Trasero.escrituras, [])

    # --- Accesos fallidos
    def test_los_fallos_de_una_persona_no_bloquean_a_las_demas(self):
        for _ in range(portal.LOGIN_MAX):
            self.assertEqual(self.login("jefa", "contraseña-mala-1", ip="203.0.113.9"), 401)
        self.assertEqual(self.login("jefa", "clave-larga-de-jefa", ip="203.0.113.9"), 429)   # quien falla, espera
        self.assertEqual(self.login("jefa", "clave-larga-de-jefa", ip="198.51.100.7"), 303)  # el resto entra

    def test_tope_global_de_fallos(self):
        with patch.object(portal, "LOGIN_MAX_GLOBAL", 6):
            for n in range(6):
                self.assertEqual(self.login("jefa", "contraseña-mala-1", ip="203.0.113." + str(n + 1)), 401)
            self.assertEqual(self.login("jefa", "clave-larga-de-jefa", ip="198.51.100.7"), 429)

    def test_ip_falsificada_con_formato_raro_no_cuenta_como_ip(self):
        handler = portal.PortalHandler.__new__(portal.PortalHandler)
        handler.client_address = ("127.0.0.1", 1)
        handler.headers = {"CF-Connecting-IP": "<script>"}
        self.assertEqual(handler.client_key(), "127.0.0.1")
        handler.headers = {"CF-Connecting-IP": "203.0.113.9"}
        self.assertEqual(handler.client_key(), "203.0.113.9")
        handler.client_address = ("192.168.1.20", 1)  # no viene del túnel: su cabecera no se cree
        self.assertEqual(handler.client_key(), "192.168.1.20")

    # --- Límite de peticiones
    def test_limite_de_peticiones_por_sesion(self):
        cookie, otra = self.sesion("visita"), self.sesion("edita")
        with patch.object(portal, "RATE_MAX_SESSION", 5):
            codes = [self.get("/glosario", cookie)[0] for _ in range(7)]
            self.assertEqual(codes, [200] * 5 + [429] * 2)
            self.assertEqual(self.get("/glosario", otra)[0], 200)  # cada sesión tiene su cuenta

    def test_limite_de_peticiones_sin_sesion(self):
        with patch.object(portal, "RATE_MAX_ANON", 3):
            codes = [self.get("/login", headers={"CF-Connecting-IP": "203.0.113.50"})[0] for _ in range(5)]
            self.assertEqual(codes, [200] * 3 + [429] * 2)
            status, headers, _ = self.get("/login", headers={"CF-Connecting-IP": "203.0.113.50"})
            self.assertEqual(headers["retry-after"], str(portal.RATE_WINDOW))
            self.assertEqual(self.get("/login", headers={"CF-Connecting-IP": "203.0.113.51"})[0], 200)

    # --- Cabeceras
    def test_ningun_buscador_debe_indexar_el_portal(self):
        status, headers, body = self.get("/robots.txt")
        self.assertEqual((status, body), (200, b"User-agent: *\nDisallow: /\n"))
        for path, cookie in (("/login", None), ("/catalogo", self.sesion("visita")), ("/api/buscar", self.sesion("edita"))):
            headers = self.get(path, cookie)[1]
            self.assertIn("noindex", headers["x-robots-tag"], path)
            self.assertEqual(headers["x-content-type-options"], "nosniff", path)
            self.assertEqual(headers["cache-control"], "no-store", path)

    def test_el_portal_comprime_y_solo_las_fotos_se_guardan_en_el_navegador(self):
        cookie = self.sesion("visita")
        Trasero.relleno = "x" * 5000
        try:
            status, headers, body = self.get("/glosario", cookie, {"Accept-Encoding": "gzip"})
            self.assertEqual((status, headers.get("content-encoding")), (200, "gzip"))
            pagina = gzip.decompress(body)
            self.assertNotIn(TOKEN.encode(), pagina)          # el filtro de lectura se aplica antes de comprimir
            self.assertIn(b"x" * 5000, pagina)
            self.assertNotIn("content-encoding", self.get("/glosario", cookie)[1])  # sin pedirlo, llega sin comprimir
        finally:
            Trasero.relleno = ""
        self.assertEqual(self.get("/glosario", cookie)[1]["cache-control"], "no-store")
        foto = "/imagenes/" + "a" * 64 + ".jpg"
        self.assertEqual(self.get(foto, cookie)[1]["cache-control"], "private, max-age=604800")
        self.assertEqual(self.get(foto)[0], 303)              # sin sesión, ni la foto

    def test_paginas_no_se_pueden_incrustar_en_otra_web(self):
        self.assertEqual(self.get("/login")[1]["x-frame-options"], "DENY")
        self.assertEqual(self.get("/catalogo", self.sesion("visita"))[1]["x-frame-options"], "SAMEORIGIN")

    def test_cookie_de_sesion_protegida(self):
        status, headers, _ = pedir(self.port, "POST", "/auth/login", {"Content-Type": "application/x-www-form-urlencoded", "X-Forwarded-Proto": "https"},
                                   urlencode({"username": "jefa", "password": "clave-larga-de-jefa"}).encode())
        self.assertEqual(status, 303)
        for flag in ("HttpOnly", "SameSite=Strict", "Secure"):
            self.assertIn(flag, headers["set-cookie"])

    def test_recuperar_administrador_no_existe_desde_fuera(self):
        self.assertEqual(self.get("/recuperar-admin-local", headers={"X-Forwarded-For": "203.0.113.9"})[0], 404)


if __name__ == "__main__":
    unittest.main()
