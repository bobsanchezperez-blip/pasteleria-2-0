"""Conexión con FlavorDB2 (IIIT Delhi) para comprobar si combinan ingredientes escritos a mano.

FlavorDB2 es gratuita y no pide registro: https://cosylab.iiitd.edu.in/flavordb2/
Cada ingrediente («entidad») se consulta en entities_json?id=N y trae sus moléculas
de sabor. Para no depender de la red en cada consulta, la primera vez se descarga
una copia reducida (nombre, sinónimos y moléculas con su perfil) en fichas/flavordb2.json.

La afinidad aromática (moléculas compartidas) se combina con la base propia de
maridaje (clásicos y contrastes): compartir moléculas ayuda a descubrir parejas,
pero no garantiza que gusten. Siempre cata pequeña antes de fijar una fórmula.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / "flavordb2.json"
SOURCE = "https://cosylab.iiitd.edu.in/flavordb2/entities_json?id={}"
SITE = "https://cosylab.iiitd.edu.in/flavordb2/"
USER_AGENT = "Pasteleria2.0-Bobmoulds/1.0 (uso personal; consulta FlavorDB2 con pausas)"
MAX_ID = 1100
PAUSE = 0.25
LOCK = threading.Lock()
STATUS = {"estado": "inactivo", "hechos": 0, "total": MAX_ID, "encontrados": 0, "error": ""}

# Español → nombres que usa FlavorDB2 (en inglés). Se prueban en orden.
ES_EN = {
    "fresa": ["Strawberry"], "frambuesa": ["Raspberry"], "cereza": ["Cherry", "Sour Cherry"], "guinda": ["Sour Cherry", "Cherry"],
    "arandano": ["Blueberry", "Cranberry"], "mora": ["Blackberry"], "grosella": ["Currant", "Blackcurrant"], "melocoton": ["Peach"],
    "albaricoque": ["Apricot"], "ciruela": ["Plum"], "pera": ["Pear"], "manzana": ["Apple"], "membrillo": ["Quince"], "higo": ["Fig"],
    "uva": ["Grape"], "kiwi": ["Kiwi"], "melon": ["Melon", "Muskmelon"], "sandia": ["Watermelon"], "granada": ["Pomegranate"],
    "limon": ["Lemon"], "lima": ["Lime"], "naranja": ["Orange", "Sweet Orange"], "naranja sanguina": ["Blood Orange", "Orange"],
    "mandarina": ["Mandarin Orange", "Tangerine"], "pomelo": ["Grapefruit"], "bergamota": ["Bergamot"], "yuzu": ["Yuzu"],
    "mango": ["Mango"], "maracuya": ["Passion Fruit", "Passionfruit"], "fruta de la pasion": ["Passion Fruit"], "pina": ["Pineapple"],
    "coco": ["Coconut"], "platano": ["Banana"], "guayaba": ["Guava"], "papaya": ["Papaya"], "lichi": ["Lychee", "Litchi"],
    "rosa": ["Rose"], "lavanda": ["Lavender"], "azahar": ["Orange Flower", "Neroli"], "violeta": ["Violet"], "jazmin": ["Jasmine"],
    "hibisco": ["Roselle", "Hibiscus"], "albahaca": ["Basil"], "menta": ["Peppermint", "Mint", "Spearmint"], "hierbabuena": ["Spearmint"],
    "romero": ["Rosemary"], "tomillo": ["Thyme"], "salvia": ["Sage"], "estragon": ["Tarragon"], "cilantro": ["Coriander"],
    "te": ["Tea"], "te verde": ["Green Tea", "Tea"], "matcha": ["Green Tea", "Tea"], "te negro": ["Black Tea", "Tea"],
    "tomate": ["Tomato"], "zanahoria": ["Carrot"], "calabaza": ["Pumpkin"], "remolacha": ["Beetroot", "Beet"], "pepino": ["Cucumber"],
    "aceite de oliva": ["Olive Oil", "Olive"], "aceituna": ["Olive"], "canela": ["Cinnamon"], "clavo": ["Clove"], "anis": ["Anise"],
    "anis estrellado": ["Star Anise"], "hinojo": ["Fennel"], "jengibre": ["Ginger"], "cardamomo": ["Cardamom"], "haba tonka": ["Tonka Bean"],
    "nuez moscada": ["Nutmeg"], "pimienta": ["Black Pepper", "Pepper"], "pimienta rosa": ["Pink Pepper"], "azafran": ["Saffron"],
    "vainilla": ["Vanilla"], "chocolate": ["Cocoa", "Chocolate"], "chocolate negro": ["Dark Chocolate", "Cocoa"],
    "cacao": ["Cocoa", "Chocolate"], "chocolate con leche": ["Milk Chocolate"], "chocolate blanco": ["White Chocolate"],
    "cafe": ["Coffee"], "caramelo": ["Caramel"], "miel": ["Honey"], "azucar moreno": ["Brown Sugar"], "melaza": ["Molasses"],
    "jarabe de arce": ["Maple Syrup"], "ron": ["Rum"], "whisky": ["Whisky", "Whiskey"], "cerveza": ["Beer"], "vino": ["Wine"],
    "mantequilla": ["Butter"], "nata": ["Cream"], "leche": ["Milk"], "yogur": ["Yogurt", "Yoghurt"], "queso crema": ["Cream Cheese"],
    "mascarpone": ["Mascarpone", "Cream Cheese"], "queso": ["Cheese"], "queso azul": ["Blue Cheese"], "huevo": ["Egg"],
    "almendra": ["Almond"], "avellana": ["Hazelnut"], "pistacho": ["Pistachio"], "nuez": ["Walnut"], "pecana": ["Pecan"],
    "cacahuete": ["Peanut"], "anacardo": ["Cashew"], "macadamia": ["Macadamia Nut"], "sesamo": ["Sesame"], "castana": ["Chestnut"],
    "gofio": ["Roasted Corn", "Corn", "Wheat"], "maiz": ["Corn"], "trigo": ["Wheat"], "avena": ["Oat"], "arroz": ["Rice"],
    "caviar": ["Caviar"], "salmon": ["Salmon"],
}

DESCRIPTORS = {
    "sweet": "dulce", "fruity": "afrutado", "fruit": "fruta", "floral": "floral", "flower": "flor", "green": "verde", "nutty": "a fruto seco",
    "nut": "fruto seco", "caramel": "caramelo", "roasted": "tostado", "roast": "tostado", "citrus": "cítrico", "lemon": "limón", "orange": "naranja",
    "butter": "mantequilla", "buttery": "mantecoso", "vanilla": "vainilla", "cocoa": "cacao", "chocolate": "chocolate", "coffee": "café",
    "woody": "amaderado", "wood": "madera", "spicy": "especiado", "spice": "especia", "honey": "miel", "rose": "rosa", "fatty": "graso",
    "fat": "graso", "waxy": "ceroso", "herbal": "herbal", "herbaceous": "herbáceo", "mint": "menta", "minty": "mentolado", "earthy": "terroso",
    "creamy": "cremoso", "cream": "nata", "milky": "lácteo", "cheese": "queso", "bitter": "amargo", "sour": "ácido", "almond": "almendra",
    "peanut": "cacahuete", "hazelnut": "avellana", "walnut": "nuez", "coconut": "coco", "apple": "manzana", "pear": "pera", "banana": "plátano",
    "pineapple": "piña", "strawberry": "fresa", "raspberry": "frambuesa", "cherry": "cereza", "peach": "melocotón", "apricot": "albaricoque",
    "grape": "uva", "berry": "frutos rojos", "tropical": "tropical", "melon": "melón", "smoky": "ahumado", "smoke": "humo", "burnt": "quemado",
    "balsamic": "balsámico", "camphor": "alcanfor", "pine": "pino", "resinous": "resinoso", "medicinal": "medicinal", "musty": "humedad",
    "sulfurous": "sulfuroso", "meaty": "cárnico", "meat": "carne", "fresh": "fresco", "clean": "limpio", "pungent": "punzante", "anise": "anís",
    "licorice": "regaliz", "clove": "clavo", "cinnamon": "canela", "jasmine": "jazmín", "violet": "violeta", "lavender": "lavanda", "tea": "té",
    "hay": "heno", "grass": "hierba", "grassy": "herbáceo", "leafy": "a hoja", "cucumber": "pepino", "tomato": "tomate", "malty": "malta",
    "bread": "pan", "toasted": "tostado", "wine": "vino", "rum": "ron", "brandy": "brandy", "ethereal": "etéreo", "solvent": "disolvente",
    "rancid": "rancio", "soapy": "jabonoso", "powdery": "atalcado", "musk": "almizcle", "lactonic": "lactónico", "peach skin": "piel de melocotón",
}

STOP_TOKENS = re.compile(r"\b(\d+([.,]\d+)?\s*(%|g|gr|ml|kg)|pure|pulpa|zumo|ralladura|piel|pasta|polvo|liofilizad[ao]|fresc[ao]s?|"
                         r"de|del|la|el|las|los|en|y|con|para|tipo|cobertura|organic[ao]|natural|extracto|esencia|aroma)\b")


def plain(value: object) -> str:
    text = unicodedata.normalize("NFD", str(value).casefold())
    return re.sub(r"\s+", " ", "".join(c for c in text if unicodedata.category(c) != "Mn")).strip()


# ---------- copia local ----------
FOODB = HERE / "foodb_aroma.json"   # ampliación con FooDB (ver el campo "filtro" del archivo)


def _con_foodb(data: dict) -> dict:
    """Añade a la copia de FlavorDB2 las moléculas e ingredientes de FooDB, sin escribir en flavordb2.json."""
    try:
        extra = json.loads(FOODB.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return data
    for key, mol in extra.get("moleculas_nuevas", {}).items():
        data["moleculas"].setdefault(key, mol)
    for ident, keys in extra.get("enriquecer", {}).items():
        entity = data["entidades"].get(ident)
        if entity:
            entity["moleculas"] = sorted(set(entity["moleculas"]) | set(keys))
            entity["fuentes"] = ["FlavorDB2", "FooDB"]
    for ident, item in extra.get("nuevos", {}).items():
        data["entidades"].setdefault(ident, {"nombre": item["nombre"], "sinonimos": item.get("sinonimos", []), "categoria": item["categoria"],
                                             "moleculas": list(item["moleculas"]), "fuentes": ["FooDB"]})
    data["ampliacion"] = {"fuente": extra.get("fuente"), "licencia": extra.get("licencia")}
    return data


def load_cache(raw: bool = False) -> dict | None:
    """Copia local de FlavorDB2; salvo raw=True, ampliada con FooDB (foodb_aroma.json)."""
    try:
        data = json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not data.get("entidades"):
        return None
    return data if raw else _con_foodb(data)


def _stamp() -> tuple:
    return (CACHE.stat().st_mtime, FOODB.stat().st_mtime if FOODB.exists() else 0)


_INDEX: dict = {"stamp": None}


def _index() -> dict | None:
    """Índice de nombres (normalizados) → id de entidad, recalculado si cambia la copia."""
    try:
        stamp = _stamp()
    except OSError:
        return None
    if _INDEX.get("stamp") != stamp:
        data = load_cache()
        if not data:
            return None
        names = {}
        for ident, entity in data["entidades"].items():
            for name in [entity["nombre"]] + entity.get("sinonimos", []):
                names.setdefault(plain(name), ident)
        _INDEX.clear()
        _INDEX.update({"stamp": stamp, "data": data, "names": names})
    return _INDEX


def status() -> dict:
    """Estado de la copia de FlavorDB2 (sin la ampliación de FooDB, que se cuenta aparte)."""
    data = load_cache(raw=True)
    extra = load_cache()
    return {**STATUS, "copia": bool(data), "entidades": len(data["entidades"]) if data else 0,
            "moleculas": len(data["moleculas"]) if data else 0, "actualizado": data.get("actualizado") if data else None,
            "fuente": SITE,
            "foodb": {"entidades": len(extra["entidades"]) - len(data["entidades"]), "moleculas": len(extra["moleculas"]) - len(data["moleculas"])} if data and extra else None}


def _fetch(ident: int, opener=urllib.request.urlopen) -> dict | None:
    request = urllib.request.Request(SOURCE.format(ident), headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with opener(request, timeout=20) as reply:
            raw = reply.read()
    except urllib.error.HTTPError as error:
        if error.code in (404, 500):
            return None
        raise
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    return data if isinstance(data, dict) and data.get("molecules") is not None else None


def _reduce(entity: dict, molecules: dict) -> dict:
    ids = []
    for m in entity.get("molecules") or []:
        pid = m.get("pubchem_id")
        if pid is None:
            continue
        key = str(pid)
        ids.append(key)
        if key not in molecules:
            profile = str(m.get("flavor_profile") or m.get("fooddb_flavor_profile") or "")
            words = [w.strip() for w in profile.split("@") if w.strip()]
            molecules[key] = {"nombre": str(m.get("common_name") or m.get("iupac_name") or key)[:80], "perfil": words[:10]}
    synonyms = [s.strip() for s in str(entity.get("entity_alias_synonyms") or "").split(",") if s.strip()]
    return {"nombre": str(entity.get("entity_alias_readable") or entity.get("entity_alias") or "").strip(),
            "sinonimos": synonyms[:12], "categoria": str(entity.get("category_readable") or ""), "moleculas": sorted(set(ids))}


def _save(data: dict) -> None:
    data["actualizado"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    temporary = CACHE.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(temporary, CACHE)


def sync(max_id: int = MAX_ID, pause: float = PAUSE, opener=urllib.request.urlopen, on_done=None) -> None:
    """Descarga (o completa) la copia local. Retoma donde se quedó si se interrumpe."""
    with LOCK:
        if STATUS["estado"] == "descargando":
            return
        STATUS.update({"estado": "descargando", "hechos": 0, "total": max_id, "encontrados": 0, "error": ""})
    data = load_cache(raw=True) or {"fuente": SITE, "entidades": {}, "moleculas": {}, "vacios": []}   # la copia pura: FooDB nunca se guarda aquí
    data.setdefault("vacios", [])
    misses, errors = 0, 0
    try:
        for ident in range(1, max_id + 1):
            STATUS["hechos"] = ident
            key = str(ident)
            if key in data["entidades"] or ident in data["vacios"]:
                STATUS["encontrados"] = len(data["entidades"])
                continue
            try:
                entity = _fetch(ident, opener)
                errors = 0
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                errors += 1
                if errors >= 5:
                    raise RuntimeError("Sin conexión con FlavorDB2: " + str(getattr(error, "reason", error))) from error
                time.sleep(2)
                continue
            if entity and entity.get("molecules"):
                data["entidades"][key] = _reduce(entity, data["moleculas"])
                misses = 0
            else:
                data["vacios"].append(ident)
                misses += 1
            STATUS["encontrados"] = len(data["entidades"])
            if ident % 50 == 0:
                _save(data)
            if ident > 950 and misses >= 40:
                break
            time.sleep(pause)
        _save(data)
        STATUS["estado"] = "listo"
        if on_done:
            on_done()
    except Exception as error:  # el estado lo muestra la página; la copia parcial se conserva
        if data["entidades"]:
            _save(data)
        STATUS.update({"estado": "error", "error": str(error)[:300]})


def start_sync(on_done=None) -> dict:
    if STATUS["estado"] != "descargando":
        threading.Thread(target=sync, kwargs={"on_done": on_done}, daemon=True).start()
        time.sleep(0.05)
    return status()


# ---------- búsqueda y combinación ----------
def _clean(name: str) -> str:
    text = STOP_TOKENS.sub(" ", plain(name))
    return re.sub(r"\s+", " ", text).strip()


def resolve(name: str) -> dict:
    """Busca un ingrediente escrito a mano (español o inglés) en la copia de FlavorDB2."""
    index = _index()
    original = str(name).strip()[:80]
    if not index:
        return {"escrito": original, "encontrado": False, "motivo": "sin_copia"}
    names, entities = index["names"], index["data"]["entidades"]
    full, cleaned = plain(original), _clean(original)
    candidates = []
    for key in (full, cleaned):
        candidates += ES_EN.get(key, [])
    for key, values in sorted(ES_EN.items(), key=lambda kv: -len(kv[0])):
        if re.search(r"\b" + re.escape(key) + r"(s|es)?\b", full):
            candidates += values
            break
    candidates += [original, cleaned]
    for candidate in candidates:
        ident = names.get(plain(candidate))
        if ident:
            return {"escrito": original, "encontrado": True, "id": ident, "nombre": entities[ident]["nombre"],
                    "categoria": entities[ident]["categoria"], "moleculas": len(entities[ident]["moleculas"])}
    # Coincidencia parcial con los nombres en inglés
    for candidate in candidates:
        needle = plain(candidate)
        if len(needle) < 3:
            continue
        hits = [(len(k), v) for k, v in names.items() if re.search(r"\b" + re.escape(needle) + r"\b", k)]
        if hits:
            ident = sorted(hits)[0][1]
            return {"escrito": original, "encontrado": True, "id": ident, "nombre": entities[ident]["nombre"],
                    "categoria": entities[ident]["categoria"], "moleculas": len(entities[ident]["moleculas"]), "aproximado": True}
    return {"escrito": original, "encontrado": False, "motivo": "no_encontrado"}

# Descriptores de FlavorDB2 que no estaban en la tabla anterior (traducción propia). Cadena vacía = no es un aroma
# (p. ej. «odorless») y no se muestra como nota.
DESCRIPTORS.update({
    "onion": "cebolla", "vegetable": "vegetal", "oily": "aceitoso", "odorless": "", "odourless": "", "garlic": "ajo", "mild": "suave",
    "balsam": "balsámico", "sulfury": "sulfuroso", "tobacco": "tabaco", "phenolic": "fenólico", "herb": "hierba", "warm": "cálido",
    "fishy": "a pescado", "sulfur": "azufre", "potato": "patata", "ether": "etéreo", "sharp": "punzante", "alkane": "alcano", "oil": "aceite",
    "cabbage": "col", "pepper": "pimienta", "wax": "cera", "jasmin": "jazmín", "bland": "neutro", "ripe": "maduro", "alcoholic": "alcohólico",
    "mustard": "mostaza", "metallic": "metálico", "mushroom": "champiñón", "powerful": "intenso", "amber": "ámbar", "must": "mosto",
    "coumarin": "cumarina", "alliaceous": "aliáceo", "sweat": "sudor", "medical": "medicinal", "acidic": "ácido", "gasoline": "gasolina",
    "dry": "seco", "geranium": "geranio", "faint": "tenue", "cheesy": "a queso", "sweaty": "sudor", "hawthorn": "espino blanco",
    "hawthorne": "espino blanco", "horseradish": "rábano picante", "peppermint": "menta piperita", "lilac": "lila", "chemical": "químico",
    "cooling": "refrescante", "raw": "crudo", "radish": "rábano", "fermented": "fermentado", "soap": "jabonoso", "jam": "mermelada",
    "neroli": "neroli", "wintergreen": "gaulteria", "rubber": "caucho", "ammoniacal": "amoniacal", "plastic": "plástico", "lime": "lima",
    "leather": "cuero", "gardenia": "gardenia", "caraway": "alcaravea", "cooked": "cocinado", "plum": "ciruela", "peppery": "apimentado",
    "celery": "apio", "tallow": "sebo", "leaf": "hoja", "turpentine": "trementina", "terpentine": "trementina", "blackcurrant": "casis",
    "anisic": "anisado", "terpene": "terpénico", "caramellic": "acaramelado", "spearmint": "hierbabuena", "earth": "tierra",
    "gassy": "gaseoso", "strong": "fuerte", "fusel": "alcohol de fusel", "moss": "musgo", "brandy": "brandy", "putrid": "pútrido",
    "menthol": "mentol", "mentholic": "mentolado", "egg": "huevo", "camphoraceous": "alcanforado", "hyacinth": "jacinto", "brown": "tostado oscuro",
    "acetone": "acetona", "very mild": "muy suave", "malt": "malta", "cortex": "corteza", "phenol": "fenol", "maple": "arce", "lily": "lirio",
    "wine_like": "vinoso", "winey": "vinoso", "vinous": "vinoso", "fennel": "hinojo", "acid": "ácido", "harsh": "áspero", "tutti frutti": "tutti frutti",
    "cotton": "algodón", "whiskey": "whisky", "bready": "a pan", "deep": "profundo", "vinegar": "vinagre", "tonka": "haba tonka",
    "orange peel": "piel de naranja", "natural": "natural", "jammy": "a mermelada", "naphthyl": "naftilo", "resin": "resina", "buchu": "buchú",
    "ester": "éster", "estery": "éster", "bacon": "beicon", "yeast": "levadura", "apple peel": "piel de manzana", "apple skin": "piel de manzana",
    "acetic": "acético", "orris": "lirio (orris)", "butterscotch": "caramelo de mantequilla", "metal": "metal", "storax": "estoraque",
    "magnolia": "magnolia", "foliage": "follaje", "weedy": "maleza", "ozone": "ozono", "bean": "judía", "lard": "manteca", "fried": "frito",
    "mimosa": "mimosa", "eucalyptus": "eucalipto", "narcissus": "narciso", "cedar": "cedro", "cedarwood": "cedro", "cedarleaf": "hoja de cedro",
    "coriander": "cilantro", "acetophenone": "acetofenona", "ammonia": "amoníaco", "fecal": "fecal", "aromatic": "aromático", "red rose": "rosa roja",
    "castoreum": "castóreo", "dill": "eneldo", "roasted nuts": "frutos secos tostados", "beefy": "a carne", "baked": "horneado",
    "popcorn": "palomitas", "cantaloupe": "melón cantalupo", "new mown hay": "heno recién cortado", "overripe fruit": "fruta pasada",
    "unripe banana": "plátano verde", "burnt sugar": "azúcar quemado", "banana peel": "piel de plátano", "privet": "aligustre", "thyme": "tomillo",
    "moldy": "moho", "mouldy": "moho", "paint": "pintura", "prune": "ciruela pasa", "cananga": "cananga", "tart": "acidulado",
    "mothball": "naftalina", "cognac": "coñac", "carnation": "clavel", "slightly waxy": "ligeramente ceroso", "clover": "trébol",
    "dairy": "lácteo", "ionone": "ionona", "peony": "peonía", "paper": "papel", "labdanum": "ládano", "chamomile": "manzanilla",
    "cut grass": "hierba cortada", "grapefruit": "pomelo", "grapefruit peel": "piel de pomelo", "cassia": "casia", "borneol": "borneol",
    "dewy": "rocío", "rosemary": "romero", "kiwi": "kiwi", "honeydew": "melón honeydew", "mandarin": "mandarina", "fir needle": "aguja de abeto",
    "fir": "abeto", "aldehydic": "aldehídico", "sweet-like": "dulzón", "heavy": "pesado", "box tree": "boj", "terpineol": "terpineol",
    "acrylate": "acrilato", "sassafrass": "sasafrás", "watercress": "berro", "soft": "suave", "straw": "paja", "rooty": "a raíz",
    "roast beef": "carne asada", "benzaldehyde": "benzaldehído", "cat": "orina de gato", "truffle": "trufa", "wasabi": "wasabi",
    "rhubarb": "ruibarbo", "ginger": "jengibre", "root": "raíz", "leek": "puerro", "amine": "amina", "vanillin": "vainillina",
    "ambergris": "ámbar gris", "musky": "almizclado", "repulsive": "repulsivo", "pork": "cerdo", "medicine": "medicinal",
})


def describe(words: list[str], limit: int = 3) -> list[str]:
    out = []
    for w in words:
        es = DESCRIPTORS.get(w.casefold().strip(), w.strip())
        if es and es not in out:
            out.append(es)
        if len(out) >= limit:
            break
    return out


def _level(shared: int, a: int, b: int) -> tuple[str, str]:
    overlap = shared / max(1, min(a, b))
    if shared >= 20 or overlap >= 0.35:
        return "alta", "Alta afinidad aromática"
    if shared >= 8 or overlap >= 0.15:
        return "media", "Afinidad aromática media"
    if shared > 0:
        return "baja", "Poca afinidad aromática"
    return "nula", "Sin moléculas en común"


def combine(names: list[str], maridaje_module=None) -> dict:
    """¿Combinan? Afinidad por FlavorDB2 + clásicos y contrastes de la base propia."""
    names = [n for n in (str(x).strip() for x in names) if n][:8]
    found = [resolve(n) for n in names]
    index = _index()
    result = {"ingredientes": found, "parejas": [], "puentes": [], "copia": bool(index), "fuente": SITE}
    local_ids = []
    if maridaje_module is not None:
        for n in names:
            ids = maridaje_module.detect(n)
            local_ids.append(ids[0] if ids else None)
    else:
        local_ids = [None] * len(names)
    molecules = index["data"]["moleculas"] if index else {}
    sets = [set(index["data"]["entidades"][f["id"]]["moleculas"]) if index and f.get("encontrado") else None for f in found]
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            pair = {"a": names[i], "b": names[j]}
            if sets[i] is not None and sets[j] is not None:
                common = sets[i] & sets[j]
                level, label = _level(len(common), len(sets[i]), len(sets[j]))
                ranked = sorted(common, key=lambda k: (-len(molecules.get(k, {}).get("perfil", [])), molecules.get(k, {}).get("nombre", "")))
                pair.update({"compartidas": len(common), "nivel": level, "nivel_texto": label,
                             "ejemplos": [{"nombre": molecules[k]["nombre"], "notas": describe(molecules[k]["perfil"])} for k in ranked[:6] if k in molecules]})
                notes: dict[str, int] = {}
                for k in common:
                    for w in describe(molecules.get(k, {}).get("perfil", []), 4):
                        notes[w] = notes.get(w, 0) + 1
                pair["notas_comunes"] = [w for w, _ in sorted(notes.items(), key=lambda kv: -kv[1])[:5]]
            else:
                pair.update({"compartidas": None, "nivel": "desconocido", "nivel_texto": "Sin datos de FlavorDB2"})
            a_id, b_id = local_ids[i], local_ids[j]
            if maridaje_module is not None and a_id and b_id and a_id != b_id:
                kb = maridaje_module.kb()
                classic = kb["classic_pairs"].get(frozenset((a_id, b_id)))
                if classic:
                    pair.update({"principio": classic["principio"], "principio_texto": classic["texto"], "clasico": True})
                else:
                    ga, gb = kb["by_id"][a_id]["gustos"], kb["by_id"][b_id]["gustos"]
                    for rule in kb["contrastes"]:
                        if (rule["si"] in ga and rule["busca"] in gb) or (rule["si"] in gb and rule["busca"] in ga):
                            pair["principio"], pair["principio_texto"] = "contraste", rule["texto"]
                            break
                if pair["compartidas"] is None:  # sin FlavorDB2: moléculas de la base propia
                    local = maridaje_module.shared(a_id, b_id)
                    if local:
                        pair.update({"compartidas": len(local), "nivel": "media" if len(local) >= 2 else "baja",
                                     "nivel_texto": "Afinidad aromática según la base propia", "notas_comunes": local})
            pair["veredicto"], pair["veredicto_texto"] = verdict(pair)
            result["parejas"].append(pair)
    valid = [s for s in sets if s]
    if len(valid) >= 3 and len(valid) == len(sets):
        common_all = set.intersection(*valid)
        result["puentes"] = [{"nombre": molecules[k]["nombre"], "notas": describe(molecules[k]["perfil"])}
                             for k in sorted(common_all, key=lambda k: -len(molecules.get(k, {}).get("perfil", [])))[:6] if k in molecules]
    scores = {"si": 3, "probable": 2, "posible": 1, "arriesgado": 0}
    known = [scores[p["veredicto"]] for p in result["parejas"] if p["veredicto"] in scores]
    if known:
        avg = sum(known) / len(known)
        weakest = min(result["parejas"], key=lambda p: scores.get(p["veredicto"], 1))
        result["conjunto"] = ("si" if avg >= 2.3 else "probable" if avg >= 1.5 else "posible" if avg >= 0.8 else "arriesgado")
        result["eslabon_debil"] = {"a": weakest["a"], "b": weakest["b"], "texto": weakest["veredicto_texto"]} if scores.get(weakest["veredicto"], 1) <= 1 else None
    return result


def verdict(pair: dict) -> tuple[str, str]:
    principle, level = pair.get("principio"), pair.get("nivel")
    if pair.get("clasico"):
        extra = f" Además comparten {pair['compartidas']} moléculas de aroma." if pair.get("compartidas") else ""
        return "si", f"Sí: combinación conocida. {pair.get('principio_texto', '')}{extra}".strip()
    labels = {"tradicion": "combinación clásica", "contraste": "contraste de gustos", "similitud": "notas que se refuerzan", "modulacion": "un ingrediente modula al otro"}
    if principle in ("tradicion", "similitud", "modulacion") or (principle == "contraste" and level in ("alta", "media")):
        extra = f" y comparten {pair['compartidas']} moléculas de aroma" if pair.get("compartidas") else ""
        return "si", f"Sí: {labels.get(principle, principle)}{extra}. {pair.get('principio_texto', '')}".strip()
    if level == "alta":
        return "probable", f"Muy probable: comparten {pair['compartidas']} moléculas de aroma ({', '.join(pair.get('notas_comunes', [])[:3])}). Buen puente aromático."
    if principle == "contraste":
        return "probable", f"Probable por contraste: {pair.get('principio_texto', '')}"
    if level == "media":
        return "posible", f"Posible: comparten {pair['compartidas']} moléculas ({', '.join(pair.get('notas_comunes', [])[:3])}). Prueba proporciones en pequeño."
    if level in ("baja", "nula"):
        return "arriesgado", "Arriesgado: poca relación aromática y sin precedente conocido. Si te apetece, cata pequeña antes de fijar la fórmula."
    return "desconocido", "Sin datos suficientes: el ingrediente no está en FlavorDB2 ni en la base propia."
