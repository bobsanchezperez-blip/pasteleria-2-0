"""Genera un anuncio vertical MP4 desde el catálogo local de Pastelería 2.0."""

from __future__ import annotations

import json
import math
import subprocess
import sys
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
FICHAS = ROOT.parent / "fichas"
DATA = json.loads((FICHAS / "recetas.json").read_text(encoding="utf-8"))
OUT = ROOT / "ANUNCIO_PASTELERIA_2_0_VERTICAL.mp4"
SILENT = ROOT / "_video_sin_audio.mp4"
AUDIO = ROOT / "_banda_sonora.wav"
POSTER = ROOT / "PORTADA_ANUNCIO.png"
WIDTH, HEIGHT, FPS = 720, 1280, 24
BG = (17, 16, 16)
CREAM = (245, 231, 215)
COPPER = (226, 157, 103)


@lru_cache(maxsize=None)
def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = Path("C:/Windows/Fonts/seguisb.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf")
    return ImageFont.truetype(str(path), size)


FONTS = {"eyebrow": font(20, True), "small": font(22), "body": font(28),
         "tiny": font(18, True), "section_title": font(42, True),
         "title": font(54, True), "hero": font(78, True), "layer": font(24, True)}


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    value = hex_color.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4)) + (alpha,)


def cover(image: Image.Image, size: tuple[int, int], zoom: float = 1.0,
          offset: tuple[float, float] = (0.5, 0.5)) -> Image.Image:
    image = image.convert("RGB")
    sw, sh = size
    ratio = max(sw / image.width, sh / image.height) * zoom
    resized = image.resize((max(sw, round(image.width * ratio)), max(sh, round(image.height * ratio))), Image.Resampling.LANCZOS)
    left = round((resized.width - sw) * offset[0])
    top = round((resized.height - sh) * offset[1])
    return resized.crop((left, top, left + sw, top + sh))


def image_for(recipe: dict) -> Image.Image:
    if recipe.get("imagenes"):
        return Image.open(FICHAS / recipe["imagenes"][0]["ruta"]).convert("RGB")
    source = Image.open(FICHAS / "cartel_referencia.jpeg").convert("RGB")
    x, y, w, h = recipe["foto"]
    return source.crop((x, y, x + w, y + h))


def short_name(name: str) -> str:
    clean = name.split("—", 1)[0].strip()
    if len(clean) > 36:
        clean = clean[:33].rstrip() + "…"
    return clean


def wrapped(draw: ImageDraw.ImageDraw, text: str, face: ImageFont.FreeTypeFont,
            max_width: int, max_lines: int = 3) -> list[str]:
    words, lines, current = text.split(), [], ""
    for word in words:
        trial = (current + " " + word).strip()
        if draw.textbbox((0, 0), trial, font=face)[2] <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
            if len(lines) == max_lines - 1:
                break
    if current and len(lines) < max_lines:
        lines.append(current)
    consumed = " ".join(lines)
    if len(consumed) < len(text) and lines:
        lines[-1] = lines[-1].rstrip("…") + "…"
    return lines


def text_center(draw: ImageDraw.ImageDraw, text: str, y: int, face: ImageFont.FreeTypeFont,
                fill=(255, 255, 255), spacing: int = 8) -> None:
    box = draw.multiline_textbbox((0, 0), text, font=face, align="center", spacing=spacing)
    draw.multiline_text(((WIDTH - (box[2] - box[0])) / 2, y), text, font=face, fill=fill, align="center", spacing=spacing)


