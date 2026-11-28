"""Añade fichas de ensayo al catálogo de recetas existente, sin publicarlas."""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import io
import json
import os
import re
import threading
from pathlib import Path

from servidor_codex import decode_image

FICHAS = Path(__file__).resolve().parent.parent / "fichas"
RECETAS = FICHAS / "recetas.json"
IMAGES = FICHAS / "imagenes"
OUTPUTS = [FICHAS / name for name in (
    "FICHAS_PRODUCCION.html", "FICHAS_PRODUCCION_MOVIL.html", "FICHAS_PRODUCCION_MOVIL.zip")]
LOCK = threading.Lock()


def _text(value: object, limit: int = 5000) -> str:
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError("Campo de texto no válido o demasiado largo.")
    return value.strip()


def prepare(raw: object, data: dict) -> tuple[dict, list[tuple[Path, bytes]], str]:
    if not isinstance(raw, dict) or raw.get("schema") != "bobmoulds-ficha-v1":
        raise ValueError("Formato de ficha incompatible.")
    name = _text(raw.get("name"), 150)
    if not name or not _text(raw.get("assembly")) or not _text(raw.get("allergens")):
        raise ValueError("Completa nombre, montaje y alérgenos antes de añadir al catálogo.")
    units = raw.get("units")
    if not isinstance(units, int) or isinstance(units, bool) or not 1 <= units <= 100:
        raise ValueError("El lote debe tener entre 1 y 100 unidades.")
    volume = raw.get("volume", 0)
    if not isinstance(volume, (int, float)) or isinstance(volume, bool) or not 0 <= volume < 100_000:
        raise ValueError("El volumen por unidad no es válido.")
    images = raw.get("images")
    components = raw.get("components")
    if not isinstance(images, list) or not 1 <= len(images) <= 6:
        raise ValueError("La ficha necesita entre 1 y 6 imágenes.")
    if not isinstance(components, list) or not 1 <= len(components) <= 30:
        raise ValueError("La ficha necesita entre 1 y 30 capas.")

    image_files = []
    image_refs = []
    for im in images:
        if not isinstance(im, dict):
            raise ValueError("Imagen no válida.")
        binary, suffix = decode_image(im.get("data", ""))
        path = IMAGES / (hashlib.sha256(binary).hexdigest() + "." + suffix)
        image_files.append((path, binary))
        image_refs.append({"ruta": "imagenes/" + path.name,
                           "descripcion": _text(im.get("caption") or im.get("name") or "Imagen", 250),
                           "tipo": "Foto declarada del lote" if im.get("kind") == "real" else "Referencia visual"})

    layers, formulas = [], []
    for c in components:
        if not isinstance(c, dict):
            raise ValueError("Capa no válida.")
        label = _text(c.get("name"), 150)
        weight = c.get("g")
        ingredients = c.get("ingredients")
        if not label or not isinstance(weight, (int, float)) or isinstance(weight, bool) or not 0 < weight < 2000:
            raise ValueError("Nombre o gramos por pieza inválidos en una capa.")
        if not isinstance(ingredients, list) or not 1 <= len(ingredients) <= 60:
            raise ValueError("Fórmula incompleta.")
        rows = []
        for ing in ingredients:
            if not isinstance(ing, dict):
                raise ValueError("Ingrediente no válido.")
            ing_name, grams = _text(ing.get("name"), 150), ing.get("g")
            if not ing_name or not isinstance(grams, (int, float)) or isinstance(grams, bool) or not 0 < grams < 100_000:
                raise ValueError("Ingrediente sin nombre o gramos válidos.")
            rows.append([ing_name, grams])
        if sum(g for _, g in rows) < weight * units:
            raise ValueError("La fórmula no cubre la aplicación declarada para el lote.")
        color = c.get("color")
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            raise ValueError("Color de capa no válido.")
        process = _text(c.get("process"))
        if not process:
            raise ValueError("Falta el proceso de una capa.")
        layers.append({"nombre": label, "g": weight, "color": color})
        formulas.append({"nombre": label, "uso_g": weight * units,
                         "ingredientes": rows, "proceso": process})

    # La huella del contenido permite reintentar sin crear fichas duplicadas.
    identity = hashlib.sha256(json.dumps({k: v for k, v in raw.items() if k != "id"}, ensure_ascii=False, sort_keys=True,
                                           separators=(",", ":")).encode("utf-8")).hexdigest()
    chosen = _text(raw.get("id", ""), 40)
    if not chosen:
        known = {r["id"] for r in data["recetas"]}
        sequence = 7
        while f"P20-{sequence:02d}" in known:
            sequence += 1
        chosen = f"P20-{sequence:02d}"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{1,39}", chosen):
        raise ValueError("El código sólo admite letras, números, guion y guion bajo.")
    entry = {"id": chosen, "nombre": name, "subtitulo": " · ".join(l["nombre"] for l in layers)[:400],
             "color": layers[0]["color"], "gramos_por_unidad": sum(l["g"] for l in layers),
             "rendimiento_unidades": units, "perfil": _text(raw.get("flavor", "")),
             "alergenos": _text(raw.get("allergens")),
             "acabado": _text(raw.get("finish", "")) or ("Por validar en obrador. Molde declarado: " + _text(raw.get("mold", ""), 150)),
             "volumen_ml": round(float(volume), 2),
             "capas": layers, "componentes": formulas, "montaje": _text(raw["assembly"]),
             "control": _text(raw.get("checks", "")), "imagenes": image_refs,
             "estado": "ENSAYO_NO_LIBERADO", "origen_hash": identity,
             "editor": {"schema": "bobmoulds-ficha-v1", "mold": _text(raw.get("mold", ""), 150),
                        "volume": round(float(volume), 2), "finish": _text(raw.get("finish", "")),
                        "storage": _text(raw.get("storage", "")), "notes": _text(raw.get("notes", "")),
                        "component_flavors": [_text(c.get("flavor", ""), 250) for c in components]}}
    return entry, image_files, identity


