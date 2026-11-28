"""Maridaje (foodpairing) de las fichas de Pastelería 2.0.

Detecta los ingredientes de sabor de una ficha, calcula su rueda de familias de
aroma (ponderada por gramos), los puentes aromáticos entre ellos, las
combinaciones clásicas presentes, el equilibrio de gustos y texturas, y
propone ingredientes para variar. Los compuestos son orientativos: el
foodpairing se usa como herramienta creativa, no como garantía de que guste.
"""

from __future__ import annotations

import html
import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

KB_PATH = Path(__file__).resolve().parent / "maridaje.json"
NEUTRAL = re.compile(r"manteca de cacao|mantequilla de cacao|cacao en polvo para decorar|agua|azucar(?! moreno)|glucosa|dextrosa|"
                     r"gelatina|pectina|agar|harina(?! de almendra| de avellana| de pistacho)|levadura|sorbitol|isomalt")
TEXTURES = (
    ("crujiente", "Crujiente", r"crujiente|sable|streusel|feuilletine|crumble|galleta|tuile|croquant|nougatine"),
    ("aireado", "Aireado", r"mousse|chantilly|espuma|bavaroise|bavaresa|merengue|montad"),
    ("cremoso", "Cremoso", r"cremoso|cremeux|ganache|curd|crema|pastelera|namelaka"),
    ("jugoso", "Jugoso o gelificado", r"gel\b|gelee|confit|compota|inserto|coulis|mermelada|jalea|pate de fruit"),
    ("tierno", "Bizcocho tierno", r"biscuit|bizcocho|genoise|joconde|financier|dacquoise|brownie|bizcochito"),
    ("brillo", "Glaseado", r"glaseado|espejo|glase|ganache montada de cobertura"),
)
TASTES = {"dulce": "Dulce", "acido": "Ácido", "amargo": "Amargo", "salado": "Salado", "graso": "Graso", "picante": "Picante", "fresco": "Fresco"}
BASE = {"nata", "mantequilla"}  # dan cuerpo, pero rara vez son el protagonista
# Peso relativo en la rueda: la base láctea y el chocolate blanco de glaseados pesan mucho en gramos y poco en sabor
DAMPING = {"nata": 0.3, "mantequilla": 0.3, "chocolate_blanco": 0.55, "yogur": 0.6}


def plain(value: object) -> str:
    text = unicodedata.normalize("NFD", str(value).casefold())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


@lru_cache(maxsize=1)
def kb() -> dict:
    data = json.loads(KB_PATH.read_text(encoding="utf-8"))
    data["by_id"] = {i["id"]: i for i in data["ingredientes"]}
    data["fam_by_id"] = {f["id"]: f for f in data["familias"]}
    patterns = []
    for item in data["ingredientes"]:
        for key in item["claves"]:
            patterns.append((len(key), re.compile(r"\b" + re.escape(plain(key)) + r"(?:s|es)?\b"), item["id"]))
    data["patterns"] = [(rx, ident) for _, rx, ident in sorted(patterns, key=lambda p: -p[0])]
    data["classic_pairs"] = {frozenset((c["a"], c["b"])): c for c in data["clasicos"]}
    return data


def detect(text: str) -> list[str]:
    """Ingredientes de sabor nombrados en un texto, en orden de aparición y sin repetir."""
    source = NEUTRAL.sub(" ", plain(text))
    claimed: list[tuple[int, int, str]] = []
    for rx, ident in kb()["patterns"]:
        for m in rx.finditer(source):
            if any(m.start() < e and m.end() > s for s, e, _ in claimed):
                continue
            claimed.append((m.start(), m.end(), ident))
    seen, ordered = set(), []
    for _, _, ident in sorted(claimed):
        if ident not in seen:
            seen.add(ident)
            ordered.append(ident)
    return ordered


def shared(a: str, b: str) -> list[str]:
    items = kb()["by_id"]
    return sorted(set(items[a]["compuestos"]) & set(items[b]["compuestos"]))


def pair_reason(a: str, b: str) -> dict | None:
    """Por qué combinan dos ingredientes, si la base lo sabe."""
    data = kb()
    classic = data["classic_pairs"].get(frozenset((a, b)))
    common = shared(a, b)
    if classic:
        return {"principio": classic["principio"], "texto": classic["texto"], "compuestos": common}
    if common:
        return {"principio": "aroma", "texto": "Comparten " + ", ".join(common) + ".", "compuestos": common}
    return None


