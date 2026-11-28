"""BrainSpark como asistente de toda la app (modo «JARVIS»).

El navegador (JARVIS.js) escucha, transcribe con la voz de BrainSpark y resuelve en local lo inmediato
(navegar, temporizadores, callarse). Todo lo demás llega aquí con lo que el usuario tiene delante:
sección, ficha abierta, texto visible y los controles de la página (con su valor actual).
BrainSpark devuelve una respuesta breve para decir en voz alta y, si hace falta, acciones sobre la página.
Este módulo solo valida: una acción que no nombra una sección o un control que existen se descarta.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

import cerebro

ACCIONES = {"navegar", "ficha", "poner", "pulsar", "temporizador", "recordatorio", "investigar"}
MAX_TEXTO = 600
MAX_CONTROLES = 140

INSTRUCCIONES = """Eres BrainSpark, el asistente de voz de Pastelería 2.0 (Bobmoulds), al estilo de JARVIS: atento, educado y muy breve.
Respondes en español, en una o dos frases que se van a leer en voz alta (sin listas ni markdown).
Puedes actuar sobre la aplicación. Responde SOLO con un objeto JSON, sin texto alrededor:
{"di": "lo que dices en voz alta", "acciones": [ ... ]}
Acciones posibles (usa solo las que hagan falta, en orden):
  {"tipo": "navegar", "seccion": "<id de una sección de la lista>"}
  {"tipo": "ficha", "id": "<código de ficha, p. ej. P20-03>"}
  {"tipo": "poner", "control": "<clave de un control de la lista>", "valor": "<valor>"}
  {"tipo": "pulsar", "control": "<clave de un botón de la lista>"}
  {"tipo": "temporizador", "segundos": <número>, "etiqueta": "<qué es>"}
  {"tipo": "recordatorio", "minutos": <número>, "texto": "<qué recordar>"}
  {"tipo": "investigar", "pregunta": "<qué buscar en internet>"}   (precios actuales, proveedores, normativa, técnicas o datos que no estén en el contexto; se responde con fuentes)
