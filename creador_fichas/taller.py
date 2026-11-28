"""Taller de moldes: la parte técnica de creación (idea → Tripo → revisión 3D → MoldBoxer → impresión → silicona).

- Cada molde es un «expediente» en fichas/taller_moldes.json; sus archivos de trabajo van a
  fichas/taller/<molde>/ (modelo de Tripo, máster escalado y vista previa ligera).
- La carpeta de MoldBoxer (Descargas/moldboxer) no se toca: ahí sólo escribe MoldBoxer al exportar.
  Los moldes que ya hay en ella aparecen como expedientes importados.
- Tripo se usa en su web; aquí se sube el archivo descargado (STL, OBJ o GLB).
- MoldBoxer es un complemento comercial de Blender: no se automatiza ni se modifica. El taller abre
  el Blender portátil de MoldBoxer con el máster ya importado en milímetros, y el resto lo haces tú.
"""
from __future__ import annotations

import base64
import json
import os
import re
import struct
import subprocess
import sys
import threading
import unicodedata
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
FICHAS = ROOT.parent / "fichas"
DATA = FICHAS / "taller_moldes.json"
WORK = FICHAS / "taller"
BLENDER = Path(os.environ.get("BOBMOULDS_BLENDER", str(Path.home() / "Downloads" / "MoldboxerBlender" / "Moldboxer Blender" / "blender.exe")))
BLENDER_SCRIPT = ROOT / "taller_blender.py"
TRIPO_URL = "https://www.tripo3d.ai/app"
LOCK = threading.Lock()
MAX_UPLOAD = 80_000_000
PREVIEW_TRIANGLES = 40_000
ESTADOS = ("idea", "modelo", "revisado", "moldboxer", "impreso", "silicona", "validado")
ESTADO_TEXTO = {"idea": "Idea", "modelo": "Modelo 3D", "revisado": "Revisado", "moldboxer": "Molde generado",
                "impreso": "Impreso", "silicona": "Silicona colada", "validado": "Validado"}
SLUG = re.compile(r"[a-z0-9][a-z0-9_]{0,59}")
STL_DTYPE = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])


def slug(text: str) -> str:
    text = unicodedata.normalize("NFD", str(text).casefold())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")[:60]


def _load() -> dict:
    try:
        data = json.loads(DATA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data.setdefault("expedientes", {})
    return data


def _save(data: dict) -> None:
    tmp = DATA.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, DATA)


def _mold_dir() -> Path:
    import obrador
    return obrador.MOLD_DIR


