"""Salas VR compartidas de Pastelería 2.0: varias personas, desde distintos sitios, en la misma sala 3D.

Todo con la biblioteca estándar (sin dependencias nuevas): un servidor WebSocket mínimo que
solo reenvía mensajes pequeños entre los participantes de una sala.

  * El organizador crea la sala con una clave que solo existe en este PC (vr/certificado/sala_clave.txt)
    y comparte el código de 6 letras; los invitados entran con ese código, sin cuentas.
  * Se reenvían poses (cabeza y mandos), el estado de la escena que dirige el organizador
    (modo, ficha, molde) y la señalización WebRTC de la voz. Nada más: ninguna ruta de edición.
  * El audio viaja directo entre navegadores (WebRTC); este servidor solo hace de centralita.

Cada conexión la atiende un único hilo (lee y escribe), así que no se comparte nunca un
socket TLS entre hilos; los demás hilos solo dejan mensajes en una cola y avisan.
"""

from __future__ import annotations

import base64
import collections
import hashlib
import hmac
import json
import math
import os
import re
import secrets
import select
import socket
import struct
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
ALFABETO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sin 0/O ni 1/I/L: se dicta y se teclea con gafas
MAX_PERSONAS = 8                 # 1 organizador + 7 invitados (voz en malla: más gente satura las subidas)
MAX_SALAS = 4
MAX_TRAMA = 16_384
MAX_MENSAJES_S = 60              # media por conexión; las poses van a ~15/s
TTL_SALA_VACIA = 30 * 60
TTL_SALA = 12 * 3600
MODOS = ("vitrina", "moldes", "cocina", "taller", "obrador")
ID_RE = re.compile(r"^[A-Za-z0-9_\-]{1,60}$")
CODIGO_RE = re.compile(r"^[A-Z2-9]{6}$")
COLORES = ["#D9A36C", "#6FB1D8", "#8FD0A2", "#E58AA0", "#B79CE8", "#E3B65E", "#7FD6CE", "#F0805A"]
ICE_POR_DEFECTO = [{"urls": "stun:stun.l.google.com:19302"}]


def servidores_ice() -> list[dict]:
    """STUN público por defecto; con SALA_ICE (JSON) se añaden TURN propios para redes que lo exijan."""
    try:
        extra = json.loads(os.environ.get("SALA_ICE", "") or "null")
        if isinstance(extra, list) and all(isinstance(x, dict) and x.get("urls") for x in extra):
            return extra[:6]
    except ValueError:
        pass
    return ICE_POR_DEFECTO


def limpio(texto: object, largo: int, por_defecto: str = "") -> str:
    texto = "".join(c for c in str(texto or "") if c.isprintable())[:largo].strip()
    return texto or por_defecto


def numero(valor: object, limite: float = 1000.0) -> float | None:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    if not math.isfinite(valor) or abs(valor) > limite:
        return None
    return round(float(valor), 3)


def lista(valor: object, largo: int) -> list[float] | None:
    if not isinstance(valor, list) or len(valor) != largo:
        return None
    salida = [numero(v) for v in valor]
    return None if any(v is None for v in salida) else salida  # type: ignore[return-value]


# ---------------------------------------------------------------- clave del organizador
def clave_organizador(carpeta: Path) -> str:
    """Clave de 10 caracteres que solo existe en este PC. Se crea la primera vez."""
    archivo = carpeta / "sala_clave.txt"
    try:
        clave = archivo.read_text(encoding="ascii").strip()
        if len(clave) >= 8:
            return clave
    except OSError:
        pass
    clave = "".join(secrets.choice(ALFABETO) for _ in range(10))
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        archivo.write_text(clave + "\n", encoding="ascii")
    except OSError:
        pass
    return clave


# ---------------------------------------------------------------- WebSocket (RFC 6455, lo mínimo)
def aceptar(clave: str) -> str:
    return base64.b64encode(hashlib.sha1((clave + GUID).encode("ascii")).digest()).decode("ascii")


