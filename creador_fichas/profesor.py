"""Profesor virtual de Pastelería 2.0: fuentes contrastadas + puente con BrainSpark.

El profesor es una extensión de BrainSpark (POST /api/profesor en 127.0.0.1:8300):
BrainSpark redacta y verifica; este módulo decide QUÉ puede usar como fuente.

Fuentes que sí cuentan como contrastadas:
- Glosario técnico y sus métodos (con bibliografía: Modern French Pastry, Oriol Balaguer…).
- Glosario de material (con sus fuentes: Le Cordon Bleu, Escoffier, ICE…).
- Fórmulas de referencia publicadas por escuelas (Le Cordon Bleu…) con URL.
- Fichas técnicas de productos de marca (referencias_mercado.json, con su fuente).
- Las fichas propias (se citan como «Ficha propia», con su estado: en ensayo / probada / liberada).
- Las lecciones de texto que el autor escribe en la Escuela.

Fuera a propósito: la base de maridaje (sus compuestos son orientativos y simplificados)
y la transcripción OCR del libro de Magnier (pendiente de verificación visual).

Si BrainSpark no responde, el profesor no improvisa: enseña las fuentes literalmente.
"""
from __future__ import annotations

import json
import math
import os
import re
import threading
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FICHAS = ROOT.parent / "fichas"
PROGRESS = FICHAS / "escuela_progreso.json"
BRAINSPARK_URL = os.environ.get("BRAINSPARK_URL", "http://127.0.0.1:8300").rstrip("/")
TIMEOUT = float(os.environ.get("PROFESOR_TIMEOUT", "90"))
MAX_SOURCES = 8
LOCK = threading.Lock()
_CACHE: dict = {"key": None, "passages": [], "idf": {}}
STOP = set("""a al ante bajo con contra de del desde durante en entre hacia hasta mediante para por segun sin sobre tras
el la los las un una unos unas lo y o u e ni que como cuando donde cual cuales quien es son ser esta estan este esto
esa ese eso mas muy ya se su sus tu tus mi mis me te le les nos pero porque si no hay tiene tienen hace hacer puede
cada todo toda todos todas otra otro sea qué cómo por qué cual cuál""".split())


def plain(text: object) -> str:
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", text.casefold()).strip()


def tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]{3,}", plain(text)) if w not in STOP]


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


# ------------------------------------------------------------------ corpus
def _passage(pid, titulo, origen, texto, url="", nivel="contrastado", tags=()):
    return {"id": pid, "titulo": titulo, "origen": origen, "url": url, "texto": re.sub(r"\s+", " ", texto).strip(),
            "nivel": nivel, "tags": set(tags)}


def _rows(component: dict) -> str:
    out = []
    for row in component.get("ingredientes", []):
        if isinstance(row, (list, tuple)) and row:
            out.append(f"{row[0]} {row[1]} g" if len(row) > 1 and row[1] not in ("", None) else str(row[0]))
        elif isinstance(row, dict):
            out.append(f"{row.get('name', '')} {row.get('g', '')} g")
    return ", ".join(out)


