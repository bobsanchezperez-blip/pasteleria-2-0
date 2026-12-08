"""Portal autenticado para compartir Bobmoulds sin exponer el servidor Codex."""

from __future__ import annotations

import gzip
import hashlib
import hmac
import html
import http.client
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / "private"
DB_PATH = PRIVATE / "access.sqlite3"
INITIAL_CREDENTIALS = PRIVATE / "ADMIN_INICIAL.txt"
RESET_CREDENTIALS = PRIVATE / "ADMIN_ACCESO.txt"
HOST = "127.0.0.1"
PORT = 8766
BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 8765
SESSION_SECONDS = 12 * 60 * 60
INVITE_SECONDS = 7 * 24 * 60 * 60
MAX_BODY = 36_000_000
USERNAME = re.compile(r"^[A-Za-z0-9_.-]{3,40}$")
READ_PATHS = ("/catalogo", "/fichas", "/indice", "/glosario", "/imagenes/", "/cartel_referencia.jpeg",
              "/vr", "/api/vr/datos", "/api/vr/neuro", "/api/obrador", "/maridaje", "/api/maridaje/combinar", "/api/flavordb/estado", "/material", "/i18n/", "/escuela", "/api/escuela", "/etiquetas", "/api/etiquetas",
              "/api/buscar", "/panaderia", "/api/panaderia", "/macarons", "/api/macarons")
LOGIN_WINDOW = 900            # segundos en los que se cuentan los accesos fallidos
LOGIN_MAX = 5                 # fallos por persona (IP real) antes de hacerla esperar
LOGIN_MAX_GLOBAL = 60         # fallos entre todos: freno a un ataque repartido entre muchas IP
RATE_WINDOW = 60
RATE_MAX_SESSION = 600        # peticiones por minuto con sesión iniciada
RATE_MAX_ANON = 60            # peticiones por minuto sin sesión (pantalla de acceso, invitaciones)
ROBOTS = b"User-agent: *\nDisallow: /\n"
TOKEN_META = re.compile(rb'(<meta name="bobmoulds-token" content=")[^"]*(")')
IP = re.compile(r"^[0-9A-Fa-f:.]{3,45}$")


CALC_ACTIONS = ("calcular", "agua", "friccion")  # cálculos de Panadería: no guardan nada
_BACKEND = {"token": ""}


def backend_token(refresh: bool = False) -> str:
    """Token del servidor local, leído en este PC. Sirve para reenviar un cálculo de una cuenta de lectura sin dárselo a ella."""
    if refresh or not _BACKEND["token"]:
        connection = http.client.HTTPConnection(BACKEND_HOST, BACKEND_PORT, timeout=15)
        try:
            connection.request("GET", "/catalogo", headers={"Host": f"{BACKEND_HOST}:{BACKEND_PORT}"})
            match = re.search(rb'<meta name="bobmoulds-token" content="([A-Za-z0-9_-]{20,})"', connection.getresponse().read())
            _BACKEND["token"] = match.group(1).decode("ascii") if match else ""
        except OSError:
            _BACKEND["token"] = ""
        finally:
            connection.close()
    return _BACKEND["token"]


def is_calculation(path: str, body: bytes | None) -> bool:
    if path != "/api/panaderia" or not body or len(body) > 4096:
        return False
    try:
        request = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        return False
    return isinstance(request, dict) and request.get("accion") in CALC_ACTIONS


def can_read(path: str) -> bool:
    """Rutas que ve una cuenta de lectura: coincidencia exacta, o prefijo sólo en carpetas."""
    for prefix in READ_PATHS:
        if path == prefix or (prefix.endswith("/") and path.startswith(prefix)):
            return True
    return path.startswith("/vr/")


# Vista del catálogo → ruta que carga. Las que una cuenta de lectura no puede abrir se le ocultan.
VIEW_PATHS = {"indice": "/indice", "catalogo": "/fichas", "glosario": "/glosario", "maridaje": "/maridaje", "material": "/material",
              "obrador": "/vr", "panaderia": "/panaderia", "parametrico": "/parametrico", "macarons": "/macarons", "neuro": "/neurogastronomia", "mise": "/mise", "bombon": "/bombon", "edificio": "/edificio", "disco": "/disco", "analisis": "/analisis", "escuela": "/escuela",
              "escandallo": "/escandallo", "etiquetas": "/etiquetas", "taller": "/taller", "crear": "/CREADOR_FICHAS.html"}