def _write(data: dict, image_files: list[tuple[Path, bytes]], original: bytes) -> None:
        spec = importlib.util.spec_from_file_location("pasteleria_build", FICHAS / "build.py")
        assert spec and spec.loader
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        builder.DATA = data
        builder.check()
        previous = {path: path.read_bytes() if path.exists() else None for path in OUTPUTS}
        created = []
        temporary = RECETAS.with_suffix(".json.tmp")
        try:
            IMAGES.mkdir(exist_ok=True)
            for path, binary in image_files:
                if path.exists():
                    if path.read_bytes() != binary:
                        raise ValueError("Conflicto en el hash de una imagen del catálogo.")
                else:
                    with path.open("xb") as image:
                        image.write(binary)
                    created.append(path)
            temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(temporary, RECETAS)
            builder.main()
        except Exception:
            RECETAS.write_bytes(original)
            for path, content in previous.items():
                if content is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(content)
            for path in created:
                path.unlink(missing_ok=True)
            raise
        finally:
            temporary.unlink(missing_ok=True)


def add(raw: object) -> dict:
    with LOCK:
        original = RECETAS.read_bytes()
        data = json.loads(original)
        entry, image_files, identity = prepare(raw, data)
        for existing in data["recetas"]:
            if existing.get("origen_hash") == identity:
                return {"id": existing["id"], "added": False, "status": "ENSAYO_NO_LIBERADO"}
            if existing["id"].casefold() == entry["id"].casefold():
                raise ValueError("El código ya existe en el catálogo. Elige otro código.")
        data["recetas"].append(entry)
        _write(data, image_files, original)
        return {"id": entry["id"], "added": True, "updated": False,
                "status": "ENSAYO_NO_LIBERADO"}


def editable(recipe: dict) -> bool:
    return bool(recipe.get("id")) and bool(recipe.get("capas")) and bool(recipe.get("componentes"))


