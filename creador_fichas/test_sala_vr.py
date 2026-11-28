"""Pruebas de la sala VR compartida (vr/sala.py + rutas de vr/servidor_red.py): sin dependencias, con WebSocket real."""
import base64
import json
import os
import socket
import struct
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "vr"))
import sala as sala_mod  # noqa: E402
import servidor_red as red  # noqa: E402


class Cliente:
    """Cliente WebSocket mínimo (enmascarado, como un navegador)."""

    def __init__(self, port, origin=None, headers=None):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=5)
        clave = base64.b64encode(os.urandom(16)).decode()
        extra = "".join(f"{k}: {v}\r\n" for k, v in (headers or {}).items())
        peticion = (f"GET /vr/sala/ws HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                    f"Sec-WebSocket-Key: {clave}\r\nSec-WebSocket-Version: 13\r\n" + (f"Origin: {origin}\r\n" if origin else "") + extra + "\r\n")
        self.s.sendall(peticion.encode())
        self.cab = b""
        while b"\r\n\r\n" not in self.cab:
            self.cab += self.s.recv(1)
        self.status = int(self.cab.split(b" ", 2)[1])
        self.esperado = sala_mod.aceptar(clave)
        self.buf = b""

    def enviar(self, obj, op=1, crudo=None):
        datos = crudo if crudo is not None else json.dumps(obj).encode()
        n = len(datos)
        cab = bytes([0x80 | op])
        cab += bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n)
        m = os.urandom(4)
        self.s.sendall(cab + m + bytes(c ^ m[i % 4] for i, c in enumerate(datos)))

    def _leer(self, n):
        while len(self.buf) < n:
            trozo = self.s.recv(65536)
            if not trozo:
                raise EOFError
            self.buf += trozo
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def recibir(self, tipo=None, espera=3.0):
        fin = time.time() + espera
        while time.time() < fin:
            self.s.settimeout(max(0.05, fin - time.time()))
            try:
                b0, b1 = self._leer(2)
                n = b1 & 0x7F
                if n == 126:
                    n = struct.unpack(">H", self._leer(2))[0]
                elif n == 127:
                    n = struct.unpack(">Q", self._leer(8))[0]
                datos = self._leer(n)
            except (socket.timeout, TimeoutError):
                break
            except EOFError:
                return None
            if b0 & 0x0F == 8:
                return None
            if b0 & 0x0F != 1:
                continue
            m = json.loads(datos)
            if tipo is None or m.get("t") == tipo:
                return m
        return None

    def cerrar(self):
        try:
            self.s.close()
        except OSError:
            pass


