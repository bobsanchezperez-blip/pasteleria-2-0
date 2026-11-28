"""Escandallo (coste por pieza y PVP) y registro de lotes reales para validar fichas.

- precios.json (junto a recetas.json): materias primas con su precio, parámetros de coste
  (mano de obra, energía, packaging, molde, margen, IGIC) y tiempos de cada ficha.
- lotes.json + carpeta lotes/: lotes reales con fotos, pesos y temperaturas medidos y cata.

Los precios de partida son ORIENTATIVOS: se corrigen en la pestaña Escandallo.
"""

from __future__ import annotations

import base64
import hashlib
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
PRICES = FICHAS / "precios.json"
LOTS = FICHAS / "lotes.json"
LOT_DIR = FICHAS / "lotes"
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{1,39}")
LOCK = threading.Lock()
MAX_PHOTOS = 4
MAX_PHOTO_BYTES = 2_500_000

DEFAULT_PARAMS = {
    "coste_hora": 15.0,        # € por hora de trabajo (coste empresa)
    "kwh": 0.22,               # € por kWh
    "horno_kw": 3.5,
    "abatidor_kw": 1.2,
    "caja": 0.55, "base": 0.12, "etiqueta": 0.04,  # € por pieza
    "molde_usos": 250,         # desmoldes que aguanta un molde de silicona
    "margen": 65,              # % de margen bruto sobre el precio sin impuestos
    "igic": 7,                 # % IGIC: 7 venta al público, 3 venta a hostelería
}