def trama(opcode: int, datos: bytes) -> bytes:
    n = len(datos)
    cab = bytes([0x80 | opcode])
    if n < 126:
        cab += bytes([n])
    elif n < 65536:
        cab += bytes([126]) + struct.pack(">H", n)
    else:
        cab += bytes([127]) + struct.pack(">Q", n)
    return cab + datos


class Lector:
    """Acumula bytes y devuelve mensajes completos (texto/ping/cierre) de un cliente."""

    def __init__(self) -> None:
        self.buf = bytearray()
        self.frag: bytearray | None = None
        self.frag_op = 0

    def alimentar(self, datos: bytes) -> list[tuple[int, bytes]]:
        self.buf += datos
        salida: list[tuple[int, bytes]] = []
        while True:
            b = self.buf
            if len(b) < 2:
                break
            fin, op, enmascarado, n = bool(b[0] & 0x80), b[0] & 0x0F, bool(b[1] & 0x80), b[1] & 0x7F
            if b[0] & 0x70 or not enmascarado:
                raise ValueError("trama no válida")  # los clientes siempre enmascaran
            pos = 2
            if n == 126:
                if len(b) < 4:
                    break
                n, pos = struct.unpack(">H", b[2:4])[0], 4
            elif n == 127:
                if len(b) < 10:
                    break
                n, pos = struct.unpack(">Q", b[2:10])[0], 10
            if n > MAX_TRAMA or (op >= 8 and (n > 125 or not fin)):
                raise ValueError("trama demasiado grande")
            if len(b) < pos + 4 + n:
                break
            mascara = bytes(b[pos:pos + 4])
            carga = bytes(c ^ mascara[i % 4] for i, c in enumerate(b[pos + 4:pos + 4 + n]))
            del self.buf[:pos + 4 + n]
            if op >= 8:
                salida.append((op, carga))
                continue
            if op in (1, 2):
                self.frag, self.frag_op = bytearray(carga), op
            elif op == 0 and self.frag is not None:
                self.frag += carga
            else:
                raise ValueError("fragmento inesperado")
            if self.frag is not None and len(self.frag) > MAX_TRAMA:
                raise ValueError("mensaje demasiado grande")
            if fin and self.frag is not None:
                salida.append((self.frag_op, bytes(self.frag)))
                self.frag = None
        return salida


class Participante:
    def __init__(self, sock: socket.socket, ip: str) -> None:
        self.sock, self.ip = sock, ip
        self.cola: collections.deque[bytes] = collections.deque()
        self.lock = threading.Lock()
        self.aviso_r, self.aviso_w = socket.socketpair()
        self.aviso_r.setblocking(False)
        self.aviso_w.setblocking(False)
        self.vivo = True
        self.id = ""
        self.nombre = ""
        self.rol = "invitado"
        self.asiento = 0
        self.color = COLORES[0]
        self.mic = False
        self.sala: "Sala | None" = None

    def avisar(self) -> None:
        try:
            self.aviso_w.send(b"x")
        except OSError:
            pass

    def enviar(self, mensaje: dict | str, *, soltable: bool = False) -> None:
        texto = mensaje if isinstance(mensaje, str) else json.dumps(mensaje, separators=(",", ":"), ensure_ascii=False)
        with self.lock:
            if not self.vivo:
                return
            if soltable and len(self.cola) > 40:
                return  # cliente lento: se descartan poses, nunca mensajes de control
            if len(self.cola) > 400:
                self.vivo = False
            else:
                self.cola.append(trama(1, texto.encode("utf-8")))
        self.avisar()

    def cerrar(self) -> None:
        with self.lock:
            self.vivo = False
        self.avisar()

    def vaciar(self) -> None:
        while True:
            with self.lock:
                if not self.cola:
                    return
                paquete = self.cola.popleft()
            self.sock.sendall(paquete)


