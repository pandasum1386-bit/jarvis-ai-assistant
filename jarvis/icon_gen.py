"""Generate K.A.U.L. multi-resolution app icons (.png and .ico) from bundled kaul_icon_src.png."""

from __future__ import annotations

from pathlib import Path


def generate_arc_icon(output_dir: str | Path = "assets") -> Path:
    """Export multi-resolution .ico/.png icons using the official K.A.U.L. pixel-K icon image."""
    from PIL import Image, ImageDraw  # type: ignore

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    src_path = Path(__file__).resolve().parent / "assets" / "kaul_icon_src.png"

    if src_path.exists():
        img = Image.open(src_path).convert("RGBA")
        if img.size != (512, 512):
            img = img.resize((512, 512), Image.Resampling.LANCZOS)
    else:
        # Minimal clean dark-rounded fallback if source image is missing
        img = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((20, 20, 492, 492), radius=108, fill=(24, 28, 38, 255), outline=(255, 255, 255, 210), width=10)

    sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    for stem in ("kaul", "jarvis"):
        img.save(out_dir / f"{stem}.png", format="PNG")
        img.save(out_dir / f"{stem}.ico", format="ICO", sizes=sizes)
    return out_dir / "kaul.ico"


if __name__ == "__main__":
    path = generate_arc_icon()
    print(f"Generated K.A.U.L. icon: {path}")