def base_photo(recipe: dict, t: float) -> Image.Image:
    source = image_for(recipe)
    zoom = 1.03 + 0.10 * ease(t)
    x = 0.46 + 0.08 * math.sin((t - .5) * math.pi)
    frame = cover(source, (WIDTH, HEIGHT), zoom, (x, 0.48))
    frame = ImageEnhance.Color(frame).enhance(1.12)
    background = frame.filter(ImageFilter.GaussianBlur(18)).convert("RGBA")
    background.alpha_composite(Image.new("RGBA", (WIDTH, HEIGHT), (5, 5, 5, 85)))
    card = cover(source, (590, 760), 1.02 + 0.05 * ease(t), (0.5, 0.5))
    card = card.filter(ImageFilter.UnsharpMask(radius=2, percent=120, threshold=3))
    shadow = Image.new("RGBA", (620, 790), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((10, 10, 610, 780), 30, fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(15))
    background.alpha_composite(shadow, (50, 160))
    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, card.width, card.height), 26, fill=255)
    background.paste(card.convert("RGBA"), (65, 165), mask)
    return background


def intro_frame(t: float) -> Image.Image:
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), BG + (255,))
    draw = ImageDraw.Draw(canvas)
    for i in range(18):
        angle = i * math.pi * 2 / 18 + t * .6
        radius = 235 + 24 * math.sin(t * math.pi * 2 + i)
        x, y = WIDTH / 2 + math.cos(angle) * radius, 505 + math.sin(angle) * radius
        draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill=COPPER + (110,))
    alpha = round(255 * ease(min(1, t * 2.4)))
    text_center(draw, "FORMAS QUE DESPIERTAN EMOCIONES", 285, FONTS["eyebrow"], COPPER + (alpha,))
    text_center(draw, "PASTELERÍA", 385, FONTS["hero"], (255, 255, 255, alpha))
    text_center(draw, "2.0", 480, font(112, True), COPPER + (alpha,))
    draw.line((155, 635, 565, 635), fill=COPPER + (alpha,), width=2)
    text_center(draw, "DISEÑO  ·  SABOR  ·  INNOVACIÓN", 670, FONTS["body"], CREAM + (alpha,))
    text_center(draw, "BOBMOULDS", 1050, FONTS["title"], (255, 255, 255, alpha))
    text_center(draw, "CONCEPTOS DE PASTELERÍA EN DESARROLLO", 1125, FONTS["small"], COPPER + (alpha,))
    return canvas.convert("RGB")


def product_frame(recipe: dict, t: float) -> Image.Image:
    canvas = base_photo(recipe, t)
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle((0, 0, WIDTH, 160), fill=(12, 11, 11, 205))
    draw.rectangle((0, 990, WIDTH, HEIGHT), fill=(12, 11, 11, 225))
    draw.text((42, 42), recipe["id"], font=FONTS["eyebrow"], fill=COPPER)
    draw.text((WIDTH - 218, 42), "COLECCIÓN 2.0", font=FONTS["eyebrow"], fill=CREAM)
    name = short_name(recipe["nombre"])
    lines = wrapped(draw, name.upper(), FONTS["title"], WIDTH - 84, 2)
    draw.multiline_text((42, 1010), "\n".join(lines), font=FONTS["title"], fill="white", spacing=2)
    profile = str(recipe.get("perfil", ""))
    profile_lines = wrapped(draw, profile, FONTS["small"], WIDTH - 84, 2)
    draw.multiline_text((44, 1155), "\n".join(profile_lines), font=FONTS["small"], fill=CREAM, spacing=3)
    draw.rectangle((42, 975, 42 + round((WIDTH - 84) * t), 981), fill=COPPER)
    canvas.alpha_composite(overlay)
    return canvas.convert("RGB")


