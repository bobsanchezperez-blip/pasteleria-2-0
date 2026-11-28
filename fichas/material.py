"""Glosario de material de pastelería y detección del material que pide cada ficha."""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

PATH = Path(__file__).resolve().parent / "material.json"


def plain(value: object) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(value).casefold()) if unicodedata.category(c) != "Mn")


@lru_cache(maxsize=1)
def data() -> dict:
    return json.loads(PATH.read_text(encoding="utf-8"))


def recipe_text(recipe: dict) -> str:
    parts = [recipe.get("nombre", ""), recipe.get("montaje", ""), recipe.get("acabado", ""), recipe.get("control", "")]
    parts += [str(c.get("nombre", "")) for c in recipe.get("capas", [])]
    for component in recipe.get("componentes", []):
        parts += [str(component.get("nombre", "")), str(component.get("proceso", ""))]
        parts += [str(row[0]) if isinstance(row, (list, tuple)) else str(row.get("name", "")) for row in component.get("ingredientes", [])]
    return plain(" ".join(parts))


def for_recipe(recipe: dict) -> list[dict]:
    """Material que se deduce de las técnicas de una ficha, en el orden del glosario."""
    text = recipe_text(recipe)
    return [m for m in data()["material"] if m["detectar"] != "$^" and re.search(plain(m["detectar"]), text)]
