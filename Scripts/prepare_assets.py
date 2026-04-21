from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "Assets" / "generated"

THEMES = ("fantasy", "candy", "gems", "modern")


def remove_dark_background(image: Image.Image, threshold: int = 18, soft: int = 58) -> Image.Image:
    image = image.convert("RGBA")
    result = Image.new("RGBA", image.size)
    source_pixels = image.load()
    target_pixels = result.load()
    for y in range(image.height):
        for x in range(image.width):
            r, g, b, a = source_pixels[x, y]
            brightness = max(r, g, b)
            if brightness <= threshold:
                alpha = 0
            elif brightness <= soft:
                alpha = int((brightness - threshold) / max(1, soft - threshold) * 190)
            else:
                alpha = a
            target_pixels[x, y] = (r, g, b, alpha)
    return result


def fit_and_save(image: Image.Image, size: tuple[int, int], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fitted = ImageOps.fit(image.convert("RGBA"), size, method=Image.Resampling.LANCZOS)
    fitted.save(path)


def crop_tiles(theme: str) -> None:
    source_path = ASSETS / "tiles" / f"{theme}_sheet.png"
    if not source_path.exists():
        return
    sheet = Image.open(source_path).convert("RGBA")
    cell_w = sheet.width // 4
    cell_h = sheet.height // 2
    tile_dir = ASSETS / "tiles" / theme
    tile_dir.mkdir(parents=True, exist_ok=True)
    for index in range(8):
        col = index % 4
        row = index // 4
        square = min(cell_w, cell_h)
        top_padding = (cell_h - square) // 2
        box = (
            col * cell_w,
            row * cell_h + top_padding,
            col * cell_w + square,
            row * cell_h + top_padding + square,
        )
        cropped = sheet.crop(box)
        cropped = remove_dark_background(cropped)
        contained = ImageOps.contain(cropped, (320, 320), method=Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (320, 320), (0, 0, 0, 0))
        offset = ((320 - contained.width) // 2, (320 - contained.height) // 2)
        canvas.paste(contained, offset, contained)
        filename = "collectible.png" if index == 7 else f"tile_{index}.png"
        canvas.save(tile_dir / filename)


def prepare_background(theme: str) -> None:
    source_path = ASSETS / "backgrounds" / f"{theme}_bg_source.png"
    if source_path.exists():
        fit_and_save(Image.open(source_path), (1600, 900), ASSETS / "backgrounds" / f"{theme}_bg.png")


def prepare_ui(theme: str) -> None:
    source_path = ASSETS / "ui" / f"{theme}_ui_source.png"
    if source_path.exists():
        image = remove_dark_background(Image.open(source_path), threshold=16, soft=60)
        fit_and_save(image, (1024, 512), ASSETS / "ui" / f"{theme}_ui.png")


def prepare_icon() -> None:
    source = ASSETS / "icons" / "brilliora_icon_source.png"
    if not source.exists():
        return
    image = remove_dark_background(Image.open(source), threshold=14, soft=70)
    fit_and_save(image, (512, 512), ASSETS / "icons" / "brilliora_icon.png")
    fit_and_save(image, (256, 256), ASSETS / "icons" / "brilliora_icon_256.png")
    icon_sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)]
    image.save(ASSETS / "icons" / "brilliora.ico", sizes=icon_sizes)


def main() -> None:
    for theme in THEMES:
        crop_tiles(theme)
        prepare_background(theme)
        prepare_ui(theme)
    prepare_icon()


if __name__ == "__main__":
    main()