Reglas: usa solo claves de control y secciones que aparezcan abajo; respeta mínimo y máximo de cada control;
si te falta un dato, pregúntalo en "di" sin acciones; no inventes cifras, recetas ni datos que no estén en el contexto.
"""


def _clean(text: object, limit: int) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def _vista(vista: dict) -> tuple[str, set, set]:
    """Texto de contexto para BrainSpark y los conjuntos de claves válidas (controles y secciones)."""
    vista = vista if isinstance(vista, dict) else {}
    partes, claves, secciones = [], set(), set()
    secs = [s for s in (vista.get("secciones") or []) if isinstance(s, dict)][:40]
    for s in secs:
        sid = _clean(s.get("id"), 30)
        if re.fullmatch(r"[a-z]{2,30}", sid):
            secciones.add(sid)
    partes.append("Secciones: " + "; ".join(f"{_clean(s.get('id'), 30)} = {_clean(s.get('nombre'), 60)}" for s in secs))
    partes.append("Sección abierta: " + (_clean(vista.get("seccion"), 30) or "inicio") + (" · " + _clean(vista.get("titulo"), 120) if vista.get("titulo") else ""))
    ficha = _clean(vista.get("ficha"), 40)
    if ficha and cerebro.ID_PATTERN.fullmatch(ficha):
        r = cerebro.recipe(ficha)
        if r is not None:
            partes.append("Ficha abierta:\n" + cerebro.summary(r)[:1600])
    if vista.get("texto"):
        partes.append("Texto visible (extracto): " + _clean(vista.get("texto"), 1500))
    filas = []
    for c in [c for c in (vista.get("controles") or []) if isinstance(c, dict)][:MAX_CONTROLES]:
        k = _clean(c.get("k"), 60)
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", k):
            continue
        claves.add(k)
        linea = f"{k} [{_clean(c.get('tipo'), 12)}] «{_clean(c.get('etiqueta'), 80)}»"
        if c.get("valor") not in (None, ""):
            linea += f" = {_clean(c.get('valor'), 60)}"
        if c.get("min") not in (None, "") or c.get("max") not in (None, ""):
            linea += f" (de {_clean(c.get('min'), 12)} a {_clean(c.get('max'), 12)})"
        if c.get("opciones"):
            linea += " opciones: " + " | ".join(_clean(o, 40) for o in list(c["opciones"])[:20])
        filas.append(linea)
    partes.append("Controles de la página:\n" + ("\n".join(filas) if filas else "(ninguno)"))
    return "\n".join(partes), claves, secciones


def build_message(texto: str, vista: dict, historial: list | None = None) -> tuple[str, set, set]:
    texto = _clean(texto, MAX_TEXTO)
    if not texto:
        raise ValueError("No he oído nada.")
    contexto, claves, secciones = _vista(vista)
    previo = []
    for h in (historial or [])[-6:]:
        if isinstance(h, dict) and h.get("yo"):
            previo.append(f"Usuario: {_clean(h.get('yo'), 300)}\nBrainSpark: {_clean(h.get('bs'), 300)}")
    msg = INSTRUCCIONES + "\n" + contexto + ("\n\nConversación reciente:\n" + "\n".join(previo) if previo else "") + "\n\nUsuario: " + texto
    return msg, claves, secciones


def _json_obj(answer: str) -> dict | None:
    """El primer objeto JSON del texto (los modelos a veces lo envuelven en ```json o en una frase)."""
    start = answer.find("{")
    while start >= 0:
        depth, quote, esc = 0, False, False
        for i in range(start, len(answer)):
            ch = answer[i]
            if quote:
                esc = (ch == "\\") and not esc
                if ch == '"' and not esc:
                    quote = False
                continue
            if ch == '"':
                quote = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(answer[start:i + 1])
                        return obj if isinstance(obj, dict) else None
                    except ValueError:
                        break
        start = answer.find("{", start + 1)
    return None


def validar(obj: dict, claves: set, secciones: set) -> list[dict]:
    out = []
    for a in (obj.get("acciones") or [])[:8] if isinstance(obj.get("acciones"), list) else []:
        if not isinstance(a, dict) or a.get("tipo") not in ACCIONES:
            continue
        t = a["tipo"]
        if t == "navegar" and str(a.get("seccion")) in secciones:
            out.append({"tipo": t, "seccion": str(a["seccion"])})
        elif t == "ficha" and cerebro.ID_PATTERN.fullmatch(str(a.get("id") or "")) and cerebro.recipe(str(a["id"])) is not None:
            out.append({"tipo": t, "id": str(a["id"])})
        elif t in ("poner", "pulsar") and str(a.get("control")) in claves:
            item = {"tipo": t, "control": str(a["control"])}
            if t == "poner":
                item["valor"] = _clean(a.get("valor"), 200)
            out.append(item)
        elif t == "temporizador":
            try:
                s = float(a.get("segundos"))
            except (TypeError, ValueError):
                continue
            if 1 <= s <= 86_400:
                out.append({"tipo": t, "segundos": round(s), "etiqueta": _clean(a.get("etiqueta"), 80)})
        elif t == "investigar" and _clean(a.get("pregunta"), 300):
            out.append({"tipo": t, "pregunta": _clean(a.get("pregunta"), 300)})
        elif t == "recordatorio":
            try:
                m = float(a.get("minutos"))
            except (TypeError, ValueError):
                continue
            if 0.1 <= m <= 1440 and _clean(a.get("texto"), 200):
                out.append({"tipo": t, "minutos": m, "texto": _clean(a.get("texto"), 200)})
    return out


def ask(request: dict, opener=urllib.request.urlopen) -> dict:
    if not isinstance(request, dict):
        raise ValueError("Solicitud no válida.")
    message, claves, secciones = build_message(request.get("texto", ""), request.get("vista") or {}, request.get("historial"))
    sistema, _, usuario = message.rpartition("\n\nUsuario: ")
    answer = cerebro.fast(sistema, usuario, opener)              # ruta corta de BrainSpark (segundos)
    if answer is None:                                           # BrainSpark aún sin la ruta: el chat general
        req = urllib.request.Request(cerebro.BRAINSPARK_URL + "/api/chat",
                                     data=json.dumps({"message": message, "author": "Architect"}).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            with opener(req, timeout=cerebro.ASK_TIMEOUT) as reply:
                data = json.loads(reply.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            raise RuntimeError(f"BrainSpark respondió con error {error.code}.") from None
        except (OSError, ValueError):
            raise RuntimeError("BrainSpark no responde. Arráncalo con BrainSpark.bat.") from None
        answer = str(data.get("answer") or data.get("response") or "").strip()
    if not answer:
        raise RuntimeError("BrainSpark no devolvió respuesta.")
    obj = _json_obj(answer)
    if obj is None:                                   # respondió en prosa: se dice tal cual, sin acciones
        return {"di": _clean(re.sub(r"[*#`_>]", "", answer), 900), "acciones": []}
    out = {"di": _clean(obj.get("di"), 900), "acciones": validar(obj, claves, secciones)}
    for a in [a for a in out["acciones"] if a["tipo"] == "investigar"][:1]:   # se busca aquí y se responde con fuentes
        try:
            found = cerebro.investigar(a["pregunta"], opener)
            out["di"], out["fuentes"] = found["respuesta"], found["fuentes"]
        except (RuntimeError, ValueError) as error:
            out["di"] = (out["di"] + " " if out["di"] else "") + "No he podido buscarlo: " + str(error)
    out["acciones"] = [a for a in out["acciones"] if a["tipo"] != "investigar"]
    return out
