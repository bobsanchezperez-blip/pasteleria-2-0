"""Valida el MP4 y crea una hoja de contacto para control visual."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
VIDEO = ROOT / "ANUNCIO_PASTELERIA_2_0_VERTICAL.mp4"
CONTACT = ROOT / "CONTROL_VISUAL.jpg"


def main() -> None:
    sys.path.insert(0, str(Path.home() / "AppData/Local/Temp/bobmoulds_video_runtime"))
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    check = subprocess.run([ffmpeg, "-v", "error", "-i", str(VIDEO), "-f", "null", "NUL"],
                           capture_output=True, text=True)
    if check.returncode:
        raise SystemExit(check.stderr)
    frames = []
    for index, moment in enumerate((1.5, 5.2, 12.1, 20.8, 28.2, 31.4), 1):
        target = ROOT / f"_control_{index}.jpg"
        subprocess.run([ffmpeg, "-y", "-ss", str(moment), "-i", str(VIDEO), "-frames:v", "1",
                        "-q:v", "2", str(target)], check=True, capture_output=True)
        frames.append((moment, Image.open(target).convert("RGB")))
    sheet = Image.new("RGB", (750, 920), (28, 27, 26))
    draw = ImageDraw.Draw(sheet)
    face = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 20)
    for i, (moment, frame) in enumerate(frames):
        thumb = frame.resize((225, 400), Image.Resampling.LANCZOS)
        x = 20 + (i % 3) * 245
        y = 35 + (i // 3) * 440
        sheet.paste(thumb, (x, y))
        draw.text((x, y + 404), f"{moment:.1f} s", font=face, fill=(230, 172, 122))
    sheet.save(CONTACT, quality=90, optimize=True)
    for _, frame in frames:
        frame.close()
    for index in range(1, 7):
        (ROOT / f"_control_{index}.jpg").unlink(missing_ok=True)
    print(json.dumps({"decode": "PASS", "contact_sheet": str(CONTACT),
                      "video_bytes": VIDEO.stat().st_size,
                      "has_faststart": VIDEO.read_bytes()[:200000].find(b"moov") >= 0}, ensure_ascii=False))


if __name__ == "__main__":
    main()
