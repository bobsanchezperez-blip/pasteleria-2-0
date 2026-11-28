"""Moldes · «Diseña tu bombón»: el configurador de bombones de la web de Bobmoulds, traído a Pastelería 2.0.

Todo el cálculo (imagen → relieve → cuerpo con desmoldeo → vista 3D → STL) ocurre en el navegador
(BOMBON_RELIEVE.js). Aquí solo se guardan y se listan los diseños, en fichas/bombones/<id>/:
  relieve.png  mapa de alturas (16 bits en R+G, máscara en B) del que sale el STL
  vista.jpg    vista previa
  (la «Caracola áurea» es paramétrica: no lleva imagen, solo sus medidas en los ajustes)
  imagen.png|jpg  la imagen de partida (este programa es local: así el diseño se puede reabrir y editar)
  datos.json   nombre, forma, medidas, cavidades, molde y todos los ajustes del panel
"""
from __future__ import annotations

import base64
import json
import re
import secrets
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIR = ROOT.parent / "fichas" / "bombones"
ID = re.compile(r"B-\d{6}-[a-f0-9]{6}")
FORMAS = ("rect", "redondo", "ovalado", "barrita", "contorno", "imagen")
COUNTS = (1, 2, 4, 6, 8, 10, 12, 15, 16, 20, 24, 30, 35, 40, 48)
FILES = {"relieve.png": "image/png", "vista.jpg": "image/jpeg", "imagen.png": "image/png", "imagen.jpg": "image/jpeg"}
MAGIC = {"png": b"\x89PNG\r\n\x1a\n", "jpg": b"\xff\xd8\xff"}

# Ajustes del panel que se guardan (clave, mínimo, máximo); lo demás se descarta.
NUM = (("relieve", 0.6, 8), ("suave", 0, 4), ("grosor", 0, 0.6), ("contraste", 0.5, 2.5), ("zoom", 0.6, 2), ("tam", 20, 60),
       ("escala", 60, 150), ("cuerpo", 3, 16), ("cupula", 0, 4), ("desmoldeo", 3, 20), ("mx", -50, 50), ("my", -50, 50),
       ("terrazas", 0, 20), ("escalones", 0, 8), ("roca", 0, 4), ("textura", 0, 1), ("pat_tam", 4, 24), ("pat_sep", 0, 10),
       ("giro", 0, 3), ("semilla", 0, 1_000_000),
       ("car_radio", 10, 30), ("car_alto", 10, 45), ("car_largo", 10, 60), ("car_relieve", 0.5, 4), ("car_giro", 0, 355),
       ("car_draft", 5, 20), ("car_draftrel", 2, 15))
OPC = {"origen": ("imagen", "estratos", "geoda", "caracola"), "forma": FORMAS, "modo": ("alto", "grabado"),
       "acabado": ("negro", "leche", "blanco", "lava", "oceano", "oro"), "pat_trama": ("grid", "brick", "diagonal")}
BOOL = ("invertir", "espejo", "completo", "mosaico")


def _data_url(value, kinds: dict, limit: int) -> tuple[bytes, str]:
    m = re.fullmatch(r"data:(image/(?:png|jpeg));base64,([A-Za-z0-9+/=]+)", value or "")
    ext = kinds.get(m.group(1)) if m else None
    if not ext:
        raise ValueError("Imagen no válida.")
    raw = base64.b64decode(m.group(2))
    if not raw.startswith(MAGIC[ext]) or len(raw) > limit:
        raise ValueError("Imagen no válida o demasiado grande.")
    return raw, ext


def _ajustes(a) -> dict:
    a = a if isinstance(a, dict) else {}
    out = {}
    for k, lo, hi in NUM:
        try:
            v = float(a.get(k))
        except (TypeError, ValueError):
            continue
        if lo <= v <= hi:
            out[k] = v
    for k, allowed in OPC.items():
        if a.get(k) in allowed:
            out[k] = a[k]
    for k in BOOL:
        out[k] = bool(a.get(k))
    try:
        cav = int(a.get("cav"))
        if cav in COUNTS:
            out["cav"] = cav
    except (TypeError, ValueError):
        pass
    return out


def _num(d: dict, key: str, lo: float, hi: float) -> float:
    v = float(d.get(key) or 0)
    if not lo <= v <= hi:
        raise ValueError(f"Valor fuera de rango: {key}.")
    return v