def build_corpus() -> list[dict]:
    passages = []
    states = _load(FICHAS / "estado_obrador.json", {})
    state_of = {}
    if isinstance(states, dict):
        for key, value in (states.get("fichas") or states).items():
            if isinstance(value, dict) and value.get("estado"):
                state_of[key] = value["estado"]
    for recipe in _load(FICHAS / "recetas.json", {}).get("recetas", []):
        rid, name = str(recipe.get("id", "")), str(recipe.get("nombre", "")).strip(" ;")
        origin = f"Ficha propia {rid} ({state_of.get(rid, 'en ensayo')})"
        tags = {"ficha:" + rid}
        head = f"Ficha {rid} {name}: {recipe.get('subtitulo', '')}. Lote de {recipe.get('rendimiento_unidades', 8)} piezas de {recipe.get('gramos_por_unidad', '?')} g."
        passages.append(_passage(f"ficha:{rid}", f"{name} · resumen", origin,
                                 head + f" Perfil: {recipe.get('perfil', '')}. Alérgenos: {recipe.get('alergenos', '')}.", tags=tags))
        for n, comp in enumerate(recipe.get("componentes", []), 1):
            passages.append(_passage(f"ficha:{rid}:{n}", f"{name} · {comp.get('nombre', '')}", origin,
                                     f"{comp.get('nombre', '')} ({comp.get('uso_g', '?')} g para el lote). Ingredientes: {_rows(comp)}. "
                                     f"Proceso: {comp.get('proceso', '')}", tags=tags))
        passages.append(_passage(f"ficha:{rid}:montaje", f"{name} · montaje y control", origin,
                                 f"Montaje: {recipe.get('montaje', '')} Acabado: {recipe.get('acabado', '')} Control: {recipe.get('control', '')}",
                                 tags=tags))
    glossary = _load(ROOT / "glosario.json", {}).get("terminos", [])
    methods = _load(ROOT / "metodos_glosario.json", {}).get("metodos", {})
    for term in glossary:
        name = term.get("termino", "")
        sources = "; ".join(term.get("fuentes") or []) or "Glosario técnico"
        tags = {"tecnica:" + name} | {"ficha:" + f for f in term.get("fichas") or []}
        passages.append(_passage(f"glosario:{name}", name, "Glosario · " + sources,
                                 f"{name}: {term.get('definicion', '')} Para qué sirve: {term.get('funcion', '')} "
                                 f"Control de calidad: {term.get('control', '')}", tags=tags))
        method = methods.get(name)
        if isinstance(method, dict) and method.get("pasos"):
            steps = " ".join(f"{i}) {p}" for i, p in enumerate(method["pasos"], 1))
            passages.append(_passage(f"metodo:{name}", f"{name} · método", "Método del glosario · " + sources,
                                     f"Objetivo: {method.get('objetivo', '')} Pasos: {steps}", tags=tags))
    material = _load(FICHAS / "material.json", {})
    names = {k: v.get("nombre", k) for k, v in (material.get("fuentes") or {}).items()}
    urls = {k: v.get("url", "") for k, v in (material.get("fuentes") or {}).items()}
    for item in material.get("material", []):
        src = item.get("fuentes") or []
        passages.append(_passage(f"material:{item.get('id')}", item.get("nombre", ""),
                                 "Material · " + ", ".join(names.get(s, s) for s in src),
                                 f"{item.get('nombre', '')}: {item.get('descripcion', '')} Uso: {item.get('uso', '')} "
                                 f"Qué comprar: {item.get('comprar', '')}", url=urls.get(src[0], "") if src else "",
                                 tags={"material:" + str(item.get("categoria")), "material"}))
    for name, f in (_load(ROOT / "formulas_referencia_web.json", {}).get("formulas") or {}).items():
        ingr = ", ".join(f"{i.get('ingrediente')} {i.get('cantidad')} {i.get('unidad', '')}".strip() for i in f.get("ingredientes", []))
        passages.append(_passage(f"formula:{name}", f.get("titulo", name), f"Fórmula publicada · {f.get('fuente', '')}",
                                 f"{f.get('titulo', name)} ({f.get('rendimiento', '')}): {ingr}. {f.get('proceso', '') or ''}",
                                 url=f.get("url", ""), nivel="referencia publicada", tags={"tecnica:" + name}))
    for p in _load(FICHAS / "referencias_mercado.json", {}).get("productos", []):
        parts = [f"{p.get('marca')} {p.get('producto')}"]
        for key, label in (("composicion", "Composición"), ("notas_uso", "Uso"), ("dosis", "Dosis"), ("conservacion", "Conservación")):
            if p.get(key):
                parts.append(f"{label}: {p[key]}")
        url = str(p.get("fuente") or "").split("|")[0].split(";")[0].strip()
        passages.append(_passage(f"marca:{p.get('id')}", f"{p.get('marca')} · {p.get('producto')}", f"Ficha de producto · {p.get('marca')}",
                                 ". ".join(parts), url=url, nivel="ficha de fabricante", tags={"marca"}))
    try:
        import panaderia
        for item in panaderia.passages():
            if item["id"].startswith("fuente:"):
                passages.append(_passage(item["id"], item["titulo"], item["origen"], item["texto"], url=item["url"],
                                         tags={"pan", "normativa"}))
                continue
            pid = item["id"].split(":")[1]
            passages.append(_passage(item["id"], item["titulo"], f"Ficha de pan propia {pid} (en ensayo)", item["texto"],
                                     tags={"ficha:" + pid, "pan"}))
    except Exception:
        pass  # sin panes, el resto del corpus sigue igual
    try:
        import escuela  # cursos guardados o, si aún no hay archivo, los de serie (incluidas sus lecciones de texto)
        school = escuela._load()
    except Exception:
        school = _load(FICHAS / "escuela.json", {})
    for course in school.get("cursos", []) if isinstance(school, dict) else []:
        for n, lesson in enumerate(course.get("lecciones", []), 1):
            if lesson.get("tipo") == "texto" and lesson.get("contenido"):
                passages.append(_passage(f"leccion:{course.get('id')}:{n}", lesson.get("titulo", ""), "Lección del curso · autor",
                                         lesson["contenido"] + " " + " ".join(lesson.get("puntos") or []),
                                         nivel="autor", tags={"curso:" + str(course.get("id"))}))
    return passages


