"""Coste de fabricación de cada molde: impresión 3D (filamento, luz, horas de máquina,
amortización, fallos), diseño, silicona, colada y packaging, y PVP del molde como producto.

Lee las piezas imprimibles de cada carpeta de MoldBoxer (todos los .stl menos
silicone_mold_*.stl), mide su volumen, superficie y caja envolvente, y estima el
filamento y las horas. Las medidas se guardan en caché (moldes_stl.json) para no
releer archivos de 100 MB cada vez. Todo es editable desde la pestaña Escandallo.
"""

from __future__ import annotations

import json
import os
import re
import struct
import threading
from pathlib import Path

import obrador

CACHE = obrador.FICHAS / "moldes_stl.json"
SILICONE_FILE = re.compile(r"silicone_mold", re.I)
MASTER_FILE = re.compile(r"^(original_master|patron)_", re.I)
CHUNK = 400_000  # triángulos por bloque (memoria acotada con archivos grandes)
_LOCK = threading.Lock()
_STATE = {"running": False, "done": 0, "total": 0, "error": ""}

DEFAULT_MACHINES = [
    {"id": "impresora_1", "nombre": "Impresora 1 (FDM)", "precio_eur": 650.0, "vida_horas": 5000.0,
     "potencia_w": 150.0, "mantenimiento_eur_h": 0.05, "velocidad_g_h": 18.0, "orientativo": True},
    {"id": "impresora_2", "nombre": "Impresora 2 (FDM)", "precio_eur": 650.0, "vida_horas": 5000.0,
     "potencia_w": 150.0, "mantenimiento_eur_h": 0.05, "velocidad_g_h": 18.0, "orientativo": True},
]
DEFAULT_FILAMENTS = {
    "pla": {"nombre": "PLA", "precio_kg": 20.0, "densidad": 1.24, "orientativo": True},
    "petg": {"nombre": "PETG", "precio_kg": 22.0, "densidad": 1.27, "orientativo": True},
    "pla_plus": {"nombre": "PLA+ / PLA Pro", "precio_kg": 24.0, "densidad": 1.24, "orientativo": True},
}
DEFAULT_MOLD_PARAMS = {
    "relleno_pct": 15.0,          # relleno de las piezas impresas
    "pared_mm": 1.2,              # grosor de paredes y techos
    "soportes_pct": 8.0,          # soportes, purga y faldón
    "fallos_pct": 10.0,           # impresiones fallidas o repetidas
    "diseno_min": 90.0,           # Tripo 3D + Blender + MoldBoxer por diseño
    "postprocesado_min": 30.0,    # lijar, limpiar y montar la caja
    "colada_min": 30.0,           # pesar, mezclar, desgasificar y verter la silicona
    "coladas_por_juego": 10.0,    # moldes de silicona que salen de un mismo juego impreso
    "silicona_eur_kg": round(obrador.SILICONE_EUR_PER_G * 1000, 2),
    "silicona_densidad": 1.1,     # g/cm³ de la silicona curada
    "margen_silicona_mm": 10.0,   # grosor de silicona alrededor de la pieza (para estimar)
    "packaging_molde": 1.5,       # caja/bolsa y etiqueta del molde vendido
    "margen_molde": 60.0,         # % margen bruto del molde como producto
}


# ---------------------------------------------------------------- medidas de STL
def _binary(path: Path) -> int | None:
    size = path.stat().st_size
    if size < 84:
        return None
    with path.open("rb") as handle:
        handle.seek(80)
        count = struct.unpack("<I", handle.read(4))[0]
    return count if 84 + 50 * count == size else None


def stl_metrics(path: Path) -> dict:
    """Volumen (cm³), superficie (cm²) y caja envolvente (mm) de un STL en milímetros."""
    count = _binary(path)
    if count is None:
        return _ascii_metrics(path)
    try:
        import numpy as np
    except ImportError:
        return _python_metrics(path, count)
    dtype = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    data = np.memmap(path, dtype=dtype, mode="r", offset=84, shape=(count,))
    volume = area = 0.0
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    for start in range(0, count, CHUNK):
        v = np.asarray(data["v"][start:start + CHUNK], dtype=np.float64)
        a, b, c = v[:, 0], v[:, 1], v[:, 2]
        volume += float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6.0
        area += float(np.linalg.norm(np.cross(b - a, c - a), axis=1).sum()) / 2.0
        flat = v.reshape(-1, 3)
        low, high = np.minimum(low, flat.min(axis=0)), np.maximum(high, flat.max(axis=0))
    del data
    return {"volumen_cm3": round(abs(volume) / 1000, 3), "area_cm2": round(area / 100, 2),
            "caja_mm": [round(float(x), 1) for x in (high - low)], "triangulos": count}