# ------------------------------------------------------------------ lectura de mallas
def read_stl(raw: bytes) -> np.ndarray:
    if len(raw) >= 84:
        count = struct.unpack_from("<I", raw, 80)[0]
        if len(raw) == 84 + 50 * count:
            return np.frombuffer(raw, STL_DTYPE, count, 84)["v"].astype(np.float64)
    pts = re.findall(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", raw)
    if not pts or len(pts) % 3:
        raise ValueError("El STL no se puede leer.")
    return np.array(pts, dtype=np.float64).reshape(-1, 3, 3)


def read_obj(raw: bytes) -> np.ndarray:
    verts, faces = [], []
    for line in raw.decode("utf-8", "ignore").splitlines():
        if line.startswith("v "):
            verts.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("f "):
            idx = [int(p.split("/")[0]) for p in line.split()[1:]]
            idx = [i - 1 if i > 0 else len(verts) + i for i in idx]
            for k in range(1, len(idx) - 1):  # abanico: polígonos a triángulos
                faces.append((idx[0], idx[k], idx[k + 1]))
    if not verts or not faces:
        raise ValueError("El OBJ no tiene caras.")
    return np.asarray(verts, dtype=np.float64)[np.asarray(faces)]


_GLTF_TYPES = {5120: "<i1", 5121: "<u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
_GLTF_SIZE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _node_matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        return np.asarray(node["matrix"], dtype=np.float64).reshape(4, 4).T
    t = np.eye(4)
    t[:3, 3] = node.get("translation", [0, 0, 0])
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    r = np.eye(4)
    r[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                 [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                 [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    s = np.diag(list(node.get("scale", [1, 1, 1])) + [1])
    return t @ r @ s


def read_glb(raw: bytes) -> np.ndarray:
    if raw[:4] != b"glTF":
        raise ValueError("No es un GLB.")
    offset, gltf, binary = 12, None, b""
    while offset < len(raw):
        length, kind = struct.unpack_from("<II", raw, offset)
        chunk = raw[offset + 8: offset + 8 + length]
        if kind == 0x4E4F534A:
            gltf = json.loads(chunk)
        elif kind == 0x004E4942:
            binary = chunk
        offset += 8 + length
    if not gltf:
        raise ValueError("GLB sin cabecera JSON.")
    if "KHR_draco_mesh_compression" in (gltf.get("extensionsUsed") or []):
        raise ValueError("Este GLB está comprimido con Draco: descárgalo de Tripo en STL u OBJ.")

    def accessor(i):
        acc = gltf["accessors"][i]
        view = gltf["bufferViews"][acc["bufferView"]]
        dtype = np.dtype(_GLTF_TYPES[acc["componentType"]])
        n = _GLTF_SIZE[acc["type"]]
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = view.get("byteStride") or dtype.itemsize * n
        if stride == dtype.itemsize * n:
            arr = np.frombuffer(binary, dtype, acc["count"] * n, start).reshape(acc["count"], n)
        else:
            arr = np.stack([np.frombuffer(binary, dtype, n, start + k * stride) for k in range(acc["count"])])
        return arr.astype(np.float64 if acc["componentType"] == 5126 else np.int64)

    out = []

    def walk(index, parent):
        node = gltf["nodes"][index]
        matrix = parent @ _node_matrix(node)
        if "mesh" in node:
            for prim in gltf["meshes"][node["mesh"]]["primitives"]:
                if prim.get("mode", 4) != 4:
                    continue
                pos = accessor(prim["attributes"]["POSITION"])
                pos = (np.c_[pos, np.ones(len(pos))] @ matrix.T)[:, :3]
                idx = accessor(prim["indices"]).ravel() if "indices" in prim else np.arange(len(pos))
                out.append(pos[idx.reshape(-1, 3)])
        for child in node.get("children", []):
            walk(child, matrix)

    scene = gltf.get("scenes", [{}])[gltf.get("scene", 0)] if gltf.get("scenes") else {"nodes": list(range(len(gltf.get("nodes", []))))}
    for root in scene.get("nodes", []):
        walk(root, np.eye(4))
    if not out:
        raise ValueError("El GLB no contiene mallas.")
    return np.concatenate(out)


def read_mesh(path: Path) -> np.ndarray:
    raw = path.read_bytes()
    ext = path.suffix.lower()
    tris = read_glb(raw) if ext == ".glb" else read_obj(raw) if ext == ".obj" else read_stl(raw)
    if len(tris) == 0:
        raise ValueError("La malla está vacía.")
    return tris


def write_stl(path: Path, tris: np.ndarray) -> None:
    tris = np.asarray(tris, dtype=np.float64)
    normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = np.divide(normals, lengths, out=np.zeros_like(normals), where=lengths > 0)
    data = np.zeros(len(tris), dtype=STL_DTYPE)
    data["n"], data["v"] = normals, tris
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(b"Bobmoulds taller de moldes".ljust(80, b" "))
        handle.write(struct.pack("<I", len(tris)))
        handle.write(data.tobytes())


# ------------------------------------------------------------------ revisión técnica
def analyse(tris: np.ndarray) -> dict:
    """Medidas y comprobaciones de la malla, en las unidades del archivo (se asumen mm)."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    cross = np.cross(b - a, c - a)
    area_t = np.linalg.norm(cross, axis=1) / 2
    volume = float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6.0
    flat = tris.reshape(-1, 3)
    low, high = flat.min(0), flat.max(0)
    size = high - low
    scale = float(size.max()) or 1.0
    q = np.round((flat - low) / scale * 1e6).astype(np.int64)
    keys = (q[:, 0] * 2_000_003 + q[:, 1]) * 2_000_003 + q[:, 2]
    _, vid = np.unique(keys, return_inverse=True)
    vid = vid.reshape(-1, 3)
    edges = np.sort(np.concatenate([vid[:, [0, 1]], vid[:, [1, 2]], vid[:, [2, 0]]]), axis=1)
    _, counts = np.unique(edges[:, 0] * (len(keys) + 1) + edges[:, 1], return_counts=True)
    open_edges = int((counts == 1).sum())
    nonmanifold = int((counts > 2).sum())
    degenerate = int((area_t < 1e-12).sum())
    normals = np.divide(cross, (area_t * 2)[:, None], out=np.zeros_like(cross), where=area_t[:, None] > 0)
    zmin = low[2]
    base_band = size[2] * 0.01 + 1e-9
    centers = tris.mean(axis=1)
    at_base = (normals[:, 2] < -0.95) & (centers[:, 2] - zmin < base_band)
    base_area = float(area_t[at_base].sum())
    # Caras que miran hacia abajo fuera de la base: retienen la pieza al desmoldar hacia arriba.
    overhang = (normals[:, 2] < -0.3) & ~at_base
    total_area = float(area_t.sum()) or 1.0
    return {
        "triangulos": int(len(tris)),
        "caja": [round(float(x), 2) for x in size],
        "volumen": round(abs(volume), 3),
        "area": round(total_area, 2),
        "cerrada": open_edges == 0 and nonmanifold == 0,
        "bordes_abiertos": open_edges,
        "bordes_no_manifold": nonmanifold,
        "degenerados": degenerate,
        "normales_invertidas": volume < 0,
        "base_mm2": round(base_area, 1),
        "base_pct": round(base_area / max(float(size[0] * size[1]), 1e-9) * 100, 1),
        "retencion_pct": round(float(area_t[overhang].sum()) / total_area * 100, 1),
    }


def checks(info: dict, objetivo: dict | None = None) -> list[dict]:
    """Semáforo técnico. Umbrales prácticos de molde de silicona por colada (orientativos)."""
    out = []

    def add(nivel, texto):
        out.append({"nivel": nivel, "texto": re.sub(r"(\d)\.(\d)", r"\1,\2", texto)})  # decimales con coma
    if info["cerrada"]:
        add("ok", "Malla cerrada y estanca: se puede calcular el volumen y generar la caja.")
    else:
        add("mal", f"Malla abierta: {info['bordes_abiertos']} bordes sueltos y {info['bordes_no_manifold']} bordes no-manifold. "
                   "Repárala en Blender (Malla → Limpiar → Rellenar agujeros) o reexporta desde Tripo antes de MoldBoxer.")
    if info["normales_invertidas"]:
        add("aviso", "Las normales apuntan hacia dentro (volumen negativo). Recalcúlalas en Blender (Mayús+N).")
    if info["triangulos"] > 500_000:
        add("aviso", f"{info['triangulos']:,} triángulos: MoldBoxer irá lento. Diezma a unos 200 000 conservando el detalle.".replace(",", " "))
    if info["base_pct"] < 15:
        add("aviso", f"Base plana pequeña ({info['base_pct']} % de la huella). Para un molde abierto conviene una base plana: "
                     "córtala en Blender o deja que MoldBoxer añada una base de máster.")
    else:
        add("ok", f"Base plana del {info['base_pct']} % de la huella: buena para apoyar el máster.")
    if info["retencion_pct"] > 12:
        add("aviso", f"Retención alta ({info['retencion_pct']} % de la superficie mira hacia abajo): valora un molde de dos partes "
                     "o con piel (direct skin) en MoldBoxer.")
    else:
        add("ok", f"Retención baja ({info['retencion_pct']} %): debería desmoldar bien en un molde de una pieza.")
    small = min(info["caja"]) if info["caja"] else 0
    if objetivo and objetivo.get("escala"):
        add("info", f"Escala aplicada ×{objetivo['escala']:g}.")
    if small and small < 5:
        add("aviso", f"Una de las medidas es de {small:g} mm: revisa la escala (Tripo exporta sin unidades reales).")
    return out


def scale_for(info: dict, objetivo: dict) -> float | None:
    """Factor de escala para llegar al objetivo: alto (Z), lado mayor o volumen en ml."""
    if objetivo.get("volumen_ml") and info["volumen"] > 0:
        return (float(objetivo["volumen_ml"]) * 1000 / info["volumen"]) ** (1 / 3)
    if objetivo.get("alto_mm") and info["caja"][2] > 0:
        return float(objetivo["alto_mm"]) / info["caja"][2]
    if objetivo.get("lado_mm") and max(info["caja"]) > 0:
        return float(objetivo["lado_mm"]) / max(info["caja"])
    return None


def simplify(tris: np.ndarray, target: int = PREVIEW_TRIANGLES) -> np.ndarray:
    sys.path.insert(0, str(ROOT / "vr"))
    try:
        import preparar_moldes
        return preparar_moldes.simplify(tris, target)
    except Exception:
        step = max(1, len(tris) // target)
        return tris[::step]


# ------------------------------------------------------------------ expedientes
def _folder_state(folder: Path) -> str:
    try:
        names = [p.name.lower() for p in folder.iterdir() if p.suffix.lower() == ".stl"]
    except OSError:
        return "idea"
    return "moldboxer" if any("mold_box" in n or "casting_box" in n for n in names) else ("modelo" if names else "idea")


def overview() -> dict:
    data = _load()
    mold_dir = _mold_dir()
    try:
        folders = sorted(p.name for p in mold_dir.iterdir() if p.is_dir())
    except OSError:
        folders = []
    items = {}
    for key, exp in data["expedientes"].items():
        item = dict(exp)
        item["id"] = key
        out_folder = mold_dir / (exp.get("carpeta") or key)
        item["moldboxer_listo"] = out_folder.is_dir() and _folder_state(out_folder) == "moldboxer"
        if item["moldboxer_listo"] and ESTADOS.index(item.get("estado", "idea")) < ESTADOS.index("moldboxer"):
            item["estado"] = "moldboxer"
        item["piezas_moldboxer"] = sorted(p.name for p in out_folder.glob("*.stl")) if out_folder.is_dir() else []
        items[key] = item
    linked = {exp.get("carpeta") or key for key, exp in data["expedientes"].items()}
    for name in folders:
        if name in linked:
            continue
        key = "mbx_" + (slug(name) or "molde")
        items[key] = {"id": key, "nombre": name, "carpeta": name, "estado": _folder_state(mold_dir / name),
                      "importado": True, "piezas_moldboxer": sorted(p.name for p in (mold_dir / name).glob("*.stl"))}
    return {"expedientes": items, "estados": ESTADO_TEXTO, "carpeta_moldboxer": str(mold_dir),
            "blender": {"ruta": str(BLENDER), "disponible": BLENDER.is_file() and os.name == "nt"}, "tripo": TRIPO_URL}


def _num(value, low, high):
    if value in (None, ""):
        return None
    value = float(str(value).replace(",", "."))
    if not low <= value <= high:
        raise ValueError("Valor fuera de rango.")
    return value


def save(request: dict) -> dict:
    if not isinstance(request, dict):
        raise ValueError("Solicitud no válida.")
    with LOCK:
        data = _load()
        if request.get("borrar"):
            key = str(request["borrar"])
            data["expedientes"].pop(key, None)
            _save(data)
            return {"ok": True}
        name = re.sub(r"\s+", " ", str(request.get("nombre") or "")).strip()[:80]
        key = str(request.get("id") or "")
        if key.startswith("mbx_") or not key:
            if not name:
                raise ValueError("Ponle un nombre al molde.")
            key = slug(name) or "molde"
            base, n = key, 2
            while key in data["expedientes"] and not request.get("id"):
                key, n = f"{base}_{n}", n + 1
        if not SLUG.fullmatch(key):
            raise ValueError("Identificador no válido.")
        exp = data["expedientes"].setdefault(key, {"creado": datetime.now().strftime("%Y-%m-%d"), "estado": "idea"})
        if name:
            exp["nombre"] = name
        if "carpeta" in request:
            folder = str(request["carpeta"] or "").strip()
            if folder and (("/" in folder) or ("\\" in folder) or folder.startswith(".")):
                raise ValueError("Carpeta no válida.")
            exp["carpeta"] = folder or key
        exp.setdefault("carpeta", key)
        for field, limit in (("ficha", 40), ("notas", 4000), ("idea", 2000), ("prompt_tripo", 1000), ("tipo_molde", 60),
                             ("impresion", 2000), ("silicona", 2000), ("validacion", 2000)):
            if field in request:
                exp[field] = str(request[field] or "")[:limit]
        if "objetivo" in request:
            obj = request["objetivo"] or {}
            exp["objetivo"] = {k: v for k, v in {"alto_mm": _num(obj.get("alto_mm"), 1, 1000), "lado_mm": _num(obj.get("lado_mm"), 1, 1000),
                                                "volumen_ml": _num(obj.get("volumen_ml"), 1, 20000),
                                                "cavidades": _num(obj.get("cavidades"), 1, 200)}.items() if v is not None}
        if "estado" in request:
            if request["estado"] not in ESTADOS:
                raise ValueError("Estado no válido.")
            exp["estado"] = request["estado"]
        exp["actualizado"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        _save(data)
    return {"ok": True, "id": key}


def _exp(key: str) -> dict:
    data = _load()
    if key not in data["expedientes"]:
        raise ValueError("Ese molde no existe. Guárdalo primero.")
    return data["expedientes"][key]


def upload(request: dict) -> dict:
    key = str(request.get("id") or "")
    _exp(key)
    name = Path(str(request.get("nombre_archivo") or "modelo.stl")).name
    ext = Path(name).suffix.lower()
    if ext not in (".stl", ".obj", ".glb"):
        raise ValueError("Sube el modelo en STL, OBJ o GLB.")
    raw = base64.b64decode(str(request.get("datos") or "").split(",", 1)[-1], validate=True)
    if not raw or len(raw) > MAX_UPLOAD:
        raise ValueError("Archivo vacío o de más de 80 MB.")
    folder = WORK / key
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("fuente.*"):
        old.unlink(missing_ok=True)
    target = folder / ("fuente" + ext)
    target.write_bytes(raw)
    with LOCK:
        data = _load()
        for field in ("z_arriba", "escala", "revision"):
            data["expedientes"][key].pop(field, None)
        _save(data)
    try:
        info = review(key, path=target)
    except ValueError:
        target.unlink(missing_ok=True)
        raise
    with LOCK:
        data = _load()
        exp = data["expedientes"][key]
        exp["fuente"] = {"archivo": name, "formato": ext[1:], "bytes": len(raw), "fecha": datetime.now().strftime("%Y-%m-%d %H:%M")}
        if ESTADOS.index(exp.get("estado", "idea")) < ESTADOS.index("modelo"):
            exp["estado"] = "modelo"
        _save(data)
    return info


def _source(key: str) -> Path:
    for ext in (".stl", ".obj", ".glb"):
        path = WORK / key / ("fuente" + ext)
        if path.is_file():
            return path
    raise ValueError("Todavía no hay modelo 3D: sube el archivo de Tripo.")


def review(key: str, escala: float | None = None, path: Path | None = None, z_arriba: str | None = None) -> dict:
    """Analiza el modelo, aplica escala/orientación, guarda vista previa y el máster para MoldBoxer."""
    exp = _exp(key)
    source = path or _source(key)
    tris = read_mesh(source)
    axis = z_arriba or exp.get("z_arriba") or ("y" if source.suffix.lower() == ".glb" else "z")
    if axis == "y":  # Tripo/glTF usan Y hacia arriba; MoldBoxer y la impresora, Z
        tris = tris[:, :, [0, 2, 1]] * np.array([1, -1, 1])
    raw_info = analyse(tris)
    objetivo = exp.get("objetivo") or {}
    factor = escala if escala else (scale_for(raw_info, objetivo) or exp.get("escala") or 1.0)
    tris = tris * float(factor)
    flat = tris.reshape(-1, 3)
    low, high = flat.min(0), flat.max(0)
    tris = tris - np.array([(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]])  # centrado y apoyado en Z=0
    info = analyse(tris)
    info["escala"] = round(float(factor), 6)
    info["volumen_ml"] = round(info["volumen"] / 1000, 1)
    info["caja_original"] = raw_info["caja"]
    info["z_arriba"] = axis
    info["avisos"] = checks(info, {"escala": round(float(factor), 4)})
    folder = WORK / key
    write_stl(folder / f"master_{key}_{int(round(info['volumen_ml']))}ml.stl", tris)
    for old in folder.glob("master_*ml.stl"):
        if old.name != f"master_{key}_{int(round(info['volumen_ml']))}ml.stl":
            old.unlink(missing_ok=True)
    write_stl(folder / "vista.stl", simplify(tris))
    with LOCK:
        data = _load()
        e = data["expedientes"][key]
        e["revision"], e["escala"], e["z_arriba"] = info, info["escala"], axis
        if ESTADOS.index(e.get("estado", "idea")) < ESTADOS.index("revisado") and info["cerrada"]:
            e["estado"] = "revisado"
        _save(data)
    return info


def master_path(key: str) -> Path | None:
    found = sorted((WORK / key).glob("master_*ml.stl")) if SLUG.fullmatch(key or "") else []
    return found[0] if found else None


def preview_path(key: str) -> Path | None:
    if not SLUG.fullmatch(key or ""):
        return None
    path = WORK / key / "vista.stl"
    if path.is_file():
        return path
    import obrador  # moldes importados de MoldBoxer: la pieza original
    if key.startswith("mbx_"):
        for folder in (p for p in obrador.MOLD_DIR.iterdir() if p.is_dir()):
            if "mbx_" + slug(folder.name) == key:
                masters = sorted(folder.glob("original_master_*.stl")) or sorted(folder.glob("patron_*.stl"))
                if masters:
                    cache = WORK / key / "vista.stl"
                    write_stl(cache, simplify(read_mesh(masters[0])))
                    return cache
    return None


def open_moldboxer(key: str, popen=subprocess.Popen, system: str = os.name) -> dict:
    exp = _exp(key)
    master = master_path(key)
    if master is None:
        raise ValueError("Primero revisa el modelo para generar el máster en milímetros.")
    if system != "nt" or not BLENDER.is_file():
        raise ValueError(f"No encuentro el Blender de MoldBoxer en {BLENDER}. Ábrelo a mano e importa {master}.")
    out_dir = _mold_dir() / (exp.get("carpeta") or key)
    out_dir.mkdir(parents=True, exist_ok=True)
    popen([str(BLENDER), "--python", str(BLENDER_SCRIPT), "--", str(master), str(out_dir)],
          cwd=str(BLENDER.parent), creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    with LOCK:
        data = _load()
        data["expedientes"][key]["moldboxer_abierto"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        _save(data)
    return {"ok": True, "master": str(master), "exportar_en": str(out_dir)}
