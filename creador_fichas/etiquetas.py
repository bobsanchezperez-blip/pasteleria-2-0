"""Etiquetado de las fichas: ingredientes, alérgenos, información nutricional, lote y fechas.

Usa las mismas materias primas que el escandallo (escandallo.match) y añade a cada una los datos de
etiqueta: denominación legal, composición, los 14 alérgenos del Reglamento (UE) 1169/2011, trazas y
valores nutricionales por 100 g. Los valores de partida son orientativos: se corrigen con la ficha
técnica de cada proveedor y quedan guardados en fichas/etiquetas.json.
"""
from __future__ import annotations

import re
import threading
from datetime import date, timedelta

import escandallo as e

DATA = e.FICHAS / "etiquetas.json"
REFS = e.FICHAS / "referencias_mercado.json"
LOCK = threading.Lock()

ALERGENOS = {
    "gluten": "Cereales con gluten", "crustaceos": "Crustáceos", "huevo": "Huevo", "pescado": "Pescado",
    "cacahuete": "Cacahuete", "soja": "Soja", "leche": "Leche", "frutos_cascara": "Frutos de cáscara",
    "apio": "Apio", "mostaza": "Mostaza", "sesamo": "Sésamo", "sulfitos": "Sulfitos",
    "altramuces": "Altramuces", "moluscos": "Moluscos",
}
# Palabras que delatan cada alérgeno en un texto (sin acentos, minúsculas).
ALERGENO_PALABRAS = {
    "gluten": r"gluten|trigo|cebada|centeno|avena|espelta|kamut|feuilletine|barquillo|galleta",
    "crustaceos": r"crustace|gamba|langost|cangrejo",
    "huevo": r"huevo|yema|clara|albumina",
    "pescado": r"pescado",
    "cacahuete": r"cacahuete|mani\b",
    "soja": r"\bsoja\b|lecitina de soja",
    "leche": r"leche(?! de coco)|nata|mantequilla|lact|yogur|queso|suero",
    "frutos_cascara": r"almendra|avellana|pistacho|nuez|nueces|anacardo|pecana|macadamia|frutos de cascara|praline",
    "apio": r"\bapio\b",
    "mostaza": r"mostaza",
    "sesamo": r"sesamo",
    "sulfitos": r"sulfito|anhidrido sulfuroso|metabisulfito",
    "altramuces": r"altramu",
    "moluscos": r"molusco|mejillon|calamar|pulpo",
}
# Palabras que se resaltan en la lista de ingredientes (con acentos, tal como se escriben).
RESALTAR = re.compile(r"\b(trigo|gluten|cebada|centeno|avena|espelta|kamut|huevos?|leche(?! de coco)|lactosa|"
                      r"mantequilla|nata|suero de leche|soja|almendras?|avellanas?|pistachos?|nuez|nueces|anacardos?|pecanas?|"
                      r"macadamias?|cacahuetes?|sésamo|apio|mostaza|sulfitos|altramuces|pescado|crustáceos|moluscos)\b", re.I)
NUTRIENTES = ("kcal", "grasas", "saturadas", "hidratos", "azucares", "proteinas", "sal")