# Materias primas de partida: (clave, nombre, €/unidad, unidad, patrón de detección sobre el nombre sin acentos)
# Precios orientativos de proveedor de hostelería (sin IGIC), para corregir con tus albaranes.
SEED = [
    ("total", "Fila de total (no es ingrediente)", 0, "kg", r"^total\b"),
    ("masa_gelatina_5", "Masa de gelatina 1:5", None, "kg", r"masa de gelatina (1:5|hidratada)"),
    ("agua", "Agua", 0, "l", r"^agua\b|infusion"),
    ("azucar_glas", "Azúcar glas", 1.8, "kg", r"azucar glas"),
    ("azucar", "Azúcar", 1.1, "kg", r"^azucar"),
    ("glucosa", "Jarabe de glucosa", 3.5, "kg", r"glucosa"),
    ("miel", "Miel", 9.0, "kg", r"\bmiel\b"),
    ("leche_condensada", "Leche condensada", 3.8, "kg", r"leche condensada"),
    ("leche_coco", "Leche de coco", 4.0, "l", r"leche de coco"),
    ("crema_coco", "Crema de coco", 6.0, "kg", r"crema de coco"),
    ("leche", "Leche entera", 1.05, "l", r"^leche entera|^leche\b"),
    ("nata", "Nata 35 % MG", 4.5, "l", r"\bnata\b"),
    ("yogur", "Yogur natural", 2.5, "kg", r"yogur"),
    ("mantequilla", "Mantequilla", 9.5, "kg", r"mantequilla"),
    ("manteca_cacao", "Manteca de cacao", 22.0, "kg", r"manteca de cacao"),
    ("choco_blanco", "Chocolate blanco de cobertura", 14.0, "kg", r"chocolate blanco"),
    ("choco_leche", "Chocolate con leche de cobertura", 14.0, "kg", r"chocolate con leche"),
    ("choco_negro", "Chocolate negro de cobertura 64–70 %", 15.0, "kg", r"chocolate negro"),
    ("cacao", "Cacao en polvo", 12.0, "kg", r"cacao (negro )?en polvo"),
    ("harina_almendra", "Harina de almendra", 14.0, "kg", r"harina de almendra"),
    ("harina_avellana", "Harina de avellana", 16.0, "kg", r"harina de avellana"),
    ("pistacho_molido", "Pistacho molido / harina de pistacho", 38.0, "kg", r"(harina (o pistacho|de pistacho)|pistacho (finamente )?molido)"),
    ("harina", "Harina de trigo floja", 0.9, "kg", r"harina (de trigo|floja)"),
    ("pasta_pistacho", "Pasta pura de pistacho", 55.0, "kg", r"pasta (pura )?de pistacho"),
    ("pasta_avellana", "Pasta de avellana 100 %", 28.0, "kg", r"pasta de avellana"),
    ("pasta_almendra", "Pasta pura de almendra", 20.0, "kg", r"pasta pura de almendra"),
    ("pasta_sesamo", "Pasta de sésamo negro", 14.0, "kg", r"sesamo"),
    ("praline_almendra", "Praliné de almendra", 22.0, "kg", r"praline de almendra"),
    ("praline_avellana", "Praliné de avellana", 24.0, "kg", r"praline de avellana"),
    ("almendra", "Almendra tostada", 13.0, "kg", r"almendra tostada"),
    ("avellana", "Avellana tostada", 15.0, "kg", r"avellana tostada"),
    ("coco_rallado", "Coco rallado", 7.0, "kg", r"coco rallado"),
    ("feuilletine", "Feuilletine (barquillo)", 9.0, "kg", r"feuilletine|barquillo"),
    ("yema", "Yema pasteurizada", 7.5, "kg", r"\byemas?\b"),
    ("clara", "Clara pasteurizada", 2.8, "kg", r"\bclaras?\b"),
    ("huevo", "Huevo entero pasteurizado", 3.2, "kg", r"huevo"),
    ("gelatina", "Gelatina en polvo 200 Bloom", 30.0, "kg", r"gelatina"),
    ("pectina", "Pectina NH", 60.0, "kg", r"pectina"),
    ("impulsor", "Impulsor químico", 8.0, "kg", r"impulsor"),
    ("sal", "Sal fina", 0.6, "kg", r"^sal\b"),
    ("vainilla", "Pasta / extracto de vainilla", 150.0, "kg", r"vainilla"),
    ("colorante", "Colorantes alimentarios", 120.0, "kg", r"colorante"),
    ("frambuesa_liof", "Frambuesa liofilizada", 120.0, "kg", r"frambuesa liofilizada"),
    ("pure_frambuesa", "Puré de frambuesa", 9.0, "kg", r"pure de frambuesa"),
    ("pure_fresa", "Puré de fresa", 7.5, "kg", r"pure de fresa"),
    ("pure_mango", "Puré de mango", 7.0, "kg", r"pure de mango"),
    ("pure_maracuya", "Puré de maracuyá", 10.0, "kg", r"maracuya"),
    ("pure_cereza", "Puré de cereza ácida", 9.0, "kg", r"cereza"),
    ("pure_albaricoque", "Puré de albaricoque", 7.0, "kg", r"albaricoque"),
    ("pure_mandarina", "Puré de mandarina", 9.0, "kg", r"pure de mandarina"),
    ("pure_sanguina", "Puré de naranja sanguina", 9.0, "kg", r"naranja sanguina"),
    ("pure_naranja", "Puré / zumo de naranja", 7.0, "kg", r"(pure|zumo) de naranja"),
    ("pure_pera", "Puré de pera", 7.0, "kg", r"pure de pera"),
    ("pure_manzana", "Puré de manzana", 6.0, "kg", r"manzana"),
    ("yuzu", "Zumo o puré de yuzu", 45.0, "kg", r"yuzu"),
    ("zumo_lima", "Zumo de lima", 4.0, "l", r"zumo de lima"),
    ("zumo_limon", "Zumo de limón", 3.0, "l", r"zumo de limon"),
    ("ralladura", "Ralladura de cítricos", 12.0, "kg", r"ralladura"),
    ("hibisco", "Hibisco en polvo", 40.0, "kg", r"hibisco"),
    ("matcha", "Matcha culinario", 60.0, "kg", r"matcha"),
    ("cafe", "Café espresso", 15.0, "kg", r"cafe"),
    ("mango", "Mango fresco", 4.0, "kg", r"mango fresco"),
    ("pera", "Pera fresca", 2.5, "kg", r"\bpera\b"),
    ("aceite", "Aceite neutro / girasol alto oleico", 2.5, "l", r"aceite"),
]


