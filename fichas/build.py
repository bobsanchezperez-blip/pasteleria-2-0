"""Genera fichas de producción imprimibles a partir de recetas.json."""

from __future__ import annotations

import base64
import html
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
import sys  # noqa: E402
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
try:
    import maridaje  # noqa: E402
except ImportError:  # copia aislada de build.py sin el motor de maridaje: las fichas se generan sin esa sección
    maridaje = None
try:
    import flavordb  # noqa: E402
except ImportError:
    flavordb = None
try:
    import material  # noqa: E402
except ImportError:
    material = None


def tools(recipe: dict) -> str:
    """Material que piden las técnicas de la ficha, agrupado por categoría."""
    if material is None:
        return ""
    try:
        items = material.for_recipe(recipe)
        names = {c["id"]: c["nombre"] for c in material.data()["categorias"]}
    except (OSError, ValueError, KeyError):
        return ""
    if not items:
        return ""
    groups = {}
    for item in items:
        groups.setdefault(item["categoria"], []).append(item)
    rows = "".join(f'<div class="tool-group"><b>{e(names[cat])}</b> '
                   + " · ".join(f'<span class="tool{" key" if i["nivel"] == "imprescindible" else ""}">{e(i["nombre"])}</span>' for i in group)
                   + '</div>' for cat, group in groups.items())
    return ('<section class="tools-needed" aria-label="Material necesario"><h3>Material necesario</h3>'
            f'<div class="tool-list">{rows}</div><p class="small">Deducido de las técnicas de la ficha. '
            'Descripción y fuentes de cada elemento en la pestaña Material del catálogo.</p></section>')

DATA = json.loads((ROOT / "recetas.json").read_text(encoding="utf-8"))


def e(value: object) -> str:
    return html.escape(str(value), quote=True)


# Alérgenos que se detectan en el texto declarado. Es deliberadamente conservador:
# si el texto menciona un alérgeno (aunque sea como traza posible), se marca.
ALLERGENS = (
    ("gluten", "Gluten", r"gluten|trigo|harina|barquillo|feuilletine"),
    ("huevo", "Huevo", r"huevo"),
    ("leche", "Leche", r"leche|lact|mantequilla|nata"),
    ("cascara", "Frutos de cáscara", r"frutos de c[aá]scara|almendra|avellana|pistacho|nuez|nueces|anacardo|macadamia|pecana"),
    ("soja", "Soja", r"soja|lecitina"),
    ("cacahuete", "Cacahuete", r"cacahuete"),
)
PALETTE = ("#e7b98a", "#f3dfc3", "#c98b5b", "#efcfae", "#a8764f", "#dcb48f")


def allergens(text: str) -> list[tuple[str, str]]:
    import re
    low = str(text).casefold()
    return [(key, label) for key, label, pattern in ALLERGENS if re.search(pattern, low)]


def display_name(value: object) -> str:
    """Nombre legible: sin puntuación final y con mayúscula inicial (no cambia el dato)."""
    name = str(value).strip().rstrip(";,. ")
    return name[:1].upper() + name[1:]


def finish_text(value: object) -> str:
    import re
    return re.sub(r"\s*Molde declarado:\s*$", "", str(value)).strip() or "Por validar en obrador."


def caption(image: dict) -> str:
    import re
    text = str(image.get("descripcion", ""))
    looks_like_file = bool(re.search(r"\.(png|jpe?g|webp)$", text, re.I)) or (" " not in text and "_" in text)
    return e(image.get("tipo", "Imagen")) + ("" if looks_like_file or not text else " · " + e(text))


def fmt(grams: float) -> str:
    """Formato de gramos: enteros con separador de miles; menos de 20 g con un decimal (gelificantes, sal)."""
    if grams < 20 and round(grams, 1) != round(grams):
        return f"{grams:.1f}".replace(".", ",")
    return f"{round(grams):,}".replace(",", ".")


def check() -> None:
    assert len(DATA["recetas"]) >= 6
    ids = set()
    for recipe in DATA["recetas"]:
        assert recipe["id"] not in ids
        ids.add(recipe["id"])
        assert sum(layer["g"] for layer in recipe["capas"]) == recipe["gramos_por_unidad"]
        assert len(recipe["capas"]) == len(recipe["componentes"])
        units = recipe.get("rendimiento_unidades", DATA["rendimiento_unidades"])
        assert isinstance(units, int) and 1 <= units <= 100
        assert sorted(c["uso_g"] for c in recipe["componentes"]) == sorted(
            layer["g"] * units for layer in recipe["capas"]
        )
        for component in recipe["componentes"]:
            total = sum(g for _, g in component["ingredientes"])
            assert total >= component["uso_g"], (recipe["id"], component["nombre"])
            assert component["uso_g"] > 0


def photo_img(im: dict, recipe: dict) -> str:
    """Foto de una ficha. Se carga sólo al mostrarse (las demás fichas están ocultas) y su texto alternativo
    nunca es un nombre de archivo: si la descripción guardada lo es, se describe por la ficha a la que pertenece."""
    alt = str(im["descripcion"])
    if re.search(r"\.(png|jpe?g|webp)$", alt.strip(), re.I):
        alt = "Imagen de referencia de " + display_name(recipe["nombre"])
    return f'<img class="photo" loading="lazy" decoding="async" src="{e(im["ruta"])}" alt="{e(alt)}">'


def photo(recipe: dict, idx: int) -> str:
    if "imagenes" in recipe:
        return '<div class="photo-gallery">' + ''.join(
            f'<figure>{photo_img(im, recipe)}'
            f'<figcaption>{caption(im)}</figcaption></figure>'
            for im in recipe["imagenes"]
        ) + '</div>'
    x, y, width, height = recipe["foto"]
    return (f'<svg class="photo" viewBox="{x} {y} {width} {height}" '
            f'role="img" aria-label="Recorte conceptual: {e(recipe["nombre"])}">'
            '<image href="cartel_referencia.jpeg" x="0" y="0" width="1024" height="1536"/>'
            '</svg>')