# clave escandallo: (denominación, composición, alérgenos, trazas, kcal, grasas, saturadas, hidratos, azúcares, proteínas, sal)
SEED = {
    "agua": ("agua", "", [], [], 0, 0, 0, 0, 0, 0, 0),
    "azucar_glas": ("azúcar glas", "azúcar, almidón de maíz", [], [], 398, 0, 0, 99.5, 97, 0, 0),
    "azucar": ("azúcar", "", [], [], 400, 0, 0, 100, 100, 0, 0),
    "glucosa": ("jarabe de glucosa", "", [], [], 300, 0, 0, 78, 38, 0, 0),
    "miel": ("miel", "", [], [], 304, 0, 0, 82, 82, 0.3, 0),
    "leche_condensada": ("leche condensada azucarada", "leche entera, azúcar", ["leche"], [], 321, 8.7, 5.5, 54, 54, 7.9, 0.3),
    "leche_coco": ("leche de coco", "extracto de coco, agua", [], [], 197, 21, 18.9, 2.8, 2, 2, 0.03),
    "crema_coco": ("crema de coco", "extracto de coco, agua", [], [], 330, 34, 30, 6.6, 3, 3.6, 0.03),
    "leche": ("leche entera", "", ["leche"], [], 64, 3.6, 2.3, 4.7, 4.7, 3.2, 0.1),
    "nata": ("nata (leche)", "", ["leche"], [], 337, 35, 23, 3, 3, 2.1, 0.08),
    "yogur": ("yogur natural", "leche, fermentos lácticos", ["leche"], [], 61, 3.3, 2.1, 4.7, 4.7, 3.5, 0.13),
    "mantequilla": ("mantequilla (leche)", "", ["leche"], [], 740, 82, 53, 0.6, 0.6, 0.7, 0.02),
    "manteca_cacao": ("manteca de cacao", "", [], [], 884, 100, 60, 0, 0, 0, 0),
    "choco_blanco": ("chocolate blanco", "azúcar, manteca de cacao, leche entera en polvo, emulgente: lecitina de soja, aroma natural de vainilla",
                     ["leche", "soja"], [], 560, 34, 21, 56, 55, 6, 0.25),
    "choco_leche": ("chocolate con leche", "azúcar, manteca de cacao, leche entera en polvo, pasta de cacao, emulgente: lecitina de soja, aroma natural de vainilla",
                    ["leche", "soja"], [], 550, 36, 22, 51, 50, 7.5, 0.2),
    "choco_negro": ("chocolate negro", "pasta de cacao, azúcar, manteca de cacao, emulgente: lecitina de soja, aroma natural de vainilla",
                    ["soja"], ["leche"], 560, 40, 24, 35, 30, 8, 0.02),
    "cacao": ("cacao en polvo", "", [], [], 360, 21, 13, 12, 0.5, 20, 0.05),
    "harina_almendra": ("almendra molida", "", ["frutos_cascara"], [], 600, 52, 4, 7, 4.5, 21, 0),
    "harina_avellana": ("avellana molida", "", ["frutos_cascara"], [], 640, 61, 4.5, 7, 4, 15, 0),
    "pistacho_molido": ("pistacho molido", "", ["frutos_cascara"], [], 570, 46, 5.6, 17, 7.7, 20, 0),
    "harina": ("harina de trigo", "", ["gluten"], [], 350, 1.2, 0.2, 74, 1.5, 10, 0),
    "pasta_pistacho": ("pasta de pistacho", "pistacho", ["frutos_cascara"], [], 600, 50, 6, 15, 7, 21, 0),
    "pasta_avellana": ("pasta de avellana", "avellana", ["frutos_cascara"], [], 650, 62, 4.5, 9, 4.5, 15, 0),
    "pasta_almendra": ("pasta de almendra", "almendra", ["frutos_cascara"], [], 620, 53, 4.2, 8, 4.5, 22, 0),
    "pasta_sesamo": ("pasta de sésamo negro", "sésamo negro", ["sesamo"], [], 600, 54, 7.5, 10, 0.5, 18, 0.1),
    "praline_almendra": ("praliné de almendra", "azúcar, almendra", ["frutos_cascara"], [], 540, 32, 3, 52, 50, 10, 0),
    "praline_avellana": ("praliné de avellana", "avellana, azúcar", ["frutos_cascara"], [], 560, 36, 3, 48, 46, 8, 0),
    "almendra": ("almendra tostada", "", ["frutos_cascara"], [], 620, 55, 4.2, 7, 4.4, 22, 0),
    "avellana": ("avellana tostada", "", ["frutos_cascara"], [], 650, 62, 4.5, 8, 4.3, 15, 0),
    "coco_rallado": ("coco rallado", "", [], [], 660, 64, 57, 7, 7, 6.9, 0.04),
    "feuilletine": ("barquillo crujiente", "harina de trigo, azúcar, grasa de mantequilla (leche), lactosa (leche), proteínas de leche, sal, malta de cebada, gasificante: bicarbonato sódico",
                    ["gluten", "leche"], [], 480, 18, 10, 72, 20, 6, 0.8),
    "yema": ("yema de huevo pasteurizada", "", ["huevo"], [], 320, 27, 9.5, 0.6, 0.6, 16, 0.12),
    "clara": ("clara de huevo pasteurizada", "", ["huevo"], [], 48, 0.2, 0, 0.7, 0.7, 11, 0.4),
    "huevo": ("huevo pasteurizado", "", ["huevo"], [], 140, 9.5, 2.6, 0.7, 0.7, 12.5, 0.35),
    "gelatina": ("gelatina", "", [], [], 350, 0.1, 0, 0, 0, 87, 0.5),
    "pectina": ("gelificante: pectina", "", [], [], 330, 0.3, 0, 80, 0, 0.3, 0.5),
    "impulsor": ("gasificantes", "difosfato disódico, carbonato ácido de sodio, almidón de maíz", [], [], 120, 0, 0, 30, 0, 0, 25),
    "sal": ("sal", "", [], [], 0, 0, 0, 0, 0, 0, 100),
    "vainilla": ("extracto de vainilla", "", [], [], 250, 0.1, 0, 60, 50, 0, 0),
    "colorante": ("colorante", "", [], [], 0, 0, 0, 0, 0, 0, 0),
    "frambuesa_liof": ("frambuesa liofilizada", "", [], [], 350, 3, 0, 70, 40, 5, 0),
    "pure_frambuesa": ("puré de frambuesa", "frambuesa, azúcar", [], [], 60, 0.5, 0, 11, 10, 1, 0),
    "pure_fresa": ("puré de fresa", "fresa, azúcar", [], [], 50, 0.3, 0, 11, 10, 0.7, 0),
    "pure_mango": ("puré de mango", "mango, azúcar", [], [], 70, 0.3, 0, 16, 15, 0.6, 0),
    "pure_maracuya": ("puré de maracuyá", "maracuyá, azúcar", [], [], 70, 0.4, 0, 15, 13, 1.5, 0),
    "pure_cereza": ("puré de cereza ácida", "cereza ácida, azúcar", [], [], 70, 0.3, 0, 15, 14, 1, 0),
    "pure_albaricoque": ("puré de albaricoque", "albaricoque, azúcar", [], [], 60, 0.2, 0, 14, 12, 0.8, 0),
    "pure_mandarina": ("puré de mandarina", "mandarina, azúcar", [], [], 55, 0.2, 0, 13, 12, 0.7, 0),
    "pure_sanguina": ("puré de naranja sanguina", "naranja sanguina, azúcar", [], [], 55, 0.2, 0, 12, 11, 0.8, 0),
    "pure_naranja": ("zumo de naranja", "", [], [], 45, 0.2, 0, 10, 9, 0.7, 0),
    "pure_pera": ("puré de pera", "pera, azúcar", [], [], 55, 0.2, 0, 13, 11, 0.4, 0),
    "pure_manzana": ("puré de manzana", "", [], [], 55, 0.2, 0, 13, 11, 0.3, 0),
    "yuzu": ("zumo de yuzu", "", [], [], 30, 0.1, 0, 7, 2.5, 0.5, 0),
    "zumo_lima": ("zumo de lima", "", [], [], 25, 0.1, 0, 8, 1.7, 0.4, 0),
    "zumo_limon": ("zumo de limón", "", [], [], 22, 0.2, 0, 7, 2.5, 0.4, 0),
    "ralladura": ("piel de cítricos", "", [], [], 97, 0.3, 0, 25, 4, 1.5, 0),
    "hibisco": ("flor de hibisco en polvo", "", [], [], 300, 0.6, 0, 70, 1, 4, 0),
    "matcha": ("té verde matcha", "", [], [], 325, 5, 1, 39, 0, 30, 0),
    "cafe": ("café", "", [], [], 2, 0, 0, 0, 0, 0.1, 0),
    "mango": ("mango", "", [], [], 60, 0.4, 0.1, 15, 14, 0.8, 0),
    "pera": ("pera", "", [], [], 57, 0.1, 0, 15, 10, 0.4, 0),
    "aceite": ("aceite de girasol alto oleico", "", [], [], 900, 100, 8, 0, 0, 0, 0),
}
AVISOS = {
    "colorante": "Indica el nombre o número E de cada colorante (p. ej. «colorante: E-160a»).",
    "gelatina": "Si quieres, indica el origen (porcino, bovino…): lo piden clientes halal, kosher o vegetarianos.",
    "feuilletine": "Composición típica de barquillo: confírmala con la ficha técnica de tu proveedor.",
}

