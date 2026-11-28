"""Bandejas de bombones: repite una pieza paramétrica en una matriz y la deja lista para MoldBoxer.

- Recibe el STL de UNA pieza (la que se diseña en «Tarta paramétrica», en mm y apoyada en Z = 0),
  filas, columnas y la separación entre piezas (borde con borde, en mm).
- Guarda todo en  modelos_3d/<nombre>/ :  pieza_*.stl, bandeja_FxC_*.stl y parametros.json.
  Esa carpeta es el archivo común de modelos 3D de Pastelería 2.0 (con indice.json en la raíz).
- Registra la bandeja como expediente del Taller de moldes (máster centrado en milímetros) y, si se pide,
  abre el Blender portátil de MoldBoxer con ella importada. MoldBoxer es un complemento comercial de Blender:
  no se automatiza ni se modifica; el molde se genera dentro de MoldBoxer.
"""
from __future__ import annotations

import base64
import binascii
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

import numpy as np

import taller

ROOT = Path(__file__).resolve().parent
MODELOS = ROOT.parent / "modelos_3d"
INDICE = MODELOS / "indice.json"
MAX_PIEZA = 30_000_000        # bytes del STL de la pieza (base64 incluido ya descontado)
MAX_CAVIDADES = 100
MAX_TRIANGULOS = 8_000_000
LEEME = (
    "Modelos 3D de Pastelería 2.0\n\n"
    "Cada carpeta es un diseño de la «Tarta paramétrica»:\n"
    "  pieza_*.stl            la pieza (tarta o bombón) en milímetros, apoyada en Z = 0\n"
    "  bandeja_FxC_*.stl      la pieza repetida en matriz (filas x columnas) para llevar a MoldBoxer\n"
    "  parametros.json        forma, medidas, patrón, matriz y fecha\n\n"
    "El molde de silicona se genera dentro de MoldBoxer (complemento de Blender) a partir de la bandeja.\n"
)


def _num(value, low, high, name):
    try:
        value = float(str(value).replace(",", "."))
    except ValueError as error:
        raise ValueError(f"{name}: valor no válido.") from error
    if not low <= value <= high:
        raise ValueError(f"{name}: debe estar entre {low:g} y {high:g}.")
    return value


def _decode(data) -> bytes:
    try:
        raw = base64.b64decode(str(data or "").split(",", 1)[-1], validate=True)
    except (binascii.Error, ValueError) as error:
        raise ValueError("El STL de la pieza no llegó bien.") from error
    if not raw or len(raw) > MAX_PIEZA:
        raise ValueError("El STL de la pieza está vacío o pesa más de 30 MB: baja la calidad de malla.")
    return raw


def _folder(name: str) -> tuple[str, Path]:
    base = taller.slug(name) or "modelo"
    key, n = base, 2
    while (MODELOS / key).exists():
        key, n = f"{base}_{n}", n + 1
    return key, MODELOS / key


def _clean_params(params) -> dict:
    out = {}
    if isinstance(params, dict):
        for k, v in params.items():
            if isinstance(k, str) and len(k) < 40 and isinstance(v, (str, int, float, bool)) and k != "logoMask":
                out[k] = v if not isinstance(v, str) else v[:80]
    return out


