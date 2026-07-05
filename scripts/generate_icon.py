from __future__ import annotations

import struct
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
ASSETS_DIR = BASE_DIR / "assets"
ICON_PATH = ASSETS_DIR / "app.ico"


def draw_with_pillow(path: Path) -> bool:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return False

    image = Image.new("RGBA", (256, 256), (34, 28, 54, 255))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((28, 28, 228, 228), radius=40, fill=(78, 60, 132, 255))
    draw.rectangle((74, 94, 102, 122), fill=(230, 240, 255, 255))
    draw.rectangle((154, 94, 182, 122), fill=(230, 240, 255, 255))
    draw.rectangle((82, 156, 174, 174), fill=(28, 22, 38, 255))
    draw.rectangle((54, 54, 74, 84), fill=(170, 120, 255, 255))
    draw.rectangle((182, 54, 202, 84), fill=(170, 120, 255, 255))

    try:
        font = ImageFont.truetype("arial.ttf", 32)
        draw.text((108, 184), "P", fill=(245, 240, 255, 255), font=font)
    except Exception:
        draw.text((112, 184), "P", fill=(245, 240, 255, 255))

    image.save(path, sizes=[(256, 256), (64, 64), (32, 32)])
    return True


def rect(pixels: bytearray, x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int, int]) -> None:
    width = 256
    b, g, r, a = color
    for y in range(max(0, y0), min(256, y1)):
        for x in range(max(0, x0), min(256, x1)):
            idx = (y * width + x) * 4
            pixels[idx : idx + 4] = bytes((b, g, r, a))


def draw_stdlib_icon(path: Path) -> None:
    width = height = 256
    pixels = bytearray((34, 28, 54, 255) * width * height)

    rect(pixels, 28, 28, 228, 228, (132, 60, 78, 255))
    rect(pixels, 74, 94, 102, 122, (255, 240, 230, 255))
    rect(pixels, 154, 94, 182, 122, (255, 240, 230, 255))
    rect(pixels, 82, 156, 174, 174, (38, 22, 28, 255))
    rect(pixels, 54, 54, 74, 84, (255, 120, 170, 255))
    rect(pixels, 182, 54, 202, 84, (255, 120, 170, 255))
    rect(pixels, 112, 184, 130, 214, (255, 240, 245, 255))
    rect(pixels, 130, 184, 156, 194, (255, 240, 245, 255))
    rect(pixels, 130, 202, 152, 212, (255, 240, 245, 255))

    xor_bitmap = bytearray()
    for y in range(height - 1, -1, -1):
        row_start = y * width * 4
        xor_bitmap.extend(pixels[row_start : row_start + width * 4])

    and_mask_stride = ((width + 31) // 32) * 4
    and_mask = bytes(and_mask_stride * height)
    bitmap_header = struct.pack(
        "<IIIHHIIIIII",
        40,
        width,
        height * 2,
        1,
        32,
        0,
        len(xor_bitmap) + len(and_mask),
        0,
        0,
        0,
        0,
    )
    image_data = bitmap_header + xor_bitmap + and_mask

    icon_dir = struct.pack("<HHH", 0, 1, 1)
    icon_entry = struct.pack(
        "<BBBBHHII",
        0,
        0,
        0,
        0,
        1,
        32,
        len(image_data),
        len(icon_dir) + 16,
    )
    path.write_bytes(icon_dir + icon_entry + image_data)


def main() -> int:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    if draw_with_pillow(ICON_PATH):
        print(f"Icon generated with Pillow: {ICON_PATH}")
    else:
        draw_stdlib_icon(ICON_PATH)
        print(f"Icon generated with stdlib fallback: {ICON_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
