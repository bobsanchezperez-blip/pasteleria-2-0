"""Traducción automática de fichas nuevas o editadas (en, zh, fr, ko, ja) con gpt-4o-mini.

Las traducciones revisadas viven en i18n/<idioma>.json. Cuando se añade o edita una ficha,
sus textos que todavía no estén traducidos se envían a OpenAI y se guardan en
i18n/auto_<idioma>.json (la base revisada siempre manda sobre la automática).

Uso manual (traduce lo que falte de todas las fichas):
    python traductor.py            -> traduce lo pendiente
    python traductor.py --ver      -> sólo cuenta lo pendiente, sin gastar nada

La clave se lee de la variable de entorno OPENAI_API_KEY; nunca se guarda en archivos.
Tope de gasto por ejecución: TRADUCTOR_TOPE_USD (0,05 $ por defecto).
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
I18N = ROOT / "i18n"
RECETAS = ROOT.parent / "fichas" / "recetas.json"
LANGS = {"en": "English", "zh": "Simplified Chinese (zh-Hans)", "fr": "French", "ko": "Korean", "ja": "Japanese"}
MODEL = os.environ.get("TRADUCTOR_MODELO", "gpt-4o-mini")
PRICE_IN, PRICE_OUT = 0.15 / 1e6, 0.60 / 1e6  # US$ por token de gpt-4o-mini
CAP_USD = float(os.environ.get("TRADUCTOR_TOPE_USD", "0.05"))
NUM = re.compile(r"\d+(?:[.,]\d+)?")
PLACEHOLDER = re.compile(r"\{(?:\d+|x|y)\}")
LOCK = threading.Lock()

GLOSSARY = """Fixed pastry glossary (Spanish → English / Chinese / French):
ficha → sheet / 配方卡 / fiche; obrador → pastry kitchen / 工坊 / laboratoire; molde → mould / 模具 / moule;
glaseado espejo → mirror glaze / 镜面淋面 / glaçage miroir; cremoso → crémeux / 奶霜 / crémeux; inserto → insert / 夹心 / insert;
bizcocho → sponge / 海绵蛋糕 / biscuit; crujiente → crunchy layer / 脆层 / croustillant; montaje → assembly / 组装 / montage;
nata → cream / 淡奶油 / crème; gelatina → gelatin / 吉利丁 / gélatine; semimontada → soft peaks / 六分发 / mi-montée;
abatidor → blast chiller / 急冻柜 / cellule de refroidissement; túrmix → immersion blender / 手持搅拌棒 / mixeur plongeant;
lote → batch / 批次 / lot; alérgenos → allergens / 过敏原 / allergènes.
Korean: obrador → 작업실; ficha → 레시피 카드; pieza → 피스; glaseado espejo → 미러 글레이즈; cremoso → 크레뫼; inserto → 인서트; crujiente → 크루스티앙; lote → 로트; alérgenos → 알레르기 유발 물질.
Japanese: obrador → 工房; ficha → レシピカード; pieza → ピース; glaseado espejo → グラサージュ・ミロワール; cremoso → クレムー; inserto → インサート; crujiente → クルスティアン; lote → ロット; alérgenos → アレルゲン."""


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip()


def skeleton(text: str) -> str:
    counter = iter(range(10_000))
    return NUM.sub(lambda _m: "{%d}" % next(counter), text)


def recipe_strings(recipe: dict) -> list[str]:
    """Textos visibles de una ficha, en el mismo formato que usa el traductor del navegador."""
    out: list[str] = []

    def add(value: object) -> None:
        text = norm(value)
        if text and re.search(r"[A-Za-zÀ-ÿ]{2}", text):
            out.append(skeleton(text))
            # El modo cocina y la VR muestran los procesos frase a frase
            for sentence in re.split(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])", text):
                if sentence != text and re.search(r"[A-Za-zÀ-ÿ]{3}", sentence):
                    out.append(skeleton(sentence.strip()))

    for key in ("nombre", "subtitulo", "perfil", "alergenos", "acabado", "montaje", "control"):
        add(recipe.get(key, ""))
    for layer in recipe.get("capas", []):
        add(layer.get("nombre", ""))
    for comp in recipe.get("componentes", []):
        add(comp.get("nombre", ""))
        add(comp.get("proceso", ""))
        for row in comp.get("ingredientes", []):
            add(row[0] if isinstance(row, (list, tuple)) and row else (row.get("name", "") if isinstance(row, dict) else ""))
    for image in recipe.get("imagenes", []) or []:
        add(image.get("descripcion", ""))
    seen, unique = set(), []
    for s in out:
        if s not in seen:
            seen.add(s)
            unique.append(s)
    return unique


def _load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def pending(strings: list[str]) -> dict[str, list[str]]:
    todo = {}
    for lang in LANGS:
        known = _load(I18N / f"{lang}.json")
        known.update(_load(I18N / f"auto_{lang}.json"))
        todo[lang] = [s for s in strings if s not in known]
    return todo


def _ask_openai(lang: str, batch: list[str], key: str, opener=urllib.request.urlopen) -> tuple[dict, float]:
    items = {f"t{i}": s for i, s in enumerate(batch)}
    body = {
        "model": MODEL,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": (
                f"You translate professional pastry production sheets from Spanish to {LANGS[lang]}. "
                "Return a JSON object with exactly the same keys and the translated strings. "
                "Keep placeholders like {0}, {1}, {x} exactly; keep numbers, units (g, kg, ml, mm, cm, °C, %, h, min), "
                "codes (P20-09) and brand or proper names unchanged. Concise, technical pastry-kitchen style; "
                "imperative mood for instructions. If the text is ALL CAPS keep it caps (not for Chinese, Korean or Japanese).\n" + GLOSSARY)},
            {"role": "user", "content": json.dumps(items, ensure_ascii=False)},
        ],
    }
    request = urllib.request.Request("https://api.openai.com/v1/chat/completions",
                                     data=json.dumps(body).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with opener(request, timeout=120) as reply:
        data = json.loads(reply.read().decode("utf-8"))
    usage = data.get("usage") or {}
    cost = usage.get("prompt_tokens", 0) * PRICE_IN + usage.get("completion_tokens", 0) * PRICE_OUT
    answer = json.loads(data["choices"][0]["message"]["content"])
    result = {}
    for k, src in items.items():
        out = answer.get(k)
        if isinstance(out, str) and out.strip() and sorted(PLACEHOLDER.findall(out)) == sorted(PLACEHOLDER.findall(src)):
            result[src] = out.strip()
    return result, cost


def translate(strings: list[str], opener=urllib.request.urlopen, log=print) -> dict:
    """Traduce lo que falte. Devuelve un resumen; no lanza si no hay clave o red."""
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    todo = pending(strings)
    total = sum(len(v) for v in todo.values())
    if not total:
        return {"pendientes": 0, "traducidos": 0, "coste_usd": 0.0}
    if not key:
        return {"pendientes": total, "traducidos": 0, "coste_usd": 0.0, "error": "Falta OPENAI_API_KEY en las variables de entorno."}
    spent, done = 0.0, 0
    with LOCK:
        for lang, items in todo.items():
            auto_path = I18N / f"auto_{lang}.json"
            auto = _load(auto_path)
            for start in range(0, len(items), 60):
                if spent >= CAP_USD:
                    log(f"Tope de gasto alcanzado ({spent:.4f} US$).")
                    break
                batch = items[start:start + 60]
                try:
                    got, cost = _ask_openai(lang, batch, key, opener)
                except (urllib.error.URLError, OSError, ValueError, KeyError) as error:
                    log(f"No se pudo traducir a {lang}: {error}")
                    break
                spent += cost
                auto.update(got)
                done += len(got)
            I18N.mkdir(exist_ok=True)
            tmp = auto_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(auto, ensure_ascii=False, indent=0), encoding="utf-8")
            tmp.replace(auto_path)
    return {"pendientes": total, "traducidos": done, "coste_usd": round(spent, 5)}


def translate_recipe_in_background(recipe_id: str) -> None:
    def run() -> None:
        try:
            recipes = json.loads(RECETAS.read_text(encoding="utf-8"))["recetas"]
            recipe = next((r for r in recipes if str(r.get("id")) == str(recipe_id)), None)
            if recipe is not None:
                translate(recipe_strings(recipe), log=lambda *_: None)
        except Exception:
            pass  # la traducción nunca debe romper el guardado de una ficha
    threading.Thread(target=run, daemon=True).start()


def main() -> None:
    recipes = json.loads(RECETAS.read_text(encoding="utf-8"))["recetas"]
    strings = []
    for recipe in recipes:
        strings += recipe_strings(recipe)
    todo = pending(list(dict.fromkeys(strings)))
    print("Pendientes:", {k: len(v) for k, v in todo.items()})
    if "--ver" in sys.argv:
        return
    print(translate(list(dict.fromkeys(strings))))


if __name__ == "__main__":
    main()