def corpus() -> tuple[list[dict], dict]:
    files = [FICHAS / "recetas.json", ROOT / "glosario.json", ROOT / "metodos_glosario.json", FICHAS / "material.json",
             ROOT / "formulas_referencia_web.json", FICHAS / "referencias_mercado.json", FICHAS / "escuela.json", FICHAS / "panes.json", FICHAS / "fuentes_panaderia.json",
             FICHAS / "estado_obrador.json"]
    key = tuple((str(f), f.stat().st_mtime if f.exists() else 0) for f in files)
    with LOCK:
        if _CACHE["key"] != key:
            passages = build_corpus()
            df: dict = {}
            for p in passages:
                p["tok"] = tokens(p["titulo"] + " " + p["texto"])
                for t in set(p["tok"]):
                    df[t] = df.get(t, 0) + 1
            n = max(len(passages), 1)
            _CACHE.update(key=key, passages=passages, idf={t: math.log(1 + n / c) for t, c in df.items()})
        return _CACHE["passages"], _CACHE["idf"]


def lesson_tags(lesson: dict | None) -> set:
    if not isinstance(lesson, dict):
        return set()
    kind, ref = lesson.get("tipo"), str(lesson.get("ref") or "")
    if kind == "tecnica":
        return {"tecnica:" + ref}
    if kind in ("ficha", "obrador", "taller"):
        return {"ficha:" + ref}
    if kind == "material":
        return {"material:" + ref, "ficha:" + ref}
    return set()


def search(query: str, lesson: dict | None = None, limit: int = MAX_SOURCES) -> list[dict]:
    passages, idf = corpus()
    q = tokens(query)
    want = lesson_tags(lesson)
    title = plain((lesson or {}).get("titulo") or (lesson or {}).get("ref") or "")
    scored = []
    for p in passages:
        score = 0.0
        if q:
            counts = {}
            for t in p["tok"]:
                counts[t] = counts.get(t, 0) + 1
            length = len(p["tok"]) or 1
            for t in set(q):
                if t in counts:
                    tf = counts[t]
                    score += idf.get(t, 0) * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * length / 60))
        linked = bool(want & p["tags"])
        if linked:
            score += 6.0 if not q else 2.5
        if title and title in plain(p["titulo"]):
            score += 2.0
        if p["nivel"] == "referencia publicada" and not q:
            score -= 1.0
        if score > 0.6:
            scored.append((score, p))
    scored.sort(key=lambda x: -x[0])
    return [{k: p[k] for k in ("id", "titulo", "origen", "url", "texto", "nivel")} for _, p in scored[:limit]]


# ------------------------------------------------------------------ clase
def _extractive(sources: list[dict]) -> str:
    if not sources:
        return "No tengo datos contrastados sobre eso en mis fuentes, así que no voy a responder de memoria."
    return "BrainSpark no responde ahora, así que solo puedo enseñarte lo que dicen mis fuentes, literalmente: " + \
        " ".join(f"«{s['texto'][:350]}» [F{i}]" for i, s in enumerate(sources[:2], 1))


def ask(request: dict, opener=urllib.request.urlopen) -> dict:
    if not isinstance(request, dict):
        raise ValueError("Solicitud no válida.")
    mode = request.get("modo") if request.get("modo") in ("explicar", "preguntar", "corregir", "libre", "comentar") else "libre"
    lesson = request.get("leccion") if isinstance(request.get("leccion"), dict) else None
    question = str(request.get("pregunta") or "")[:1200]
    if mode in ("libre", "comentar") and not question.strip():
        raise ValueError("Escribe una pregunta.")
    exam = request.get("examen") if isinstance(request.get("examen"), dict) else None
    query = " ".join(filter(None, [question, (lesson or {}).get("titulo", ""), (exam or {}).get("pregunta", "")]))
    sources = search(query, lesson)
    if mode == "corregir" and exam and exam.get("fuentes_ref"):
        passages, _ = corpus()
        keep = {p["id"]: p for p in passages}
        fixed = [keep[i] for i in exam["fuentes_ref"] if i in keep]
        sources = [{k: p[k] for k in ("id", "titulo", "origen", "url", "texto", "nivel")} for p in fixed] or sources
    payload = {"modo": mode, "pregunta": question or (lesson or {}).get("titulo", ""), "leccion": (lesson or {}).get("titulo", ""),
               "historial": request.get("historial") or [], "idioma": request.get("idioma") or "es",
               "respuesta_alumno": str(request.get("respuesta_alumno") or "")[:1200], "examen": exam or {},
               "producto": "pasteleria_2_0", "fuentes": sources}
    try:
        req = urllib.request.Request(BRAINSPARK_URL + "/api/profesor", data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with opener(req, timeout=TIMEOUT) as response:
            out = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError, TimeoutError) as error:
        out = {"ok": False, "modo": mode, "texto": _extractive(sources), "motivo": "brainspark_offline",
               "error": "BrainSpark no está en marcha (" + type(error).__name__ + ").",
               "fuentes": [{"id": f"F{i}", "ref": s["id"], "titulo": s["titulo"], "origen": s["origen"], "url": s["url"]}
                           for i, s in enumerate(sources, 1)], "citas": []}
    by_ref = {s["id"]: s for s in sources}
    for item in out.get("fuentes", []) + out.get("citas", []):
        src = by_ref.get(item.get("ref"))
        if src:
            item["texto"] = src["texto"]
            item["nivel"] = src["nivel"]
    if out.get("examen"):
        ids = set(out["examen"].get("fuentes") or [])
        out["examen"]["fuentes_ref"] = [f["ref"] for f in out.get("fuentes", []) if f.get("id") in ids] or [s["id"] for s in sources[:3]]
    if mode == "corregir" and out.get("veredicto"):
        record(request, out)
    return out