DEFAULT_EMPRESA = {"razon_social": "", "direccion": "", "rgseaa": "", "contacto": ""}
DEFAULT_FICHA = {"vida_util_dias": 3, "conservacion": "Conservar en refrigeración entre 0 y 4 °C.",
                 "uso": "Sacar del frío 10–15 min antes de consumir.", "descongelado": True, "trazas": [], "quid": None,
                 "denominacion": "", "peso_neto": None, "nutricion": True}


def _seed_entry(key: str) -> dict:
    row = SEED.get(key)
    if row is None:
        return {"denominacion": "", "composicion": "", "alergenos": [], "trazas": [], "nutricion": None, "orientativo": True, "producto_ref": None}
    name, comp, allergens, traces, *values = row
    return {"denominacion": name, "composicion": comp, "alergenos": list(allergens), "trazas": list(traces),
            "nutricion": dict(zip(NUTRIENTES, values)), "orientativo": True, "producto_ref": None}


def data() -> dict:
    """etiquetas.json completado con los valores de partida y con las materias nuevas del escandallo."""
    stored = e._load(DATA, {})
    prices = e.prices()
    materias = stored.get("materias") if isinstance(stored.get("materias"), dict) else {}
    out = {}
    for key, entry in prices["materias"].items():
        if key in ("total", "masa_gelatina_5"):
            continue
        item = _seed_entry(key)
        if not item["denominacion"]:
            item["denominacion"] = str(entry.get("nombre", key)).lower()
        item.update({k: v for k, v in (materias.get(key) or {}).items() if k in item})
        item["nombre"] = entry.get("nombre", key)
        if key in AVISOS:
            item["aviso"] = AVISOS[key]
        out[key] = item
    empresa = dict(DEFAULT_EMPRESA)
    empresa.update({k: str(v) for k, v in (stored.get("empresa") or {}).items() if k in DEFAULT_EMPRESA})
    fichas = stored.get("fichas") if isinstance(stored.get("fichas"), dict) else {}
    return {"materias": out, "empresa": empresa, "fichas": fichas, "precios": prices}


