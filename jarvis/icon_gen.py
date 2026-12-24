"""Generate an Iron Man Arc Reactor icon (.png and .ico) for JARVIS."""

from __future__ import annotations

import math
from pathlib import Path


def generate_arc_icon(output_dir: str | Path = "assets") -> Path:
    """Render a crisp multi-resolution Arc Reactor icon using Pillow."""
    from PIL import Image, ImageDraw  # type: ignore

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    size = 512
    cx = cy = size // 2

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Dark circular housing
    draw.ellipse((16, 16, size - 16, size - 16), fill=(6, 14, 24, 255), outline=(0, 229, 255, 220), width=12)

    # Soft concentric glow rings
    for r, alpha, width in ((210, 70, 18), (186, 150, 8), (154, 220, 14), (112, 180, 6)):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(0, 229, 255, alpha), width=width)

    # 10 segmented Arc Reactor coils
    for i in range(10):
        angle = math.radians(i * 36)
        r_in, r_out = 122, 168
        x1 = cx + math.cos(angle) * r_in
        y1 = cy + math.sin(angle) * r_in
        x2 = cx + math.cos(angle) * r_out
        y2 = cy + math.sin(angle) * r_out
        draw.line((x1, y1, x2, y2), fill=(5, 16, 28, 255), width=16)

    # Glowing white-cyan core
    draw.ellipse((cx - 88, cy - 88, cx + 88, cy + 88), fill=(0, 229, 255, 120))
    draw.ellipse((cx - 64, cy - 64, cx + 64, cy + 64), fill=(180, 250, 255, 235), outline=(0, 229, 255, 255), width=8)
    draw.ellipse((cx - 34, cy - 34, cx + 34, cy + 34), fill=(255, 255, 255, 255))

    png_path = out_dir / "jarvis.png"
    ico_path = out_dir / "jarvis.ico"
    img.save(png_path, format="PNG")
    img.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return ico_path


if __name__ == "__main__":
    path = generate_arc_icon()
    print(f"Generated icon: {path}")