def analyze(recipe: dict) -> dict:
    data = kb()
    weights: dict[str, float] = {}
    for component in recipe.get("componentes", []):
        for row in component.get("ingredientes", []):
            name, grams = (row[0], row[1]) if isinstance(row, (list, tuple)) else (row.get("name", ""), row.get("g", 0))
            for ident in detect(name):
                weights[ident] = weights.get(ident, 0.0) + float(grams or 0) * DAMPING.get(ident, 1.0)
    titles = " · ".join([str(recipe.get("nombre", ""))] + [str(c.get("nombre", "")) for c in recipe.get("capas", [])]
                        + [str(c.get("nombre", "")) for c in recipe.get("componentes", [])])
    named = detect(str(recipe.get("nombre", "")) + " · " + str(recipe.get("perfil", ""))[:160])
    peak_weight = max(weights.values(), default=0.0) or 20.0
    for ident in detect(titles):
        weights.setdefault(ident, 0.0)
    for ident in named:  # el sabor que da nombre a la pieza es protagonista aunque pese poco
        weights[ident] = weights.get(ident, 0.0) + 0.35 * peak_weight
    present = sorted(weights, key=lambda i: (i not in named, -weights[i]))
    flavor = [i for i in present if i not in BASE and data["by_id"][i]["familias"]] or present

    families = {f["id"]: 0.0 for f in data["familias"]}
    for ident in present:
        fams = data["by_id"][ident]["familias"]
        for fam in fams:
            families[fam] += weights[ident] / len(fams)
    total = sum(families.values()) or 1.0
    families = {k: round(v / total, 3) for k, v in families.items()}
    dominant = [k for k, v in sorted(families.items(), key=lambda kv: -kv[1]) if v >= 0.12][:3]

    main = flavor[:6]
    bridges, classics = [], []
    for i, a in enumerate(main):
        for b in main[i + 1:]:
            classic = data["classic_pairs"].get(frozenset((a, b)))
            if classic:
                classics.append({"a": data["by_id"][a]["nombre"], "b": data["by_id"][b]["nombre"],
                                 "principio": classic["principio"], "texto": classic["texto"]})
            common = shared(a, b)
            if common:
                bridges.append({"a": data["by_id"][a]["nombre"], "b": data["by_id"][b]["nombre"], "compuestos": common})
    bridges.sort(key=lambda b: -len(b["compuestos"]))

    tastes = set()
    for ident in present:
        tastes.update(data["by_id"][ident]["gustos"])
    if any(data["by_id"][i]["familias"] for i in present) and not tastes & {"dulce"}:
        tastes.add("dulce")  # toda pieza de pastelería lleva azúcar
    layer_text = plain(" ".join(str(c.get("nombre", "")) for c in recipe.get("capas", []) + recipe.get("componentes", [])))
    textures = [label for key, label, rx in TEXTURES if re.search(rx, layer_text)]

    advice = []
    acids = [data["by_id"][i]["nombre"] for i in flavor if "acido" in data["by_id"][i]["gustos"]]
    fats = [data["by_id"][i]["nombre"] for i in present if "graso" in data["by_id"][i]["gustos"]]
    bitter = [data["by_id"][i]["nombre"] for i in present if "amargo" in data["by_id"][i]["gustos"]]
    if acids and fats:
        advice.append({"tipo": "ok", "texto": f"La acidez de {acids[0].lower()} compensa la grasa de {fats[0].lower()}."})
    elif not acids:
        advice.append({"tipo": "mejora", "texto": "No hay un punto ácido claro: una fruta ácida o un cítrico daría frescura y equilibraría el dulzor."})
    if bitter:
        advice.append({"tipo": "ok", "texto": f"El amargor de {bitter[0].lower()} equilibra el dulzor del conjunto."})
    if "Crujiente" not in textures:
        advice.append({"tipo": "mejora", "texto": "No hay textura crujiente: un sablé, un streusel o un crujiente de frutos secos daría contraste."})
    else:
        advice.append({"tipo": "ok", "texto": "Hay contraste de texturas: el crujiente se opone a las capas cremosas."})
    top = max(families.values()) if families else 0
    if top >= 0.6 and dominant:
        name = data["fam_by_id"][dominant[0]]["nombre"].lower()
        advice.append({"tipo": "mejora", "texto": f"Perfil muy concentrado en la familia {name}: un contraste de otra familia daría más profundidad."})
    elif len([v for v in families.values() if v >= 0.12]) >= 4:
        advice.append({"tipo": "mejora", "texto": "Perfil con muchas familias a la vez: cuida que haya un sabor protagonista claro."})

    # Sugerencias para variar: ingredientes que no están y encajan con los principales
    scores = []
    for item in data["ingredientes"]:
        ident = item["id"]
        if ident in weights or ident in BASE or not item["familias"]:
            continue
        score, reasons = 0.0, []
        for k, main_id in enumerate(main[:3]):
            reason = pair_reason(main_id, ident)
            if reason:
                bonus = (2.5 if reason["principio"] != "aroma" else 1.0) + 0.5 * len(reason["compuestos"])
                score += bonus / (1 + k * 0.5)
                reasons.append(data["by_id"][main_id]["nombre"] + ": " + reason["texto"])
        if not acids and "acido" in item["gustos"]:
            score += 1.5
            reasons.append("Aporta el punto ácido que falta.")
        if score > 0:
            scores.append((score, {"id": ident, "nombre": item["nombre"], "motivo": reasons[0]}))
    scores.sort(key=lambda s: -s[0])
    return {
        "ingredientes": [{"id": i, "nombre": data["by_id"][i]["nombre"], "peso": round(weights[i], 1)} for i in present],
        "principales": [data["by_id"][i]["nombre"] for i in main],
        "familias": families,
        "dominantes": [data["fam_by_id"][f]["nombre"] for f in dominant],
        "dominantes_id": dominant,
        "puentes": bridges[:4],
        "clasicos": classics[:4],
        "gustos": [TASTES[t] for t in TASTES if t in tastes],
        "texturas": textures,
        "equilibrio": advice,
        "sugerencias": [s for _, s in scores[:4]],
    }


