"""Shrink the README pictures so they load quickly on a phone: 1600 pixels wide, a 256-colour palette.

Run after re-rendering any picture from docs/source: python3 docs/source/shrink_pictures.py
"""
from pathlib import Path

from PIL import Image

DOCS = Path(__file__).resolve().parents[1]
for name in ("journey", "cleanteam", "finding", "deck", "attacklab", "architecture", "architecture-overview", "architecture-detailed",
             "value", "shield", "quantum", "intake", "qa", "dealmap", "dealmap_world", "dealstoppers", "deal_layers", "deal_layers_ai"):
    path = DOCS / f"{name}.png"
    image = Image.open(path).convert("RGB")
    if image.width > 1600:
        image = image.resize((1600, round(image.height * 1600 / image.width)), Image.LANCZOS)
    image.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(path, optimize=True)
    print(f"{name}.png: {path.stat().st_size // 1024} KB")