# ---------------------------------------------------------------- cálculo de la etiqueta
def _usage(recipe: dict, prices: dict) -> tuple[dict, list]:
    """Gramos de cada materia prima que acaban en una pieza (proporción usada de cada elaboración)."""
    grams: dict[str, float] = {}
    unknown = []
    pieces = float(recipe.get("rendimiento_unidades") or 8)
    for comp in recipe.get("componentes", []):
        rows = [(name, g) for name, g in e._ingredients(comp) if e.match(name, prices) != "total"]
        made = sum(g for _, g in rows)
        if made <= 0:
            continue
        used = float(comp.get("uso_g") or made)
        share = min(used / made, 1.0)
        for name, g in rows:
            key = e.match(name, prices)
            portions = [("gelatina", 1 / 6), ("agua", 5 / 6)] if key == "masa_gelatina_5" else [(key, 1.0)]
            for part, ratio in portions:
                if part is None:
                    part = "?" + name.strip()
                    if name.strip() not in unknown:
                        unknown.append(name.strip())
                grams[part] = grams.get(part, 0.0) + g * share * ratio / pieces
    return grams, unknown


def _emphasis(text: str) -> list[list]:
    """Trozos [texto, resaltado] para poner en negrita los alérgenos dentro de los ingredientes."""
    parts, last = [], 0
    for found in RESALTAR.finditer(text):
        if found.start() > last:
            parts.append([text[last:found.start()], False])
        parts.append([found.group(0), True])
        last = found.end()
    if last < len(text):
        parts.append([text[last:], False])
    return parts


def _round(name: str, value: float) -> str:
    """Redondeo de la guía de la Comisión Europea para la información nutricional."""
    def num(v, digits):
        return (f"{v:.{digits}f}").replace(".", ",")
    if name == "sal":
        if value < 0.0125:
            return "0"
        return num(value, 1) if value >= 1 else num(value, 2)
    if name == "saturadas" and value < 0.1:
        return "<0,1"
    if value < 0.5:
        return "<0,5"
    return num(value, 0) if value >= 10 else num(value, 1)


QUID_STOP = {"de", "del", "la", "el", "en", "con", "y", "pure", "zumo", "pasta", "molida", "molido", "tostada", "tostado",
             "pasteurizada", "polvo", "extracto", "entera", "natural", "liofilizada", "pura", "fresco", "fresca", "jarabe"}


def _in_name(denomination: str, name_plain: str) -> bool:
    """Ingrediente destacado en el nombre del producto: hay que declarar su porcentaje (QUID)."""
    words = [w for w in re.findall(r"[a-z]+", e.plain(re.sub(r"\(.*?\)", "", denomination))) if w not in QUID_STOP and len(w) > 2]
    return bool(words) and re.search(r"\b" + words[0] + r"\b", name_plain) is not None


def _pct(value: float) -> str:
    return (f"{value:.1f}" if value < 10 else f"{value:.0f}").replace(".", ",")