def wheel_svg(families: dict[str, float], size: int = 220, stroke: str = "#9b593d", grid: str = "#d9c9b8",
              text: str = "#5d3a26", fill_opacity: float = 0.28, label: str = "Rueda de aromas") -> str:
    """Rueda (radar) de las diez familias de aroma, ponderada por gramos."""
    fams = kb()["familias"]
    n, c, r = len(fams), size / 2, size / 2 - 42
    peak = max(families.values()) if families and max(families.values()) > 0 else 1
    def point(i: int, value: float) -> tuple[float, float]:
        a = -math.pi / 2 + 2 * math.pi * i / n
        return c + math.cos(a) * r * value, c + math.sin(a) * r * value
    pad = 26
    parts = [f'<svg class="aroma-wheel" viewBox="{-pad} 0 {size + 2 * pad} {size}" width="{size + 2 * pad}" height="{size}" role="img" aria-label="{html.escape(label, quote=True)}">']
    for ring in (0.33, 0.66, 1.0):
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (point(i, ring) for i in range(n)))
        parts.append(f'<polygon points="{pts}" fill="none" stroke="{grid}" stroke-width="1"/>')
    for i, fam in enumerate(fams):
        x, y = point(i, 1.0)
        parts.append(f'<line x1="{c}" y1="{c}" x2="{x:.1f}" y2="{y:.1f}" stroke="{grid}" stroke-width="1"/>')
        lx, ly = point(i, 1.22)
        anchor = "middle" if abs(lx - c) < 8 else ("start" if lx > c else "end")
        parts.append(f'<text x="{lx:.1f}" y="{ly + 3:.1f}" font-size="9.5" text-anchor="{anchor}" fill="{text}" font-family="Arial,sans-serif">'
                     f'{html.escape(fam["nombre"].split(" y ")[0])}</text>')
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (point(i, (families.get(f["id"], 0) / peak) ** 0.5) for i, f in enumerate(fams)))
    parts.append(f'<polygon points="{pts}" fill="{stroke}" fill-opacity="{fill_opacity}" stroke="{stroke}" stroke-width="2" stroke-linejoin="round"/>')
    for i, f in enumerate(fams):
        v = families.get(f["id"], 0)
        if v > 0:
            x, y = point(i, (v / peak) ** 0.5)
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="{f["color"]}" stroke="#fff" stroke-width="1"/>')
    parts.append("</svg>")
    return "".join(parts)


def companions(ident: str) -> dict:
    """Para el buscador: acompañantes de un ingrediente, agrupados por principio."""
    data = kb()
    groups: dict[str, list] = {"aroma": [], "clasico": [], "contraste": []}
    base = data["by_id"][ident]
    for other in data["ingredientes"]:
        if other["id"] == ident:
            continue
        classic = data["classic_pairs"].get(frozenset((ident, other["id"])))
        common = shared(ident, other["id"])
        if classic:
            groups["clasico"].append({"id": other["id"], "nombre": other["nombre"], "principio": classic["principio"], "texto": classic["texto"]})
        if common:
            groups["aroma"].append({"id": other["id"], "nombre": other["nombre"], "compuestos": common})
        for rule in data["contrastes"]:
            if rule["si"] in base["gustos"] and rule["busca"] in other["gustos"] and not classic:
                groups["contraste"].append({"id": other["id"], "nombre": other["nombre"], "texto": rule["texto"]})
                break
    groups["aroma"].sort(key=lambda x: -len(x["compuestos"]))
    return groups