def hidden_views() -> list[str]:
    return sorted(view for view, path in VIEW_PATHS.items() if not can_read(path))


def launches_program(path: str, body: bytes | None) -> bool:
    """¿Esta petición abriría Blender/MoldBoxer en el PC del organizador? Sólo el administrador puede."""
    if path == "/bobmoulds/api/pedido":
        return True  # generar un molde de Bobmoulds abre Blender/MoldBoxer en este PC
    if path not in ("/api/taller", "/api/bandeja"):
        return False
    try:
        request = json.loads(body or b"")
    except (ValueError, UnicodeDecodeError):
        return True  # no se puede saber: se trata como peligrosa
    if not isinstance(request, dict):
        return True
    return request.get("accion") == "moldboxer" or bool(request.get("abrir_moldboxer"))


def filter_for_viewer(path: str, payload: bytes, content_type: str) -> bytes:
    """Lo que no debe llegar a una cuenta de lectura: el token del servidor, rutas del PC, costes y notas internas."""
    if content_type.startswith("text/html"):
        payload = TOKEN_META.sub(rb"\1\2", payload)
        if path == "/catalogo":
            meta = '<meta name="bobmoulds-ocultar" content="' + ",".join(hidden_views()) + '">'
            payload = payload.replace(b"</head>", meta.encode("ascii") + b"</head>", 1)
        return payload
    if path not in ("/api/obrador", "/api/vr/datos") or not content_type.startswith("application/json"):
        return payload
    try:
        data = json.loads(payload)
    except ValueError:
        return b'{"error": "No disponible."}'
    view = data.get("obrador") if path == "/api/vr/datos" else data
    if isinstance(view, dict):
        view.pop("carpeta_moldes", None)
        view.pop("silicona_eur_g", None)
        for item in (view.get("fichas") or {}).values():
            if isinstance(item, dict) and "notas" in item:
                item["notas"] = []
    return json.dumps(data, ensure_ascii=False).encode("utf-8")


class Limiter:
    """Cuenta sucesos por clave en una ventana de tiempo (accesos fallidos, peticiones por sesión)."""

    def __init__(self) -> None:
        self.hits: dict[str, list[float]] = {}
        self.lock = threading.Lock()

    def count(self, key: str, window: int) -> int:
        with self.lock:
            recent = [stamp for stamp in self.hits.get(key, []) if stamp > time.time() - window]
            if recent:
                self.hits[key] = recent
            else:
                self.hits.pop(key, None)
            return len(recent)

    def add(self, key: str, window: int) -> int:
        with self.lock:
            limit = time.time() - window
            if len(self.hits) > 5000:  # no crecer sin fin si llegan muchas IP distintas
                self.hits = {k: v for k, v in self.hits.items() if v and v[-1] > limit}
            recent = [stamp for stamp in self.hits.get(key, []) if stamp > limit]
            recent.append(time.time())
            self.hits[key] = recent
            return len(recent)


def now() -> int:
    return int(time.time())


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def password_hash(password: str, salt: bytes | None = None) -> str:
    if not 12 <= len(password) <= 200:
        raise ValueError("La contraseña debe tener entre 12 y 200 caracteres.")
    salt = salt or secrets.token_bytes(16)
    result = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return salt.hex() + ":" + result.hex()


def password_matches(password: str, encoded: str) -> bool:
    try:
        salt_hex, expected = encoded.split(":", 1)
        actual = password_hash(password, bytes.fromhex(salt_hex)).split(":", 1)[1]
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def invitation_token(value: str) -> str:
    """Acepta un código o un enlace completo sin relajar el formato del token."""
    candidate = value.strip()
    if "/invite/" in candidate:
        candidate = urlsplit(candidate).path.rsplit("/invite/", 1)[-1]
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", candidate):
        raise ValueError("El código de invitación no es válido.")
    return candidate


def role_label(role: str) -> str:
    return {"admin": "Administrador", "editor": "Edición y generación", "viewer": "Lectura"}.get(role, role)