class Sala:
    def __init__(self, codigo: str, ticket: str) -> None:
        self.codigo, self.ticket = codigo, ticket
        self.gente: dict[str, Participante] = {}
        self.estado: dict = {}
        self.lock = threading.RLock()
        self.creada = self.ultima = time.time()

    def asiento_libre(self, rol: str) -> int | None:
        usados = {p.asiento for p in self.gente.values()}
        for i in ([0] if rol == "organizador" else range(1, MAX_PERSONAS)):
            if i not in usados:
                return i
        return None

    def publicos(self) -> list[dict]:
        return [{"id": p.id, "nombre": p.nombre, "rol": p.rol, "color": p.color, "asiento": p.asiento, "mic": p.mic}
                for p in self.gente.values()]

    def difundir(self, mensaje: dict, excepto: str = "", *, soltable: bool = False) -> None:
        with self.lock:
            destino = [p for i, p in self.gente.items() if i != excepto]
        texto = json.dumps(mensaje, separators=(",", ":"), ensure_ascii=False)
        for p in destino:
            p.enviar(texto, soltable=soltable)


class Salas:
    def __init__(self, clave: str) -> None:
        self.clave = clave
        self.salas: dict[str, Sala] = {}
        self.sesiones: dict[str, tuple[str, float]] = {}   # cookie -> (código, caducidad)
        self.fallos: dict[str, list[float]] = collections.defaultdict(list)
        self.lock = threading.Lock()

    def _limpiar(self) -> None:
        ahora = time.time()
        for codigo, sala in list(self.salas.items()):
            vacia = not sala.gente and ahora - sala.ultima > TTL_SALA_VACIA
            if vacia or ahora - sala.creada > TTL_SALA:
                for p in list(sala.gente.values()):
                    p.cerrar()
                del self.salas[codigo]
        for sid, (codigo, caduca) in list(self.sesiones.items()):
            if caduca < ahora or codigo not in self.salas:
                del self.sesiones[sid]

    def bloqueado(self, ip: str) -> bool:
        ahora = time.time()
        self.fallos[ip] = [t for t in self.fallos[ip] if ahora - t < 600]
        return len(self.fallos[ip]) >= 6

    def crear(self, clave: str, ip: str) -> tuple[int, dict]:
        with self.lock:
            self._limpiar()
            if self.bloqueado(ip):
                return 429, {"error": "Demasiados intentos: espera unos minutos."}
            if not hmac.compare_digest(str(clave or "").strip().upper().encode(), self.clave.upper().encode()):
                self.fallos[ip].append(time.time())
                return 403, {"error": "Clave de organizador incorrecta."}
            if len(self.salas) >= MAX_SALAS:
                return 409, {"error": "Hay demasiadas salas abiertas en este PC."}
            codigo = "".join(secrets.choice(ALFABETO) for _ in range(6))
            while codigo in self.salas:
                codigo = "".join(secrets.choice(ALFABETO) for _ in range(6))
            ticket = secrets.token_urlsafe(18)
            self.salas[codigo] = Sala(codigo, ticket)
            sid = self._sesion(codigo)
            return 200, {"codigo": codigo, "ticket": ticket, "sid": sid, "ice": servidores_ice(), "max": MAX_PERSONAS}

    def entrar(self, codigo: str, ip: str) -> tuple[int, dict]:
        with self.lock:
            self._limpiar()
            if self.bloqueado(ip):
                return 429, {"error": "Demasiados intentos: espera unos minutos."}
            codigo = limpio(codigo, 6).upper()
            if not CODIGO_RE.match(codigo) or codigo not in self.salas:
                self.fallos[ip].append(time.time())
                return 404, {"error": "No existe esa sala. Revisa el código con el organizador."}
            return 200, {"codigo": codigo, "sid": self._sesion(codigo), "ice": servidores_ice(), "max": MAX_PERSONAS}

    def _sesion(self, codigo: str) -> str:
        sid = secrets.token_urlsafe(18)
        self.sesiones[sid] = (codigo, time.time() + TTL_SALA)
        return sid

    def sesion_valida(self, sid: str) -> bool:
        with self.lock:
            dato = self.sesiones.get(sid or "")
            return bool(dato and dato[1] > time.time() and dato[0] in self.salas)

    def sala(self, codigo: str) -> Sala | None:
        with self.lock:
            return self.salas.get(codigo)