class SalaVR(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        red.SALAS = sala_mod.Salas("CLAVE12345")
        cls.front = red.ThreadingHTTPServer(("127.0.0.1", 0), red.Handler)
        threading.Thread(target=cls.front.serve_forever, daemon=True).start()
        cls.port = cls.front.server_port
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.front.shutdown()
        cls.front.server_close()
        red.SALAS = None

    def setUp(self):
        self.abiertos = []
        red.SALAS.salas.clear(); red.SALAS.fallos.clear(); red.SALAS.sesiones.clear()

    def tearDown(self):
        for c in self.abiertos:
            c.cerrar()

    def post(self, ruta, cuerpo, headers=None):
        h = {"Content-Type": "application/json"}; h.update(headers or {})
        return urlopen(Request(self.base + ruta, data=json.dumps(cuerpo).encode(), method="POST", headers=h), timeout=5)

    def crear_sala(self):
        datos = json.loads(self.post("/vr/sala/crear", {"clave": "clave12345"}).read())
        return datos["codigo"], datos["ticket"]

    def entrar(self, codigo, nombre="Ana", org=None):
        c = Cliente(self.port); self.abiertos.append(c)
        self.assertEqual(c.status, 101)
        c.enviar({"t": "hola", "codigo": codigo, "nombre": nombre, "org": org})
        return c, c.recibir("ok")

    # ---- crear / entrar
    def test_crear_exige_la_clave_y_bloquea_fuerza_bruta(self):
        with self.assertRaises(HTTPError) as ctx:
            self.post("/vr/sala/crear", {"clave": "mala"})
        self.assertEqual(ctx.exception.code, 403)
        for _ in range(8):
            try:
                self.post("/vr/sala/crear", {"clave": "otra"})
            except HTTPError as e:
                ultimo = e.code
        self.assertEqual(ultimo, 429)
        with self.assertRaises(HTTPError) as ctx:   # bloqueada también con la clave buena
            self.post("/vr/sala/crear", {"clave": "clave12345"})
        self.assertEqual(ctx.exception.code, 429)

    def test_crear_devuelve_codigo_ticket_y_cookie(self):
        r = self.post("/vr/sala/crear", {"clave": "clave12345"})
        datos = json.loads(r.read())
        self.assertRegex(datos["codigo"], r"^[A-Z2-9]{6}$")
        self.assertNotIn("sid", datos)
        self.assertIn("sala=", r.headers["Set-Cookie"]); self.assertIn("HttpOnly", r.headers["Set-Cookie"])
        self.assertIn("ice", datos)

    def test_entrar_con_codigo_valido_y_no_valido(self):
        codigo, _ = self.crear_sala()
        self.assertEqual(json.loads(self.post("/vr/sala/entrar", {"codigo": codigo.lower()}).read())["codigo"], codigo)
        with self.assertRaises(HTTPError) as ctx:
            self.post("/vr/sala/entrar", {"codigo": "ZZZZZZ"})
        self.assertEqual(ctx.exception.code, 404)

    # ---- WebSocket
    def test_roles_asientos_y_presencia(self):
        codigo, ticket = self.crear_sala()
        org, ok_org = self.entrar(codigo, "Chago", ticket)
        self.assertEqual((ok_org["rol"], ok_org["asiento"]), ("organizador", 0))
        inv, ok_inv = self.entrar(codigo, "Ana")
        self.assertEqual((ok_inv["rol"], ok_inv["asiento"]), ("invitado", 1))
        self.assertEqual([g["nombre"] for g in ok_inv["gente"]], ["Chago"])
        self.assertEqual(org.recibir("entra")["gente"]["nombre"], "Ana")
        inv.cerrar()
        self.assertEqual(org.recibir("sale")["id"], ok_inv["id"])

    def test_un_invitado_no_puede_dirigir_la_escena(self):
        codigo, ticket = self.crear_sala()
        org, _ = self.entrar(codigo, "Chago", ticket)
        inv, _ = self.entrar(codigo, "Ana")
        org.recibir("entra")
        inv.enviar({"t": "estado", "e": {"modo": "cocina", "id": "P20-01", "giro": 0}})
        inv.enviar({"t": "reunir", "pos": [0, 1.6, 0], "yaw": 0})
        self.assertIsNone(org.recibir("estado", 0.6))
        org.enviar({"t": "estado", "e": {"modo": "cocina", "id": "P20-01", "receta": None, "molde": None, "ficha": None, "giro": 0.5}})
        m = inv.recibir("estado")
        self.assertEqual((m["e"]["modo"], m["e"]["id"], m["e"]["giro"]), ("cocina", "P20-01", 0.5))

    def test_estado_invalido_se_ignora_y_el_nuevo_lo_recibe(self):
        codigo, ticket = self.crear_sala()
        org, _ = self.entrar(codigo, "Chago", ticket)
        org.enviar({"t": "estado", "e": {"modo": "hackeo", "id": "x"}})
        org.enviar({"t": "estado", "e": {"modo": "vitrina", "id": "<script>"}})
        org.enviar({"t": "estado", "e": {"modo": "moldes", "id": None, "molde": "p20_07", "ficha": "P20-07", "receta": None, "giro": 1.25}})
        time.sleep(0.3)
        _, ok = self.entrar(codigo, "Ana")
        self.assertEqual((ok["estado"]["modo"], ok["estado"]["molde"], ok["estado"]["giro"]), ("moldes", "p20_07", 1.25))

    def test_pose_se_reenvia_validada_y_a_los_demas(self):
        codigo, ticket = self.crear_sala()
        org, ok_org = self.entrar(codigo, "Chago", ticket)
        inv, _ = self.entrar(codigo, "Ana")
        org.recibir("entra")
        inv.enviar({"t": "pose", "h": [0, 1.6, 0, 0, 0, 0, 1], "l": None, "r": [0.2, 1.2, -0.3, 0, 0, 0, 1]})
        m = org.recibir("pose")
        self.assertEqual(m["h"][1], 1.6); self.assertIsNone(m["l"]); self.assertEqual(m["r"][0], 0.2)
        inv.enviar({"t": "pose", "h": [0, 1e9, 0, 0, 0, 0, 1]})        # fuera de rango
        inv.enviar({"t": "pose", "h": ["a"] * 7})
        self.assertIsNone(org.recibir("pose", 0.6))
        self.assertIsNone(inv.recibir("pose", 0.4))                    # no se devuelve al emisor

    def test_senalizacion_de_voz_solo_llega_al_destinatario(self):
        codigo, ticket = self.crear_sala()
        org, ok_org = self.entrar(codigo, "Chago", ticket)
        a, ok_a = self.entrar(codigo, "Ana"); org.recibir("entra")
        b, ok_b = self.entrar(codigo, "Beto"); org.recibir("entra"); a.recibir("entra")
        b.enviar({"t": "rtc", "a": ok_a["id"], "d": {"sdp": {"type": "offer", "sdp": "v=0"}}})
        m = a.recibir("rtc")
        self.assertEqual((m["de"], m["d"]["sdp"]["type"]), (ok_b["id"], "offer"))
        self.assertIsNone(org.recibir("rtc", 0.5))

    def test_sala_llena_y_codigo_inexistente(self):
        codigo, ticket = self.crear_sala()
        self.entrar(codigo, "Chago", ticket)
        for i in range(sala_mod.MAX_PERSONAS - 1):
            _, ok = self.entrar(codigo, f"I{i}")
            self.assertIsNotNone(ok)
        c, ok = self.entrar(codigo, "Sobra")
        self.assertIsNone(ok)
        c2, ok2 = self.entrar("ABCDEF", "Nadie")
        self.assertIsNone(ok2)

    def test_origen_ajeno_no_se_acepta(self):
        c = Cliente(self.port, origin="https://malo.example"); self.abiertos.append(c)
        self.assertEqual(c.status, 403)

    def test_trama_sin_enmascarar_cierra_la_conexion(self):
        codigo, _ = self.crear_sala()
        c = Cliente(self.port); self.abiertos.append(c)
        c.s.sendall(b"\x81\x05hello")   # un cliente de verdad siempre enmascara
        self.assertIsNone(c.recibir(None, 2))

    def test_mensaje_enorme_cierra_la_conexion(self):
        codigo, _ = self.crear_sala()
        c, ok = self.entrar(codigo, "Ana")
        c.enviar(None, crudo=b"x" * 20_000)
        self.assertIsNone(c.recibir("pong", 2))

    # ---- puerta por el túnel de internet
    def test_por_el_tunel_los_datos_exigen_cookie_y_el_profesor_no_existe(self):
        h = {"Cf-Connecting-Ip": "203.0.113.9", "Cf-Ray": "abc"}
        with patch.object(red, "BACKEND", ("127.0.0.1", 9)):
            with self.assertRaises(HTTPError) as ctx:
                urlopen(Request(self.base + "/api/vr/datos", headers=h), timeout=5)
            self.assertEqual(ctx.exception.code, 403)
            with self.assertRaises(HTTPError) as ctx:
                urlopen(Request(self.base + "/vr/moldes/p20_07.stl", headers=h), timeout=5)
            self.assertEqual(ctx.exception.code, 403)
            # con cookie de una sala abierta pasa la puerta (el backend de prueba no existe: 502, no 403)
            codigo, _ = self.crear_sala()
            sid = next(iter(red.SALAS.sesiones))
            with self.assertRaises(HTTPError) as ctx:
                urlopen(Request(self.base + "/api/vr/datos", headers={**h, "Cookie": "sala=" + sid}), timeout=5)
            self.assertEqual(ctx.exception.code, 502)
            with self.assertRaises(HTTPError) as ctx:   # profesor: nunca por internet, aunque haya sala
                self.post("/api/profesor", {"pregunta": "hola"}, {**h, "Cookie": "sala=" + sid})
            self.assertEqual(ctx.exception.code, 403)

    def test_una_cabecera_de_cloudflare_falsa_desde_otra_maquina_no_cambia_nada(self):
        # solo se creen las cabeceras del túnel cuando la conexión viene de este mismo PC (cloudflared)
        class Falso:
            client_address = ("192.168.1.50", 1234)
            headers = {"Cf-Connecting-Ip": "1.2.3.4"}
        self.assertFalse(red.Handler.por_tunel(Falso()))
        Falso.client_address = ("127.0.0.1", 1234)
        self.assertTrue(red.Handler.por_tunel(Falso()))

    def test_limpieza_de_salas_vacias(self):
        codigo, _ = self.crear_sala()
        sala = red.SALAS.salas[codigo]
        sala.ultima -= sala_mod.TTL_SALA_VACIA + 5
        with red.SALAS.lock:
            red.SALAS._limpiar()
        self.assertNotIn(codigo, red.SALAS.salas)


class Clave(unittest.TestCase):
    def test_la_clave_se_crea_una_vez(self):
        with tempfile.TemporaryDirectory() as d:
            a = sala_mod.clave_organizador(Path(d)); b = sala_mod.clave_organizador(Path(d))
            self.assertEqual(a, b); self.assertEqual(len(a), 10)



class AvisoSinPuerta(unittest.TestCase):
    def test_sin_puerta_vr_explica_como_abrir_la_sala(self):
        js = (Path(__file__).resolve().parent / "vr" / "sala.js").read_text(encoding="utf-8")
        self.assertIn("r.status === 404 && ruta.startsWith('/vr/sala/')", js)
        self.assertIn("VR_SALA.cmd", js)
        self.assertIn(":8443/vr", js)


if __name__ == "__main__":
    unittest.main()
