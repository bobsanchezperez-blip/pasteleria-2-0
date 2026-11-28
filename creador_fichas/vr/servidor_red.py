"""Puerta de solo lectura para abrir la experiencia VR desde las Quest por Wi-Fi.

Escucha en la red local (https://IP-del-PC:8443/vr) y reenvía al servidor de
Pastelería 2.0 (127.0.0.1:8765) únicamente las rutas de la experiencia VR.
No expone el creador de fichas, Codex ni las rutas de edición, y quita el
token del servidor de la página, así que desde la red no se puede modificar nada.
Única excepción: las tres rutas del profesor virtual (preguntar, hablar y escuchar),
que esta puerta reenvía añadiendo ella misma el token; el token nunca sale del PC.

También aloja las salas compartidas (vr/sala.py): /vr/sala/crear, /vr/sala/entrar y el
WebSocket /vr/sala/ws. Para invitados por internet se publica esta misma puerta con un túnel
de Cloudflare (VR_SALA.cmd); las peticiones que llegan por el túnel solo reciben datos con la
cookie de una sala abierta, y el profesor virtual (que gasta cuota de IA) no se ofrece.

El navegador de las gafas exige HTTPS para entrar en realidad virtual: por eso
usa un certificado propio (vr/certificado). La primera vez el navegador avisa de
que la conexión no es privada: pulsa «Avanzado» y «Continuar».
"""

from __future__ import annotations

import http.client
import json
import re
import socket
import ssl
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sala as salas_mod  # noqa: E402

HERE = Path(__file__).resolve().parent
CERT, KEY = HERE / "certificado" / "vr.crt", HERE / "certificado" / "vr.key"
BACKEND = ("127.0.0.1", 8765)
ORIGIN = "http://127.0.0.1:8765"  # el servidor local solo acepta escrituras con este origen
PORT = 8443
ALLOWED = re.compile(r"^/(vr|vr/|vr/app\.js|vr/three\.module\.js|vr/sala\.js|vr/neuro\.js|vr/neuro_core\.js|vr/mise\.js|vr/i18n\.js|i18n/(?:en|zh|fr|ko|ja)\.json|vr/moldes/[a-z0-9_]{1,60}\.stl|vr/avatar/[a-z0-9_]{1,60}\.glb|api/vr/datos|api/vr/neuro|api/vr/neuro/receta|api/mise|"
                     r"cartel_referencia\.jpeg|imagenes/[a-f0-9]{64}\.(?:jpg|png|webp))$")
# Por el túnel de internet estas rutas son públicas (la página y su código); el resto exige la cookie de una sala abierta.
LIBRES_TUNEL = re.compile(r"^/(vr|vr/|vr/app\.js|vr/three\.module\.js|vr/sala\.js|vr/neuro\.js|vr/neuro_core\.js|vr/mise\.js|vr/i18n\.js|i18n/(?:en|zh|fr|ko|ja)\.json)$")
SALA_RUTAS = ("/vr/sala/crear", "/vr/sala/entrar")
COOKIE = re.compile(r"(?:^|;\s*)sala=([A-Za-z0-9_\-]{10,64})")
MAX_JSON = 2_000
SALAS: "salas_mod.Salas | None" = None
PASS_HEADERS = ("Content-Type", "Content-Encoding", "Cache-Control", "Content-Security-Policy", "X-Content-Type-Options")
TOKEN = re.compile(rb'(<meta name="bobmoulds-token" content=")([^"]*)(")')
PROFESOR = ("/api/profesor", "/api/profesor/voz", "/api/profesor/escucha")
MISE = ("/api/mise/registro",)   # la mise en place completada en las gafas queda en el registro (sólo en la wifi de casa)
MAX_BODY = 4_500_000
_REAL = {"token": ""}


def real_token() -> str:
    """Lee el token del servidor local (solo en este PC) para reenviar las rutas del profesor."""
    if not _REAL["token"]:
        connection = http.client.HTTPConnection(*BACKEND, timeout=10)
        connection.request("GET", "/vr")
        match = TOKEN.search(connection.getresponse().read())
        _REAL["token"] = match.group(2).decode("ascii", "replace") if match else ""
    return _REAL["token"]


def salas() -> "salas_mod.Salas":
    global SALAS
    if SALAS is None:
        SALAS = salas_mod.Salas(salas_mod.clave_organizador(CERT.parent))
    return SALAS


def local_addresses() -> list[str]:
    found = []
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("10.255.255.255", 1))  # no envía nada; solo elige la interfaz de la red local
        found.append(probe.getsockname()[0])
        probe.close()
    except OSError:
        pass
    try:
        for address in socket.gethostbyname_ex(socket.gethostname())[2]:
            if address not in found and not address.startswith("127."):
                found.append(address)
    except OSError:
        pass
    return found


