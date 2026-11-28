"""Estado de ensayo, notas de lote y moldes vinculados de cada ficha.

Se guarda aparte de recetas.json para no regenerar el recetario al marcar un
ensayo. Los moldes se leen de la carpeta de MoldBoxer por el nombre de sus
archivos (original_master_40ml.stl, patron_134ml.stl, silicone_mold_293g.stl).
"""

from __future__ import annotations

import json
import os
import re
import threading
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FICHAS = ROOT.parent / "fichas"
RECETAS = FICHAS / "recetas.json"
STATE = FICHAS / "estado_obrador.json"
MOLD_DIR = Path(os.environ.get("BOBMOULDS_MOLDES", str(Path.home() / "Downloads" / "moldboxer")))
STATES = {"ensayo": "En ensayo", "probada": "Probada", "liberada": "Liberada"}
SILICONE_EUR_PER_G = 42.65 / 2000  # Oh! Mold alimentaria, kit de 2 kg sin impuestos
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{1,39}")
VOLUME = re.compile(r"(?:original_master|patron)_(\d+(?:[.,]\d+)?)ml", re.I)
SILICONE = re.compile(r"silicone_mold_(\d+(?:[.,]\d+)?)g", re.I)
LOCK = threading.Lock()


def _key(value: str) -> str:
    text = unicodedata.normalize("NFD", value.casefold())
    return re.sub(r"[^a-z0-9]+", "", "".join(c for c in text if unicodedata.category(c) != "Mn"))


def _number(match: re.Match | None) -> float | None:
    return float(match.group(1).replace(",", ".")) if match else None


def scan_molds(base: Path | None = None) -> list[dict]:
    """Lista las carpetas de moldes con volumen de pieza y silicona si el nombre lo indica."""
    base = base or MOLD_DIR
    molds = []
    try:
        folders = sorted((p for p in base.iterdir() if p.is_dir()), key=lambda p: _key(p.name))
    except OSError:
        return []
    for folder in folders:
        try:
            names = [p.name for p in folder.iterdir() if p.is_file()]
        except OSError:
            continue
        stls = [n for n in names if n.lower().endswith(".stl")]
        volume = next((v for v in (_number(VOLUME.search(n)) for n in stls) if v is not None), None)
        silicone = next((v for v in (_number(SILICONE.search(n)) for n in stls) if v is not None), None)
        molds.append({"carpeta": folder.name, "volumen_ml": volume, "silicona_g": silicone,
                      "archivos_stl": len(stls),
                      "coste_silicona": round(silicone * SILICONE_EUR_PER_G, 2) if silicone else None})
    return molds


def _load_state() -> dict:
    try:
        data = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"fichas": {}}
    if not isinstance(data, dict) or not isinstance(data.get("fichas"), dict):
        return {"fichas": {}}
    return data


def _recipes() -> list[dict]:
    return json.loads(RECETAS.read_text(encoding="utf-8"))["recetas"]


def _auto_mold(identity: str, molds: list[dict]) -> dict | None:
    wanted = _key(identity)
    return next((m for m in molds if _key(m["carpeta"]) == wanted), None)


def _fit(recipe: dict, mold: dict | None) -> dict | None:
    """Compara la masa por pieza de la ficha con la cavidad del molde (densidad ≈ 1 g/ml)."""
    if not mold or not mold.get("volumen_ml"):
        return None
    grams = float(recipe.get("gramos_por_unidad") or 0)
    if grams <= 0:
        return None
    ratio = grams / float(mold["volumen_ml"])
    level = "ok" if 0.8 <= ratio <= 1.15 else "revisar"
    return {"ratio": round(ratio, 2), "nivel": level,
            "texto": (f"La ficha pide {grams:g} g por pieza y la cavidad tiene {mold['volumen_ml']:g} ml.")}


def view(molds: list[dict] | None = None) -> dict:
    """Estado combinado por ficha, listo para pintar el índice o la ficha."""
    molds = scan_molds() if molds is None else molds
    state = _load_state()["fichas"]
    by_name = {m["carpeta"]: m for m in molds}
    items = {}
    for recipe in _recipes():
        identity = str(recipe["id"])
        saved = state.get(identity, {})
        chosen = saved.get("molde")
        if chosen == "":
            mold, origin = None, "ninguno"
        elif chosen and chosen in by_name:
            mold, origin = by_name[chosen], "manual"
        elif chosen:
            mold, origin = None, "no_encontrado"
        else:
            mold = _auto_mold(identity, molds)
            origin = "automatico" if mold else "ninguno"
        estado = saved.get("estado") if saved.get("estado") in STATES else "ensayo"
        items[identity] = {"estado": estado, "estado_texto": STATES[estado],
                           "notas": saved.get("notas", [])[-50:], "molde": mold, "molde_origen": origin,
                           "molde_guardado": chosen or "",
                           "molde_modo": "auto" if chosen is None else ("ninguno" if chosen == "" else "manual"),
                           "ajuste": _fit(recipe, mold)}
    return {"fichas": items, "moldes": molds, "carpeta_moldes": str(MOLD_DIR),
            "estados": STATES, "silicona_eur_g": SILICONE_EUR_PER_G}


def update(request: object) -> dict:
    if not isinstance(request, dict):
        raise ValueError("Solicitud no válida.")
    identity = request.get("id")
    if not isinstance(identity, str) or not ID_PATTERN.fullmatch(identity):
        raise ValueError("Código de ficha no válido.")
    if identity not in {str(r["id"]) for r in _recipes()}:
        raise ValueError("Esa ficha no está en el catálogo.")
    with LOCK:
        data = _load_state()
        entry = dict(data["fichas"].get(identity, {}))
        if "estado" in request:
            if request["estado"] not in STATES:
                raise ValueError("Estado no válido: usa ensayo, probada o liberada.")
            entry["estado"] = request["estado"]
        if "molde" in request:
            mold = request["molde"]
            if mold is None:
                entry.pop("molde", None)  # volver a la vinculación automática
            elif not isinstance(mold, str) or len(mold) > 150:
                raise ValueError("Molde no válido.")
            elif mold and mold not in {m["carpeta"] for m in scan_molds()}:
                raise ValueError("No encuentro ese molde en la carpeta de MoldBoxer.")
            else:
                entry["molde"] = mold
        if "nota" in request:
            note = request["nota"]
            if not isinstance(note, str) or not note.strip() or len(note) > 2000:
                raise ValueError("La nota debe tener entre 1 y 2000 caracteres.")
            notes = list(entry.get("notas", []))
            notes.append({"fecha": datetime.now().strftime("%Y-%m-%d %H:%M"), "texto": note.strip(),
                          "estado": entry.get("estado", "ensayo")})
            entry["notas"] = notes[-200:]
        data["fichas"][identity] = entry
        temporary = STATE.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, STATE)
    return view()["fichas"][identity]