# ------------------------------------------------------------------ progreso
def _key(lesson: dict | None) -> str:
    lesson = lesson or {}
    return f"{lesson.get('tipo', '')}:{lesson.get('ref') or lesson.get('titulo', '')}"[:120]


def record(request: dict, out: dict) -> None:
    student = re.sub(r"[^\w .@-]", "", str(request.get("alumno") or "yo"))[:60] or "yo"
    course = re.sub(r"[^a-z0-9_-]", "", str(request.get("curso") or ""))[:60] or "general"
    with LOCK:
        data = _load(PROGRESS, {})
        entry = data.setdefault(student, {}).setdefault(course, {}).setdefault(_key(request.get("leccion")),
                                                                               {"intentos": 0, "mejor": 0, "aciertos": 0})
        entry["intentos"] += 1
        entry["mejor"] = max(entry["mejor"], int(out.get("puntos") or 0))
        entry["aciertos"] += 1 if out.get("veredicto") == "correcta" else 0
        entry["ultima"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        tmp = PROGRESS.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, PROGRESS)


def progress(student: str = "yo") -> dict:
    return _load(PROGRESS, {}).get(student or "yo", {})


def status(opener=urllib.request.urlopen) -> dict:
    try:
        with opener(urllib.request.Request(BRAINSPARK_URL + "/health"), timeout=2.5) as response:
            return {"ok": 200 <= response.status < 300, "url": BRAINSPARK_URL}
    except (urllib.error.URLError, OSError, ValueError):
        return {"ok": False, "url": BRAINSPARK_URL}


# ------------------------------------------------------------------ voz (fase 2)
def speak(text: str, lang: str = "es", opener=urllib.request.urlopen) -> bytes:
    """WAV con la voz de BrainSpark. ValueError si ese idioma no tiene voz local (el navegador usa la suya)."""
    body = json.dumps({"texto": str(text or "")[:900], "idioma": lang if lang in ("es", "en", "fr", "zh", "ko", "ja") else "es"}).encode("utf-8")
    req = urllib.request.Request(BRAINSPARK_URL + "/api/profesor/voz", data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with opener(req, timeout=45) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        if error.code == 415:
            raise ValueError("Sin voz local para este idioma.") from None
        raise RuntimeError("BrainSpark no pudo hablar.") from None
    except (urllib.error.URLError, OSError) as error:
        raise RuntimeError("BrainSpark no está en marcha.") from None


def listen(audio: bytes, content_type: str, lang: str = "es", opener=urllib.request.urlopen) -> str:
    lang = lang if lang in ("es", "en", "fr", "zh", "ko", "ja") else "es"
    req = urllib.request.Request(BRAINSPARK_URL + "/api/profesor/escucha?idioma=" + lang, data=audio,
                                 headers={"Content-Type": content_type or "audio/webm"}, method="POST")
    try:
        with opener(req, timeout=90) as response:
            return str(json.loads(response.read().decode("utf-8")).get("texto") or "")
    except urllib.error.HTTPError as error:
        try:
            detail = json.loads(error.read().decode("utf-8")).get("error")
        except (ValueError, OSError):
            detail = None
        raise RuntimeError(detail or "BrainSpark no pudo entender el audio.") from None
    except (urllib.error.URLError, OSError):
        raise RuntimeError("BrainSpark no está en marcha.") from None