def label(recipe: dict, info: dict | None = None) -> dict:
    info = info or data()
    prices, materias = info["precios"], info["materias"]
    settings = dict(DEFAULT_FICHA)
    settings.update(info["fichas"].get(str(recipe["id"])) or {})
    grams, unknown = _usage(recipe, prices)
    total = sum(grams.values()) or 1.0
    water = grams.get("agua", 0.0)
    notes = []
    if water and water / total < 0.05:
        grams.pop("agua")
        notes.append("El agua añadida es menos del 5 % del producto: no hace falta declararla.")
    name_plain = e.plain(recipe.get("nombre", ""))
    quid_keys = settings.get("quid")
    rows, allergens, traces, missing = [], set(), set(settings.get("trazas") or []), []
    nutrition = {k: 0.0 for k in NUTRIENTES}
    nutrition_known = 0.0
    for key, g in sorted(grams.items(), key=lambda item: -item[1]):
        pct = g / total * 100
        if key.startswith("?"):
            rows.append({"clave": None, "texto": key[1:].lower(), "nombre": key[1:].lower(), "composicion": "", "g": round(g, 2), "pct": round(pct, 1), "sin_datos": True})
            for akey, pattern in ALERGENO_PALABRAS.items():
                if re.search(pattern, e.plain(key[1:])):
                    allergens.add(akey)
            continue
        entry = materias.get(key) or _seed_entry(key)
        quid = key in quid_keys if quid_keys is not None else _in_name(entry["denominacion"] or key, name_plain)
        text = entry["denominacion"] or key
        if quid:
            text += " " + _pct(pct) + " %"
        if entry.get("composicion"):
            text += " (" + entry["composicion"] + ")"
        allergens.update(entry.get("alergenos") or [])
        traces.update(entry.get("trazas") or [])
        values = entry.get("nutricion")
        if values:
            nutrition_known += g
            for n in NUTRIENTES:
                nutrition[n] += g * float(values.get(n) or 0)
        else:
            missing.append(key)
        rows.append({"clave": key, "texto": text, "nombre": entry["denominacion"] or key, "composicion": entry.get("composicion") or "",
                     "g": round(g, 2), "pct": round(pct, 1), "quid": quid,
                     "sin_datos": not values, "orientativo": bool(entry.get("orientativo")),
                     "producto_ref": entry.get("producto_ref")})
    traces -= allergens
    per100 = {n: nutrition[n] / total for n in NUTRIENTES}  # valores por 100 g × g / g totales
    ingredients_text = ", ".join(r["texto"] for r in rows)
    if settings.get("descongelado"):
        notes.append("Producto descongelado: no volver a congelar.")
    sheet_text = e.plain(recipe.get("alergenos", ""))
    in_sheet = {a for a, p in ALERGENO_PALABRAS.items() if re.search(p, sheet_text)}
    made = date.today()
    weight = settings.get("peso_neto") or recipe.get("gramos_por_unidad") or round(total)
    return {
        "id": recipe["id"], "nombre": recipe.get("nombre", ""),
        "denominacion": settings.get("denominacion") or "Entremet de " + recipe.get("nombre", "").strip(" ;.,").lower(),
        "ingredientes": rows, "ingredientes_texto": ingredients_text, "ingredientes_trozos": _emphasis(ingredients_text),
        "alergenos": sorted(allergens, key=list(ALERGENOS).index),
        "trazas": sorted((t for t in traces if t in ALERGENOS), key=list(ALERGENOS).index),
        "ficha_alergenos": recipe.get("alergenos", ""),
        "revisar": {"faltan_en_ficha": sorted(allergens - in_sheet), "sobran_en_ficha": sorted(in_sheet - allergens)},
        "nutricion": {n: round(per100[n], 3) for n in NUTRIENTES},
        "nutricion_texto": {**{n: _round(n, per100[n]) for n in NUTRIENTES if n != "kcal"},
                            "kj": str(round(per100["kcal"] * 4.184)), "kcal": str(round(per100["kcal"]))},
        "nutricion_cobertura": round(nutrition_known / total * 100, 1),
        "sin_datos": missing, "sin_asignar": unknown, "notas": notes,
        "peso_pieza_calculado": round(total, 1), "peso_neto": weight,
        "ajustes": settings, "elaboracion": made.isoformat(),
        "caducidad": (made + timedelta(days=int(settings.get("vida_util_dias") or 0))).isoformat(),
    }


