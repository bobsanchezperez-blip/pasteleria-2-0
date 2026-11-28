"""Índice del buscador global de Pastelería 2.0.

Reúne en una sola lista lo que ya existe en los datos del proyecto (fichas, glosario y
cursos de la escuela) para que la barra superior pueda buscar en todo a la vez.
No añade ni infiere contenido: cada entrada copia campos que ya están en los datos.
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RECETAS = ROOT.parent / "fichas" / "recetas.json"
GLOSARIO = ROOT / "glosario.json"
MAX_TEXTO = 400


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, igual que hace el navegador al comparar."""
    plano = unicodedata.normalize("NFD", str(texto).casefold())
    return "".join(c for c in plano if unicodedata.category(c) != "Mn")


def _fichas(recetas: list) -> list[dict]:
    salida = []
    for receta in recetas:
        componentes = [str(c.get("nombre", "")) for c in receta.get("componentes", []) if isinstance(c, dict)]
        extra = " ".join([str(receta.get("perfil", "")), " ".join(componentes)])
        salida.append({
            "id": str(receta["id"]),
            "titulo": str(receta["nombre"]),
            "detalle": str(receta.get("subtitulo", "")),
            "texto": normalizar(extra)[:MAX_TEXTO],
        })
    return salida


def _glosario(terminos: list) -> list[dict]:
    salida = []
    for termino in terminos:
        alias = [str(a) for a in termino.get("alias", [])]
        salida.append({
            "titulo": str(termino["termino"]),
            "detalle": str(termino.get("categoria", "")),
            "texto": normalizar(" ".join(alias))[:MAX_TEXTO],
        })
    return salida


def _cursos(cursos: list) -> list[dict]:
    salida = []
    for curso in cursos:
        salida.append({
            "id": str(curso["id"]),
            "titulo": str(curso["titulo"]),
            "detalle": str(curso.get("nivel", "")),
            "texto": normalizar(str(curso.get("descripcion", "")))[:MAX_TEXTO],
        })
    return salida


def indice(recetas_path: Path = RECETAS, glosario_path: Path = GLOSARIO, cursos: list | None = None) -> dict:
    """Devuelve {"fichas": [...], "glosario": [...], "cursos": [...]} listo para enviar como JSON."""
    recetas = json.loads(recetas_path.read_text(encoding="utf-8"))["recetas"]
    terminos = json.loads(glosario_path.read_text(encoding="utf-8"))["terminos"]
    if cursos is None:
        try:
            import escuela
            cursos = escuela.courses()["cursos"]
        except (OSError, ValueError, KeyError):
            cursos = []
    return {"fichas": _fichas(recetas), "glosario": _glosario(terminos), "cursos": _cursos(cursos)}


def buscar(datos: dict, consulta: str, limite: int = 6) -> dict:
    """Misma búsqueda que hace la página (para pruebas): todas las palabras deben aparecer."""
    palabras = normalizar(consulta).split()
    resultado = {}
    for grupo, entradas in datos.items():
        encontrados = []
        for entrada in entradas:
            pajar = " ".join([normalizar(entrada.get("id", "")), normalizar(entrada["titulo"]),
                              normalizar(entrada.get("detalle", "")), entrada.get("texto", "")])
            if palabras and all(p in pajar for p in palabras):
                encontrados.append(entrada)
        resultado[grupo] = encontrados[:limite]
    return resultado