def _folder(cid: str) -> Path:
    if not ID.fullmatch(cid or ""):
        raise ValueError("Diseño no válido.")
    return DIR / cid


def _meta(folder: Path) -> dict | None:
    try:
        meta = json.loads((folder / "datos.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    meta["imagen"] = next((n for n in ("imagen.png", "imagen.jpg") if (folder / n).is_file()), None)
    return meta


def listar() -> list[dict]:
    if not DIR.is_dir():
        return []
    items = [m for f in DIR.iterdir() if f.is_dir() and ID.fullmatch(f.name) and (m := _meta(f))]
    return sorted(items, key=lambda m: m.get("creado", ""), reverse=True)


def guardar(d: dict) -> dict:
    forma = d.get("forma")
    if forma not in FORMAS:
        raise ValueError("Forma no válida.")
    hmax = _num(d, "hmax", 1, 40)
    ancho, largo = _num(d, "ancho_mm", 4, 300), _num(d, "alto_mm", 4, 300)
    ml = _num(d, "ml_bombon", 0.05, 200)
    cav = int(d.get("cavidades") or 1)
    if cav not in COUNTS:
        raise ValueError("Número de cavidades no válido.")
    lay = d.get("disposicion") if isinstance(d.get("disposicion"), dict) else {}
    disp = {k: float(lay.get(k) or 0) for k in ("cols", "rows", "px", "py")}
    if round(disp["cols"]) * round(disp["rows"]) != cav or not all(0 <= disp[k] <= 400 for k in disp):
        raise ValueError("La disposición de las cavidades no cuadra.")
    relieve, _ = _data_url(d.get("hm"), {"image/png": "png"}, 4_000_000)
    vista, _ = _data_url(d.get("preview"), {"image/jpeg": "jpg"}, 2_000_000)
    imagen = None
    if d.get("imagen"):
        imagen = _data_url(d["imagen"], {"image/png": "png", "image/jpeg": "jpg"}, 15_000_000)
    nombre = re.sub(r"\s+", " ", str(d.get("nombre") or "")).strip()[:80] or "Bombón sin nombre"
    cid = d.get("id") if ID.fullmatch(str(d.get("id") or "")) and (DIR / str(d.get("id"))).is_dir() else None
    nuevo = cid is None
    cid = cid or "B-" + datetime.now().strftime("%y%m%d") + "-" + secrets.token_hex(3)
    folder = DIR / cid
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "relieve.png").write_bytes(relieve)
    (folder / "vista.jpg").write_bytes(vista)
    for n in ("imagen.png", "imagen.jpg"):
        if imagen is not None and (folder / n).exists():
            (folder / n).unlink()
    if imagen is not None:
        (folder / f"imagen.{imagen[1]}").write_bytes(imagen[0])
    old = (_meta(folder) or {}) if not nuevo else {}
    meta = {"id": cid, "nombre": nombre, "forma": forma, "hmax": hmax, "ancho_mm": round(ancho, 1), "alto_mm": round(largo, 1),
            "ml_bombon": round(ml, 3), "cavidades": cav, "disposicion": disp, "molde": str(d.get("molde") or "")[:400],
            "ajustes": _ajustes(d.get("ajustes")), "creado": old.get("creado") or datetime.now().isoformat(timespec="seconds"),
            "modificado": datetime.now().isoformat(timespec="seconds")}
    (folder / "datos.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "id": cid, "nuevo": nuevo, "disenos": listar()}


def borrar(cid: str) -> dict:
    folder = _folder(cid)
    if folder.is_dir():
        shutil.rmtree(folder)
    return {"ok": True, "disenos": listar()}


def archivo(cid: str, name: str) -> tuple[Path, str] | None:
    if name not in FILES or not ID.fullmatch(cid or ""):
        return None
    path = DIR / cid / name
    return (path, FILES[name]) if path.is_file() else None


def handle(request: dict) -> dict:
    if not isinstance(request, dict):
        raise ValueError("Solicitud no válida.")
    accion = request.get("accion")
    if accion == "guardar":
        return guardar(request)
    if accion == "borrar":
        return borrar(str(request.get("id") or ""))
    raise ValueError("Acción desconocida.")