def _accumulate(triangles) -> dict:
    volume = area = 0.0
    low, high = [float("inf")] * 3, [float("-inf")] * 3
    count = 0
    for a, b, c in triangles:
        count += 1
        cross = (b[1] * c[2] - b[2] * c[1], b[2] * c[0] - b[0] * c[2], b[0] * c[1] - b[1] * c[0])
        volume += (a[0] * cross[0] + a[1] * cross[1] + a[2] * cross[2]) / 6.0
        u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        w = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        area += (n[0] ** 2 + n[1] ** 2 + n[2] ** 2) ** 0.5 / 2.0
        for p in (a, b, c):
            for i in range(3):
                low[i] = min(low[i], p[i])
                high[i] = max(high[i], p[i])
    return {"volumen_cm3": round(abs(volume) / 1000, 3), "area_cm2": round(area / 100, 2),
            "caja_mm": [round(high[i] - low[i], 1) for i in range(3)] if count else [0, 0, 0], "triangulos": count}


def _python_metrics(path: Path, count: int) -> dict:
    def triangles():
        with path.open("rb") as handle:
            handle.seek(84)
            for _ in range(count):
                values = struct.unpack("<12fH", handle.read(50))
                yield values[3:6], values[6:9], values[9:12]
    return _accumulate(triangles())


def _ascii_metrics(path: Path) -> dict:
    numbers = re.compile(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)")
    points = [tuple(float(x) for x in m.groups()) for m in numbers.finditer(path.read_bytes())]
    return _accumulate(zip(points[0::3], points[1::3], points[2::3]))


def _cache() -> dict:
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _key(path: Path) -> str:
    return str(path.relative_to(obrador.MOLD_DIR)).replace("\\", "/")


def _stamp(path: Path) -> list:
    stat = path.stat()
    return [stat.st_size, int(stat.st_mtime)]


def mold_files() -> dict[str, list[Path]]:
    out = {}
    try:
        folders = sorted(p for p in obrador.MOLD_DIR.iterdir() if p.is_dir())
    except OSError:
        return {}
    for folder in folders:
        try:
            out[folder.name] = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".stl")
        except OSError:
            continue
    return out


def analyse(wait: bool = False) -> dict:
    """Mide en segundo plano los STL que falten o hayan cambiado."""
    files = [p for paths in mold_files().values() for p in paths]
    cache = _cache()
    todo = [p for p in files if cache.get(_key(p), {}).get("stamp") != _stamp(p)]
    if todo and not _STATE["running"]:
        _STATE.update(running=True, done=0, total=len(todo), error="")

        def run():
            try:
                for path in todo:
                    try:
                        metrics = stl_metrics(path)
                    except (OSError, ValueError, struct.error) as error:
                        metrics = {"error": str(error)}
                    with _LOCK:
                        data = _cache()
                        data[_key(path)] = {"stamp": _stamp(path), **metrics}
                        tmp = CACHE.with_suffix(".tmp")
                        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                        os.replace(tmp, CACHE)
                    _STATE["done"] += 1
            except Exception as error:  # nunca tumba el servidor
                _STATE["error"] = str(error)
            finally:
                _STATE["running"] = False
        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        if wait:
            thread.join()
    return {"pendientes": len(todo), **_STATE}


# ---------------------------------------------------------------- coste
def settings(data: dict) -> tuple[list, dict, dict, dict]:
    machines = data.get("maquinas") if isinstance(data.get("maquinas"), list) and data.get("maquinas") else [dict(m) for m in DEFAULT_MACHINES]
    filaments = dict(DEFAULT_FILAMENTS)
    filaments.update(data.get("filamentos") or {})
    params = dict(DEFAULT_MOLD_PARAMS)
    params.update({k: float(v) for k, v in (data.get("parametros_molde") or {}).items() if k in DEFAULT_MOLD_PARAMS})
    return machines, filaments, params, data.get("moldes") or {}


