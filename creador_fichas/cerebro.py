"""Segundo cerebro: puente entre Pastelería 2.0 y BrainSpark.

- Notas de Obsidian: una nota por ficha en <vault>/Projects/Pasteleria/, para que el
  recall del chat de BrainSpark encuentre tus fichas, moldes y estados de ensayo.
  Sólo escribe en esa subcarpeta y sólo toca archivos que llevan la marca de origen.
- Preguntas: con el contexto de la ficha, por la ruta corta de BrainSpark (/api/pasteleria/asistente;
  si aún no la tiene, por /api/chat). «A fondo» sigue yendo a /api/chat con «piensa:».
- Investigar: búsqueda en internet con fuentes (/api/pasteleria/investiga, los Ojos de BrainSpark).

Pastelería no usa claves ni red externa; BrainSpark decide qué modelo usa y la búsqueda web sí sale a internet.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CATALOG_ROOT = ROOT.parent / "fichas"
LAB_ROOT = ROOT.parents[2]
BRAINSPARK_URL = os.environ.get("BRAINSPARK_URL", "http://127.0.0.1:8300").rstrip("/")
SUBFOLDER = ("Projects", "Pasteleria")
MARK = "fuente: pasteleria_2_0"
MAX_QUESTION = 1200
ASK_TIMEOUT = float(os.environ.get("BRAINSPARK_TIMEOUT", "150"))
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{1,39}")
_SYNC_LOCK = threading.Lock()


# -- datos de Pastelería -------------------------------------------------------------
def _fichas_path() -> None:
    if str(CATALOG_ROOT) not in sys.path:
        sys.path.insert(0, str(CATALOG_ROOT))
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))


def recipes() -> list[dict]:
    data = json.loads((CATALOG_ROOT / "recetas.json").read_text(encoding="utf-8"))
    return [r for r in data["recetas"] if ID_PATTERN.fullmatch(str(r.get("id", "")))]


def recipe(identity: str) -> dict | None:
    return next((r for r in recipes() if str(r["id"]) == str(identity)), None)


def name(recipe_: dict) -> str:
    return re.sub(r"\s+", " ", str(recipe_.get("nombre", ""))).strip()


def _workshop() -> dict:
    _fichas_path()
    try:
        import obrador
        return obrador.view()
    except Exception:
        return {"fichas": {}, "moldes": []}


def _pairing(recipe_: dict) -> dict:
    _fichas_path()
    try:
        import maridaje
        return maridaje.analyze(recipe_)
    except Exception:
        return {}


def _tools(recipe_: dict) -> list[str]:
    _fichas_path()
    try:
        import material
        return [m["nombre"] for m in material.for_recipe(recipe_) if m.get("nivel") == "imprescindible"]
    except Exception:
        return []


def _ingredients(component: dict) -> list[tuple[str, object]]:
    rows = []
    for row in component.get("ingredientes", []):
        if isinstance(row, (list, tuple)) and row:
            rows.append((str(row[0]), row[1] if len(row) > 1 else ""))
        elif isinstance(row, dict):
            rows.append((str(row.get("name", "")), row.get("g", "")))
    return rows


def summary(recipe_: dict, info: dict | None = None, long: bool = False) -> str:
    """Resumen de una ficha en texto llano; con long=True añade procesos, montaje,
    equilibrio, material y notas de lote después del resumen compacto."""
    info = info or {}
    lines = [f"Ficha {recipe_['id']} · {name(recipe_)}"]
    if recipe_.get("perfil"):
        lines.append("Perfil: " + str(recipe_["perfil"]))
    estado = info.get("estado_texto")
    mold = info.get("molde") or {}
    if estado:
        lines.append("Estado en obrador: " + estado + (f" · molde {mold.get('carpeta')}" if mold.get("carpeta") else " · sin molde vinculado"))
    lines.append(f"Lote: {recipe_.get('rendimiento_unidades', '?')} unidades de {recipe_.get('gramos_por_unidad', '?')} g")
    pairing = _pairing(recipe_)
    if pairing.get("dominantes"):
        lines.append("Aromas dominantes: " + ", ".join(pairing["dominantes"]))
    for comp in recipe_.get("componentes", []):
        ingr = ", ".join(f"{n} {g} g" if g not in ("", None) else n for n, g in _ingredients(comp))
        lines.append(f"- {comp.get('nombre', '')} ({comp.get('uso_g', '?')} g): {ingr}")
    if recipe_.get("alergenos"):
        lines.append("Alérgenos: " + str(recipe_["alergenos"]))
    if long:
        lines.append("\n## Procesos")
        for comp in recipe_.get("componentes", []):
            if comp.get("proceso"):
                lines.append(f"- {comp.get('nombre', '')}: {comp['proceso']}")
        if recipe_.get("montaje"):
            lines.append("Montaje: " + str(recipe_["montaje"]))
        for item in pairing.get("equilibrio", [])[:3]:
            lines.append("Equilibrio: " + item.get("texto", ""))
        tools = _tools(recipe_)
        if tools:
            lines.append("Material imprescindible: " + ", ".join(tools))
        notes = info.get("notas") or []
        for note in notes[-5:]:
            text = note.get("texto") if isinstance(note, dict) else str(note)
            when = note.get("fecha", "") if isinstance(note, dict) else ""
            if text:
                lines.append(f"Nota de lote {when}: {text}".replace("  ", " "))
    return "\n".join(lines)


# -- notas en Obsidian ---------------------------------------------------------------
def vault_dir() -> Path | None:
    """Misma regla que BrainSpark: BRAINSPARK_VAULT, config.json {"vault"} o <lab>/ObsidianVault.
    Si el vault no existe no se crea nada (BrainSpark lo trata como desactivado)."""
    path = os.environ.get("BRAINSPARK_VAULT")
    if not path:
        try:
            path = json.loads((LAB_ROOT / "config.json").read_text(encoding="utf-8")).get("vault")
        except (OSError, ValueError, AttributeError):
            path = None
    base = Path(path) if path else LAB_ROOT / "ObsidianVault"
    return base.joinpath(*SUBFOLDER) if base.is_dir() else None


def _filename(text: str) -> str:
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f#\[\]^]', " ", text)
    return re.sub(r"\s+", " ", text).strip()[:110] + ".md"


def _write(path: Path, content: str) -> bool:
    try:
        if path.read_text(encoding="utf-8") == content:
            return False
    except OSError:
        pass
    tmp = path.with_suffix(".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)
    return True


def notes() -> dict[str, str]:
    """{nombre de archivo: contenido}. Lo importante va al principio: BrainSpark lee los
    primeros 1500 caracteres de cada nota y puntúa sobre todo por el título."""
    workshop = _workshop().get("fichas", {})
    out, index_rows = {}, []
    for r in recipes():
        info = workshop.get(str(r["id"]), {})
        title = f"Pastelería {r['id']} {name(r)}"
        body = (f"---\n{MARK}\nficha: {r['id']}\n---\n# {title}\n\n#pasteleria #ficha\n\n"
                + summary(r, info, long=True)
                + "\n\nÍndice: [[Pastelería 2.0 fichas]]\n")
        out[_filename(title)] = body
        estado = info.get("estado_texto", "En ensayo")
        index_rows.append(f"- [[{title}]] · {estado} · {str(r.get('perfil', ''))[:90]}")
    molds = _workshop().get("moldes", [])
    index = (f"---\n{MARK}\n---\n# Pastelería 2.0 fichas\n\n#pasteleria\n\n"
             "Proyecto Pastelería 2.0 / Bobmoulds: fichas de producción, moldes propios de silicona, "
             f"maridaje y obrador virtual. {len(index_rows)} fichas; {len(molds)} moldes en la carpeta de MoldBoxer.\n\n"
             + "\n".join(index_rows) + "\n")
    out[_filename("Pastelería 2.0 fichas")] = index
    return out


def sync_vault() -> dict:
    folder = vault_dir()
    if folder is None:
        return {"ok": False, "motivo": "No se encontró el vault de Obsidian de BrainSpark.", "notas": 0}
    with _SYNC_LOCK:
        folder.mkdir(parents=True, exist_ok=True)
        wanted = notes()
        changed = sum(_write(folder / fn, text) for fn, text in wanted.items())
        stale = []
        for path in folder.glob("*.md"):
            if path.name in wanted:
                continue
            try:
                if MARK in path.read_text(encoding="utf-8")[:200]:
                    stale.append(path)
            except OSError:
                continue
        for path in stale:  # sólo notas generadas por este puente (fichas eliminadas o renombradas)
            try:
                path.unlink()
            except OSError:
                pass
    return {"ok": True, "carpeta": str(folder), "notas": len(wanted), "cambiadas": changed, "retiradas": len(stale)}


def sync_in_background() -> None:
    threading.Thread(target=lambda: _safe(sync_vault), daemon=True).start()


def _safe(fn):
    try:
        return fn()
    except Exception:
        return None


# -- preguntas a BrainSpark ------------------------------------------------------------
def status(timeout: float = 2.5) -> dict:
    folder = vault_dir()
    online = False
    try:
        with urllib.request.urlopen(BRAINSPARK_URL + "/api/opstate", timeout=timeout) as reply:
            online = 200 <= reply.status < 500
    except urllib.error.HTTPError:
        online = True  # responde, aunque esa ruta no exista
    except (OSError, ValueError):
        online = False
    count = len(list(folder.glob("*.md"))) if folder and folder.is_dir() else 0
    return {"brainspark": online, "url": BRAINSPARK_URL, "vault": bool(folder), "notas": count}


LANG_NAMES = {"es": "español", "en": "inglés", "zh": "chino simplificado", "fr": "francés", "ko": "coreano", "ja": "japonés"}


def build_message(question: str, identity: str = "", context: str = "", deep: bool = False, lang: str = "es") -> str:
    question = re.sub(r"\s+", " ", str(question or "")).strip()[:MAX_QUESTION]
    if not question:
        raise ValueError("Escribe una pregunta.")
    # «piensa:» manda la pregunta a la mente de BrainSpark: investiga en la carpeta del
    # laboratorio (incluidas las fichas de products/pasteleria_2_0) antes de responder.
    parts = [("piensa: " if deep else "") + question, "(Pregunta desde Pastelería 2.0 / Bobmoulds. Responde en " + LANG_NAMES.get(lang, "español") + ", breve y práctico, como pastelero profesional.)"]
    if identity:
        if not ID_PATTERN.fullmatch(identity):
            raise ValueError("Código de ficha no válido.")
        r = recipe(identity)
        if r is None:
            raise ValueError("No existe la ficha " + identity + ".")
        info = _workshop().get("fichas", {}).get(identity, {})
        parts.append("Contexto, mi ficha:\n" + summary(r, info)[:1800])
    context = str(context or "").strip()[:1500]
    if context:
        parts.append("Contexto adicional:\n" + context)
    return "\n\n".join(parts)


class _NoRoute(Exception):
    """Este BrainSpark aún no tiene la ruta (no se ha reiniciado tras actualizarlo)."""


def _post(path: str, payload: dict, timeout: float, opener=urllib.request.urlopen) -> dict:
    request = urllib.request.Request(BRAINSPARK_URL + path, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
    try:
        with opener(request, timeout=timeout) as reply:
            return json.loads(reply.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        if error.code in (404, 405):
            raise _NoRoute() from None
        try:
            detail = json.loads(error.read().decode("utf-8")).get("error")
        except (ValueError, OSError, AttributeError):
            detail = None
        raise RuntimeError(detail or f"BrainSpark respondió con error {error.code}.") from None
    except (OSError, ValueError):
        raise RuntimeError("BrainSpark no responde en " + BRAINSPARK_URL + ". Arráncalo con BrainSpark.bat.") from None


def fast(sistema: str, mensaje: str, opener=urllib.request.urlopen) -> str | None:
    """Un turno corto (/api/pasteleria/asistente): sin el camino pesado de memoria. None si BrainSpark aún no la tiene."""
    try:
        data = _post("/api/pasteleria/asistente", {"sistema": sistema, "mensaje": mensaje}, ASK_TIMEOUT, opener)
    except _NoRoute:
        return None
    answer = str(data.get("answer") or "").strip()
    if not answer:
        raise RuntimeError(str(data.get("error") or "BrainSpark no devolvió respuesta."))
    return answer


def ask(question: str, identity: str = "", context: str = "", deep: bool = False, opener=urllib.request.urlopen, lang: str = "es") -> dict:
    message = build_message(question, identity, context, deep, lang)
    if not deep:                                   # lo normal: ruta corta, en segundos
        question_clean = re.sub(r"\s+", " ", str(question or "")).strip()[:MAX_QUESTION]
        sistema = message[len(question_clean):].strip()
        answer = fast("Eres BrainSpark, el asistente de Pastelería 2.0 (Bobmoulds). No inventes datos: si algo no está en el contexto, dilo.\n" + sistema,
                      question_clean, opener)
        if answer is not None:
            return {"respuesta": answer, "ruta": "pasteleria"}
    data = _post("/api/chat", {"message": message, "author": "Architect"}, ASK_TIMEOUT * (2 if deep else 1), opener)
    answer = str(data.get("answer") or data.get("response") or "").strip()
    if not answer:
        raise RuntimeError("BrainSpark no devolvió respuesta.")
    return {"respuesta": answer, "ruta": data.get("routed_to", "")}


def investigar(question: str, opener=urllib.request.urlopen) -> dict:
    """Búsqueda web con fuentes (los Ojos de BrainSpark): responde solo con lo leído y devuelve las fuentes."""
    question = re.sub(r"\s+", " ", str(question or "")).strip()[:400]
    if not question:
        raise ValueError("Escribe qué quieres buscar.")
    try:
        data = _post("/api/pasteleria/investiga", {"pregunta": question}, ASK_TIMEOUT, opener)
    except _NoRoute:
        raise RuntimeError("Reinicia BrainSpark (BrainSpark.bat) para activar la búsqueda en internet.") from None
    fuentes = [{"n": int(f.get("n") or 0), "titulo": str(f.get("titulo") or "")[:160], "url": str(f.get("url") or "")}
               for f in (data.get("fuentes") or []) if str(f.get("url") or "").startswith(("http://", "https://"))]
    answer = str(data.get("answer") or "").strip()
    if not answer:
        raise RuntimeError(str(data.get("error") or "No encontré nada fiable."))
    return {"respuesta": answer, "fuentes": fuentes, "ruta": "investiga"}


def avisar(texto: str, opener=urllib.request.urlopen) -> dict:
    """Aviso al móvil por los canales de BrainSpark (WhatsApp, si está configurado). Nunca lanza: devuelve el resultado."""
    texto = re.sub(r"\s+", " ", str(texto or "")).strip()[:300]
    if not texto:
        raise ValueError("Aviso vacío.")
    try:
        data = _post("/api/notify", {"event": "pasteleria_aviso", "message": "Pastelería 2.0: " + texto}, 30, opener)
    except _NoRoute:
        return {"ok": False, "motivo": "Este BrainSpark no tiene avisos."}
    except RuntimeError as error:
        return {"ok": False, "motivo": str(error)}
    if data.get("ok"):
        return {"ok": True}
    return {"ok": False, "motivo": {"reporting disabled": "Los avisos de BrainSpark están desactivados.",
                                     "no configured notification channel": "BrainSpark no tiene canal de avisos (WhatsApp) configurado."}
            .get(str(data.get("skipped") or data.get("reason") or ""), "BrainSpark no pudo enviar el aviso.")}

