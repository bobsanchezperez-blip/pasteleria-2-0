"""Prepara versiones ligeras de las piezas de MoldBoxer para verlas en las Oculus Quest.

Lee el archivo original_master_XXml.stl o patron_XXml.stl de cada carpeta (la forma
de la pieza), lo simplifica por agrupación de vértices y guarda un STL binario
pequeño en vr/moldes/. No modifica la carpeta de MoldBoxer.

Uso:  python vr/preparar_moldes.py            (solo los que falten o hayan cambiado)
      python vr/preparar_moldes.py --todo     (rehacer todos)
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import obrador  # noqa: E402

OUT = HERE / "moldes"
MANIFEST = OUT / "moldes.json"
TARGET_TRIANGLES = 24_000
MASTER = re.compile(r"^(?:original_master|patron)_(\d+(?:[.,]\d+)?)ml\.stl$", re.I)
STL_DTYPE = np.dtype([("normal", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])


def slug(name: str) -> str:
    text = unicodedata.normalize("NFD", name.casefold())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")[:60] or "molde"


def read_stl(path: Path) -> np.ndarray:
    raw = path.read_bytes()
    count = int(np.frombuffer(raw, "<u4", 1, 80)[0])
    if len(raw) != 84 + 50 * count:
        raise ValueError("STL no binario o incompleto: " + path.name)
    return np.frombuffer(raw, STL_DTYPE, count, 84)["v"].astype(np.float64)


def simplify(tris: np.ndarray, target: int = TARGET_TRIANGLES) -> np.ndarray:
    """Agrupa vértices en una rejilla y descarta triángulos degenerados."""
    if len(tris) <= target:
        return tris
    lo, hi = tris.reshape(-1, 3).min(0), tris.reshape(-1, 3).max(0)
    size = float((hi - lo).max())
    cells = int(np.sqrt(target) * 1.1)
    best = tris
    for _ in range(12):
        step = size / cells
        keys = np.floor((tris.reshape(-1, 3) - lo) / step).astype(np.int64)
        flat = (keys[:, 0] * 1_000_003 + keys[:, 1]) * 1_000_003 + keys[:, 2]
        uniq, inverse = np.unique(flat, return_inverse=True)
        sums = np.zeros((len(uniq), 3))
        np.add.at(sums, inverse, tris.reshape(-1, 3))
        centers = sums / np.bincount(inverse)[:, None]
        idx = inverse.reshape(-1, 3)
        keep = (idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 0] != idx[:, 2])
        idx = np.unique(np.sort(idx[keep], axis=1), axis=0, return_index=True)[1]
        result = centers[inverse.reshape(-1, 3)[keep][np.sort(idx)]]
        best = result
        if len(result) > target * 1.25:
            cells = int(cells * 0.85)
        elif len(result) < target * 0.6:
            cells = int(cells * 1.15)
        else:
            break
    return best


def simplify_big(path: Path, target: int = TARGET_TRIANGLES, chunk: int = 2_000_000) -> np.ndarray:
    """Para STL enormes (cientos de MB): una pasada por bloques con rejilla fija."""
    with path.open("rb") as handle:
        handle.seek(80)
        count = int(np.frombuffer(handle.read(4), "<u4")[0])
    data = np.memmap(path, STL_DTYPE, "r", 84, (count,))
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for start in range(0, count, chunk):
        v = np.asarray(data["v"][start:start + chunk]).reshape(-1, 3)
        lo, hi = np.minimum(lo, v.min(0)), np.maximum(hi, v.max(0))
    step = float((hi - lo).max()) / int(np.sqrt(target) * 0.9)
    cell_keys, cell_sums, cell_counts, tri_keys = [], [], [], []
    for start in range(0, count, chunk):
        v = np.asarray(data["v"][start:start + chunk], dtype=np.float64).reshape(-1, 3)
        k = np.floor((v - lo) / step).astype(np.int64)
        flat = (k[:, 0] * 1_000_003 + k[:, 1]) * 1_000_003 + k[:, 2]
        u, inv = np.unique(flat, return_inverse=True)
        sums = np.zeros((len(u), 3)); np.add.at(sums, inv, v)
        cell_keys.append(u); cell_sums.append(sums); cell_counts.append(np.bincount(inv))
        t = flat.reshape(-1, 3)
        t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
        tri_keys.append(np.unique(t, axis=0))
    keys = np.concatenate(cell_keys)
    u, inv = np.unique(keys, return_inverse=True)
    sums = np.zeros((len(u), 3)); np.add.at(sums, inv, np.concatenate(cell_sums))
    counts = np.zeros(len(u)); np.add.at(counts, inv, np.concatenate(cell_counts))
    centers = sums / counts[:, None]
    tris = np.unique(np.concatenate(tri_keys), axis=0)
    order = np.sort(tris, axis=1)
    _, first = np.unique(order, axis=0, return_index=True)
    tris = tris[np.sort(first)]
    return centers[np.searchsorted(u, tris)]


def write_stl(path: Path, tris: np.ndarray) -> None:
    data = np.zeros(len(tris), STL_DTYPE)
    data["v"] = tris.astype(np.float32)
    normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    data["normal"] = (normals / np.where(lengths == 0, 1, lengths)).astype(np.float32)
    header = b"Bobmoulds VR".ljust(80, b" ")
    path.write_bytes(header + np.uint32(len(tris)).tobytes() + data.tobytes())


# ---- Bobmoulds: los moldes generados por el configurador (pedidos) también se ven en la sala VR
import os  # noqa: E402
BOBMOULDS = Path(os.environ.get("BOBMOULDS_DIR", HERE.parents[2] / "bobmoulds_worker"))
SILICONA = re.compile(r"^silicone_mold_(\d+(?:[.,]\d+)?)g\.stl$", re.I)
FORMAS = {"redondo": "redondo", "rect": "cuadrado", "ovalado": "ovalado", "barrita": "barrita", "contorno": "silueta",
          "semiesfera": "semiesférico", "tableta": "tableta", "stl": "desde STL", "silueta": "silueta", "imagen": "imagen"}


def bobmoulds_items() -> list[dict]:
    items = []
    for info in sorted((BOBMOULDS / "pedidos").glob("*/pedido.json")):
        try:
            data = json.loads(info.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if data.get("estado") != "ok":
            continue
        folder = info.parent
        ref = folder / "stl" / "reference"
        molds = sorted(p for p in ref.glob("silicone_mold_*.stl")) if ref.is_dir() else []
        source, kind = (molds[0], "molde") if molds else ((folder / "bombones.stl", "piezas") if (folder / "bombones.stl").exists() else (None, ""))
        if source is None:
            continue
        entry = data.get("entrada", {}); b = entry.get("bombon") or {}
        line = "vela" if entry.get("pieza") == "vela" else ("jabón" if entry.get("linea") == "jabon" else "bombón")
        when = str(data["id"])[:8]
        num = lambda v: "" if v in (None, "") else (f"{float(v):.1f}".rstrip("0").rstrip(".") if isinstance(v, (int, float)) else str(v))
        name = f"{line} {FORMAS.get(b.get('forma'), b.get('forma') or '')} {num(b.get('ancho_mm', entry.get('ancho_mm')))}×{num(b.get('largo_mm'))} mm · {when[6:8]}/{when[4:6]}"
        sil = SILICONA.match(source.name)
        items.append({"key": "bm_" + data["id"], "source": source, "nombre": re.sub(r"\s+", " ", name).replace("×  mm", " mm"),
                      "tipo": kind, "silicona_g": float(sil.group(1).replace(",", ".")) if sil else None,
                      "volumen_ml": b.get("ml_por_bombon"), "cavidades": data.get("cavidades"), "pedido": data["id"],
                      "fecha": when[:4] + "-" + when[4:6] + "-" + when[6:8], "linea": entry.get("linea"), "pieza": entry.get("pieza")})
    return items


def bobmoulds_pass(manifest: dict, redo: bool) -> None:
    for item in bobmoulds_items():
        src = item["source"]; stat = src.stat(); stamp = f"{stat.st_size}-{int(stat.st_mtime)}"
        name = slug(item["key"]) + ".stl"
        known = manifest.get(item["key"])
        if not redo and known and known.get("origen") == stamp and (OUT / name).exists():
            continue
        try:
            light = simplify_big(src) if stat.st_size > 150_000_000 else simplify(read_stl(src))
        except (OSError, ValueError) as error:
            print(item["key"], "no se pudo leer:", error, flush=True); continue
        dims = (light.reshape(-1, 3).max(0) - light.reshape(-1, 3).min(0)).round(1).tolist()
        write_stl(OUT / name, light)
        manifest[item["key"]] = {"archivo": name, "fuente": "bobmoulds", "nombre": item["nombre"], "tipo": item["tipo"],
                                 "volumen_ml": item["volumen_ml"], "silicona_g": item["silicona_g"], "cavidades": item["cavidades"],
                                 "pedido": item["pedido"], "fecha": item["fecha"], "linea": item["linea"], "pieza": item["pieza"],
                                 "triangulos": int(len(light)), "medidas_mm": dims, "origen": stamp}
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{item['key']}: {item['nombre']} → {len(light)} triángulos, {dims} mm", flush=True)


def main() -> None:
    redo = "--todo" in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    OUT.mkdir(exist_ok=True)
    try:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    if (BOBMOULDS / "pedidos").is_dir():
        bobmoulds_pass(manifest, redo)
    if "--solo-bobmoulds" in sys.argv:
        print("Listo:", len(manifest), "piezas en", OUT); return
    folders = sorted(p for p in obrador.MOLD_DIR.iterdir() if p.is_dir())
    for folder in folders:
        if only and folder.name not in only:
            continue
        masters = [p for p in folder.iterdir() if MASTER.match(p.name)]
        if not masters:
            continue
        master = masters[0]
        stat = master.stat()
        stamp = f"{stat.st_size}-{int(stat.st_mtime)}"
        name = slug(folder.name) + ".stl"
        known = manifest.get(folder.name)
        if not redo and known and known.get("origen") == stamp and (OUT / name).exists():
            continue
        if stat.st_size > 150_000_000:
            light = simplify_big(master)
            tris = light
            print(f"{folder.name}: archivo grande ({stat.st_size // 1_000_000} MB), simplificado por bloques", flush=True)
        else:
            tris = read_stl(master)
            light = simplify(tris)
        dims = (light.reshape(-1, 3).max(0) - light.reshape(-1, 3).min(0)).round(1).tolist()
        write_stl(OUT / name, light)
        manifest[folder.name] = {"archivo": name, "volumen_ml": float(MASTER.match(master.name).group(1).replace(",", ".")),
                                 "triangulos": int(len(light)), "medidas_mm": dims, "origen": stamp}
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{folder.name}: {len(tris)} → {len(light)} triángulos, {dims} mm", flush=True)
    print("Listo:", len(manifest), "piezas en", OUT)


if __name__ == "__main__":
    main()
