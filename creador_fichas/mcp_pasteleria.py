"""Servidor MCP de Pastelería 2.0 (stdio, sin dependencias, sólo lectura).

Para BrainSpark, desde su chat:
  añade servidor mcp pasteleria: C:\\BRAIN_SPARK_LAB\\.venv\\Scripts\\python.exe C:\\BRAIN_SPARK_LAB\\products\\pasteleria_2_0\\creador_fichas\\mcp_pasteleria.py
  aprueba mcp pasteleria

Herramientas: buscar_fichas, ver_ficha, combinan, material, obrador. Ninguna modifica nada.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata

import cerebro

PROTOCOL = "2025-06-18"
READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}

TOOLS = [
    {"name": "buscar_fichas",
     "description": "Busca fichas de producción de Pastelería 2.0 (Bobmoulds) por nombre, sabor, ingrediente o técnica. Devuelve código, nombre, estado de ensayo y coincidencias.",
     "inputSchema": {"type": "object", "properties": {"texto": {"type": "string", "description": "Palabras a buscar, p. ej. 'maracuyá', 'glaseado espejo', 'pistacho'. Vacío lista todas."}}}},
    {"name": "ver_ficha",
     "description": "Ficha completa de Pastelería 2.0: componentes con gramos, procesos, montaje, aromas, alérgenos, material, estado y notas de lote.",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string", "description": "Código de la ficha, p. ej. P20-09"}}, "required": ["id"]}},
    {"name": "combinan",
     "description": "¿Combinan estos ingredientes? Afinidad aromática (FlavorDB2 si hay copia local) más clásicos y contrastes de la base de maridaje de Pastelería 2.0.",
     "inputSchema": {"type": "object", "properties": {"ingredientes": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 8}}, "required": ["ingredientes"]}},
    {"name": "material",
     "description": "Glosario de material de pastelería (utensilios y equipos, con fuentes de escuelas y pasteleros). Busca por texto o pide el material que necesita una ficha.",
     "inputSchema": {"type": "object", "properties": {"texto": {"type": "string"}, "ficha": {"type": "string", "description": "Código de ficha para obtener su material"}}}},
    {"name": "obrador",
     "description": "Estado del obrador: por ficha, si está en ensayo, probada o liberada, el molde vinculado, el ajuste de llenado y las últimas notas de lote.",
     "inputSchema": {"type": "object", "properties": {}}},
]
for _tool in TOOLS:
    _tool["annotations"] = READ_ONLY


def plain(text: object) -> str:
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", text.casefold()).strip()


def buscar_fichas(texto: str = "") -> dict:
    words = [w for w in plain(texto).split() if len(w) > 2]
    workshop = cerebro._workshop().get("fichas", {})
    hits = []
    for r in cerebro.recipes():
        blob = plain(cerebro.summary(r, long=True))
        found = [w for w in words if w in blob]
        if words and not found:
            continue
        info = workshop.get(str(r["id"]), {})
        hits.append({"id": r["id"], "nombre": cerebro.name(r), "estado": info.get("estado_texto", "En ensayo"),
                     "perfil": str(r.get("perfil", ""))[:160], "coincide": found, "_n": len(found)})
    hits.sort(key=lambda h: -h["_n"])
    for h in hits:
        h.pop("_n")
    return {"fichas": hits[:20], "total": len(hits)}


def ver_ficha(id: str) -> str:  # noqa: A002 - nombre del parámetro del esquema
    r = cerebro.recipe(str(id).strip())
    if r is None:
        raise ValueError("No existe la ficha " + str(id))
    info = cerebro._workshop().get("fichas", {}).get(str(r["id"]), {})
    return cerebro.summary(r, info, long=True)


def combinan(ingredientes: list) -> dict:
    names = [str(x)[:80] for x in (ingredientes or []) if str(x).strip()][:8]
    if len(names) < 2:
        raise ValueError("Hacen falta al menos dos ingredientes.")
    cerebro._fichas_path()
    import flavordb
    import maridaje
    return flavordb.combine(names, maridaje)


def material(texto: str = "", ficha: str = "") -> dict:
    cerebro._fichas_path()
    import material as glossary
    if ficha:
        r = cerebro.recipe(ficha.strip())
        if r is None:
            raise ValueError("No existe la ficha " + ficha)
        items = glossary.for_recipe(r)
    else:
        words = [w for w in plain(texto).split() if len(w) > 2]
        items = [m for m in glossary.data()["material"]
                 if not words or any(w in plain(m["nombre"] + " " + m["descripcion"] + " " + m.get("uso", "")) for w in words)]
    return {"material": [{k: m.get(k) for k in ("nombre", "categoria", "nivel", "descripcion", "uso", "comprar")} for m in items[:25]],
            "total": len(items)}


def obrador() -> dict:
    view = cerebro._workshop()
    out = []
    for identity, info in view.get("fichas", {}).items():
        mold = info.get("molde") or {}
        out.append({"id": identity, "estado": info.get("estado_texto"), "molde": mold.get("carpeta"),
                    "ajuste": info.get("ajuste"), "ultimas_notas": (info.get("notas") or [])[-3:]})
    return {"fichas": out, "moldes_en_carpeta": len(view.get("moldes", []))}


HANDLERS = {"buscar_fichas": buscar_fichas, "ver_ficha": ver_ficha, "combinan": combinan,
            "material": material, "obrador": obrador}


def handle(message: dict) -> dict | None:
    method, ident = message.get("method"), message.get("id")
    if ident is None:
        return None  # notificación
    if method == "initialize":
        result = {"protocolVersion": (message.get("params") or {}).get("protocolVersion") or PROTOCOL,
                  "capabilities": {"tools": {"listChanged": False}},
                  "serverInfo": {"name": "pasteleria", "version": "1.0"},
                  "instructions": "Datos de Pastelería 2.0 / Bobmoulds: fichas, maridaje, material y obrador. Sólo lectura."}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = message.get("params") or {}
        fn = HANDLERS.get(params.get("name"))
        if fn is None:
            return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32602, "message": "Herramienta desconocida"}}
        try:
            value = fn(**(params.get("arguments") or {}))
            text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
            result = {"content": [{"type": "text", "text": text}], "isError": False}
        except Exception as error:  # el error vuelve a BrainSpark como texto, el servidor sigue vivo
            result = {"content": [{"type": "text", "text": f"Error: {error}"}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": "Método no soportado"}}
    return {"jsonrpc": "2.0", "id": ident, "result": result}


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    stdin = open(sys.stdin.fileno(), encoding="utf-8", errors="replace", closefd=False)
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            reply = handle(json.loads(line))
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON no válido"}}
        if reply is not None:
            sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