# ---------------------------------------------------------------- una conexión
def saneado_estado(e: object) -> dict | None:
    if not isinstance(e, dict) or e.get("modo") not in MODOS:
        return None
    salida: dict = {"modo": e["modo"]}
    for campo in ("id", "receta", "molde", "ficha"):
        v = e.get(campo)
        if v is None:
            salida[campo] = None
        elif isinstance(v, str) and (ID_RE.match(v) or (campo == "molde" and len(v) <= 80 and v.isprintable())):
            salida[campo] = v
        else:
            return None
    giro = numero(e.get("giro"), 1e5)
    salida["giro"] = giro or 0.0
    return salida


def manejar(participante: Participante, salas: Salas, primer_mensaje_s: float = 10.0) -> None:
    """Bucle de una conexión ya promovida a WebSocket. Termina al cerrarse la conexión."""
    lector, sock, sala = Lector(), participante.sock, None
    sock.settimeout(8)
    ritmo, ventana = 0, time.time()
    hasta = time.time() + primer_mensaje_s
    try:
        while participante.vivo:
            participante.vaciar()
            if not participante.vivo:
                break
            espera = max(0.1, min(25.0, hasta - time.time())) if sala is None else 25.0
            listos, _, _ = select.select([sock, participante.aviso_r], [], [], espera)
            if participante.aviso_r in listos:
                try:
                    while participante.aviso_r.recv(512):
                        pass
                except (BlockingIOError, OSError):
                    pass
            if sala is None and time.time() > hasta:
                break
            if not listos and sala is not None:
                break  # 25 s sin ni un ping del cliente: se da por perdido
            if sock in listos or (hasattr(sock, "pending") and sock.pending()):
                datos = sock.recv(65536)
                if not datos:
                    break
                for op, carga in lector.alimentar(datos):
                    if op == 8:
                        raise ConnectionError("cierre")
                    if op == 9:
                        with participante.lock:
                            participante.cola.append(trama(10, carga))
                        continue
                    if op != 1:
                        continue
                    ahora = time.time()
                    if ahora - ventana > 1:
                        ritmo, ventana = 0, ahora
                    ritmo += 1
                    if ritmo > MAX_MENSAJES_S * 2:
                        raise ConnectionError("demasiados mensajes")
                    try:
                        msg = json.loads(carga.decode("utf-8"))
                    except ValueError:
                        continue
                    if not isinstance(msg, dict):
                        continue
                    if sala is None:
                        sala = _hola(participante, salas, msg)
                        if sala is None:
                            raise ConnectionError("hola rechazado")
                    else:
                        _mensaje(participante, sala, msg)
                        sala.ultima = time.time()
    except (OSError, ValueError, ConnectionError):
        pass
    finally:
        participante.vivo = False
        s = participante.sala
        if s is not None:
            with s.lock:
                if s.gente.get(participante.id) is participante:
                    del s.gente[participante.id]
            s.ultima = time.time()
            s.difundir({"t": "sale", "id": participante.id})
        for extremo in (participante.aviso_r, participante.aviso_w):
            try:
                extremo.close()
            except OSError:
                pass
        try:
            participante.sock.sendall(trama(8, struct.pack(">H", 1000)))
        except OSError:
            pass