class AccessStore:
    def __init__(self, path: Path = DB_PATH):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS users(
              id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
              password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('viewer','editor','admin')),
              active INTEGER NOT NULL DEFAULT 1, created_at INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS sessions(
              token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, csrf TEXT NOT NULL,
              expires_at INTEGER NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id));
            CREATE TABLE IF NOT EXISTS invites(
              token_hash TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('viewer','editor')),
              expires_at INTEGER NOT NULL, used_at INTEGER, created_by INTEGER NOT NULL,
              FOREIGN KEY(created_by) REFERENCES users(id));
        """)
        self.db.commit()

    def user_count(self) -> int:
        return int(self.db.execute("SELECT COUNT(*) FROM users").fetchone()[0])

    def create_user(self, username: str, password: str, role: str) -> int:
        username = username.strip()
        if not USERNAME.fullmatch(username):
            raise ValueError("Usuario inválido: usa 3–40 letras, números, punto, guion o guion bajo.")
        if role not in ("viewer", "editor", "admin"):
            raise ValueError("Rol inválido.")
        try:
            row = self.db.execute(
                "INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,?,?)",
                (username, password_hash(password), role, now()),
            )
            self.db.commit()
            return int(row.lastrowid)
        except sqlite3.IntegrityError as error:
            raise ValueError("Ese usuario ya existe.") from error

    def authenticate(self, username: str, password: str) -> dict | None:
        row = self.db.execute("SELECT * FROM users WHERE username=? AND active=1", (username.strip(),)).fetchone()
        if not row or not password_matches(password, row["password_hash"]):
            return None
        return dict(row)

    def change_password(self, user_id: int, password: str) -> None:
        encoded = password_hash(password)
        changed = self.db.execute(
            "UPDATE users SET password_hash=? WHERE id=? AND active=1",
            (encoded, user_id),
        ).rowcount
        if changed != 1:
            raise ValueError("No se pudo actualizar la cuenta.")
        self.db.commit()

    def change_admin_password(self, password: str) -> None:
        encoded = password_hash(password)
        changed = self.db.execute(
            "UPDATE users SET password_hash=? WHERE username='admin' AND role='admin' AND active=1",
            (encoded,),
        ).rowcount
        if changed != 1:
            raise ValueError("No existe una cuenta admin activa inequívoca.")
        self.db.commit()

    def create_session(self, user_id: int) -> tuple[str, str]:
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
        self.db.execute("DELETE FROM sessions WHERE expires_at<?", (now(),))
        self.db.execute("INSERT INTO sessions VALUES(?,?,?,?)", (digest(token), user_id, csrf, now() + SESSION_SECONDS))
        self.db.commit()
        return token, csrf

    def session(self, token: str) -> dict | None:
        row = self.db.execute(
            "SELECT u.id,u.username,u.role,s.csrf,s.expires_at FROM sessions s JOIN users u ON u.id=s.user_id "
            "WHERE s.token_hash=? AND s.expires_at>? AND u.active=1", (digest(token), now()),
        ).fetchone()
        return dict(row) if row else None

    def logout(self, token: str) -> None:
        self.db.execute("DELETE FROM sessions WHERE token_hash=?", (digest(token),))
        self.db.commit()

    def create_invite(self, creator: int, role: str) -> str:
        if role not in ("viewer", "editor"):
            raise ValueError("Rol de invitación inválido.")
        token = secrets.token_urlsafe(32)
        self.db.execute("INSERT INTO invites VALUES(?,?,?,?,?)", (digest(token), role, now() + INVITE_SECONDS, None, creator))
        self.db.commit()
        return token

    def invite(self, token: str) -> dict | None:
        row = self.db.execute("SELECT * FROM invites WHERE token_hash=? AND used_at IS NULL AND expires_at>?", (digest(token), now())).fetchone()
        return dict(row) if row else None

    def accept_invite(self, token: str, username: str, password: str) -> int:
        invitation = self.invite(token)
        if not invitation:
            raise ValueError("La invitación no existe, ya se utilizó o ha caducado.")
        username = username.strip()
        if not USERNAME.fullmatch(username):
            raise ValueError("Usuario inválido: usa 3–40 letras, números, punto, guion o guion bajo.")
        encoded = password_hash(password)
        with self.db:
            try:
                cursor = self.db.execute(
                    "INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,?,?)",
                    (username, encoded, invitation["role"], now()),
                )
            except sqlite3.IntegrityError as error:
                raise ValueError("Ese usuario ya existe.") from error
            changed = self.db.execute("UPDATE invites SET used_at=? WHERE token_hash=? AND used_at IS NULL", (now(), digest(token))).rowcount
            if changed != 1:
                raise ValueError("La invitación ya no está disponible.")
        return int(cursor.lastrowid)


def bootstrap_admin(store: AccessStore) -> None:
    if store.user_count():
        return
    password = secrets.token_urlsafe(18)
    store.create_user("admin", password, "admin")
    INITIAL_CREDENTIALS.write_text(
        "USUARIO: admin\nCONTRASEÑA TEMPORAL: " + password +
        "\n\nEste archivo se elimina tras el primer inicio de sesión correcto del administrador.\n",
        encoding="utf-8",
    )


def page(title: str, body: str) -> bytes:
    return ("""<!doctype html><html lang=\"es\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>"""
            + html.escape(title) + """ · Bobmoulds</title><style>*{box-sizing:border-box}body{margin:0;background:#201f1d;color:#211d19;font:16px/1.45 Arial}main{max-width:620px;margin:5vh auto;padding:28px;background:#fffaf4;border-radius:16px}h1{margin-top:0}label{display:block;margin:14px 0 6px;font-weight:bold}input,select,button{width:100%;padding:12px;border:1px solid #aa7b58;border-radius:8px;font:inherit}button{margin-top:18px;background:#793d24;color:#fff;font-weight:bold;cursor:pointer}.error{background:#ffe1dc;padding:10px}.links,.access-tabs{display:flex;gap:8px;flex-wrap:wrap}.links a,.access-tabs a{color:#793d24}.access-tabs{margin:20px 0;border-bottom:1px solid #d7bba5;padding-bottom:10px}.access-tabs a{padding:9px 12px;border-radius:8px;text-decoration:none;font-weight:bold}.access-tabs a.active{background:#793d24;color:#fff}.invite{padding:12px;background:#fff0d7;overflow-wrap:anywhere;border-radius:8px}.profile-card{background:#f4e7d8;padding:16px;border-radius:12px;margin:18px 0}.muted{color:#6b625a;font-size:.9rem}.danger{background:#4d4540}@media(max-width:640px){main{margin:0;min-height:100vh;border-radius:0;padding:22px}}</style></head><body><main>"""
            + body + "</main></body></html>").encode("utf-8")