def layer_ink(color: str) -> str:
    """Estilo extra para el texto de una capa: blanco o negro cuando el texto oscuro no alcanza contraste 4,5:1 sobre ese color."""
    match = re.fullmatch(r"#([0-9a-fA-F]{6})", str(color).strip())
    if not match:
        return ""
    def luminance(hexa: str) -> float:
        parts = [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    back = luminance(match.group(1))
    def contrast(ink: str) -> float:
        a, b = sorted((back, luminance(ink)), reverse=True)
        return (a + 0.05) / (b + 0.05)
    if contrast("241b14") >= 4.5:
        return ""  # el texto oscuro de siempre ya se lee
    best = max(("ffffff", "000000"), key=contrast)
    return ";color:#" + ("fff" if best == "ffffff" else "000")


def diagram(recipe: dict) -> str:
    rows = []
    same = len({layer["color"] for layer in recipe["capas"]}) == 1 and len(recipe["capas"]) > 1
    for n, layer in enumerate(recipe["capas"]):
        color = PALETTE[n % len(PALETTE)] if same else layer["color"]
        rows.append(f'<div class="layer" style="--layer:{e(color)}{layer_ink(color)}">'
                    f'<span>{e(layer["nombre"])}</span><strong><span class="scale" data-g="{layer["g"]}" data-per-piece="1">{layer["g"]}</span> g</strong></div>')
    return '<div class="cut" aria-label="Sección esquemática, de exterior a base">' + ''.join(rows) + '</div>'


def component(c: dict, n: int) -> str:
    total = sum(g for _, g in c["ingredientes"])
    num = lambda g: f'<span class="scale" data-g="{g}">{fmt(g)}</span>'
    ingredients = ''.join(f'<tr><td>{e(name)}</td><td>{num(g)} g</td></tr>' for name, g in c["ingredientes"])
    return f'''<div class="component">
      <div class="component-head"><h4>{n:02d}. {e(c['nombre'])}</h4><span>Fórmula {num(total)} g · aplicación {num(c['uso_g'])} g / <span class="pieces">{c.get('unidades', 8)}</span> uds.</span></div>
      <table><thead><tr><th>Ingrediente</th><th>Peso</th></tr></thead><tbody>{ingredients}<tr class="total"><td>Total teórico de ingredientes</td><td>{num(total)} g</td></tr></tbody></table>
      <p><b>Proceso:</b> {e(c['proceso'])}</p>
      <p class="yield">Margen teórico para recorte, merma y dosificación: {num(total - c['uso_g'])} g. Pesar el rendimiento real; no suponer que la cocción conserva la masa.</p>
    </div>'''


PRINCIPLE_LABELS = {"aroma": "Aroma compartido", "similitud": "Similitud", "contraste": "Contraste",
                    "modulacion": "Modulación", "tradicion": "Tradición", "emergencia": "Emergencia"}


def pairing(recipe: dict) -> str:
    """Sección de maridaje: rueda de aromas, por qué funciona, equilibrio y variaciones."""
    if maridaje is None:
        return ""
    try:
        a = maridaje.analyze(recipe)
    except (OSError, ValueError, KeyError):
        return ""
    if not a["ingredientes"]:
        return ""
    compounds = maridaje.kb()["compuestos"]
    reasons = [f'<li><span class="principle">{e(PRINCIPLE_LABELS.get(c["principio"], c["principio"]))}</span>'
               f'<b>{e(c["a"])} + {e(c["b"])}:</b> {e(c["texto"])}</li>' for c in a["clasicos"]]
    known = {(c["a"], c["b"]) for c in a["clasicos"]}
    reasons += [f'<li><span class="principle">Aroma compartido</span><b>{e(b["a"])} + {e(b["b"])}:</b> comparten '
                + ", ".join(f'{e(x)} <span class="cnote">({e(compounds.get(x, ""))})</span>' for x in b["compuestos"]) + '</li>'
                for b in a["puentes"] if (b["a"], b["b"]) not in known][:max(0, 5 - len(reasons))]
    if not reasons:
        reasons = ['<li>No hay combinaciones registradas entre sus sabores principales: es una propuesta abierta para validar en cata.</li>']
    chips = "".join(f'<span class="chip taste">{e(t)}</span>' for t in a["gustos"]) + "".join(f'<span class="chip texture">{e(t)}</span>' for t in a["texturas"])
    advice = "".join(f'<li class="{e(x["tipo"])}">{e(x["texto"])}</li>' for x in a["equilibrio"])
    ideas = "".join(f'<li><b>{e(x["nombre"])}</b> · {e(x["motivo"])}</li>' for x in a["sugerencias"])
    dominant = " · ".join(a["dominantes"]) or "sin dato"
    flavor_db = ""
    if flavordb is not None and flavordb.load_cache():
        try:
            combo = flavordb.combine(a["principales"][:4], maridaje)
            pairs = sorted((p for p in combo["parejas"] if p.get("compartidas") and p.get("nivel") in ("alta", "media", "baja")),
                           key=lambda p: -p["compartidas"])[:3]
            if pairs:
                flavor_db = ('<h4>Según FlavorDB2</h4><ul class="reasons">' + "".join(
                    f'<li><b>{e(p["a"])} + {e(p["b"])}:</b> comparten {p["compartidas"]} {"molécula" if p["compartidas"] == 1 else "moléculas"} de aroma'
                    + (f' <span class="cnote">({e(", ".join(p.get("notas_comunes", [])[:4]))})</span>' if p.get("notas_comunes") else "")
                    + '</li>' for p in pairs) + '</ul>')
        except (OSError, ValueError, KeyError):
            flavor_db = ""
    return (f'<section class="pairing" aria-label="Maridaje"><h3>Maridaje y equilibrio</h3><div class="pairing-grid">'
            f'<figure>{maridaje.wheel_svg(a["familias"], label="Rueda de aromas de " + display_name(recipe["nombre"]))}'
            f'<figcaption>Aroma dominante: <b>{e(dominant)}</b><br>Sabores principales: {e(", ".join(a["principales"][:5]))}</figcaption></figure>'
            f'<div><h4>Por qué funciona</h4><ul class="reasons">{"".join(reasons)}</ul>{flavor_db}'
            f'<h4>Equilibrio de gustos y texturas</h4><div class="chips-row">{chips}</div><ul class="advice">{advice}</ul>'
            + (f'<h4>Para variar</h4><ul class="ideas">{ideas}</ul>' if ideas else "")
            + '</div></div><p class="small">Foodpairing orientativo: los compuestos de aroma ayudan a descubrir combinaciones, '
              'pero no garantizan que gusten. Validar siempre en cata.</p></section>')


def page(recipe: dict, idx: int) -> str:
    units = recipe.get("rendimiento_unidades", DATA["rendimiento_unidades"])
    editor = recipe.get("editor") or {}
    volume = recipe.get("volumen_ml") or editor.get("volume") or 0
    volume_meta = f" · {e(volume)} ml/ud" if volume else ""
    storage = editor.get("storage") or "por determinar mediante validación APPCC/vida útil del obrador. Esta ficha no asigna caducidad."
    pieces = ''.join(component({**c, "unidades": units}, n) for n, c in enumerate(recipe["componentes"], 1))
    chips = ''.join(f'<span class="allergen">{e(label)}</span>' for _, label in allergens(recipe['alergenos'])) or '<span class="allergen none">Alérgenos por revisar</span>'
    image_note = ("Imágenes declaradas en la ficha; su etiqueta distingue referencia visual de foto del lote. "
                  "Una foto no verifica por sí sola la fórmula." if "imagenes" in recipe else
                  "Imagen del cartel aportado por el usuario. Referencia visual conceptual; no es fotografía de esta fórmula ya elaborada.")
    return f'''<section class="sheet" id="{e(recipe['id'])}" data-title="{e(display_name(recipe['nombre']))}" data-units="{units}">
      <div class="eyebrow">BOBMOULDS · PASTELERÍA 2.0 <span>FICHA {e(recipe['id'])} · REV. 0.1 · ENSAYO</span></div>
      <h2>{e(display_name(recipe['nombre']))}</h2><p class="subtitle">{e(recipe['subtitulo'])}</p>
      <div class="facts"><span><b class="pieces">{units}</b> piezas</span><span><b>{recipe['gramos_por_unidad']} g</b> por pieza</span><span><b>{len(recipe['componentes'])}</b> elaboraciones</span><span class="allergen-list" aria-label="Alérgenos previstos">{chips}</span></div>
      <div class="hero">{photo(recipe, idx)}<div class="hero-notes"><p><b>{e(image_note)}</b></p><p><b>Perfil:</b> {e(recipe['perfil'])}</p><p><b>Formato de ensayo:</b> {units} piezas de {recipe['gramos_por_unidad']} g de masa aplicada{volume_meta} antes de pérdidas de glaseado y decoración. Medir el volumen útil del molde real antes de dosificar.</p><p><b>Acabado:</b> {e(finish_text(recipe['acabado']))}</p><div class="obrador-info" hidden></div></div></div>
      <div class="twocol"><div><h3>Sección propuesta</h3><p class="small">Lectura de exterior / superficie hacia la base. Esquema técnico, no corte fotografiado.</p>{diagram(recipe)}</div><div><h3>Ruta de producción</h3><ol class="route"><li><b>D−1:</b> pesar, preparar bizcocho/base e inserto; enfriar y congelar inserto.</li><li><b>D−1:</b> preparar glaseado y dejar reposar cubierto en frío.</li><li><b>D0:</b> preparar mousse; montar con inserto congelado y base. Congelar hasta núcleo firme.</li><li><b>D+1:</b> desmoldar, glasear; descongelar en refrigeración y controlar la pieza antes de servir.</li></ol></div></div>
      <h3>Fórmulas — todos los pesos en gramos</h3><div class="scaler"><label>Calcular para <input type="number" class="scale-input" min="1" max="500" step="1" value="{units}" inputmode="numeric" aria-label="Número de piezas"> piezas</label><span class="scale-quick"><button type="button" data-mult="1">×1</button><button type="button" data-mult="2">×2</button><button type="button" data-mult="3">×3</button></span><span class="scale-note" aria-live="polite"></span></div>
      <p class="small">Cada fórmula es un lote de trabajo; la columna “aplicación” fija lo que se dosifica en las <span class="pieces">{units}</span> piezas. Al escalar, los gramos se multiplican en proporción: revisa en obrador gelificantes, levaduras y tiempos, que no siempre escalan igual. El excedente teórico no equivale a rendimiento garantizado.</p>
      <div class="components">{pieces}</div>
      {pairing(recipe)}
      {tools(recipe)}
      <div class="bottom-grid"><div><h3>Montaje y puntos críticos</h3><p>{e(recipe['montaje'])}</p><p><b>Aceptación sensorial:</b> {e(recipe['control'])}</p></div><div><h3>Trazabilidad y seguridad</h3><p><b>Alérgenos previstos:</b> {e(recipe['alergenos'])}</p><p>Registrar lote de cada ingrediente, temperatura de recepción, tiempo fuera de frío, limpieza del molde, núcleo en congelación, temperatura de descongelado y responsable.</p><p><b>Vida útil comercial:</b> {e(storage)}</p></div></div>
      <div class="checks">Lote: __________ &nbsp; Fecha: __________ &nbsp; Molde/cavidad: __________ &nbsp; Peso real/u: __________ g &nbsp; Responsable: __________<br>□ Dimensiones verificadas &nbsp; □ Alérgenos verificados &nbsp; □ Trazabilidad completa &nbsp; □ Foto real añadida &nbsp; □ Liberación autorizada</div>
    </section>'''


def blank() -> str:
    return ('''<section class="sheet blank" id="plantilla">
      <div class="eyebrow">BOBMOULDS · PASTELERÍA 2.0 <span>PLANTILLA REUTILIZABLE</span></div><h2>Nueva elaboración</h2>
      <p>Ficha ID: __________ &nbsp; Versión: __________ &nbsp; Fecha: __________ &nbsp; Responsable: __________</p>
      <p>Nombre: ____________________ &nbsp; Perfil de sabor: ____________________ &nbsp; Unidades: ______ &nbsp; Peso por unidad: ______ g</p>
      <div class="blank-photo">Insertar aquí fotografía real de la pieza elaborada y su lote. No sustituirla por el render conceptual en documentación comercial.</div>
      <h3>Sección / capas</h3><table><thead><tr><th>Orden exterior → base</th><th>Sabor y textura</th><th>g/unidad</th><th>g/lote</th></tr></thead><tbody>'''
      + ''.join('<tr><td>________________</td><td>________________</td><td>______</td><td>______</td></tr>' for _ in range(6)) + '''</tbody></table>
      <h3>Fórmulas</h3><p>Para cada componente, registrar ingrediente, peso en gramos, temperatura, tiempo, rendimiento real, merma y lote.</p>
      <table><thead><tr><th>Componente / ingrediente</th><th>g</th><th>Proceso y control</th></tr></thead><tbody>'''
      + ''.join('<tr><td>________________</td><td>______</td><td>________________________________</td></tr>' for _ in range(12)) + '''</tbody></table>
      <h3>Controles antes de liberar</h3><p>Molde alimentario / uso declarado: __________ · Alérgenos: __________ · Trazabilidad: __________ · Frío: __________ · Vida útil validada: __________ · Foto real: __________</p>
    </section>''')


STYLE = r'''<style>
@page{size:A4;margin:12mm}*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#d8d0c6;color:#242321;font-family:Arial,Helvetica,sans-serif;line-height:1.4}a{color:#954f36}[hidden]{display:none!important}.toolbar{position:sticky;top:0;background:#242321;color:#fff;padding:10px clamp(10px,3vw,34px);z-index:9;display:flex;gap:9px;align-items:center;box-shadow:0 4px 18px #0003}.toolbar button{border:1px solid #bb8a67;border-radius:6px;background:#e7aa72;color:#242321;padding:9px 13px;font:700 .82rem/1 Arial,sans-serif;cursor:pointer}.toolbar button.secondary{background:transparent;color:#fff}.toolbar button:disabled{opacity:.35;cursor:not-allowed}.book-position{min-width:0;flex:1;text-align:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font:700 .82rem/1.2 Georgia,serif;color:#f6e9dc}.cover,.sheet{width:min(calc(100% - 32px),1080px);margin:26px auto;padding:42px 48px;background:#fffdf9;box-shadow:0 16px 45px #38291e24;border:1px solid #d1c2b6}.cover{background:#242321;color:white;border-radius:5px 17px 17px 5px;box-shadow:0 18px 48px #24180f38,12px 0 #ad7550 inset}.cover h1{font-size:4rem;font-weight:300;letter-spacing:.08em;margin:20px 0 0}.cover h1 span{color:#e0a271}.cover p{max-width:700px}.cover-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:35px 0}.cover-grid a{color:white;border:1px solid #777;padding:18px;text-decoration:none}.cover-grid a:hover{background:#39332e}.cover-grid strong{display:block}.note{border-left:4px solid #dd9a69;padding:10px 15px;background:#f8f1e9;color:#282522}.cover .note{background:#34302c;color:#eee}.eyebrow{display:flex;flex-wrap:wrap;gap:6px 16px;justify-content:space-between;font-size:.72rem;font-weight:bold;letter-spacing:.18em;color:#9b593d;border-bottom:2px solid #ca9472;padding-bottom:10px}.sheet h2{font:400 2.55rem/1.1 Georgia,"Times New Roman",serif;margin:18px 0 0}.subtitle{font-size:1.13rem;color:#865b48;margin-top:2px}.hero{display:grid;grid-template-columns:37% 1fr;gap:23px;margin:20px 0}.photo-gallery{display:grid;gap:12px}.photo-gallery figure{margin:0}.photo-gallery figcaption{font-size:.72rem;color:#685c56}.photo{width:100%;height:280px;object-fit:cover;background:#272523;border-radius:6px}.hero-notes{background:#f7f3ef;padding:15px}.hero-notes p{margin:0 0 12px}.twocol,.bottom-grid{display:grid;grid-template-columns:1fr 1fr;gap:24px}.sheet h3{font-size:1.18rem;margin:21px 0 9px;color:#76462f;border-bottom:1px solid #e6d3c4;padding-bottom:5px}.small,.yield{font-size:.8rem;color:#685c56}.cut{max-width:440px;border:1px solid #d8cec5;border-radius:45% 45% 6px 6px / 20% 20% 6px 6px;overflow:hidden;padding-top:12px;background:#f5f0e9}.layer{background:var(--layer);height:36px;display:flex;align-items:center;justify-content:space-between;padding:0 14px;border-top:1px solid #ffffffaa;font-size:.85rem}.layer strong{white-space:nowrap;margin-left:10px}.route{padding-left:20px}.route li{margin-bottom:10px}.components{display:grid;grid-template-columns:1fr 1fr;gap:16px}.component{border:1px solid #e5d8cc;padding:13px;break-inside:avoid}.component-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}.component h4{font-size:1.06rem;margin:0 0 10px}.component-head span{font-size:.76rem;color:#795845;text-align:right}.component p{font-size:.85rem}.component .yield{font-size:.74rem}.sheet table{border-collapse:collapse;width:100%;font-size:.82rem}.sheet th{text-align:left;background:#f2ebe4}.sheet td,.sheet th{border-bottom:1px solid #ddd1c7;padding:4px 6px}.sheet td:last-child,.sheet th:last-child{text-align:right;white-space:nowrap}.total{font-weight:bold}.bottom-grid{margin-top:8px}.checks{background:#f7f1eb;padding:13px;margin-top:18px;font-size:.84rem;line-height:2}.sources{font-size:.85rem}.sources li{margin:7px 0}.blank-photo{height:170px;border:2px dashed #ae9e91;display:grid;place-items:center;text-align:center;color:#786b62;margin:20px 0;padding:30px}.facts{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;margin:14px 0 4px;font-size:.92rem;color:#4d3f36}.facts b{color:#242321}.allergen-list{display:flex;flex-wrap:wrap;gap:6px}.allergen{border:1px solid #c98b5b;background:#fbf1e7;color:#6b3b22;border-radius:999px;padding:2px 10px;font-size:.78rem;font-weight:700}.allergen.none{border-style:dashed}.scaler{display:flex;flex-wrap:wrap;align-items:center;gap:10px 14px;background:#f7f1eb;border:1px solid #e5d8cc;border-radius:8px;padding:10px 14px;margin:6px 0 10px;font-size:.92rem}.scaler label{font-weight:700;color:#5d3a26}.scale-input{width:5.5em;margin:0 6px;padding:6px 8px;border:1px solid #b99a84;border-radius:6px;font:700 1rem/1 Arial,sans-serif;text-align:center}.scale-quick{display:flex;gap:6px}.scale-quick button{border:1px solid #bb8a67;background:#fffdf9;border-radius:6px;padding:6px 10px;font:700 .82rem/1 Arial,sans-serif;cursor:pointer;color:#5d3a26}.scale-quick button:hover{background:#f3e3d4}.scale-note{font-size:.8rem;color:#9b593d;font-weight:700}.scaled .scale:not([data-per-piece]){background:#fff1c9;border-radius:3px;padding:0 2px}.toolbar button:focus-visible,.scale-quick button:focus-visible,.scale-input:focus-visible{outline:3px solid #e7aa72;outline-offset:2px}@media(max-width:700px){.toolbar .long{display:none}.cover,.sheet{width:100%;margin:0;padding:22px;border:0}.cover h1{font-size:2.4rem}.cover-grid,.components,.hero,.twocol,.bottom-grid{grid-template-columns:1fr}.photo{height:250px}.toolbar{gap:6px}.toolbar button{padding:9px;font-size:.75rem}.book-position{display:none}}@media print{body{background:white}.toolbar,.scale-quick{display:none}.scaler{border:0;padding:0;background:none}.scale-input{border:0;width:auto}.scaled .scale{background:none}[hidden]{display:block!important}.cover,.sheet{box-shadow:none;border:0;width:100%;margin:0;padding:0;break-before:page}.cover{padding:15mm;background:#242321!important;color:white!important;min-height:275mm;-webkit-print-color-adjust:exact;print-color-adjust:exact}.sheet{padding-top:2mm}.sheet h2{font-size:2rem}.hero{margin:10px 0}.photo{height:160px}.component{padding:8px}.component p{margin:6px 0}.components{gap:8px}.layer{height:27px}.checks{margin-top:8px}a{color:#222;text-decoration:none}}
</style>'''

COOK_STYLE = r'''<style>
.obrador-info{margin-top:10px;padding:10px 12px;border:1px solid #e1cdb9;border-radius:8px;background:#fffaf3;font-size:.86rem}.obrador-info .pill{display:inline-block;padding:2px 10px;border-radius:999px;font-weight:700;font-size:.75rem;margin-right:8px;background:#f3e2c2;color:#6a4a12}.obrador-info .pill.probada{background:#dcebf3;color:#24506a}.obrador-info .pill.liberada{background:#dcf1e2;color:#1f5b33}.obrador-info .warn{display:block;margin-top:6px;color:#9a3f17;font-weight:700}.obrador-info .ok{display:block;margin-top:6px;color:#2f6b45;font-weight:700}
#sheet-status{font:700 .72rem/1 Arial,sans-serif;padding:6px 10px;border-radius:999px;background:#3a332c;color:#f3ecd9;white-space:nowrap}
.toolbar #cook-mode{background:#f3ecd9;border-color:#f3ecd9}
.cook{position:fixed;inset:0;z-index:50;display:flex;flex-direction:column;background:#12100E;color:#F3ECE4;font-family:"Segoe UI","Avenir Next","Helvetica Neue",Arial,sans-serif;--s:1;font-size:calc(1.15rem * var(--s));line-height:1.45}
.cook[hidden]{display:none!important}
.cook button{font:inherit;color:inherit;cursor:pointer}
.cook-top{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;padding:12px clamp(14px,3vw,36px);border-bottom:1px solid #3A332C}
.cook-title{display:flex;flex-direction:column;min-width:0;flex:1 1 240px}
.cook-kicker{font-size:.62em;letter-spacing:.2em;color:#D9A36C;font-weight:700}
.cook-title strong{font:400 1.25em/1.15 "Iowan Old Style","Palatino Linotype",Georgia,serif;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cook-timers{display:flex;flex-wrap:wrap;gap:8px}
.cook-timer{display:inline-flex;align-items:center;gap:8px;background:#26211D;border:1px solid #3A332C;border-radius:999px;padding:4px 6px 4px 12px;font-size:.8em;font-variant-numeric:tabular-nums}
.cook-timer b{font-size:1.15em}
.cook-timer button{border:0;background:#3A332C;border-radius:50%;width:30px;height:30px}
.cook-timer.done{background:#D9A36C;color:#12100E;animation:cookpulse 1s infinite}
@keyframes cookpulse{50%{transform:scale(1.06)}}
.cook-tools{display:flex;gap:6px}
.cook-tools button{min-width:44px;min-height:44px;border-radius:10px;border:1px solid #3A332C;background:#1C1916;padding:0 12px;font-size:.8em;font-weight:700}
.cook-progress{height:4px;background:#26211D}.cook-progress i{display:block;height:100%;background:#D9A36C;transition:width .25s}
.cook-body{flex:1;overflow:auto;padding:clamp(18px,4vw,48px) clamp(14px,5vw,72px)}
.cook-step{max-width:980px;margin:0 auto;display:flex;flex-direction:column;gap:18px}
.cook-eyebrow{font-size:.7em;letter-spacing:.2em;text-transform:uppercase;color:#D9A36C;font-weight:700}
.cook-step h2{margin:0;font:400 2.1em/1.08 "Iowan Old Style","Palatino Linotype",Georgia,serif;text-wrap:balance}
.cook-step p{margin:0;max-width:62ch}
.cook-muted{color:#B3A595}
.cook-list{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
.cook-list label{display:flex;align-items:center;gap:16px;padding:14px 18px;border-radius:12px;background:#1C1916;border:1px solid #3A332C;cursor:pointer;min-height:64px}
.cook-list input{width:28px;height:28px;accent-color:#D9A36C;flex:none}
.cook-list .name{flex:1;min-width:0}
.cook-list .qty{font-weight:700;font-size:1.2em;font-variant-numeric:tabular-nums;white-space:nowrap;color:#F3ECE4}
.cook-list input:checked~.name,.cook-list input:checked~.qty{opacity:.4;text-decoration:line-through}
.cook-total{display:flex;justify-content:space-between;padding:4px 18px;color:#B3A595;font-variant-numeric:tabular-nums}
.cook-sub{counter-reset:sub;list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:12px}
.cook-sub li{counter-increment:sub;display:grid;grid-template-columns:auto 1fr;gap:14px;align-items:start;padding:14px 18px;border-radius:12px;background:#1C1916;border:1px solid #3A332C}
.cook-sub li:before{content:counter(sub);font:400 1.4em/1 "Iowan Old Style",Georgia,serif;color:#D9A36C;min-width:1.2em}
.cook-sub li.done{opacity:.45}
.cook-sub li{cursor:pointer}
.cook mark.temp{background:#3D2B1A;color:#F6C08A;border-radius:6px;padding:0 6px;font-weight:700}
.cook .time{font-weight:700;color:#F3ECE4;border-bottom:2px solid #D9A36C}
.cook .timer-btn{margin-left:8px;border:1px solid #D9A36C;background:transparent;color:#D9A36C;border-radius:999px;padding:2px 12px;font-size:.78em;font-weight:700;min-height:34px;vertical-align:middle}
.cook .timer-btn:hover{background:#D9A36C;color:#12100E}
.cook-pieces{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.cook-pieces button{width:56px;height:56px;border-radius:50%;border:1px solid #3A332C;background:#1C1916;font-size:1.4em}
.cook-pieces output{font:400 3em/1 "Iowan Old Style",Georgia,serif;min-width:2ch;text-align:center;font-variant-numeric:tabular-nums}
.cook-cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px}
.cook-cards div{background:#1C1916;border:1px solid #3A332C;border-radius:12px;padding:12px 14px;font-size:.85em}
.cook-cards b{display:block;color:#D9A36C;font-size:.8em;letter-spacing:.12em}
.cook-alert{padding:12px 16px;border-radius:12px;background:#F0A07A1f;color:#F0A07A;font-size:.9em}
.cook-alert.ok{background:#8FD0A21a;color:#8FD0A2}
.cook-form{display:flex;flex-direction:column;gap:12px;max-width:720px}
.cook-form label{font-size:.7em;letter-spacing:.16em;text-transform:uppercase;color:#B3A595;font-weight:700}
.cook-form select,.cook-form textarea{font:inherit;color:#F3ECE4;background:#1C1916;border:1px solid #3A332C;border-radius:10px;padding:12px}
.cook-form textarea{min-height:140px;resize:vertical}
.cost-line{display:block;margin-top:6px}.lot-link{display:inline-block;margin-top:8px;border:1px solid currentColor;border-radius:999px;background:transparent;padding:4px 12px;font:inherit;font-size:.85em;cursor:pointer;color:#9b593d}
.lot-link+.lot-link{margin-left:8px}
.cook-form .lot-link{color:#D9A36C;min-height:44px;padding:0 18px}
.cook-form button{align-self:flex-start;min-height:56px;padding:0 26px;border-radius:999px;border:0;background:#D9A36C;color:#12100E;font-weight:700}
.cook-nav{display:flex;align-items:center;gap:12px;padding:12px clamp(14px,3vw,36px) calc(12px + env(safe-area-inset-bottom,0px));border-top:1px solid #3A332C}
.cook-nav button{min-height:64px;flex:1;max-width:340px;border-radius:16px;border:1px solid #3A332C;background:#1C1916;font-weight:700;font-size:1em}
.cook-nav button.next{margin-left:auto;background:#D9A36C;border-color:#D9A36C;color:#12100E}
.cook-nav button:disabled{opacity:.3;cursor:default}
.cook-count{color:#B3A595;font-variant-numeric:tabular-nums;white-space:nowrap}
.cook :focus-visible{outline:3px solid #D9A36C;outline-offset:3px}
@media(max-width:700px){.cook-nav .cook-count{display:none}.cook-step h2{font-size:1.6em}}
@media print{.cook,#cook-mode,#sheet-status,.obrador-info{display:none!important}}
@media(prefers-reduced-motion:reduce){.cook-timer.done{animation:none}.cook-progress i{transition:none}}
</style>'''

COOK_SCRIPT = r'''<script>(function(){
'use strict';
var meta=document.querySelector('meta[name="bobmoulds-token"]'),token=meta?meta.content:'';
var btn=document.getElementById('cook-mode'),badge=document.getElementById('sheet-status');
var obr=null,costs=null,overlay=null,state=null,timers=[],tick=null,audio=null,wake=null,checks={};
function eur(v){return v==null?'':Number(v).toLocaleString(window.bobI18n?({es:'es-ES',en:'en-GB',zh:'zh-CN',fr:'fr-FR',ko:'ko-KR',ja:'ja-JP'})[window.bobI18n.lang]:'es-ES',{style:'currency',currency:'EUR'})}
function openLots(id){if(window.parent!==window){window.parent.postMessage({type:'bobmoulds-open-lotes',id:id},location.origin)}else{location.href='/escandallo?vista=lotes&id='+encodeURIComponent(id)}}
function openLabel(id){if(window.parent!==window){window.parent.postMessage({type:'bobmoulds-open-etiqueta',id:id},location.origin)}else{location.href='/etiquetas?id='+encodeURIComponent(id)}}
function $(tag,cls,text){var n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n}
function currentSheet(){var s=document.getElementById(decodeURIComponent(location.hash.slice(1)));return s&&s.matches('section.sheet[data-units]')?s:null}
function moldText(m){var p=[];if(m.volumen_ml!=null)p.push(m.volumen_ml+' ml por pieza');if(m.silicona_g!=null)p.push(m.silicona_g+' g de silicona');return p.join(' · ')}
function paintInfo(){
  var sheet=currentSheet();btn.disabled=!sheet;
  if(!obr){badge.hidden=true;return}
  [].forEach.call(document.querySelectorAll('section.sheet[data-units]'),function(s){
    var info=obr.fichas[s.id],box=s.querySelector('.obrador-info');if(!info||!box)return;box.textContent='';
    box.appendChild($('span','pill '+info.estado,info.estado_texto));
    box.appendChild(document.createTextNode(info.molde?'Molde '+info.molde.carpeta+(moldText(info.molde)?' · '+moldText(info.molde):''):'Sin molde vinculado'));
    if(info.ajuste)box.appendChild($('span',info.ajuste.nivel==='ok'?'ok':'warn',info.ajuste.texto+(info.ajuste.nivel==='ok'?' Encaja.':' Revisa antes de producir.')));
    if(info.notas&&info.notas.length){var last=info.notas[info.notas.length-1];box.appendChild($('span','cook-muted-note',' · Última nota '+last.fecha+': '+last.texto))}
    var c=costs&&costs.fichas[s.id];
    if(c){var cl=$('span','cost-line');cl.appendChild($('b',null,'Escandallo: '));cl.appendChild(document.createTextNode(eur(c.coste_pieza)+' por pieza · PVP '+eur(c.pvp)+(c.lotes_con_rendimiento?' · '+c.lotes_con_rendimiento+' lote(s) reales':'')));box.appendChild(cl)}
    if(token){var lk=$('button','lot-link','Registrar lote real →');lk.type='button';lk.addEventListener('click',function(){openLots(s.id)});box.appendChild(lk);var lb=$('button','lot-link','Etiqueta y alérgenos →');lb.type='button';lb.addEventListener('click',function(){openLabel(s.id)});box.appendChild(lb)}
    box.hidden=false});
  var info=sheet&&obr.fichas[sheet.id];badge.hidden=!info;if(info)badge.textContent=info.estado_texto;
}
function loadObrador(){if(!token)return Promise.resolve();
  fetch('/api/escandallo').then(function(r){return r.ok?r.json():null}).then(function(d){if(d){costs=d;if(obr)paintInfo()}}).catch(function(){});
  return fetch('/api/obrador').then(function(r){return r.ok?r.json():null}).then(function(d){if(d){obr=d;paintInfo()}}).catch(function(){})}

// Lectura de la ficha visible
function readSheet(sheet){
  var comps=[].map.call(sheet.querySelectorAll('.component'),function(c){
    var rows=[].filter.call(c.querySelectorAll('tbody tr'),function(tr){return !tr.classList.contains('total')}).map(function(tr){return{name:tr.cells[0].textContent.trim(),qty:tr.cells[1].textContent.trim()}});
    var total=c.querySelector('tr.total td:last-child');
    var proc=[].filter.call(c.querySelectorAll('p'),function(p){return /^Proceso:/.test(p.textContent)})[0];
    var use=c.querySelector('.component-head span');
    return{name:c.querySelector('h4').textContent.replace(/^\d+\.\s*/,''),rows:rows,total:total?total.textContent.trim():'',use:use?use.textContent.trim():'',proc:proc?proc.textContent.replace(/^Proceso:\s*/,''):''};
  });
  var bottom=sheet.querySelector('.bottom-grid > div'),ps=bottom?bottom.querySelectorAll('p'):[];
  return{id:sheet.id,title:sheet.dataset.title,base:Number(sheet.dataset.units),pieces:Number((sheet.querySelector('.scale-input')||{}).value)||Number(sheet.dataset.units),
    comps:comps,montaje:ps[0]?ps[0].textContent:'',control:ps[1]?ps[1].textContent.replace(/^Aceptación sensorial:\s*/,''):'',
    allergens:[].map.call(sheet.querySelectorAll('.allergen'),function(a){return a.textContent})};
}
function buildSteps(d){var steps=[{type:'intro'}];d.comps.forEach(function(c,i){steps.push({type:'pesar',c:c,i:i});if(c.proc)steps.push({type:'proceso',c:c,i:i})});if(d.montaje)steps.push({type:'montaje'});steps.push({type:'cierre'});return steps}

// Texto con tiempos y temperaturas destacados
var TOKEN=/(\d+(?:[.,]\d+)?)(?:\s*[–-]\s*(\d+(?:[.,]\d+)?))?\s*(segundos?|minutos?|min\b|horas?|h\b)|([−-]?\s?\d+(?:[.,]\d+)?(?:\s*[–-]\s*[−-]?\d+(?:[.,]\d+)?)?\s*°\s?C)/gi;
function rich(text){
  var frag=document.createDocumentFragment(),last=0,m;TOKEN.lastIndex=0;
  while((m=TOKEN.exec(text))){
    frag.appendChild(document.createTextNode(text.slice(last,m.index)));
    if(m[4]){frag.appendChild($('mark','temp',m[0]))}
    else{var unit=m[3].toLowerCase(),mult=/^s/.test(unit)?1:/^h/.test(unit)?3600:60,secs=Math.round(parseFloat(m[1].replace(',','.'))*mult);
      frag.appendChild($('span','time',m[0]));
      if(secs>0&&secs<=172800){var b=$('button','timer-btn','▶ '+m[0]);b.type='button';b.dataset.secs=secs;b.dataset.label=m[0];frag.appendChild(b)}}
    last=TOKEN.lastIndex;
  }
  frag.appendChild(document.createTextNode(text.slice(last)));return frag;
}
function sentences(text){return text.split(/(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])/).map(function(s){return s.trim()}).filter(Boolean)}

// Temporizadores
function beep(){try{audio=audio||new (window.AudioContext||window.webkitAudioContext)();[0,.35,.7].forEach(function(t){var o=audio.createOscillator(),g=audio.createGain();o.frequency.value=880;g.gain.value=.15;o.connect(g);g.connect(audio.destination);o.start(audio.currentTime+t);o.stop(audio.currentTime+t+.22)})}catch(e){}try{navigator.vibrate&&navigator.vibrate([300,150,300])}catch(e){}}
function clock(s){s=Math.max(0,Math.ceil(s));var h=Math.floor(s/3600),m=Math.floor(s%3600/60),r=s%60;return(h?h+':'+String(m).padStart(2,'0'):m)+':'+String(r).padStart(2,'0')}
function startTimer(secs,label){try{audio=audio||new (window.AudioContext||window.webkitAudioContext)()}catch(e){}timers.push({label:label,end:Date.now()+secs*1000,done:false});renderTimers();if(!tick)tick=setInterval(renderTimers,500)}
function renderTimers(){
  if(!overlay)return;var tray=overlay.querySelector('.cook-timers');tray.textContent='';
  timers.forEach(function(t,i){var left=(t.end-Date.now())/1000;if(left<=0&&!t.done){t.done=true;beep()}
    var chip=$('span','cook-timer'+(t.done?' done':''));chip.appendChild($('span',null,t.label));chip.appendChild($('b',null,t.done?'¡Listo!':clock(left)));
    var x=$('button',null,'×');x.type='button';x.setAttribute('aria-label','Quitar temporizador '+t.label);x.addEventListener('click',function(){timers.splice(i,1);renderTimers()});chip.appendChild(x);tray.appendChild(chip)});
  if(!timers.length&&tick){clearInterval(tick);tick=null}
}

// Pasos
function render(){
  var d=state.data,step=state.steps[state.i],body=overlay.querySelector('.cook-body'),box=$('div','cook-step');body.textContent='';body.scrollTop=0;
  overlay.querySelector('.cook-kicker').textContent='MODO COCINA · '+d.id+' · '+d.pieces+' PIEZAS';
  overlay.querySelector('.cook-title strong').textContent=d.title;
  overlay.querySelector('.cook-progress i').style.width=((state.i+1)/state.steps.length*100)+'%';
  overlay.querySelector('.cook-count').textContent='Paso '+(state.i+1)+' de '+state.steps.length;
  overlay.querySelector('.prev').disabled=state.i===0;
  var next=overlay.querySelector('.next');next.disabled=state.i===state.steps.length-1;next.textContent=state.i===state.steps.length-2?'Cerrar lote →':'Siguiente →';
  var info=obr&&obr.fichas[d.id];
  if(step.type==='intro'){
    box.appendChild($('span','cook-eyebrow','Antes de empezar'));box.appendChild($('h2',null,d.title));
    var pcs=$('div','cook-pieces'),minus=$('button',null,'−'),plus=$('button',null,'+'),out=$('output',null,d.pieces);minus.type=plus.type='button';
    minus.setAttribute('aria-label','Una pieza menos');plus.setAttribute('aria-label','Una pieza más');
    pcs.appendChild(minus);pcs.appendChild(out);pcs.appendChild($('span','cook-muted','piezas · la ficha base es de '+d.base));pcs.appendChild(plus);
    function change(n){var sheet=document.getElementById(d.id);if(window.bobmouldsRescale)window.bobmouldsRescale(sheet,Math.max(1,Math.min(500,n)));state.data=readSheet(sheet);state.steps=buildSteps(state.data);render()}
    minus.addEventListener('click',function(){change(d.pieces-1)});plus.addEventListener('click',function(){change(d.pieces+1)});
    box.appendChild(pcs);
    var cards=$('div','cook-cards');d.comps.forEach(function(c,i){var x=$('div');x.appendChild($('b',null,String(i+1).padStart(2,'0')));x.appendChild(document.createTextNode(c.name));cards.appendChild(x)});box.appendChild(cards);
    if(d.allergens.length)box.appendChild($('p','cook-muted','Alérgenos previstos: '+d.allergens.join(', ')));
    if(info&&info.molde)box.appendChild($('p',null,'Molde: '+info.molde.carpeta+(moldText(info.molde)?' · '+moldText(info.molde):'')));
    if(info&&info.ajuste)box.appendChild($('div','cook-alert'+(info.ajuste.nivel==='ok'?' ok':''),info.ajuste.texto+(info.ajuste.nivel==='ok'?' Encaja con el molde.':' Revisa la dosificación antes de empezar.')));
    box.appendChild($('p','cook-muted','Avanza con los botones grandes o con las flechas del teclado. Los tiempos del proceso tienen botón de temporizador.'));
  }else if(step.type==='pesar'){
    box.appendChild($('span','cook-eyebrow','Pesar · elaboración '+(step.i+1)+' de '+d.comps.length));box.appendChild($('h2',null,step.c.name));
    if(step.c.use)box.appendChild($('p','cook-muted',step.c.use));
    var ul=$('ul','cook-list');step.c.rows.forEach(function(r,j){var key=d.id+'|'+d.pieces+'|'+step.i+'|'+j,li=$('li'),lab=$('label'),cb=$('input');cb.type='checkbox';cb.checked=!!checks[key];cb.addEventListener('change',function(){checks[key]=cb.checked});
      lab.appendChild(cb);lab.appendChild($('span','name',r.name));lab.appendChild($('span','qty',r.qty));li.appendChild(lab);ul.appendChild(li)});
    box.appendChild(ul);box.appendChild($('div','cook-total','Total '+step.c.total));
  }else if(step.type==='proceso'||step.type==='montaje'){
    var text=step.type==='proceso'?step.c.proc:d.montaje;
    box.appendChild($('span','cook-eyebrow',step.type==='proceso'?'Elaborar · '+(step.i+1)+' de '+d.comps.length:'Montaje'));
    box.appendChild($('h2',null,step.type==='proceso'?step.c.name:'Montaje y puntos críticos'));
    var ol=$('ol','cook-sub');sentences(text).forEach(function(s,j){var key=d.id+'|p|'+state.i+'|'+j,li=$('li');if(checks[key])li.classList.add('done');var span=$('span');span.appendChild(rich(s));li.appendChild(span);
      li.addEventListener('click',function(ev){if(ev.target.closest('.timer-btn'))return;checks[key]=!checks[key];li.classList.toggle('done',checks[key])});ol.appendChild(li)});
    box.appendChild(ol);
  }else{
    box.appendChild($('span','cook-eyebrow','Cierre del lote'));box.appendChild($('h2',null,'¿Cómo ha salido?'));
    if(d.control){var pc=$('p');pc.appendChild($('b',null,'Aceptación sensorial: '));pc.appendChild(document.createTextNode(d.control));box.appendChild(pc)}
    var form=$('form','cook-form'),msg=$('p','cook-muted');
    if(token&&obr){
      form.appendChild($('label',null,'Estado de la ficha'));var sel=$('select');sel.id='cook-estado';Object.keys(obr.estados).forEach(function(k){var o=$('option',null,obr.estados[k]);o.value=k;if(info&&info.estado===k)o.selected=true;sel.appendChild(o)});form.appendChild(sel);
      var lt=$('label',null,'Nota de lote');lt.setAttribute('for','cook-nota');form.appendChild(lt);var ta=$('textarea');ta.id='cook-nota';ta.value='Lote de '+d.pieces+' piezas. Peso real por pieza: __ g. Textura: . Cambios para la próxima vez: ';form.appendChild(ta);
      var sb=$('button',null,'Guardar en el registro');sb.type='submit';form.appendChild(sb);
      var full=$('button','lot-link','Registrar el lote completo con fotos, pesos y cata →');full.type='button';full.addEventListener('click',function(){close();openLots(d.id)});form.appendChild(full);form.appendChild(msg);
      form.addEventListener('submit',function(ev){ev.preventDefault();msg.textContent='Guardando…';
        fetch('/api/obrador/estado',{method:'POST',headers:{'Content-Type':'application/json','X-Bobmoulds-Token':token},body:JSON.stringify({id:d.id,estado:sel.value,nota:ta.value})})
          .then(function(r){return r.json().then(function(j){if(!r.ok)throw new Error(j.error||'No se pudo guardar');return j})})
          .then(function(j){obr.fichas[d.id]=j.ficha;paintInfo();msg.textContent='Guardado: '+j.ficha.estado_texto+'. La nota aparece en la colección.'})
          .catch(function(err){msg.textContent=err.message})});
    }else{form.appendChild($('p','cook-muted','Para guardar el estado y la nota del lote, abre esta ficha desde el catálogo local (servidor de Pastelería 2.0). Esta copia es de solo lectura.'))}
    box.appendChild(form);
  }
  body.appendChild(box);
  body.querySelectorAll('.timer-btn').forEach(function(b){b.addEventListener('click',function(ev){ev.stopPropagation();startTimer(Number(b.dataset.secs),b.dataset.label)})});
  var h=box.querySelector('h2');if(h){h.tabIndex=-1;h.focus({preventScroll:true})}
}
function build(){
  overlay=$('div','cook');overlay.hidden=true;overlay.setAttribute('role','dialog');overlay.setAttribute('aria-modal','true');overlay.setAttribute('aria-label','Modo cocina');
  overlay.innerHTML='<header class="cook-top"><div class="cook-title"><span class="cook-kicker"></span><strong></strong></div><div class="cook-timers" aria-live="polite"></div><div class="cook-tools"><button type="button" class="smaller" aria-label="Letra más pequeña">A−</button><button type="button" class="bigger" aria-label="Letra más grande">A+</button><button type="button" class="close">Salir</button></div></header><div class="cook-progress"><i></i></div><div class="cook-body"></div><footer class="cook-nav"><button type="button" class="prev">← Anterior</button><span class="cook-count"></span><button type="button" class="next">Siguiente →</button></footer>';
  document.body.appendChild(overlay);
  var scale=1;try{scale=Number(localStorage.getItem('bobmoulds-cocina-letra'))||1}catch(e){}overlay.style.setProperty('--s',scale);
  function setScale(v){scale=Math.max(.8,Math.min(1.8,Math.round(v*10)/10));overlay.style.setProperty('--s',scale);try{localStorage.setItem('bobmoulds-cocina-letra',scale)}catch(e){}}
  overlay.querySelector('.smaller').addEventListener('click',function(){setScale(scale-.1)});
  overlay.querySelector('.bigger').addEventListener('click',function(){setScale(scale+.1)});
  overlay.querySelector('.close').addEventListener('click',close);
  overlay.querySelector('.prev').addEventListener('click',function(){go(-1)});
  overlay.querySelector('.next').addEventListener('click',function(){go(1)});
}
function go(n){var i=state.i+n;if(i<0||i>=state.steps.length)return;state.i=i;render()}
function open(){
  var sheet=currentSheet();if(!sheet)return;if(!overlay)build();
  var data=readSheet(sheet);state={data:data,steps:buildSteps(data),i:0};overlay.hidden=false;document.documentElement.style.overflow='hidden';render();renderTimers();
  try{navigator.wakeLock&&navigator.wakeLock.request('screen').then(function(l){wake=l}).catch(function(){})}catch(e){}
}
function close(){if(!overlay)return;overlay.hidden=true;document.documentElement.style.overflow='';try{wake&&wake.release()}catch(e){}wake=null;btn.focus()}
window.addEventListener('keydown',function(ev){
  if(!overlay||overlay.hidden)return;if(ev.target.matches('textarea,input,select'))return;
  if(ev.key==='Escape'){close()}else if(ev.key==='ArrowRight'||ev.key==='PageDown'){go(1)}else if(ev.key==='ArrowLeft'||ev.key==='PageUp'){go(-1)}else return;
  ev.preventDefault();ev.stopPropagation();
},true);
btn.addEventListener('click',open);
window.addEventListener('hashchange',function(){if(overlay&&!overlay.hidden)close();paintInfo()});
paintInfo();
loadObrador().then(function(){if(/[?&]cocina=1/.test(location.search)&&currentSheet())open()});
})();</script>'''


THEME_STYLE = r"""<style>
/* Tema oscuro de la app (igual que Colección, Maridaje, Material, Escandallo y Escuela). La impresión sigue en papel claro. */
@media screen{
:root{--ground:#12100E;--surface:#1C1916;--raised:#26211D;--line:#3A332C;--text:#F3ECE4;--muted:#B3A595;--gold:#D9A36C;--ok:#8FD0A2;--warn:#F0A07A;--blue:#93B9D0;
  --display:"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif;--sans:"Segoe UI","Avenir Next","Helvetica Neue",Arial,sans-serif;color-scheme:dark}
body{background:var(--ground);color:var(--text);font-family:var(--sans);line-height:1.5}
a{color:var(--gold)}
.toolbar{background:color-mix(in srgb,var(--ground) 92%,transparent);backdrop-filter:blur(10px);border-bottom:1px solid var(--line);box-shadow:none}
.toolbar button{border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--text);font:600 .82rem/1 var(--sans);padding:9px 14px}
.toolbar button:not(.secondary):not(#cook-mode){background:var(--gold);border-color:var(--gold);color:#1A140F}
.toolbar #cook-mode{background:#F3ECE4;border-color:#F3ECE4;color:#1A140F}
.book-position{font:400 .95rem/1.2 var(--display);color:var(--text)}
#sheet-status{background:var(--raised);color:var(--gold);border:1px solid var(--line)}
.cover,.sheet{background:var(--surface);border:1px solid var(--line);border-radius:18px;box-shadow:none;color:var(--text)}
.cover{background:radial-gradient(ellipse at 80% 0%,#2a2018 0,var(--surface) 60%);border-radius:18px;box-shadow:none}
.cover h1{font:400 clamp(2.6rem,6vw,4.6rem)/1 var(--display);letter-spacing:.02em}.cover h1 span{color:var(--gold)}
.cover-grid a{border:1px solid var(--line);border-radius:14px;background:var(--ground)}.cover-grid a:hover{border-color:var(--gold);background:var(--raised)}
.cover-grid strong{color:var(--gold);font-size:.8rem;letter-spacing:.14em}
.note,.cover .note{background:var(--ground);color:var(--muted);border-left-color:var(--gold);border-radius:0 10px 10px 0}
.eyebrow{color:var(--gold);border-bottom:1px solid var(--line);font-family:var(--sans);font-weight:600;letter-spacing:.22em}
.sheet h2{font:400 clamp(2rem,4.5vw,3rem)/1.05 var(--display);color:var(--text)}
.subtitle{color:var(--gold)}
.facts{color:var(--muted)}.facts b{color:var(--text)}
.allergen{background:transparent;border-color:#5a4632;color:var(--gold)}
.hero-notes{background:var(--ground);border:1px solid var(--line);border-radius:14px}
.photo{border-radius:14px;background:var(--ground)}.photo-gallery figcaption,.small,.yield{color:var(--muted)}
.sheet h3{color:var(--muted);font:600 .74rem/1.2 var(--sans);letter-spacing:.18em;text-transform:uppercase;border-bottom:1px solid var(--line);padding-bottom:8px;margin-top:26px}
.cut{background:var(--ground);border-color:var(--line)}
.layer{color:#241b14;border-top-color:#00000022}
.component{background:var(--ground);border:1px solid var(--line);border-radius:14px}
.component h4{font:400 1.2rem/1.2 var(--display);color:var(--text)}.component-head span{color:var(--muted)}
.sheet th{background:transparent;color:var(--muted);font-size:.68rem;letter-spacing:.12em;text-transform:uppercase;font-weight:600}
.sheet td,.sheet th{border-bottom:1px solid #2a2520}
.total td{color:var(--gold)}
.checks{background:var(--ground);border:1px solid var(--line);border-radius:14px;color:var(--text)}
.blank-photo{border-color:var(--line);color:var(--muted)}
.scaler{background:var(--ground);border:1px solid var(--line);border-radius:14px;color:var(--text)}
.scaler label{color:var(--muted)}
.scale-input{background:var(--surface);border:1px solid var(--line);color:var(--text);border-radius:10px}
.scale-quick button{background:transparent;border:1px solid var(--line);border-radius:999px;color:var(--text)}.scale-quick button:hover{background:var(--raised)}
.scale-note{color:var(--gold)}
.scaled .scale:not([data-per-piece]){background:#4a3a20;color:#ffe2a8}
.obrador-info{background:var(--ground);border-color:var(--line);color:var(--text)}
.obrador-info .pill{background:transparent;border:1px solid #5a4a2a;color:#E3B65E}
.obrador-info .pill.probada{border-color:#33485a;color:var(--blue)}.obrador-info .pill.liberada{border-color:#2f5240;color:var(--ok)}
.obrador-info .ok{color:var(--ok)}.obrador-info .warn{color:var(--warn)}
.lot-link{color:var(--gold)}
.pairing{border-top:1px solid var(--line)}
.pairing figure{background:var(--ground);border-color:var(--line);border-radius:14px}.pairing figcaption{color:var(--muted)}
.aroma-wheel text{fill:#D9C3AE}.aroma-wheel [stroke="#d9c9b8"]{stroke:#3A332C}
.pairing h4,.tool-group b{color:var(--gold)}
.principle{background:var(--raised);color:var(--gold)}.cnote{color:var(--muted)}
.chip{border-color:var(--line)}.chip.taste{background:transparent;color:var(--gold)}.chip.texture{background:transparent;color:var(--ok);border-color:#2f5240}
.advice li.ok:before{color:var(--ok)}.advice li.mejora:before{color:var(--warn)}
:focus-visible{outline:2px solid var(--gold);outline-offset:3px}
}
</style>"""

PAIRING_STYLE = r"""<style>
.pairing{margin-top:22px;border-top:2px solid #ca9472;padding-top:4px}.pairing-grid{display:grid;grid-template-columns:280px 1fr;gap:24px;align-items:start}
.pairing figure{margin:0;text-align:center;background:#fbf6ef;border:1px solid #eadccd;border-radius:10px;padding:10px}.pairing figcaption{font-size:.8rem;color:#5d4a3d;margin-top:4px;line-height:1.45}
.aroma-wheel{max-width:100%;height:auto}.pairing h4{margin:6px 0 6px;font-size:.92rem;color:#76462f}
.reasons,.advice,.ideas{margin:0 0 10px;padding-left:0;list-style:none;font-size:.85rem}.reasons li,.ideas li{margin:0 0 7px}
.principle{display:inline-block;font-size:.66rem;font-weight:700;letter-spacing:.06em;text-transform:uppercase;background:#f3e2cf;color:#7a4527;border-radius:999px;padding:2px 8px;margin-right:7px}
.cnote{color:#8a7465;font-size:.78rem}.chips-row{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:8px}.chip{border-radius:999px;padding:2px 9px;font-size:.74rem;font-weight:700;border:1px solid #d6b89c}
.chip.taste{background:#fbf1e7;color:#6b3b22}.chip.texture{background:#eef3ea;color:#3e5a2e;border-color:#b9cdb0}
.advice li{padding-left:20px;position:relative;margin-bottom:6px}.advice li:before{position:absolute;left:0;top:0;font-weight:700}
.advice li.ok:before{content:"✓";color:#2f6b45}.advice li.mejora:before{content:"→";color:#a04a1c}
.tools-needed{margin-top:18px}.tool-list{display:flex;flex-direction:column;gap:6px;font-size:.84rem}.tool-group b{color:#76462f;margin-right:4px}
.tool{white-space:nowrap}.tool.key{font-weight:700}
@media(max-width:700px){.pairing-grid{grid-template-columns:1fr}.pairing figure{max-width:280px;margin:auto}}
@media print{body:not(.print-all) [hidden]{display:none!important}.sheet h3{break-after:avoid}}
@media(pointer:coarse){.toolbar button,.toolbar a,.scale-quick button,.lot-link,.scale-input{min-height:44px}}
@media print{.pairing{break-inside:avoid}.pairing-grid{grid-template-columns:180px 1fr;gap:14px}.aroma-wheel{width:180px;height:180px}}
</style>"""


def main() -> None:
    check()
    nav = ''.join(f'<a href="#{e(r["id"])}"><strong>{e(r["id"])}</strong>{e(display_name(r["nombre"]))}</a>' for r in DATA["recetas"])
    sources = ''.join(f'<li><a href="{e(s["url"])}">{e(s["nombre"])}</a> — {e(s["uso"])}</li>' for s in DATA["fuentes"])
    sheets = ''.join(page(r, i) for i, r in enumerate(DATA["recetas"]))
    recipe_ids = [str(recipe["id"]) for recipe in DATA["recetas"]]
    document = f'''<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Pastelería 2.0 · Fichas de producción</title>{STYLE}{COOK_STYLE}{PAIRING_STYLE}{THEME_STYLE}</head><body>
      <nav class="toolbar" aria-label="Navegación del recetario"><button class="secondary" id="back-index" type="button">← Índice</button><button class="secondary" id="previous-sheet" type="button" aria-label="Ficha anterior">‹<span class="long"> Anterior</span></button><span class="book-position" id="book-position">Portada del recetario</span><button class="secondary" id="next-sheet" type="button" aria-label="Ficha siguiente"><span class="long">Siguiente </span>›</button><span id="sheet-status" hidden></span><button id="cook-mode" type="button" disabled>Modo cocina</button><button class="secondary" id="edit-sheet" type="button">Editar<span class="long"> ficha</span></button><button type="button" onclick="window.print()"><span class="long">Imprimir / </span>PDF</button></nav>
      <section class="cover" id="inicio"><div class="eyebrow">BOBMOULDS <span>DESARROLLO DE PRODUCTO · 20.09.2026</span></div><h1>PASTELERÍA <span>2.0</span></h1><p>{len(DATA['recetas'])} fichas de producción para ensayos de entremets moldeados. Cada una integra imagen, sección de sabores, fórmulas en gramos, método, controles y registro de lote.</p><div class="cover-grid">{nav}</div>
      <p class="note"><b>Estado: prototipo gastronómico.</b> Las fórmulas son propuestas originales de BrainSpark, no reproducciones de recetas ajenas. El cartel aportado es una referencia de diseño, no prueba de una elaboración física. Confirmar dimensiones, volumen, material alimentario, rendimiento, alérgenos y vida útil en obrador antes de vender.</p><p><a href="#plantilla">→ Plantilla en blanco reutilizable</a></p></section>
      {sheets}{blank()}
      <section class="sheet sources"><h2>Referencias técnicas</h2><p>Las fuentes orientaron técnicas y combinaciones; los gramajes de estas fichas son formulaciones propuestas y requieren prueba de obrador.</p><ol>{sources}</ol><p>La indicación de alérgenos es preliminar y depende de las fichas técnicas de materias primas, trazas y contaminación cruzada. Las fotos finales de producto deben tomarse del lote real.</p></section>
      <script>(function(){{
        'use strict';
        var ids={json.dumps(recipe_ids, ensure_ascii=False)},cover=document.getElementById('inicio');
        var sheets=ids.map(function(id){{return document.getElementById(id)}}),previous=document.getElementById('previous-sheet'),next=document.getElementById('next-sheet'),edit=document.getElementById('edit-sheet'),position=document.getElementById('book-position');
        function openIndex(){{if(window.parent!==window){{window.parent.postMessage({{type:'bobmoulds-open-index'}},location.origin);return}}location.hash='inicio'}}
        function showPage(){{var id=decodeURIComponent(location.hash.slice(1)),index=ids.indexOf(id),reading=index>=0;document.body.classList.toggle('print-all',!reading);cover.hidden=reading;sheets.forEach(function(sheet,i){{sheet.hidden=!reading||i!==index}});document.querySelector('.blank').hidden=true;document.querySelector('.sources').hidden=true;previous.disabled=!reading||index===0;next.disabled=!reading||index===ids.length-1;edit.disabled=!reading;position.textContent=reading?(index+1)+' / '+ids.length+' · '+sheets[index].dataset.title:'Portada del recetario';if(reading)document.title=sheets[index].dataset.title+' · Pastelería 2.0';else document.title='Pastelería 2.0 · Fichas de producción';window.scrollTo(0,0)}}
        document.getElementById('back-index').addEventListener('click',openIndex);
        edit.addEventListener('click',function(){{var id=decodeURIComponent(location.hash.slice(1));if(ids.indexOf(id)<0)return;if(window.parent!==window){{window.parent.postMessage({{type:'bobmoulds-edit-sheet',id:id}},location.origin);return}}alert('Para editar, abre esta ficha desde el catálogo protegido de BrainSpark. Esta copia descargable es de lectura.')}});
        previous.addEventListener('click',function(){{var index=ids.indexOf(decodeURIComponent(location.hash.slice(1)));if(index>0)location.hash=ids[index-1]}});
        next.addEventListener('click',function(){{var index=ids.indexOf(decodeURIComponent(location.hash.slice(1)));if(index>=0&&index<ids.length-1)location.hash=ids[index+1]}});
        document.addEventListener('keydown',function(event){{if(event.target.matches('input,textarea,select'))return;if(event.key==='ArrowLeft'&&!previous.disabled)previous.click();if(event.key==='ArrowRight'&&!next.disabled)next.click()}});
        function fmt(g){{if(g<20&&Math.round(g*10)/10!==Math.round(g))return(Math.round(g*10)/10).toString().replace('.',',');return String(Math.round(g)).replace(/\\B(?=(\\d{{3}})+(?!\\d))/g,'.')}}
        function rescale(sheet,count){{var base=Number(sheet.dataset.units),n=Math.max(1,Math.min(500,Math.round(Number(count)||base))),f=n/base;sheet.classList.toggle('scaled',n!==base);sheet.querySelectorAll('.scale').forEach(function(el){{if(el.dataset.perPiece)return;el.textContent=fmt(Number(el.dataset.g)*f)}});sheet.querySelectorAll('.pieces').forEach(function(el){{el.textContent=n}});var input=sheet.querySelector('.scale-input');if(input&&Number(input.value)!==n)input.value=n;var note=sheet.querySelector('.scale-note');if(note)note.textContent=n===base?'':'Pesos recalculados para '+n+' piezas (original: '+base+').'}}
        sheets.forEach(function(sheet){{var input=sheet.querySelector('.scale-input');if(!input)return;input.addEventListener('input',function(){{if(input.value)rescale(sheet,input.value)}});input.addEventListener('change',function(){{rescale(sheet,input.value)}});sheet.querySelectorAll('.scale-quick button').forEach(function(b){{b.addEventListener('click',function(){{rescale(sheet,Number(sheet.dataset.units)*Number(b.dataset.mult))}})}})}});
        window.bobmouldsRescale=rescale;
        window.addEventListener('hashchange',showPage);showPage();window.addEventListener('beforeprint',function(){{[].forEach.call(document.images,function(i){{i.loading='eager'}})}});
      }})();</script>{COOK_SCRIPT}
    </body></html>'''
    target = ROOT / "FICHAS_PRODUCCION.html"
    target.write_text(document, encoding="utf-8")
    image_reference = 'href="cartel_referencia.jpeg"'
    assert document.count(image_reference) == sum("foto" in r for r in DATA["recetas"])
    image_data = base64.b64encode((ROOT / "cartel_referencia.jpeg").read_bytes()).decode("ascii")
    portable = document.replace(image_reference, f'href="data:image/jpeg;base64,{image_data}"')
    for recipe in DATA["recetas"]:
        for im in recipe.get("imagenes", []):
            image = ROOT / im["ruta"]
            assert image.is_file() and image.resolve().is_relative_to(ROOT.resolve())
            mime = {".jpg": "jpeg", ".png": "png", ".webp": "webp"}[image.suffix]
            encoded = base64.b64encode(image.read_bytes()).decode("ascii")
            portable = portable.replace('src="' + e(im["ruta"]) + '"', f'src="data:image/{mime};base64,{encoded}"')
    portable_target = ROOT / "FICHAS_PRODUCCION_MOVIL.html"
    portable_target.write_text(portable, encoding="utf-8")
    zip_target = ROOT / "FICHAS_PRODUCCION_MOVIL.zip"
    with ZipFile(zip_target, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        archive.write(portable_target, arcname=portable_target.name)
    print(f"OK: {len(DATA['recetas'])} fichas; {target}; {portable_target}; {zip_target}")


if __name__ == "__main__":
    main()
