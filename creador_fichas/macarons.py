"""Macarons: elaboraciones completas de ensayo para formación interna (solo lectura).

- Datos en fichas/macarons.json: cada receta lleva componentes con cantidades en gramos y proceso completo.
- Formulaciones propias de ensayo (no liberadas); referencias técnicas en texto, sin enlaces.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "fichas" / "macarons.json"
OBLIGATORIOS = ("id", "nombre", "subtitulo", "perfil", "metodo", "piezas", "alergenos", "componentes", "montaje", "control", "conservacion", "estado")


def _load() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def recetas() -> list[dict]:
    return _load()["recetas"]


def validar(receta: dict) -> None:
    for k in OBLIGATORIOS:
        if not receta.get(k):
            raise ValueError(f"{receta.get('id', '?')}: falta «{k}»")
    for c in receta["componentes"]:
        if not c.get("proceso") or not c.get("ingredientes"):
            raise ValueError(f"{receta['id']}: componente incompleto «{c.get('nombre')}»")
        for nombre, g in c["ingredientes"]:
            if not nombre or g <= 0:
                raise ValueError(f"{receta['id']}: ingrediente no válido en «{c['nombre']}»")


def overview() -> dict:
    d = _load()
    for r in d["recetas"]:
        validar(r)
        r["total_g"] = round(sum(g for c in r["componentes"] for _, g in c["ingredientes"]), 1)
    d["total"] = len(d["recetas"])
    return d


def vr_recipe(r: dict) -> dict:
    """Macaron en el formato de ficha de la VR (obrador): conchas + relleno como elaboraciones."""
    n = max(1, int(r["piezas"]))
    comps = [{"nombre": c["nombre"], "uso_g": round(sum(g for _, g in c["ingredientes"]), 1),
              "ingredientes": c["ingredientes"], "proceso": c["proceso"]} for c in r["componentes"]]
    total = sum(c["uso_g"] for c in comps)
    capas = [{"nombre": "Concha superior", "g": round(comps[0]["uso_g"] / n / 2, 1), "color": r["color_concha"]},
             {"nombre": "Relleno", "g": round(sum(c["uso_g"] for c in comps[1:]) / n, 1), "color": r["color_relleno"]},
             {"nombre": "Concha inferior", "g": round(comps[0]["uso_g"] / n / 2, 1), "color": r["color_concha"]}]
    return {"id": r["id"], "nombre": r["nombre"], "perfil": r["perfil"], "alergenos": r["alergenos"], "alergenos_lista": [],
            "capas": capas, "gramos_por_unidad": round(total / n, 1), "unidades": n, "componentes": comps,
            "montaje": r["montaje"], "control": r["control"], "imagen": None, "maridaje": None}