class Handler(BaseHTTPRequestHandler):
    server_version = "PasteleriaVR"

    def log_message(self, format: str, *args: object) -> None:
        return

    def por_tunel(self) -> bool:
        """Cloudflare añade estas cabeceras; solo se creen si la conexión llega desde este mismo PC (cloudflared)."""
        local = self.client_address[0] in ("127.0.0.1", "::1")
        return local and bool(self.headers.get("Cf-Connecting-Ip") or self.headers.get("Cf-Ray"))

    def ip(self) -> str:
        if self.por_tunel():
            return (self.headers.get("Cf-Connecting-Ip") or "tunel")[:45]
        return self.client_address[0]

    def con_sala(self) -> bool:
        encontrada = COOKIE.search(self.headers.get("Cookie") or "")
        return bool(encontrada and salas().sesion_valida(encontrada.group(1)))

    def json_respuesta(self, status: int, datos: dict, sid: str = "") -> None:
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        if sid:
            self.send_header("Set-Cookie", f"sala={sid}; Path=/; Max-Age=43200; HttpOnly; Secure; SameSite=Lax")
        self.end_headers()
        try:
            self.wfile.write(cuerpo)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/":
            self.send_response(302)
            self.send_header("Location", "/vr")
            self.end_headers()
            return
        if path == "/vr/sala/ws":
            participante = salas_mod.apreton(self, salas())
            if participante is not None:
                participante.ip = self.ip()
                salas_mod.manejar(participante, salas())
            return
        if not ALLOWED.match(path):
            self.send_error(404, "Desde la red solo está disponible la experiencia VR (/vr).")
            return
        if self.por_tunel() and not LIBRES_TUNEL.match(path) and not self.con_sala():
            self.json_respuesta(403, {"error": "Entra primero en una sala con su código."})
            return
        try:
            connection = http.client.HTTPConnection(*BACKEND, timeout=30)
            connection.request("GET", path, headers={"Accept-Encoding": "gzip"})
            reply = connection.getresponse()
            body = reply.read()
        except OSError:
            self.send_error(502, "El servidor de Pastelería 2.0 no está en marcha en este PC.")
            return
        if path in ("/vr", "/vr/") and reply.status == 200:
            match = TOKEN.search(body)
            if match:
                _REAL["token"] = match.group(2).decode("ascii", "replace")
            body = TOKEN.sub(rb"\1red\3", body)  # sin token real: desde la red es de solo lectura
        self.send_response(reply.status)
        for name in PASS_HEADERS:
            value = reply.getheader(name)
            if value:
                self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in SALA_RUTAS:
            self.sala_post(path)
            return
        if path not in PROFESOR + MISE:
            self.send_error(403, "Desde la red la experiencia es de solo lectura.")
            return
        if self.por_tunel():
            self.json_respuesta(403, {"error": "El profesor virtual y el registro de la mise en place no están disponibles en las salas por internet."})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY:
            self.send_error(413, "Petición demasiado grande.")
            return
        data = self.rfile.read(length)
        headers = {"Content-Type": self.headers.get("Content-Type") or "application/json",
                   "Origin": ORIGIN, "Content-Length": str(len(data))}
        if self.headers.get("X-Idioma"):
            headers["X-Idioma"] = self.headers["X-Idioma"][:8]
        try:
            for attempt in range(2):
                headers["X-Bobmoulds-Token"] = real_token()
                connection = http.client.HTTPConnection(*BACKEND, timeout=120)
                connection.request("POST", path, body=data, headers=headers)
                reply = connection.getresponse()
                body = reply.read()
                if reply.status != 403 or attempt:
                    break
                _REAL["token"] = ""  # el servidor se reinició: token nuevo
        except OSError:
            self.send_error(502, "El servidor de Pastelería 2.0 no está en marcha en este PC.")
            return
        self.send_response(reply.status)
        for name in PASS_HEADERS:
            value = reply.getheader(name)
            if value:
                self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass


def _sala_post(self: Handler, path: str) -> None:
    try:
        largo = int(self.headers.get("Content-Length") or 0)
        cuerpo = json.loads(self.rfile.read(largo).decode("utf-8")) if 0 < largo <= MAX_JSON else None
    except (ValueError, UnicodeDecodeError):
        cuerpo = None
    if not isinstance(cuerpo, dict):
        self.json_respuesta(400, {"error": "Petición no válida."})
        return
    if path.endswith("/crear"):
        status, datos = salas().crear(str(cuerpo.get("clave") or ""), self.ip())
    else:
        status, datos = salas().entrar(str(cuerpo.get("codigo") or ""), self.ip())
    sid = datos.pop("sid", "") if status == 200 else ""
    self.json_respuesta(status, datos, sid)


Handler.sala_post = _sala_post  # type: ignore[attr-defined]


def main() -> None:
    if not CERT.exists() or not KEY.exists():
        sys.exit("Falta el certificado en vr/certificado (vr.crt y vr.key).")
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(CERT, KEY)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    print()
    print("  PASTELERIA 2.0 · VR POR WI-FI")
    print("  ------------------------------")
    print("  En el navegador de las Quest 2 (misma red Wi-Fi que este PC) escribe:")
    print()
    for address in local_addresses() or ["IP-DE-ESTE-PC"]:
        print(f"      https://{address}:{PORT}/vr")
    print()
    print("  La primera vez saldrá 'La conexión no es privada': pulsa Avanzado > Continuar.")
    print("  Si Windows pregunta por el firewall, permite el acceso en redes privadas.")
    print("  SALA COMPARTIDA (varias personas a la vez):")
    print("  Clave de organizador (solo para ti; con ella creas la sala en el lobby):", salas().clave)
    print("  Para invitados fuera de tu red: ejecuta VR_SALA.cmd (túnel de Cloudflare).")
    print()
    print("  Deja esta ventana abierta mientras uses las gafas. Ctrl+C para cerrar.")
    print(flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
