"""Generate the K.A.U.L. (Keeping All Users Lazy) pixel-holographic app icon (.png and .ico)."""

from __future__ import annotations

import math
from pathlib import Path


def generate_arc_icon(output_dir: str | Path = "assets") -> Path:
    """Render a crisp K.A.U.L. light-blue → deep-blue constellation/pixel icon using Pillow."""
    from PIL import Image, ImageDraw, ImageFont  # type: ignore

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    size = 512
    cx = cy = size // 2

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded dark navy glass badge background
    draw.rounded_rectangle(
        (20, 20, size - 20, size - 20),
        radius=116,
        fill=(6, 14, 30, 255),
        outline=(56, 189, 248, 235),
        width=12,
    )

    # Deep blue inner halo ring
    draw.ellipse((66, 66, size - 66, size - 66), fill=(13, 71, 161, 115), outline=(56, 189, 248, 175), width=8)

    # Constellation / mind-map star nodes around the rim
    nodes = []
    for i in range(8):
        ang = math.radians(i * 45 + 22.5)
        nx = cx + math.cos(ang) * 168
        ny = cy + math.sin(ang) * 168
        nodes.append((nx, ny))
    for i in range(len(nodes)):
        x1, y1 = nodes[i]
        x2, y2 = nodes[(i + 1) % len(nodes)]
        draw.line((x1, y1, x2, y2), fill=(56, 189, 248, 120), width=4)
    for idx, (nx, ny) in enumerate(nodes):
        sz = 12 if idx % 2 == 0 else 8
        draw.rectangle((nx - sz, ny - sz, nx + sz, ny + sz), fill=(56, 189, 248, 235))
        draw.rectangle((nx - sz // 2, ny - sz // 2, nx + sz // 2, ny + sz // 2), fill=(240, 250, 255, 255))

    # Crisp shadowed circular center core
    draw.ellipse((cx - 116, cy - 116, cx + 116, cy + 116), fill=(10, 26, 56, 250), outline=(56, 189, 248, 255), width=10)

    # Draw bold geometric white "K" in the center
    font_loaded = False
    for fpath in (
        Path("jarvis/assets/fonts/AaYuanWeiTuSi-2.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ):
        if fpath.exists():
            try:
                fnt = ImageFont.truetype(str(fpath), 148)
                draw.text((cx, cy - 6), "K", fill=(255, 255, 255, 255), font=fnt, anchor="mm")
                font_loaded = True
                break
            except Exception:
                pass
    if not font_loaded:
        # Geometric fallback K strokes
        draw.rectangle((cx - 46, cy - 68, cx - 22, cy + 68), fill=(255, 255, 255, 255))
        draw.polygon([(cx - 22, cy + 4), (cx + 40, cy - 68), (cx + 60, cy - 52), (cx + 2, cy + 16)], fill=(255, 255, 255, 255))
        draw.polygon([(cx - 18, cy - 8), (cx + 60, cy + 60), (cx + 38, cy + 70), (cx - 26, cy + 12)], fill=(255, 255, 255, 255))

    # Corner pixel sparkle accents
    for px, py, sz in ((92, 92, 10), (420, 92, 8), (92, 420, 8), (420, 420, 10)):
        draw.rectangle((px - sz, py - sz, px + sz, py + sz), fill=(56, 189, 248, 220))
        draw.rectangle((px - sz // 2, py - sz // 2, px + sz // 2, py + sz // 2), fill=(255, 255, 255, 255))

    # Save K.A.U.L. icon (plus legacy jarvis.ico/png aliases)
    sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    for stem in ("kaul", "jarvis"):
        img.save(out_dir / f"{stem}.png", format="PNG")
        img.save(out_dir / f"{stem}.ico", format="ICO", sizes=sizes)
    return out_dir / "kaul.ico"


if __name__ == "__main__":
    path = generate_arc_icon()
    print(f"Generated K.A.U.L. icon: {path}")