def tile(tris: np.ndarray, filas: int, columnas: int, separacion: float) -> tuple[np.ndarray, dict]:
    """Repite la pieza en rejilla (filas x columnas) con `separacion` mm entre bordes; centrada en el origen."""
    flat = tris.reshape(-1, 3)
    low, high = flat.min(0), flat.max(0)
    size = high - low
    centered = tris - np.array([(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, 0.0])
    px, py = size[0] + separacion, size[1] + separacion
    xs = (np.arange(columnas) - (columnas - 1) / 2) * px
    ys = (np.arange(filas) - (filas - 1) / 2) * py
    offsets = np.array([[x, y, 0.0] for y in ys for x in xs])
    out = (centered[None, :, :, :] + offsets[:, None, None, :]).reshape(-1, 3, 3)
    info = {"pieza_mm": [round(float(size[0]), 2), round(float(size[1]), 2), round(float(size[2]), 2)],
            "paso_x_mm": round(float(px), 2), "paso_y_mm": round(float(py), 2),
            "bandeja_mm": [round(float(columnas * size[0] + (columnas - 1) * separacion), 2),
                           round(float(filas * size[1] + (filas - 1) * separacion), 2), round(float(size[2]), 2)]}
    return out, info


def _index_add(entry: dict) -> None:
    try:
        data = json.loads(INDICE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data.setdefault("modelos", [])
    data["modelos"] = [m for m in data["modelos"] if m.get("carpeta") != entry["carpeta"]] + [entry]
    tmp = INDICE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(INDICE)


def _ensure_root() -> None:
    MODELOS.mkdir(parents=True, exist_ok=True)
    readme = MODELOS / "LEEME.txt"
    if not readme.exists():
        readme.write_text(LEEME, encoding="utf-8")


def guardar_modelo(request: dict) -> dict:
    """Guarda una pieza (sin bandeja) en la carpeta de modelos."""
    name = re.sub(r"\s+", " ", str(request.get("nombre") or "")).strip()[:80]
    if not name:
        raise ValueError("Ponle un nombre al modelo.")
    tris = taller.read_stl(_decode(request.get("stl")))
    info = taller.analyse(tris)
    _ensure_root()
    key, folder = _folder(name)
    folder.mkdir(parents=True)
    tris = tris - np.array([0.0, 0.0, tris.reshape(-1, 3).min(0)[2]])
    pieza = folder / f"pieza_{key}.stl"
    taller.write_stl(pieza, tris)
    meta = {"nombre": name, "carpeta": key, "creado": datetime.now().strftime("%Y-%m-%d %H:%M"), "tipo": "pieza",
            "parametros": _clean_params(request.get("parametros")), "medidas_mm": info["caja"], "volumen_ml": round(info["volumen"] / 1000, 2),
            "cerrada": info["cerrada"]}
    (folder / "parametros.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    _index_add({k: meta[k] for k in ("nombre", "carpeta", "creado", "tipo", "medidas_mm", "volumen_ml")})
    return {"ok": True, "carpeta": str(folder), "archivos": [pieza.name], "cerrada": info["cerrada"],
            "medidas_mm": info["caja"], "volumen_ml": meta["volumen_ml"]}


def crear(request: dict, abrir=None) -> dict:
    """Crea la bandeja, la guarda en modelos_3d/ y la registra en el Taller. `abrir` = función que abre MoldBoxer."""
    name = re.sub(r"\s+", " ", str(request.get("nombre") or "")).strip()[:80]
    if not name:
        raise ValueError("Ponle un nombre a la bandeja.")
    filas = int(_num(request.get("filas"), 1, 20, "Filas"))
    columnas = int(_num(request.get("columnas"), 1, 20, "Columnas"))
    separacion = _num(request.get("separacion"), 0, 100, "Separación")
    if filas * columnas > MAX_CAVIDADES:
        raise ValueError(f"Máximo {MAX_CAVIDADES} cavidades por bandeja.")
    tris = taller.read_stl(_decode(request.get("stl")))
    if len(tris) * filas * columnas > MAX_TRIANGULOS:
        raise ValueError("La bandeja tendría demasiados triángulos: sube el «paso de malla» de la pieza o reduce la matriz.")
    pieza_info = taller.analyse(tris)
    if not pieza_info["cerrada"]:
        raise ValueError("La pieza no es una malla cerrada: no se puede preparar para MoldBoxer.")
    tris = tris - np.array([0.0, 0.0, tris.reshape(-1, 3).min(0)[2]])
    tray, geo = tile(tris, filas, columnas, separacion)
    n = filas * columnas
    avisos = []
    if separacion < 4:
        avisos.append(f"Con {separacion:g} mm entre piezas la pared del molde de silicona queda muy fina: recomendable 5 mm o más.")
    if geo["bandeja_mm"][0] > 300 or geo["bandeja_mm"][1] > 300:
        avisos.append("La bandeja supera los 300 mm: revisa que cabe en tu impresora para el máster y en la caja de colada.")
    _ensure_root()
    key, folder = _folder(name)
    folder.mkdir(parents=True)
    ml = pieza_info["volumen"] / 1000
    pieza_file, bandeja_file = folder / f"pieza_{key}.stl", folder / f"bandeja_{filas}x{columnas}_{separacion:g}mm_{key}.stl".replace(",", ".")
    taller.write_stl(pieza_file, tris)
    taller.write_stl(bandeja_file, tray)
    meta = {"nombre": name, "carpeta": key, "creado": datetime.now().strftime("%Y-%m-%d %H:%M"), "tipo": "bandeja",
            "matriz": {"filas": filas, "columnas": columnas, "separacion_mm": separacion, "cavidades": n},
            "parametros": _clean_params(request.get("parametros")), **geo, "volumen_pieza_ml": round(ml, 2),
            "volumen_total_ml": round(ml * n, 2), "triangulos": int(len(tray)), "avisos": avisos}
    (folder / "parametros.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    _index_add({"nombre": name, "carpeta": key, "creado": meta["creado"], "tipo": "bandeja", "medidas_mm": geo["bandeja_mm"],
                "volumen_ml": meta["volumen_total_ml"], "cavidades": n})
    exp_key = _registrar_taller(name, key, filas, columnas, separacion, tray, pieza_info, geo, n, ml)
    result = {"ok": True, "carpeta": str(folder), "archivos": [pieza_file.name, bandeja_file.name, "parametros.json"],
              "cavidades": n, "bandeja_mm": geo["bandeja_mm"], "volumen_total_ml": meta["volumen_total_ml"], "avisos": avisos,
              "taller_id": exp_key, "moldboxer": "no pedido"}
    if abrir is not None:
        try:
            opened = abrir(exp_key)
            result["moldboxer"] = "abierto"
            result["exportar_en"] = opened.get("exportar_en")
        except ValueError as error:
            result["moldboxer"] = "no se pudo abrir: " + str(error)
    return result


def _registrar_taller(name, key, filas, columnas, separacion, tray, pieza_info, geo, n, ml) -> str:
    """Crea el expediente del Taller con el máster de la bandeja (sin volver a analizar millones de triángulos)."""
    label = f"{name} · bandeja {filas}x{columnas}"[:80]
    exp_key = taller.save({"nombre": label, "tipo_molde": f"Bandeja de bombones {filas}x{columnas}", "objetivo": {"cavidades": n},
                           "notas": f"Matriz {filas} x {columnas}, {separacion:g} mm entre piezas. Modelos en modelos_3d/{key}/."})["id"]
    folder = taller.WORK / exp_key
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("master_*ml.stl"):
        old.unlink(missing_ok=True)
    total_ml = int(round(ml * n))
    taller.write_stl(folder / f"master_{exp_key}_{total_ml}ml.stl", tray)
    taller.write_stl(folder / "vista.stl", taller.simplify(tray))
    info = dict(pieza_info)
    info.update({"triangulos": int(len(tray)), "caja": geo["bandeja_mm"], "volumen": round(pieza_info["volumen"] * n, 3),
                 "area": round(pieza_info["area"] * n, 2), "base_mm2": round(pieza_info["base_mm2"] * n, 1),
                 "escala": 1.0, "z_arriba": "z", "volumen_ml": round(ml * n, 1), "caja_original": geo["bandeja_mm"]})
    foot = geo["bandeja_mm"][0] * geo["bandeja_mm"][1]
    info["base_pct"] = round(info["base_mm2"] / max(foot, 1e-9) * 100, 1)
    info["avisos"] = taller.checks(info, {"escala": 1.0})
    with taller.LOCK:
        data = taller._load()
        e = data["expedientes"][exp_key]
        e["revision"], e["escala"], e["z_arriba"] = info, 1.0, "z"
        e["fuente"] = {"archivo": f"bandeja_{key}.stl", "formato": "stl", "bytes": int(len(tray)) * 50 + 84, "fecha": datetime.now().strftime("%Y-%m-%d %H:%M")}
        if taller.ESTADOS.index(e.get("estado", "idea")) < taller.ESTADOS.index("revisado") and info["cerrada"]:
            e["estado"] = "revisado"
        taller._save(data)
    return exp_key


def listar() -> dict:
    try:
        return json.loads(INDICE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"modelos": []}