def plain(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", text.casefold()).strip()


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save(path: Path, data) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def recipes() -> list[dict]:
    return [r for r in json.loads(RECETAS.read_text(encoding="utf-8"))["recetas"] if ID_PATTERN.fullmatch(str(r.get("id", "")))]


def prices() -> dict:
    """precios.json con lo que falte completado con los valores de partida."""
    data = _load(PRICES, {})
    materias = data.get("materias") if isinstance(data.get("materias"), dict) else {}
    for key, name, price, unit, pattern in SEED:
        entry = materias.setdefault(key, {"nombre": name, "precio": price, "unidad": unit,
                                          "proveedor": "", "fecha": "", "orientativo": True})
        entry.setdefault("detectar", pattern)
    params = dict(DEFAULT_PARAMS)
    params.update({k: v for k, v in (data.get("parametros") or {}).items() if k in DEFAULT_PARAMS and isinstance(v, (int, float))})
    fichas = data.get("fichas") if isinstance(data.get("fichas"), dict) else {}
    out = {"materias": materias, "parametros": params, "fichas": fichas, "asignaciones": data.get("asignaciones") or {}}
    for key in ("maquinas", "filamentos", "parametros_molde", "moldes"):
        if key in data:
            out[key] = data[key]
    return out


def _ingredients(component: dict):
    for row in component.get("ingredientes", []):
        if isinstance(row, (list, tuple)) and row:
            name, grams = str(row[0]), row[1] if len(row) > 1 else 0
        elif isinstance(row, dict):
            name, grams = str(row.get("name", "")), row.get("g", 0)
        else:
            continue
        try:
            grams = float(grams)
        except (TypeError, ValueError):
            grams = 0.0
        yield name, grams


def match(name: str, data: dict) -> str | None:
    """Materia prima de un ingrediente: asignación manual o primera regla que encaja."""
    manual = data["asignaciones"].get(plain(name))
    if manual in data["materias"]:
        return manual
    text = plain(name)
    for key, entry in data["materias"].items():
        pattern = entry.get("detectar")
        if pattern:
            try:
                if re.search(pattern, text):
                    return key
            except re.error:
                continue
    return None


def price_per_kg(key: str, data: dict) -> float | None:
    entry = data["materias"].get(key)
    if not entry:
        return None
    if key == "masa_gelatina_5":
        gel = price_per_kg("gelatina", data)
        return None if gel is None else gel / 6
    price = entry.get("precio")
    if price in (None, ""):
        return None
    price = float(price)
    if entry.get("unidad") == "l":
        return price / float(entry.get("densidad") or 1.0)
    if entry.get("unidad") == "ud":
        grams = float(entry.get("g_por_ud") or 0)
        return price / grams * 1000 if grams else None
    return price


def _minutes(text: str, keyword: str) -> float:
    """Minutos de horno detectados en un proceso («hornear a 170 °C durante 12–15 min»)."""
    total = 0.0
    for sentence in re.split(r"(?<=[.;])\s+", text):
        if keyword not in plain(sentence):
            continue
        for low, high, unit in re.findall(r"(\d+(?:[.,]\d+)?)(?:\s*[–-]\s*(\d+(?:[.,]\d+)?))?\s*(min|minutos?|h|horas?)\b", sentence):
            value = float((high or low).replace(",", "."))
            total += value * (60 if unit.startswith("h") else 1)
    return total


def recipe_times(recipe: dict, data: dict) -> dict:
    saved = data["fichas"].get(str(recipe["id"]), {})
    comps = recipe.get("componentes", [])
    oven = sum(_minutes(str(c.get("proceso", "")), "horn") for c in comps)
    auto = {"mano_obra_min": 30 + 15 * len(comps), "horno_min": round(oven + 15 if oven else 0),
            "abatidor_min": 240}
    out = {k: float(saved.get(k, v)) for k, v in auto.items()}
    out["auto"] = {k: k not in saved for k in auto}
    return out


def yield_factor(identity: str) -> tuple[float, int]:
    lots = _load(LOTS, {}).get(identity, [])
    ratios = []
    for lot in lots:
        try:
            planned, got = float(lot.get("piezas_previstas") or 0), float(lot.get("piezas_obtenidas") or 0)
        except (TypeError, ValueError):
            continue
        if planned > 0 and got >= 0:
            ratios.append(min(max(got / planned, 0.3), 1.2))
    return (sum(ratios) / len(ratios) if ratios else 1.0), len(ratios)


def cost(recipe: dict, data: dict | None = None, molds: dict | None = None) -> dict:
    data = data or prices()
    p = data["parametros"]
    lines, missing, batch = [], [], 0.0
    for comp in recipe.get("componentes", []):
        sub = 0.0
        for name, grams in _ingredients(comp):
            key = match(name, data)
            if key == "total":
                continue
            per_kg = price_per_kg(key, data) if key else None
            value = grams / 1000 * per_kg if per_kg is not None else 0.0
            if per_kg is None and grams > 0:
                missing.append(name)
            sub += value
            lines.append({"componente": comp.get("nombre", ""), "ingrediente": name, "g": grams, "materia": key,
                          "eur_kg": per_kg, "eur": round(value, 4)})
        batch += sub
    planned = float(recipe.get("rendimiento_unidades") or 8)
    factor, lot_count = yield_factor(str(recipe["id"]))
    pieces = max(planned * factor, 1)
    times = recipe_times(recipe, data)
    labour = times["mano_obra_min"] / 60 * p["coste_hora"]
    energy = (times["horno_min"] / 60 * p["horno_kw"] + times["abatidor_min"] / 60 * p["abatidor_kw"]) * p["kwh"]
    packaging = p["caja"] + p["base"] + p["etiqueta"]
    mold = (molds or {}).get(str(recipe["id"]))
    mold_eur = 0.0
    mold_value = (mold or {}).get("coste_molde_eur") or (mold or {}).get("coste_silicona_eur")
    if mold_value:
        mold_eur = float(mold_value) / max(float(p["molde_usos"]), 1)
    per_piece = {
        "ingredientes": batch / pieces,
        "mano_obra": labour / pieces,
        "energia": energy / pieces,
        "packaging": packaging,
        "molde": mold_eur,
    }
    total = sum(per_piece.values())
    margin = min(max(float(p["margen"]), 0), 95) / 100
    net = total / (1 - margin) if margin < 1 else total
    gross = net * (1 + float(p["igic"]) / 100)
    return {
        "id": recipe["id"], "lote_eur": round(batch, 2), "piezas_previstas": planned,
        "piezas_efectivas": round(pieces, 2), "rendimiento": round(factor, 3), "lotes_con_rendimiento": lot_count,
        "tiempos": times, "por_pieza": {k: round(v, 3) for k, v in per_piece.items()},
        "coste_pieza": round(total, 2), "pvp_sin_igic": round(net, 2), "pvp": round(gross, 2),
        "food_cost": round(per_piece["ingredientes"] / net * 100, 1) if net else None,
        "lineas": lines, "sin_precio": sorted(set(missing)),
    }


def overview(links: dict | None = None) -> dict:
    """links: {ficha: carpeta del molde vinculado}. El molde se amortiza con su coste completo."""
    import moldes_coste
    data = prices()
    mold_view = moldes_coste.overview(data, data["parametros"])
    molds = {}
    for identity, value in (links or {}).items():
        if isinstance(value, dict):  # compatibilidad: {"coste_silicona_eur": …}
            molds[identity] = value
        elif value in mold_view["moldes"]:
            molds[identity] = {"coste_molde_eur": mold_view["moldes"][value]["coste_molde"], "carpeta": value}
    items = {str(r["id"]): cost(r, data, molds) for r in recipes()}
    for identity, item in items.items():
        if identity in molds and molds[identity].get("carpeta"):
            item["molde_carpeta"] = molds[identity]["carpeta"]
    unmatched = sorted({line["ingrediente"] for c in items.values() for line in c["lineas"] if line["materia"] is None})
    return {"parametros": data["parametros"], "materias": data["materias"], "asignaciones": data["asignaciones"],
            "fichas": items, "sin_asignar": unmatched, "moldes": mold_view}


def update_prices(request: object) -> dict:
    if not isinstance(request, dict):
        raise ValueError("Solicitud no válida.")
    import moldes_coste
    with LOCK:
        data = prices()
        moldes_coste.update(data, request)
        for key, change in (request.get("materias") or {}).items():
            if not re.fullmatch(r"[a-z0-9_]{1,40}", str(key)) or not isinstance(change, dict):
                raise ValueError("Materia prima no válida.")
            entry = data["materias"].setdefault(key, {"nombre": str(change.get("nombre", key))[:80], "unidad": "kg",
                                                     "precio": None, "proveedor": "", "fecha": ""})
            if "precio" in change:
                value = change["precio"]
                if value in (None, ""):
                    entry["precio"] = None
                else:
                    value = float(value)
                    if not 0 <= value < 100_000:
                        raise ValueError("Precio fuera de rango.")
                    entry["precio"] = round(value, 4)
                entry["orientativo"] = False
                entry["fecha"] = datetime.now().strftime("%Y-%m-%d")
            if "unidad" in change:
                if change["unidad"] not in ("kg", "l", "ud"):
                    raise ValueError("Unidad no válida: kg, l o ud.")
                entry["unidad"] = change["unidad"]
            for field, limit in (("proveedor", 80), ("nombre", 80)):
                if field in change:
                    entry[field] = str(change[field])[:limit]
            for field in ("densidad", "g_por_ud"):
                if field in change and change[field] not in (None, ""):
                    entry[field] = float(change[field])
        for key, value in (request.get("parametros") or {}).items():
            if key not in DEFAULT_PARAMS:
                raise ValueError("Parámetro desconocido: " + str(key))
            value = float(value)
            if not 0 <= value < 100_000:
                raise ValueError("Valor fuera de rango: " + key)
            data["parametros"][key] = value
        for name, key in (request.get("asignaciones") or {}).items():
            if key and key not in data["materias"]:
                raise ValueError("Materia prima desconocida.")
            if key:
                data["asignaciones"][plain(name)] = key
            else:
                data["asignaciones"].pop(plain(name), None)
        for identity, change in (request.get("fichas") or {}).items():
            if not ID_PATTERN.fullmatch(str(identity)) or not isinstance(change, dict):
                raise ValueError("Ficha no válida.")
            entry = data["fichas"].setdefault(identity, {})
            for field in ("mano_obra_min", "horno_min", "abatidor_min"):
                if field in change:
                    if change[field] in (None, ""):
                        entry.pop(field, None)  # volver al cálculo automático
                    else:
                        value = float(change[field])
                        if not 0 <= value < 10_000:
                            raise ValueError("Minutos fuera de rango.")
                        entry[field] = value
        _save(PRICES, {k: data[k] for k in ("materias", "parametros", "fichas", "asignaciones", "maquinas",
                                            "filamentos", "parametros_molde", "moldes") if k in data})
    return {"ok": True}


# ---------------------------------------------------------------- lotes y validación
def measure_template(recipe: dict) -> list[dict]:
    """Qué medir en un lote: peso por pieza, peso de cada fórmula y temperaturas de proceso."""
    rows = [{"clave": "pieza", "nombre": "Peso por pieza", "unidad": "g", "objetivo": float(recipe.get("gramos_por_unidad") or 0)}]
    for i, comp in enumerate(recipe.get("componentes", [])):
        total = sum(g for name, g in _ingredients(comp) if not plain(name).startswith("total"))
        if total:
            rows.append({"clave": f"c{i}", "nombre": "Lote · " + str(comp.get("nombre", "")), "unidad": "g", "objetivo": round(total, 1)})
        process = str(comp.get("proceso", ""))
        short = re.split(r"\s+[—–-]\s+|,", str(comp.get("nombre", "")))[0].strip()[:40]
        for j, m in enumerate(re.finditer(r"([−-]?\d+(?:[.,]\d+)?)(?:\s*[–-]\s*([−-]?\d+(?:[.,]\d+)?))?\s*°C", process)):
            low = float(m.group(1).replace(",", ".").replace("−", "-"))
            high = float((m.group(2) or m.group(1)).replace(",", ".").replace("−", "-"))
            context = re.split(r"[.;:]\s+", process[:m.start()])[-1].strip()
            if re.search(r"repos|conserv|congel|refriger|descongel|almacen", plain(context)) or high <= 5:
                continue  # temperaturas de conservación: no se miden en el lote
            context = re.sub(r"\s+(a|hasta|entre|de|sobre)$", "", context)
            if len(context) > 55:
                context = "…" + context[-55:].split(" ", 1)[-1]
            rows.append({"clave": f"c{i}t{j}", "nombre": f"{short} · {context or 'temperatura'}", "unidad": "°C",
                         "objetivo": low if low == high else None, "rango": [min(low, high), max(low, high)]})
    return rows[:40]


def _deviation(row: dict, real: float) -> dict:
    if row["unidad"] == "°C":
        low, high = row.get("rango") or [row["objetivo"], row["objetivo"]]
        off = 0 if low - 2 <= real <= high + 2 else min(abs(real - low), abs(real - high))
        return {"ok": off == 0, "texto": "en rango" if off == 0 else f"{off:.0f} °C fuera"}
    target = row.get("objetivo") or 0
    if not target:
        return {"ok": True, "texto": ""}
    pct = (real - target) / target * 100
    return {"ok": abs(pct) <= 5, "texto": f"{pct:+.1f} %"}


CATA = ("sabor", "textura", "aspecto", "desmoldado")


def lots(identity: str) -> list[dict]:
    return _load(LOTS, {}).get(identity, [])


def requirements(identity: str) -> dict:
    items = lots(identity)
    complete = [l for l in items if l.get("fotos") and all(l.get("cata", {}).get(k) for k in CATA)]
    def score(lot):
        return sum(lot["cata"][k] for k in CATA) / len(CATA)
    last_two = complete[-2:]
    last = items[-1] if items else None
    weights_ok = bool(last) and all(m.get("ok", True) for m in last.get("medidas", []) if m.get("unidad") == "g")
    factor, _ = yield_factor(identity)
    probada = [
        {"texto": "Al menos 1 lote con fotos y cata completa", "ok": len(complete) >= 1},
        {"texto": "Cata media ≥ 3 / 5", "ok": bool(complete) and score(complete[-1]) >= 3},
    ]
    liberada = [
        {"texto": "Al menos 2 lotes con fotos y cata completa", "ok": len(complete) >= 2},
        {"texto": "Cata media ≥ 4 / 5 en los dos últimos", "ok": len(last_two) == 2 and all(score(l) >= 4 for l in last_two)},
        {"texto": "Pesos del último lote dentro de ±5 %", "ok": weights_ok},
        {"texto": "Rendimiento ≥ 90 % de las piezas previstas", "ok": bool(items) and factor >= 0.9},
    ]
    return {"probada": probada, "liberada": liberada,
            "puede_probada": all(r["ok"] for r in probada), "puede_liberada": all(r["ok"] for r in liberada)}


def _photo(data_url: str, identity: str) -> str:
    match_ = re.fullmatch(r"data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)", data_url or "")
    if not match_:
        raise ValueError("Foto no válida (usa JPG, PNG o WEBP).")
    raw = base64.b64decode(match_.group(2), validate=True)
    if len(raw) > MAX_PHOTO_BYTES:
        raise ValueError("Foto demasiado grande.")
    suffix = {"jpeg": ".jpg", "png": ".png", "webp": ".webp"}[match_.group(1)]
    name = hashlib.sha256(raw).hexdigest()[:24] + suffix
    folder = LOT_DIR / identity
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(raw)
    return name


def add_lot(request: object) -> dict:
    if not isinstance(request, dict):
        raise ValueError("Solicitud no válida.")
    identity = str(request.get("id", ""))
    recipe = next((r for r in recipes() if str(r["id"]) == identity), None) if ID_PATTERN.fullmatch(identity) else None
    if recipe is None:
        raise ValueError("Esa ficha no está en el catálogo.")
    try:
        planned = int(request.get("piezas_previstas") or recipe.get("rendimiento_unidades") or 8)
        got = int(request.get("piezas_obtenidas"))
    except (TypeError, ValueError):
        raise ValueError("Indica cuántas piezas has obtenido.") from None
    if not (0 < planned <= 1000 and 0 <= got <= 1000):
        raise ValueError("Número de piezas fuera de rango.")
    template = {row["clave"]: row for row in measure_template(recipe)}
    measures = []
    for key, value in (request.get("medidas") or {}).items():
        if key not in template or value in (None, ""):
            continue
        real = float(str(value).replace(",", "."))
        row = template[key]
        measures.append({"clave": key, "nombre": row["nombre"], "unidad": row["unidad"], "objetivo": row.get("objetivo"),
                         "rango": row.get("rango"), "real": real, **_deviation(row, real)})
    cata = {}
    for key in CATA:
        value = (request.get("cata") or {}).get(key)
        if value not in (None, ""):
            value = int(value)
            if not 1 <= value <= 5:
                raise ValueError("La cata va de 1 a 5.")
            cata[key] = value
    notes = str(request.get("notas", ""))[:2000]
    photos = request.get("fotos") or []
    if not isinstance(photos, list) or len(photos) > MAX_PHOTOS:
        raise ValueError(f"Máximo {MAX_PHOTOS} fotos por lote.")
    with LOCK:
        names = [_photo(p, identity) for p in photos]
        data = _load(LOTS, {})
        entry = {"fecha": datetime.now().strftime("%Y-%m-%d %H:%M"), "piezas_previstas": planned, "piezas_obtenidas": got,
                 "medidas": measures, "cata": cata, "notas": notes, "fotos": names}
        data.setdefault(identity, []).append(entry)
        data[identity] = data[identity][-100:]
        _save(LOTS, data)
    return {"lote": entry, "lotes": data[identity], "requisitos": requirements(identity)}


def lot_view(identity: str) -> dict:
    recipe = next((r for r in recipes() if str(r["id"]) == identity), None) if ID_PATTERN.fullmatch(identity) else None
    if recipe is None:
        raise ValueError("Esa ficha no está en el catálogo.")
    return {"id": identity, "plantilla": measure_template(recipe), "lotes": lots(identity),
            "requisitos": requirements(identity), "piezas_previstas": recipe.get("rendimiento_unidades", 8)}


def photo_path(identity: str, name: str) -> Path | None:
    if not ID_PATTERN.fullmatch(identity) or not re.fullmatch(r"[a-f0-9]{24}\.(jpg|png|webp)", name):
        return None
    path = LOT_DIR / identity / name
    return path if path.is_file() else None