def mold_cost(folder: str, files: list[Path], cache: dict, data: dict, general: dict, scan: dict | None = None) -> dict:
    machines, filaments, p, per_mold = settings(data)
    choice = per_mold.get(folder, {})
    machine = next((m for m in machines if m["id"] == choice.get("maquina")), machines[0])
    filament_id = choice.get("filamento") if choice.get("filamento") in filaments else "pla"
    filament = filaments[filament_id]
    pieces, missing = [], 0
    master_box = None
    for path in files:
        metrics = cache.get(_key(path))
        silicone = bool(SILICONE_FILE.search(path.name))
        if not metrics or "volumen_cm3" not in metrics:
            missing += 1
            continue
        if MASTER_FILE.search(path.name):
            master_box = metrics
        if silicone:
            continue
        shell = min(metrics["volumen_cm3"], metrics["area_cm2"] * p["pared_mm"] / 10)
        solid = shell + max(metrics["volumen_cm3"] - shell, 0) * p["relleno_pct"] / 100
        grams = solid * (1 + p["soportes_pct"] / 100) * float(filament["densidad"])
        pieces.append({"archivo": path.name, "volumen_cm3": metrics["volumen_cm3"], "g": round(grams, 1)})
    grams = sum(x["g"] for x in pieces)
    if choice.get("gramos") not in (None, ""):
        grams = float(choice["gramos"])
    hours = grams / max(float(machine["velocidad_g_h"]), 1)
    if choice.get("horas") not in (None, ""):
        hours = float(choice["horas"])
    waste = 1 + p["fallos_pct"] / 100
    hourly = general["coste_hora"]
    print_set = {
        "filamento": grams / 1000 * float(filament["precio_kg"]) * waste,
        "electricidad": hours * float(machine["potencia_w"]) / 1000 * general["kwh"] * waste,
        "maquina": hours * (float(machine["precio_eur"]) / max(float(machine["vida_horas"]), 1) + float(machine["mantenimiento_eur_h"])) * waste,
        "diseno": (p["diseno_min"] + p["postprocesado_min"]) / 60 * hourly,
    }
    set_total = sum(print_set.values())
    # Silicona: del nombre del archivo, de lo que escribas o estimada por la caja de la pieza
    if scan is None:
        scan = {m["carpeta"]: m for m in obrador.scan_molds()}
    info = scan.get(folder, {})
    silicone_g, silicone_source = None, ""
    if choice.get("silicona_g") not in (None, ""):
        silicone_g, silicone_source = float(choice["silicona_g"]), "manual"
    elif info.get("silicona_g"):
        silicone_g, silicone_source = float(info["silicona_g"]), "archivo"
    elif master_box and master_box.get("caja_mm"):
        wall = p["margen_silicona_mm"]
        dims = [master_box["caja_mm"][0] + 2 * wall, master_box["caja_mm"][1] + 2 * wall, master_box["caja_mm"][2] + wall]
        cavity = dims[0] * dims[1] * dims[2] / 1000 - master_box["volumen_cm3"]
        silicone_g, silicone_source = round(max(cavity, 0) * p["silicona_densidad"]), "estimada"
    casts = max(p["coladas_por_juego"], 1)
    per_mould = {
        "impresion": set_total / casts,
        "silicona": (silicone_g or 0) / 1000 * p["silicona_eur_kg"] * waste,
        "colada": p["colada_min"] / 60 * hourly,
    }
    production = sum(per_mould.values())
    packaging = p["packaging_molde"]
    margin = min(max(p["margen_molde"], 0), 95) / 100
    net = (production + packaging) / (1 - margin)
    return {
        "carpeta": folder, "piezas": pieces, "stl_pendientes": missing, "maquina": machine["id"], "filamento": filament_id,
        "gramos": round(grams, 1), "horas": round(hours, 1), "auto": {"gramos": choice.get("gramos") in (None, ""), "horas": choice.get("horas") in (None, "")},
        "juego_impreso": {k: round(v, 2) for k, v in print_set.items()}, "juego_total": round(set_total, 2),
        "silicona_g": silicone_g, "silicona_origen": silicone_source,
        "por_molde": {k: round(v, 2) for k, v in per_mould.items()},
        "coste_molde": round(production, 2), "packaging": round(packaging, 2),
        "pvp_sin_igic": round(net, 2), "pvp": round(net * (1 + general["igic"] / 100), 2),
        "precio_venta": choice.get("precio_venta"),
    }