def section_frame(recipe: dict, t: float) -> Image.Image:
    source = cover(image_for(recipe), (WIDTH, HEIGHT), 1.18, (0.5 + .05 * math.sin(t * math.pi), .5))
    source = source.filter(ImageFilter.GaussianBlur(22)).convert("RGBA")
    source.alpha_composite(Image.new("RGBA", source.size, (8, 7, 7, 155)))
    draw = ImageDraw.Draw(source)
    draw.text((38, 46), recipe["id"] + "  ·  SECCIÓN DE SABORES", font=FONTS["eyebrow"], fill=COPPER)
    title = short_name(recipe["nombre"])
    title_face = FONTS["title"] if len(title) <= 24 else FONTS["section_title"]
    title_lines = wrapped(draw, title, title_face, WIDTH - 76, 2)
    draw.multiline_text((38, 90), "\n".join(title_lines), font=title_face, fill="white", spacing=1)
    layers = recipe["capas"]
    available = 720
    top, left, right = 255, 70, WIDTH - 70
    heights = [max(66, round(available * float(layer["g"]) / recipe["gramos_por_unidad"])) for layer in layers]
    scale = available / sum(heights)
    heights = [round(h * scale) for h in heights]
    y = top
    for i, (layer, height) in enumerate(zip(layers, heights)):
        local = max(0, min(1, t * len(layers) - i + .15))
        reveal = ease(local)
        current_right = left + round((right - left) * reveal)
        color = rgba(layer["color"], 238)
        draw.rounded_rectangle((left, y, max(left + 2, current_right), y + height - 7), 13, fill=color, outline=(255, 255, 255, 70), width=1)
        if reveal > .72:
            label = layer["nombre"]
            grams = str(layer["g"]) + " g"
            tw = draw.textbbox((0, 0), grams, font=FONTS["layer"])[2]
            available_text = right - left - tw - 58
            size = 24
            face = font(size, True)
            while size > 12 and draw.textbbox((0, 0), label, font=face)[2] > available_text:
                size -= 1
                face = font(size, True)
            draw.text((left + 18, y + max(8, (height - face.size) / 2 - 4)), label, font=face, fill=(25, 20, 18))
            draw.text((right - tw - 18, y + max(8, (height - FONTS["layer"].size) / 2 - 4)), grams, font=FONTS["layer"], fill=(25, 20, 18))
        y += height
    draw.text((70, 1030), "EXTERIOR", font=FONTS["eyebrow"], fill=COPPER)
    draw.line((185, 1044, 535, 1044), fill=CREAM, width=2)
    draw.polygon(((535, 1044), (518, 1035), (518, 1053)), fill=CREAM)
    draw.text((550, 1030), "BASE", font=FONTS["eyebrow"], fill=COPPER)
    text_center(draw, "ARQUITECTURA · TEXTURA · EQUILIBRIO", 1145, FONTS["body"], CREAM)
    return source.convert("RGB")