def _hola(p: Participante, salas: Salas, msg: dict) -> Sala | None:
    if msg.get("t") != "hola":
        return None
    codigo = limpio(msg.get("codigo"), 6).upper()
    sala = salas.sala(codigo) if CODIGO_RE.match(codigo) else None
    if sala is None:
        p.enviar({"t": "error", "texto": "No existe esa sala."})
        return None
    ticket = msg.get("org")
    es_org = isinstance(ticket, str) and hmac.compare_digest(ticket.encode(), sala.ticket.encode())
    with sala.lock:
        if es_org:  # reconexión del organizador: la conexión anterior (si queda) se cierra
            for viejo in [x for x in sala.gente.values() if x.rol == "organizador"]:
                del sala.gente[viejo.id]
                viejo.cerrar()
        rol = "organizador" if es_org else "invitado"
        asiento = sala.asiento_libre(rol)
        if asiento is None:
            p.enviar({"t": "error", "texto": f"La sala está llena ({MAX_PERSONAS} personas)."})
            return None
        p.id, p.rol, p.asiento = secrets.token_hex(4), rol, asiento
        p.nombre = limpio(msg.get("nombre"), 24, "Organizador" if es_org else "Invitado")
        p.color, p.sala = COLORES[asiento % len(COLORES)], sala
        otros = sala.publicos()
        sala.gente[p.id] = p
        estado = dict(sala.estado)
    p.enviar({"t": "ok", "id": p.id, "rol": rol, "asiento": asiento, "color": p.color, "gente": otros,
              "estado": estado, "ice": servidores_ice(), "codigo": sala.codigo})
    sala.difundir({"t": "entra", "gente": {"id": p.id, "nombre": p.nombre, "rol": p.rol, "color": p.color,
                                           "asiento": p.asiento, "mic": False}}, excepto=p.id)
    return sala


def _mensaje(p: Participante, sala: Sala, msg: dict) -> None:
    tipo = msg.get("t")
    if tipo == "ping":
        p.enviar({"t": "pong"})
    elif tipo == "pose":
        cabeza = lista(msg.get("h"), 7)
        if cabeza is None:
            return
        salida = {"t": "pose", "id": p.id, "h": cabeza, "l": lista(msg.get("l"), 7), "r": lista(msg.get("r"), 7)}
        sala.difundir(salida, excepto=p.id, soltable=True)
    elif tipo == "estado" and p.rol == "organizador":
        estado = saneado_estado(msg.get("e"))
        if estado is not None:
            with sala.lock:
                sala.estado = estado
            sala.difundir({"t": "estado", "e": estado}, excepto=p.id)
    elif tipo == "reunir" and p.rol == "organizador":
        pos, yaw = lista(msg.get("pos"), 3), numero(msg.get("yaw"), 20)
        if pos is not None and yaw is not None:
            sala.difundir({"t": "reunir", "pos": pos, "yaw": yaw}, excepto=p.id)
    elif tipo == "mic":
        p.mic = bool(msg.get("on"))
        sala.difundir({"t": "mic", "id": p.id, "on": p.mic}, excepto=p.id)
    elif tipo == "rtc":
        destino, datos = msg.get("a"), msg.get("d")
        if not isinstance(destino, str) or not isinstance(datos, dict) or len(json.dumps(datos)) > 12_000:
            return
        with sala.lock:
            otro = sala.gente.get(destino)
        if otro is not None and otro is not p:
            otro.enviar({"t": "rtc", "de": p.id, "d": datos})


def apreton(manejador, salas: Salas) -> Participante | None:
    """Convierte la petición HTTP en WebSocket. Devuelve el participante o None (ya respondió el error)."""
    h = manejador.headers
    clave = h.get("Sec-WebSocket-Key", "")
    if "websocket" not in (h.get("Upgrade") or "").lower() or "upgrade" not in (h.get("Connection") or "").lower() \
            or h.get("Sec-WebSocket-Version") != "13" or not clave or len(clave) > 40:
        manejador.send_error(400, "Se esperaba una conexión WebSocket.")
        return None
    origen = h.get("Origin")
    if origen and urlsplit(origen).netloc.lower() != (h.get("Host") or "").lower():
        manejador.send_error(403, "Origen no permitido.")
        return None
    manejador.send_response(101, "Switching Protocols")
    manejador.send_header("Upgrade", "websocket")
    manejador.send_header("Connection", "Upgrade")
    manejador.send_header("Sec-WebSocket-Accept", aceptar(clave))
    manejador.end_headers()
    manejador.wfile.flush()
    manejador.close_connection = True
    return Participante(manejador.connection, manejador.client_address[0])