def references() -> dict:
    """Productos de marca del mercado (Valrhona, Callebaut, Sosa, Boiron…) con composición, alérgenos y nutrición."""
    refs = e._load(REFS, {})
    return refs if isinstance(refs.get("productos"), list) else {"productos": []}


def overview() -> dict:
    info = data()
    labels = {str(r["id"]): label(r, info) for r in e.recipes()}
    return {"alergenos": ALERGENOS, "materias": info["materias"], "empresa": info["empresa"], "fichas": labels, "referencias": references(),
            "lotes": {k: [lot.get("fecha", "") for lot in v][-10:] for k, v in e._load(e.LOTS, {}).items()}}


# ---------------------------------------------------------------- guardar cambios
def _text(value, limit):
    return re.sub(r"[\x00-\x1f]", " ", str(value or ""))[:limit].strip()


def _allergen_list(value) -> list:
    if not isinstance(value, list) or any(v not in ALERGENOS for v in value):
        raise ValueError("Alérgeno no válido.")
    return sorted(set(value), key=list(ALERGENOS).index)


def update(request: object) -> dict:
    if not isinstance(request, dict):
        raise ValueError("Solicitud no válida.")
    with LOCK:
        stored = e._load(DATA, {})
        known = e.prices()["materias"]
        recipes = {str(r["id"]) for r in e.recipes()}
        for key, value in (request.get("empresa") or {}).items():
            if key not in DEFAULT_EMPRESA:
                raise ValueError("Campo de empresa desconocido.")
            stored.setdefault("empresa", {})[key] = _text(value, 200)
        for key, change in (request.get("materias") or {}).items():
            if key not in known or not isinstance(change, dict):
                raise ValueError("Materia prima no válida.")
            entry = stored.setdefault("materias", {}).setdefault(key, {})
            for field, limit in (("denominacion", 120), ("composicion", 600)):
                if field in change:
                    entry[field] = _text(change[field], limit)
            for field in ("alergenos", "trazas"):
                if field in change:
                    entry[field] = _allergen_list(change[field])
            if "nutricion" in change:
                values = change["nutricion"]
                if values is None:
                    entry["nutricion"] = None
                else:
                    if not isinstance(values, dict):
                        raise ValueError("Nutrición no válida.")
                    clean = {}
                    for n in NUTRIENTES:
                        v = float(str(values.get(n, 0) or 0).replace(",", "."))
                        if not 0 <= v <= (900 if n == "kcal" else 100):
                            raise ValueError("Valor nutricional fuera de rango: " + n)
                        clean[n] = v
                    if clean["saturadas"] > clean["grasas"] + 1e-9 or clean["azucares"] > clean["hidratos"] + 1e-9:
                        raise ValueError("Saturadas no pueden superar a grasas, ni azúcares a hidratos.")
                    entry["nutricion"] = clean
            if "producto_ref" in change:
                ref = change["producto_ref"]
                if ref is not None and not any(p.get("id") == ref for p in references()["productos"]):
                    raise ValueError("Producto de marca desconocido.")
                entry["producto_ref"] = ref
            entry["orientativo"] = False
        for identity, change in (request.get("fichas") or {}).items():
            if identity not in recipes or not isinstance(change, dict):
                raise ValueError("Ficha no válida.")
            entry = stored.setdefault("fichas", {}).setdefault(identity, {})
            for field, limit in (("denominacion", 160), ("conservacion", 200), ("uso", 200)):
                if field in change:
                    entry[field] = _text(change[field], limit)
            if "vida_util_dias" in change:
                days = int(change["vida_util_dias"])
                if not 0 <= days <= 730:
                    raise ValueError("Vida útil fuera de rango.")
                entry["vida_util_dias"] = days
            if "peso_neto" in change:
                weight = change["peso_neto"]
                if weight in (None, ""):
                    entry.pop("peso_neto", None)
                else:
                    weight = float(weight)
                    if not 0 < weight < 100_000:
                        raise ValueError("Peso neto fuera de rango.")
                    entry["peso_neto"] = round(weight, 1)
            for field in ("descongelado", "nutricion"):
                if field in change:
                    entry[field] = change[field] is True
            if "trazas" in change:
                entry["trazas"] = _allergen_list(change["trazas"])
            if "quid" in change:
                value = change["quid"]
                if value is None:
                    entry.pop("quid", None)
                elif isinstance(value, list) and all(v in known for v in value):
                    entry["quid"] = list(dict.fromkeys(value))
                else:
                    raise ValueError("Ingrediente destacado no válido.")
        e._save(DATA, stored)
    return {"ok": True}
