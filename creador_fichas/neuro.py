"""Datos para el simulador VR de neurogastronomía (vr/neuro.js).

Reúne la enciclopedia de sabores que ya tiene el proyecto, sin inventar nada:
- FlavorDB2 (fichas/flavordb2.json): ingredientes con sus moléculas de aroma y su perfil.
- Base propia de maridaje (fichas/maridaje.json): familias de aroma, gustos, clásicos y contrastes.

El cálculo de «¿combinan?» se hace en el navegador (vr/neuro_core.js) con exactamente las mismas
reglas que fichas/flavordb.py; test_neuro.py comprueba que ambos dan el mismo resultado.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import unicodedata
from pathlib import Path

FICHAS = Path(__file__).resolve().parent.parent / "fichas"

# Ingredientes de la base propia que FlavorDB2 no tiene (se comparan solo con la base propia).
# Categorías de FlavorDB2 → grupo de la despensa
GRUPOS = (
    ("pasteleria", "Pastelería"), ("fruta", "Fruta"), ("hierbas", "Hierbas y flores"), ("especias", "Especias"),
    ("secos", "Frutos secos y semillas"), ("lacteos", "Lácteos y cacao"), ("cereal", "Cereal y pan"),
    ("verdura", "Verdura"), ("bebidas", "Bebidas"), ("mar_carne", "Pescado y carne"), ("otros", "Otros"),
)
CATEGORIA_A_GRUPO = {
    "Fruit": "fruta", "Berry": "fruta", "Fruit Citrus": "fruta", "Fruit-Berry": "fruta", "Fruit Essence": "fruta",
    "Herb": "hierbas", "Flower": "hierbas", "Spice": "especias", "Nut": "secos", "Seed": "secos", "Legume": "secos",
    "Dairy": "lacteos", "Cereal": "cereal", "Bakery": "cereal", "Maize": "cereal",
    "Vegetable": "verdura", "Vegetable Tuber": "verdura", "Vegetable Root": "verdura", "Vegetable Fruit": "verdura",
    "Vegetable Stem": "verdura", "Cabbage": "verdura", "Gourd": "verdura", "Plant": "verdura", "Plant Derivative": "verdura",
    "Beverage": "bebidas", "Beverage Alcoholic": "bebidas", "Beverage Caffeinated": "bebidas",
    "Fish": "mar_carne", "Seafood": "mar_carne", "Meat": "mar_carne",
}
ACENTOS = {
    "pina": "Piña", "melocoton": "Melocotón", "platano": "Plátano", "limon": "Limón", "arandano": "Arándano", "sandia": "Sandía",
    "jazmin": "Jazmín", "anis": "Anís", "anis estrellado": "Anís estrellado", "azafran": "Azafrán", "estragon": "Estragón",
    "cafe": "Café", "te": "Té", "te verde": "Té verde", "te negro": "Té negro", "matcha": "Matcha", "castana": "Castaña",
    "sesamo": "Sésamo", "maracuya": "Maracuyá", "fruta de la pasion": "Fruta de la pasión", "melon": "Melón", "azucar moreno": "Azúcar moreno",
    "azahar": "Azahar", "aceite de oliva": "Aceite de oliva", "nuez moscada": "Nuez moscada", "pimienta rosa": "Pimienta rosa",
    "naranja sanguina": "Naranja sanguina", "chocolate con leche": "Chocolate con leche", "chocolate blanco": "Chocolate blanco",
    "chocolate negro": "Chocolate negro", "jarabe de arce": "Jarabe de arce", "queso crema": "Queso crema", "queso azul": "Queso azul",
    "haba tonka": "Haba tonka", "cacahuete": "Cacahuete", "hierbabuena": "Hierbabuena", "ciruela": "Ciruela", "nata": "Nata",
}
FUERA_DE_PASTELERIA = {"caviar", "salmon"}  # están en FlavorDB2 y en la tabla de nombres, pero van a «Pescado y carne»
_LOCK = threading.Lock()
_CACHE: dict = {"stamp": None, "data": None}


def _modules():
    sys.path.insert(0, str(FICHAS)) if str(FICHAS) not in sys.path else None
    import flavordb
    import maridaje
    return flavordb, maridaje


def _nombres_es() -> dict:
    """Nombres en español para las entidades de FlavorDB2 (fichas/flavordb2_es.json)."""
    try:
        return json.loads((FICHAS / "flavordb2_es.json").read_text(encoding="utf-8")).get("nombres", {})
    except (OSError, ValueError):
        return {}


def _orden(nombre: str) -> str:
    """Orden alfabético español: sin tildes y con la ñ tras la n."""
    s = nombre.casefold().replace("ñ", "n~")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _spanish(key: str) -> str:
    return ACENTOS.get(key) or key.capitalize()


def build() -> dict:
    flavordb, maridaje = _modules()
    cache = flavordb.load_cache()
    if not cache:
        raise OSError("Falta la copia de FlavorDB2 (fichas/flavordb2.json).")
    kb = maridaje.kb()
    entities, molecules_all = cache["entidades"], cache["moleculas"]

    items: list[dict] = []
    by_entity: dict[str, dict] = {}
    # 1) Los ingredientes de pastelería: los que el proyecto ya sabe nombrar en español.
    spanish_names: dict[str, str] = {}
    keys_by_entity: dict[str, list[str]] = {}
    for key in flavordb.ES_EN:
        if key in FUERA_DE_PASTELERIA:
            continue
        found = flavordb.resolve(key)
        if found.get("encontrado") and not found.get("aproximado"):
            keys_by_entity.setdefault(found["id"], []).append(key)
    for ident, keys in keys_by_entity.items():  # si hay varios nombres, gana el que la base propia reconoce
        best = next((k for k in keys if maridaje.detect(_spanish(k))), keys[0])
        spanish_names[ident] = _spanish(best)
    for ident, name in spanish_names.items():
        item = {"n": name, "en": entities[ident]["nombre"], "c": "pasteleria", "fid": ident}
        items.append(item)
        by_entity[ident] = item
    # 2) El resto de FlavorDB2, con su nombre en español (el inglés de la fuente queda en "en").
    es = _nombres_es()
    usados = {i["n"].casefold() for i in items}
    locales = {l["nombre"].split(" y ")[0].casefold() for l in kb["ingredientes"]}
    originales = {e["nombre"].casefold() for e in entities.values() if e["moleculas"]}   # p. ej. «Nance» ya es un nombre de la fuente
    for ident, entity in entities.items():
        if ident in by_entity or not entity["moleculas"]:
            continue
        nombre = es.get(entity["nombre"], entity["nombre"])
        if (nombre.casefold() in usados or nombre.casefold() in originales) and nombre != entity["nombre"]:
            nombre = f"{nombre} ({entity['nombre']})"   # dos entidades con el mismo nombre en español
        usados.add(nombre.casefold())
        # "_det": la detección en la base propia usa el nombre original, como antes, salvo que el nombre en
        # español sea exactamente un ingrediente de la base propia (p. ej. «Lavanda» = Lavendar): entonces se unen
        det = nombre if nombre.casefold() in locales else entity["nombre"]
        item = {"n": nombre, "en": entity["nombre"], "c": CATEGORIA_A_GRUPO.get(entity["categoria"], "otros"), "fid": ident, "_det": det}
        items.append(item)
        by_entity[ident] = item
    # 3) Los de la base propia que FlavorDB2 no tiene (lavanda, haba tonka, caramelo…).
    # Solo cuenta como «ya está» si lo cubre un ingrediente de pastelería o uno con el mismo nombre: así «Caramelo»
    # sigue existiendo aunque Toffee o Dulce de leche también se asocien a él en la base propia.
    have = {maridaje.detect(i.get("_det", i["n"]))[0] for i in items
            if maridaje.detect(i.get("_det", i["n"])) and (i["c"] == "pasteleria" or i.get("_det", "").casefold() in locales)}
    nombres = {i["n"].casefold() for i in items}
    for local in kb["ingredientes"]:
        if local["id"] in have or not local["familias"] or local["nombre"].split(" y ")[0].casefold() in nombres:
            continue
        found = flavordb.resolve(local["nombre"].split(" y ")[0])
        if found.get("encontrado") and not found.get("aproximado") and found["id"] in by_entity:
            continue
        items.append({"n": local["nombre"].split(" y ")[0], "en": "", "c": "pasteleria", "fid": None, "solo_base": True})

    mol_index: dict[str, int] = {}
    mol_list: list[dict] = []
    for item in items:
        local = maridaje.detect(item.pop("_det", item["n"]))
        local_id = local[0] if local else None
        if local_id and not kb["by_id"][local_id]["familias"]:
            local_id = None
        item["l"] = local_id
        if item.get("fid"):
            ids = []
            for key in entities[item["fid"]]["moleculas"]:
                if key not in mol_index:
                    mol_index[key] = len(mol_list)
                    data = molecules_all.get(key, {})
                    mol_list.append({"n": data.get("nombre", key), "w": flavordb.describe(data.get("perfil", []), 4), "p": len(data.get("perfil", []))})
                ids.append(mol_index[key])
            item["m"] = sorted(ids)
        else:
            item["m"] = []
        if local_id:
            info = kb["by_id"][local_id]
            item["g"], item["f"], item["k"] = info["gustos"], info["familias"], info["compuestos"]
        else:
            item["g"], item["f"], item["k"] = [], [], []
        item.pop("fid", None)

    order = {g: n for n, (g, _) in enumerate(GRUPOS)}
    items.sort(key=lambda i: (order[i["c"]], _orden(i["n"])))
    for number, item in enumerate(items):
        item["i"] = number
    return {
        "version": 1,
        "grupos": [{"id": g, "nombre": n} for g, n in GRUPOS],
        "familias": [{"id": f["id"], "nombre": f["nombre"], "color": f["color"]} for f in kb["familias"]],
        "ingredientes": items, "moleculas": mol_list,
        "clasicos": [[c["a"], c["b"], c["principio"], c["texto"]] for c in kb["clasicos"]],
        "contrastes": [[c["si"], c["busca"], c["texto"]] for c in kb["contrastes"]],
        "fuente": flavordb.SITE, "actualizado": cache.get("actualizado"),
        "nota": "Hipótesis del food pairing (Ahn y otros, 2011): compartir moléculas de aroma ayuda a descubrir parejas, pero no garantiza que gusten. Los gustos y los compuestos de la base propia son orientativos. Cata siempre en pequeño.",
    }


def data() -> dict:
    """Datos del simulador; se recalculan solo si cambia alguna de las dos bases."""
    flavordb, maridaje = _modules()
    es = FICHAS / "flavordb2_es.json"   # si se corrige un nombre en español, se recalcula
    stamp = (flavordb.CACHE.stat().st_mtime_ns, maridaje.KB_PATH.stat().st_mtime_ns, es.stat().st_mtime_ns if es.exists() else 0, flavordb.FOODB.stat().st_mtime_ns if flavordb.FOODB.exists() else 0)
    with _LOCK:
        if _CACHE["stamp"] != stamp:
            _CACHE.update({"stamp": stamp, "data": build()})
        return _CACHE["data"]