def finale_frame(t: float, recipes: list[dict]) -> Image.Image:
    canvas = Image.new("RGBA", (WIDTH, HEIGHT), BG + (255,))
    thumbs = [cover(image_for(r), (210, 270), 1.03, (.5, .5)) for r in recipes[-6:]]
    positions = [(25, 90), (255, 90), (485, 90), (25, 385), (255, 385), (485, 385)]
    for i, (thumb, pos) in enumerate(zip(thumbs, positions)):
        alpha = round(255 * ease(max(0, min(1, t * 2.2 - i * .12))))
        tile = thumb.convert("RGBA"); tile.putalpha(alpha)
        canvas.alpha_composite(tile, pos)
    shade = Image.new("RGBA", canvas.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(shade)
    sd.rectangle((0, 650, WIDTH, HEIGHT), fill=(14, 13, 13, 242)); canvas.alpha_composite(shade)
    draw = ImageDraw.Draw(canvas)
    text_center(draw, str(len(recipes)) + " ELABORACIONES", 740, FONTS["hero"], "white")
    text_center(draw, "CAPAS QUE CUENTAN UNA HISTORIA", 850, FONTS["body"], COPPER)
    draw.line((150, 930, 570, 930), fill=COPPER, width=3)
    text_center(draw, "BOBMOULDS", 1000, FONTS["title"], CREAM)
    text_center(draw, "PASTELERÍA 2.0", 1075, FONTS["body"], "white")
    text_center(draw, "Explora la colección", 1160, FONTS["small"], COPPER)
    return canvas.convert("RGB")


def soundtrack(duration: float) -> None:
    rate = 44100
    time = np.arange(round(duration * rate), dtype=np.float64) / rate
    envelope = np.minimum(1, time / 1.5) * np.minimum(1, (duration - time) / 2.0)
    audio = np.zeros_like(time)
    chords = [(110.0, 164.81, 220.0), (130.81, 196.0, 261.63), (98.0, 146.83, 196.0), (123.47, 185.0, 246.94)]
    bar = 4.0
    for index, chord in enumerate(chords * (math.ceil(duration / (bar * len(chords))) + 1)):
        start = index * bar
        if start >= duration:
            break
        local = time - start
        gate = (local >= 0) & (local < bar)
        fade = np.clip(local / .7, 0, 1) * np.clip((bar - local) / .8, 0, 1)
        for harmonic, frequency in enumerate(chord):
            audio += gate * fade * (0.055 / (harmonic + 1)) * np.sin(2 * np.pi * frequency * time)
    # Pulso suave y destellos de transición, enteramente sintéticos.
    for beat in np.arange(0.5, duration, 0.5):
        local = time - beat
        hit = (local >= 0) & (local < .22)
        audio += hit * .08 * np.exp(-local * 20) * np.sin(2 * np.pi * (72 - 35 * local) * local)
    rng = np.random.default_rng(20260921)
    for moment in np.arange(3.0, duration - 2, 2.2):
        local = time - moment
        whoosh = (local >= -.24) & (local < .28)
        shape = np.clip(1 - np.abs(local) / .28, 0, 1)
        audio += whoosh * shape * rng.normal(0, .018, len(time))
    audio *= envelope
    peak = max(.001, np.max(np.abs(audio)))
    pcm = np.int16(np.clip(audio / peak * .82, -1, 1) * 32767)
    stereo = np.column_stack((pcm, pcm)).ravel().tobytes()
    with wave.open(str(AUDIO), "wb") as target:
        target.setnchannels(2); target.setsampwidth(2); target.setframerate(rate); target.writeframes(stereo)


def main() -> None:
    runtime = Path.home() / "AppData/Local/Temp/bobmoulds_video_runtime"
    sys.path.insert(0, str(runtime))
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    recipes = DATA["recetas"]
    intro_seconds, product_seconds, section_seconds, finale_seconds = 3.2, 1.35, .95, 4.2
    duration = intro_seconds + len(recipes) * (product_seconds + section_seconds) + finale_seconds
    writer = imageio_ffmpeg.write_frames(str(SILENT), (WIDTH, HEIGHT), fps=FPS,
                                          codec="libx264", quality=7,
                                          output_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    writer.send(None)
    total = round(duration * FPS)
    intro_frames = round(intro_seconds * FPS)
    product_frames = round(product_seconds * FPS)
    section_frames = round(section_seconds * FPS)
    finale_start = intro_frames + len(recipes) * (product_frames + section_frames)
    for frame_index in range(total):
        if frame_index < intro_frames:
            frame = intro_frame(frame_index / max(1, intro_frames - 1))
        elif frame_index < finale_start:
            position = frame_index - intro_frames
            block = product_frames + section_frames
            recipe = recipes[position // block]
            within = position % block
            if within < product_frames:
                frame = product_frame(recipe, within / max(1, product_frames - 1))
            else:
                frame = section_frame(recipe, (within - product_frames) / max(1, section_frames - 1))
        else:
            frame = finale_frame((frame_index - finale_start) / max(1, total - finale_start - 1), recipes)
        if frame_index == 0:
            frame.save(POSTER, optimize=True)
        writer.send(np.asarray(frame, dtype=np.uint8))
    writer.close()
    soundtrack(duration)
    subprocess.run([ffmpeg, "-y", "-i", str(SILENT), "-i", str(AUDIO), "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(OUT)],
                   check=True, capture_output=True)
    SILENT.unlink(missing_ok=True)
    AUDIO.unlink(missing_ok=True)
    print(json.dumps({"output": str(OUT), "duration_seconds": round(duration, 2),
                      "resolution": f"{WIDTH}x{HEIGHT}", "fps": FPS,
                      "recipes": len(recipes), "bytes": OUT.stat().st_size}, ensure_ascii=False))


if __name__ == "__main__":
    main()