def overview(data: dict, general: dict) -> dict:
    files = mold_files()
    cache = _cache()
    machines, filaments, params, _ = settings(data)
    status = analyse()
    scan = {m["carpeta"]: m for m in obrador.scan_molds()}
    return {"moldes": {name: mold_cost(name, paths, cache, data, general, scan) for name, paths in files.items()},
            "maquinas": machines, "filamentos": filaments, "parametros_molde": params,
            "analisis": status, "carpeta": str(obrador.MOLD_DIR)}


def update(data: dict, request: dict) -> None:
    """Aplica cambios de máquinas, filamentos, parámetros de molde y ajustes por molde sobre `data`."""
    if "maquinas" in request:
        machines = []
        for m in request["maquinas"] or []:
            if not isinstance(m, dict):
                raise ValueError("Máquina no válida.")
            ident = re.sub(r"[^a-z0-9_]", "_", str(m.get("id") or m.get("nombre", "")).casefold())[:30] or "impresora"
            entry = {"id": ident, "nombre": str(m.get("nombre", ident))[:60], "orientativo": False}
            for field in ("precio_eur", "vida_horas", "potencia_w", "mantenimiento_eur_h", "velocidad_g_h"):
                value = float(m.get(field, DEFAULT_MACHINES[0][field]))
                if not 0 <= value < 1_000_000:
                    raise ValueError("Valor de máquina fuera de rango.")
                entry[field] = value
            machines.append(entry)
        if not machines:
            raise ValueError("Deja al menos una máquina.")
        if len({m["id"] for m in machines}) != len(machines):
            raise ValueError("Dos máquinas con el mismo nombre.")
        data["maquinas"] = machines
    if "filamentos" in request:
        current = dict(DEFAULT_FILAMENTS)
        current.update(data.get("filamentos") or {})
        for key, change in (request["filamentos"] or {}).items():
            if not re.fullmatch(r"[a-z0-9_]{1,30}", str(key)) or not isinstance(change, dict):
                raise ValueError("Filamento no válido.")
            entry = dict(current.get(key, {"nombre": key, "precio_kg": 20.0, "densidad": 1.24}))
            for field in ("precio_kg", "densidad"):
                if field in change:
                    value = float(change[field])
                    if not 0 < value < 10_000:
                        raise ValueError("Valor de filamento fuera de rango.")
                    entry[field] = value
            if "nombre" in change:
                entry["nombre"] = str(change["nombre"])[:40]
            entry["orientativo"] = False
            current[key] = entry
        data["filamentos"] = current
    if "parametros_molde" in request:
        params = dict(data.get("parametros_molde") or {})
        for key, value in (request["parametros_molde"] or {}).items():
            if key not in DEFAULT_MOLD_PARAMS:
                raise ValueError("Parámetro de molde desconocido: " + str(key))
            value = float(value)
            if not 0 <= value < 100_000:
                raise ValueError("Valor fuera de rango: " + key)
            params[key] = value
        data["parametros_molde"] = params
    if "moldes" in request:
        molds = dict(data.get("moldes") or {})
        known = set(mold_files())
        for folder, change in (request["moldes"] or {}).items():
            if folder not in known or not isinstance(change, dict):
                raise ValueError("Molde no encontrado en la carpeta de MoldBoxer.")
            entry = dict(molds.get(folder, {}))
            for field in ("maquina", "filamento"):
                if field in change:
                    entry[field] = str(change[field])[:30]
            for field in ("gramos", "horas", "silicona_g", "precio_venta"):
                if field in change:
                    if change[field] in (None, ""):
                        entry.pop(field, None)
                    else:
                        value = float(change[field])
                        if not 0 <= value < 1_000_000:
                            raise ValueError("Valor fuera de rango.")
                        entry[field] = value
            molds[folder] = entry
        data["moldes"] = molds