class PortalHandler(BaseHTTPRequestHandler):
    store: AccessStore
    failures = Limiter()
    requests = Limiter()

    def log_message(self, format: str, *args: object) -> None:
        return

    def send_bytes(self, status: int, payload: bytes, content_type: str = "text/html; charset=utf-8", headers: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Robots-Tag", "noindex, nofollow, noarchive")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(payload)

    def send_proxy(self, status: int, payload: bytes, headers: list[tuple[str, str]], user: dict | None = None) -> None:
        if user and urlsplit(self.path).path == "/catalogo":
            control = '<a class="profile" href="/perfil" aria-label="Abrir perfil">Perfil · ' + html.escape(user["username"]) + '</a>'
            payload = payload.replace(b"<!--__PROFILE_CONTROL__-->", control.encode("utf-8"))
        if user and user["role"] == "viewer":
            found = {key.lower(): value for key, value in headers}
            if found.get("content-encoding") == "gzip":
                try:
                    payload = gzip.decompress(payload)
                except (OSError, EOFError):
                    payload = b""
                headers = [(key, value) for key, value in headers if key.lower() != "content-encoding"]
            payload = filter_for_viewer(urlsplit(self.path).path, payload, found.get("content-type", ""))
        found = {key.lower(): value for key, value in headers}
        kind = found.get("content-type", "").split(";")[0].strip()
        zipped = False
        if ("content-encoding" not in found and len(payload) >= 1024 and status == 200
                and kind in ("text/html", "text/javascript", "application/json")
                and "gzip" in (self.headers.get("Accept-Encoding") or "").lower()):
            payload, zipped = gzip.compress(payload, compresslevel=6), True  # por el túnel, el peso es lo que más se nota
        path = urlsplit(self.path).path
        self.send_response(status)
        allowed = {"content-type", "content-encoding", "content-security-policy"}
        for key, value in headers:
            if key.lower() in allowed:
                self.send_header(key, value)
        if zipped:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("X-Robots-Tag", "noindex, nofollow, noarchive")
        self.send_header("Content-Length", str(len(payload)))
        # Las fotos llevan su huella por nombre y no cambian: el navegador de quien tiene sesión puede guardarlas.
        self.send_header("Cache-Control", "private, max-age=604800" if status == 200 and path.startswith("/imagenes/") else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.end_headers()
        for offset in range(0, len(payload), 65_536):
            self.wfile.write(payload[offset:offset + 65_536])

    def redirect(self, location: str, cookie: str | None = None) -> None:
        headers = {"Location": location}
        if cookie:
            headers["Set-Cookie"] = cookie
        self.send_bytes(303, b"", headers=headers)

    def cookie_token(self) -> str:
        jar = SimpleCookie(self.headers.get("Cookie", ""))
        return jar["bm_session"].value if "bm_session" in jar else ""

    def current_user(self) -> dict | None:
        token = self.cookie_token()
        return self.store.session(token) if token else None

    def read_form(self, limit: int = 8192) -> dict[str, str]:
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= limit:
            raise ValueError("Formulario inválido.")
        values = parse_qs(self.rfile.read(length).decode("utf-8"), strict_parsing=True)
        return {key: items[0] for key, items in values.items() if len(items) == 1}

    def secure_cookie(self, token: str) -> str:
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto", "").lower() == "https" else ""
        return f"bm_session={token}; Path=/; Max-Age={SESSION_SECONDS}; HttpOnly; SameSite=Strict{secure}"

    def is_direct_local(self) -> bool:
        host = self.headers.get("Host", "").lower()
        forwarded = any(self.headers.get(name) for name in ("X-Forwarded-For", "X-Forwarded-Host", "X-Forwarded-Proto"))
        return self.client_address[0] in ("127.0.0.1", "::1") and host in (f"{HOST}:{PORT}", f"localhost:{PORT}") and not forwarded

    def client_key(self) -> str:
        """Quién llama de verdad. Por el túnel todas las conexiones llegan desde este PC: la IP real la pone Cloudflare."""
        address = self.client_address[0]
        forwarded = (self.headers.get("CF-Connecting-IP") or "").strip()
        if address in ("127.0.0.1", "::1") and IP.fullmatch(forwarded):
            return forwarded
        return address

    def too_many_requests(self, user: dict | None) -> bool:
        key = "s:" + digest(self.cookie_token()) if user else "a:" + self.client_key()
        if self.requests.add(key, RATE_WINDOW) <= (RATE_MAX_SESSION if user else RATE_MAX_ANON):
            return False
        self.send_bytes(429, page("Espera", "<h1>Demasiadas peticiones</h1><p>Espera un minuto y vuelve a intentarlo.</p>"), headers={"Retry-After": str(RATE_WINDOW)})
        return True

    def do_GET(self) -> None:
        parsed = urlsplit(self.path)
        path = parsed.path
        if path == "/robots.txt":
            self.send_bytes(200, ROBOTS, "text/plain; charset=utf-8")
            return
        user = self.current_user()
        if self.too_many_requests(user):
            return
        if path == "/recuperar-admin-local":
            if not self.is_direct_local():
                self.send_bytes(404, page("No disponible", "<h1>No disponible</h1>"))
                return
            body = '<h1>Recuperar administrador</h1><p>Esta pantalla sólo funciona directamente desde este ordenador.</p><form method="post" action="/recuperar-admin-local"><label>Nueva contraseña</label><input type="password" name="password" minlength="12" autocomplete="new-password" required><label>Repetir contraseña</label><input type="password" name="confirm" minlength="12" autocomplete="new-password" required><button>Guardar y entrar</button></form>'
            self.send_bytes(200, page("Recuperar administrador", body))
            return
        if path == "/login":
            if user:
                self.redirect("/catalogo")
                return
            body = '<h1>Acceso por invitación</h1><p>Introduce tu usuario y contraseña.</p><form method="post" action="/auth/login"><label>Usuario</label><input name="username" autocomplete="username" required><label>Contraseña</label><input type="password" name="password" autocomplete="current-password" required><button>Entrar</button></form><p class="links"><a href="/acceso/aceptar">Tengo un código de invitación</a></p>'
            self.send_bytes(200, page("Acceso", body))
            return
        if path == "/acceso/aceptar":
            body = '<h1>Aceptar invitación</h1><p>Introduce el código recibido o pega el enlace completo.</p><form method="post" action="/acceso/usar-codigo"><label>Código o enlace</label><input name="code" autocomplete="off" required><button>Continuar</button></form><p class="links"><a href="/login">Ya tengo cuenta</a></p>'
            self.send_bytes(200, page("Aceptar invitación", body))
            return
        if path.startswith("/invite/"):
            token = path.removeprefix("/invite/")
            if not self.store.invite(token):
                self.send_bytes(410, page("Invitación", '<h1>Invitación no disponible</h1><p>Ha caducado o ya fue utilizada.</p>'))
                return
            body = '<h1>Crear acceso</h1><p>Esta invitación sólo puede utilizarse una vez.</p><form method="post" action="/auth/accept"><input type="hidden" name="invite" value="' + html.escape(token, quote=True) + '"><label>Usuario</label><input name="username" minlength="3" maxlength="40" required><label>Contraseña</label><input type="password" name="password" minlength="12" required><button>Crear cuenta</button></form>'
            self.send_bytes(200, page("Invitación", body))
            return
        if not user:
            self.redirect("/login?next=" + quote(path))
            return
        if path == "/perfil":
            admin_link = '<a href="/acceso/admin">Administrar invitaciones</a>' if user["role"] == "admin" else ''
            body = '<h1>Perfil</h1><div class="profile-card"><strong>' + html.escape(user["username"]) + '</strong><br><span>' + html.escape(role_label(user["role"])) + '</span></div><p class="links"><a href="/catalogo">Volver al catálogo</a>' + admin_link + '<a href="/perfil/contrasena">Cambiar contraseña</a><a href="/acceso/aceptar">Aceptar otra invitación</a></p><form method="post" action="/auth/logout"><input type="hidden" name="csrf" value="' + html.escape(user["csrf"], quote=True) + '"><button class="danger">Cerrar sesión</button></form>'
            self.send_bytes(200, page("Perfil", body))
            return
        if path == "/perfil/contrasena":
            body = '<h1>Cambiar contraseña</h1><p>Escribe una contraseña nueva de al menos 12 caracteres.</p><form method="post" action="/perfil/contrasena"><input type="hidden" name="csrf" value="' + html.escape(user["csrf"], quote=True) + '"><label>Nueva contraseña</label><input type="password" name="password" minlength="12" autocomplete="new-password" required><label>Repetir contraseña</label><input type="password" name="confirm" minlength="12" autocomplete="new-password" required><button>Guardar contraseña</button></form><p class="links"><a href="/perfil">Cancelar</a></p>'
            self.send_bytes(200, page("Cambiar contraseña", body))
            return
        if path == "/acceso/admin":
            if user["role"] != "admin":
                self.send_bytes(403, page("Acceso denegado", "<h1>Acceso denegado</h1>"))
                return
            tab = parse_qs(parsed.query).get("tab", ["crear"])[0]
            tabs = '<nav class="access-tabs" aria-label="Gestión de acceso"><a class="' + ('active' if tab == 'crear' else '') + '" href="/acceso/admin?tab=crear">Crear código</a><a class="' + ('active' if tab == 'aceptar' else '') + '" href="/acceso/admin?tab=aceptar">Aceptar invitación</a></nav>'
            if tab == "aceptar":
                panel = '<p>Introduce un código recibido o pega el enlace completo.</p><form method="post" action="/acceso/usar-codigo"><label>Código o enlace</label><input name="code" autocomplete="off" required><button>Continuar</button></form>'
            else:
                panel = '<p class="muted">Los códigos caducan en siete días y sólo se usan una vez.</p><form method="post" action="/acceso/invite"><input type="hidden" name="csrf" value="' + html.escape(user["csrf"], quote=True) + '"><label>Permisos</label><select name="role"><option value="viewer">Lectura</option><option value="editor">Edición y generación</option></select><button>Crear código de invitación</button></form>'
            body = '<h1>Administración de accesos</h1>' + tabs + panel + '<p class="links"><a href="/perfil">Volver al perfil</a><a href="/catalogo">Ir al catálogo</a></p>'
            self.send_bytes(200, page("Administración", body))
            return
        if path == "/":
            self.redirect("/catalogo")
            return
        if user["role"] == "viewer" and not can_read(path):
            self.send_bytes(403, page("Sólo lectura", "<h1>Cuenta de lectura</h1><p>Esta invitación no permite crear ni modificar fichas.</p><p><a href=\"/catalogo\">Volver al catálogo</a></p>"))
            return
        self.proxy()

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        if self.too_many_requests(self.current_user()):
            return
        if path == "/recuperar-admin-local":
            if not self.is_direct_local():
                self.send_bytes(404, page("No disponible", "<h1>No disponible</h1>"))
                return
            try:
                form = self.read_form()
                if form.get("password", "") != form.get("confirm", ""):
                    raise ValueError("Las contraseñas no coinciden.")
                self.store.change_admin_password(form.get("password", ""))
                RESET_CREDENTIALS.unlink(missing_ok=True)
                admin = self.store.authenticate("admin", form.get("password", ""))
                token, _ = self.store.create_session(admin["id"])
                self.redirect("/catalogo", self.secure_cookie(token))
            except ValueError as error:
                self.send_bytes(400, page("Recuperar administrador", '<h1>No se pudo cambiar</h1><p class="error">' + html.escape(str(error)) + '</p><p><a href="/recuperar-admin-local">Volver</a></p>'))
            return
        if path == "/acceso/usar-codigo":
            try:
                form = self.read_form()
                self.redirect("/invite/" + invitation_token(form.get("code", "")))
            except ValueError as error:
                self.send_bytes(400, page("Aceptar invitación", '<h1>Código no válido</h1><p class="error">' + html.escape(str(error)) + '</p><p><a href="/acceso/aceptar">Volver</a></p>'))
            return
        if path == "/auth/login":
            who = self.client_key()
            local = self.is_direct_local()  # desde el propio PC nunca te quedas fuera por culpa de otros
            if self.failures.count(who, LOGIN_WINDOW) >= LOGIN_MAX or (not local and self.failures.count("*", LOGIN_WINDOW) >= LOGIN_MAX_GLOBAL):
                self.send_bytes(429, page("Espera", "<h1>Demasiados intentos</h1><p>Espera 15 minutos.</p>"))
                return
            try:
                form = self.read_form()
                user = self.store.authenticate(form.get("username", ""), form.get("password", ""))
            except ValueError:
                user = None
            if not user:
                self.failures.add(who, LOGIN_WINDOW)
                self.failures.add("*", LOGIN_WINDOW)
                self.send_bytes(401, page("Acceso", '<h1>Acceso rechazado</h1><p class="error">Usuario o contraseña incorrectos.</p><p><a href="/login">Intentar de nuevo</a></p>'))
                return
            token, _ = self.store.create_session(user["id"])
            if user["role"] == "admin" and INITIAL_CREDENTIALS.exists():
                INITIAL_CREDENTIALS.unlink()
            self.redirect("/catalogo", self.secure_cookie(token))
            return
        if path == "/auth/accept":
            try:
                form = self.read_form()
                user_id = self.store.accept_invite(form.get("invite", ""), form.get("username", ""), form.get("password", ""))
                token, _ = self.store.create_session(user_id)
                self.redirect("/catalogo", self.secure_cookie(token))
            except ValueError as error:
                self.send_bytes(400, page("Invitación", "<h1>No se pudo crear la cuenta</h1><p class=\"error\">" + html.escape(str(error)) + "</p>"))
            return
        user = self.current_user()
        if not user:
            self.redirect("/login")
            return
        if path == "/auth/logout":
            try:
                form = self.read_form()
                if not hmac.compare_digest(form.get("csrf", ""), user["csrf"]):
                    raise ValueError("Operación no autorizada.")
                self.store.logout(self.cookie_token())
                self.redirect("/login", "bm_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")
            except ValueError as error:
                self.send_bytes(403, page("Cerrar sesión", '<h1>No autorizado</h1><p>' + html.escape(str(error)) + '</p>'))
            return
        if path == "/perfil/contrasena":
            try:
                form = self.read_form()
                if not hmac.compare_digest(form.get("csrf", ""), user["csrf"]):
                    raise ValueError("Operación no autorizada.")
                if form.get("password", "") != form.get("confirm", ""):
                    raise ValueError("Las contraseñas no coinciden.")
                self.store.change_password(user["id"], form.get("password", ""))
                if user["role"] == "admin":
                    RESET_CREDENTIALS.unlink(missing_ok=True)
                self.send_bytes(200, page("Contraseña actualizada", '<h1>Contraseña actualizada</h1><p>Ya puedes usarla en el acceso público.</p><p class="links"><a href="/catalogo">Volver al catálogo</a><a href="/perfil">Volver al perfil</a></p>'))
            except ValueError as error:
                self.send_bytes(400, page("Cambiar contraseña", '<h1>No se pudo cambiar</h1><p class="error">' + html.escape(str(error)) + '</p><p><a href="/perfil/contrasena">Volver</a></p>'))
            return
        if path == "/acceso/invite":
            try:
                form = self.read_form()
                if user["role"] != "admin" or not hmac.compare_digest(form.get("csrf", ""), user["csrf"]):
                    raise ValueError("Operación no autorizada.")
                token = self.store.create_invite(user["id"], form.get("role", ""))
                relative = "/invite/" + token
                host = self.headers.get("X-Forwarded-Host") or self.headers.get("Host", "")
                if not re.fullmatch(r"[A-Za-z0-9.-]+(?::[0-9]{1,5})?", host):
                    host = f"{HOST}:{PORT}"
                scheme = "https" if self.headers.get("X-Forwarded-Proto", "").lower() == "https" else "http"
                full_link = scheme + "://" + host + relative
                body = '<h1>Invitación creada</h1><p>Comparte el código o el enlace. La persona elegirá usuario y contraseña.</p><label>Código</label><p class="invite">' + html.escape(token) + '</p><label>Enlace directo</label><p class="invite">' + html.escape(full_link) + '</p><p class="muted">Caduca en siete días y sólo funciona una vez.</p><p class="links"><a href="/acceso/admin">Crear otra</a><a href="/perfil">Volver al perfil</a></p>'
                self.send_bytes(201, page("Invitación creada", body))
            except ValueError as error:
                self.send_bytes(403, page("Invitación", "<h1>No autorizado</h1><p>" + html.escape(str(error)) + "</p>"))
            return
        if user["role"] not in ("editor", "admin"):
            if path == "/api/panaderia":
                self.proxy(calculation_only=True)  # la calculadora de pan no guarda nada
                return
            self.send_bytes(403, page("Sólo lectura", "<h1>Cuenta de lectura</h1>"))
            return
        self.proxy()

    def proxy(self, calculation_only: bool = False) -> None:
        if urlsplit(self.path).path.startswith("/api/cerebro"):
            # BrainSpark es el cerebro privado de Chago: los invitados del portal no le hablan.
            self.send_error(403); return
        length = int(self.headers.get("Content-Length", "0"))
        if length < 0 or length > MAX_BODY:
            self.send_error(413); return
        body = self.rfile.read(length) if length else None
        user = self.current_user()
        if self.command == "POST" and (not user or user["role"] != "admin") and launches_program(urlsplit(self.path).path, body):
            payload = json.dumps({"error": "Abrir Blender o MoldBoxer sólo está permitido al administrador."}, ensure_ascii=False).encode("utf-8")
            self.send_proxy(403, payload, [("Content-Type", "application/json; charset=utf-8")], user)
            return
        headers = {key: value for key, value in self.headers.items() if key.lower() in ("content-type", "x-bobmoulds-token")}
        headers["Host"] = f"{BACKEND_HOST}:{BACKEND_PORT}"
        if calculation_only:
            if not is_calculation(urlsplit(self.path).path, body):
                payload = json.dumps({"error": "Tu cuenta es de lectura: puedes calcular, pero no guardar."}, ensure_ascii=False).encode("utf-8")
                self.send_proxy(403, payload, [("Content-Type", "application/json; charset=utf-8")], user)
                return
            headers = {"Content-Type": "application/json", "Host": headers["Host"], "X-Bobmoulds-Token": backend_token()}
        if self.command == "POST":
            headers["Origin"] = f"http://{BACKEND_HOST}:{BACKEND_PORT}"
        connection = http.client.HTTPConnection(BACKEND_HOST, BACKEND_PORT, timeout=180)
        try:
            connection.request(self.command, self.path, body=body, headers=headers)
            response = connection.getresponse()
            payload = response.read()
            if calculation_only and response.status == 403:  # el servidor local se reinició: token nuevo
                connection.close()
                headers["X-Bobmoulds-Token"] = backend_token(refresh=True)
                connection = http.client.HTTPConnection(BACKEND_HOST, BACKEND_PORT, timeout=180)
                connection.request(self.command, self.path, body=body, headers=headers)
                response = connection.getresponse()
                payload = response.read()
            self.send_proxy(response.status, payload, response.getheaders(), self.current_user())
        except OSError:
            self.send_bytes(503, page("Servicio no disponible", "<h1>Servidor local detenido</h1><p>Inicia el creador y vuelve a intentarlo.</p>"))
        finally:
            connection.close()


def main() -> None:
    store = AccessStore()
    bootstrap_admin(store)
    PortalHandler.store = store
    server = ThreadingHTTPServer((HOST, PORT), PortalHandler)
    print(f"Portal protegido listo en http://{HOST}:{PORT}/", flush=True)
    if INITIAL_CREDENTIALS.exists():
        print("Credenciales iniciales guardadas en: " + str(INITIAL_CREDENTIALS), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
