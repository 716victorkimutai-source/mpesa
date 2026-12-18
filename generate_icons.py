from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def create_icon(
    output_path: Path,
    size: int,
    bg_color: tuple[int, int, int] = (16, 185, 129),
    fg_color: tuple[int, int, int] = (255, 255, 255),
    label: str = "S",
) -> None:
    image = Image.new("RGB", (size, size), color=bg_color)
    draw = ImageDraw.Draw(image)

    padding = max(4, size // 16)
    draw.rounded_rectangle(
        [padding, padding, size - padding, size - padding],
        radius=max(8, size // 5),
        outline=fg_color,
        width=max(2, size // 64),
    )

    font = ImageFont.load_default(size=max(12, int(size * 0.42)))
    bbox = draw.textbbox((0, 0), label, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]

    x = (size - text_width) / 2 - bbox[0]
    y = (size - text_height) / 2 - bbox[1]
    draw.text((x, y), label, fill=fg_color, font=font)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, format="PNG")


if __name__ == "__main__":
    assets_dir = Path("static/icons")
    create_icon(assets_dir / "icon-192.png", 192, label="S")
    create_icon(assets_dir / "icon-512.png", 512, label="S")
    print("Icons generated successfully.")