def load(recipe_id: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{1,39}", recipe_id):
        raise ValueError("Código de ficha no válido.")
    data = json.loads(RECETAS.read_text(encoding="utf-8"))
    recipe = next((r for r in data["recetas"] if r["id"] == recipe_id), None)
    if recipe is None:
        raise ValueError("La ficha no existe.")
    if not editable(recipe):
        raise ValueError("La ficha no tiene una estructura editable.")
    images = []
    if recipe.get("imagenes"):
        for ref in recipe["imagenes"]:
            relative = str(ref.get("ruta", ""))
            if not re.fullmatch(r"imagenes/[a-f0-9]{64}\.(jpg|png|webp)", relative):
                raise ValueError("La ficha contiene una referencia de imagen no válida.")
            path = FICHAS / relative
            binary = path.read_bytes()
            suffix = path.suffix.lstrip(".")
            mime = "jpeg" if suffix == "jpg" else suffix
            images.append({"name": path.name, "data": f"data:image/{mime};base64," + base64.b64encode(binary).decode("ascii"),
                           "caption": str(ref.get("descripcion", "")),
                           "kind": "real" if ref.get("tipo") == "Foto declarada del lote" else "referencia"})
    elif recipe.get("foto"):
        from PIL import Image
        coordinates = recipe["foto"]
        if (not isinstance(coordinates, list) or len(coordinates) != 4 or
                not all(isinstance(v, int) and v >= 0 for v in coordinates)):
            raise ValueError("El recorte conceptual de la ficha no es válido.")
        x, y, width, height = coordinates
        with Image.open(FICHAS / "cartel_referencia.jpeg") as source:
            cropped = source.crop((x, y, x + width, y + height))
            output = io.BytesIO()
            cropped.save(output, format="PNG", optimize=True)
        images.append({"name": recipe["id"] + "-referencia.png",
                       "data": "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii"),
                       "caption": "Recorte conceptual de " + recipe["nombre"], "kind": "referencia"})
    if not images:
        raise ValueError("La ficha no contiene una imagen editable.")
    editor = recipe.get("editor") or {}
    flavors = editor.get("component_flavors") or []
    components = []
    layers_by_name = {layer["nombre"]: layer for layer in recipe["capas"]}
    for index, formula in enumerate(recipe["componentes"]):
        layer = layers_by_name.get(formula["nombre"])
        if layer is None:
            raise ValueError("Una fórmula no tiene su capa correspondiente.")
        components.append({"name": formula["nombre"], "g": layer["g"],
                           "flavor": flavors[index] if index < len(flavors) else "",
                           "color": layer["color"], "process": formula["proceso"],
                           "ingredients": [{"name": name, "g": grams} for name, grams in formula["ingredientes"]]})
    return {"schema": "bobmoulds-ficha-v1", "id": recipe["id"], "name": recipe["nombre"],
            "units": recipe.get("rendimiento_unidades", data["rendimiento_unidades"]),
            "mold": editor.get("mold", ""), "volume": editor.get("volume", recipe.get("volumen_ml", 0)),
            "flavor": recipe.get("perfil", ""), "finish": editor.get("finish", recipe.get("acabado", "")),
            "assembly": recipe.get("montaje", ""), "checks": recipe.get("control", ""),
            "allergens": recipe.get("alergenos", ""), "storage": editor.get("storage", ""),
            "notes": editor.get("notes", ""), "images": images, "components": components}


def update(recipe_id: str, raw: object) -> dict:
    if not isinstance(raw, dict) or raw.get("id") != recipe_id:
        raise ValueError("No se puede cambiar el código durante la edición.")
    with LOCK:
        original = RECETAS.read_bytes()
        data = json.loads(original)
        position = next((i for i, r in enumerate(data["recetas"]) if r["id"] == recipe_id), None)
        if position is None:
            raise ValueError("La ficha no existe.")
        if not editable(data["recetas"][position]):
            raise ValueError("La ficha no tiene una estructura editable.")
        entry, image_files, _ = prepare(raw, data)
        if entry["id"] != recipe_id:
            raise ValueError("No se puede cambiar el código durante la edición.")
        data["recetas"][position] = entry
        _write(data, image_files, original)
        return {"id": recipe_id, "added": False, "updated": True,
                "status": "ENSAYO_NO_LIBERADO"}
