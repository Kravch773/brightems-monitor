# -*- coding: utf-8 -*-
"""Генерує багаторозмірний icon.ico (16..256 px, батарея з блискавкою) для BrightEMS Monitor v2."""
from PIL import Image, ImageDraw


def draw(size=256):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size
    # Темний сучасний фон із тонкою рамкою
    d.rounded_rectangle(
        [s * 0.04, s * 0.04, s * 0.96, s * 0.96],
        radius=s * 0.22,
        fill=(18, 24, 34, 255),
        outline=(45, 58, 76, 255),
        width=max(1, int(s * 0.025)),
    )
    # Корпус батареї
    bx0, by0, bx1, by1 = s * 0.27, s * 0.24, s * 0.73, s * 0.82
    d.rounded_rectangle(
        [bx0, by0, bx1, by1],
        radius=s * 0.07,
        outline=(34, 197, 94, 255),
        width=max(2, int(s * 0.045)),
    )
    # Верхній контакт батареї
    d.rounded_rectangle(
        [s * 0.41, s * 0.14, s * 0.59, s * 0.23],
        radius=s * 0.03,
        fill=(34, 197, 94, 255),
    )
    # Заповнення заряду
    pad = s * 0.055
    d.rounded_rectangle(
        [bx0 + pad, by0 + s * 0.18, bx1 - pad, by1 - pad],
        radius=s * 0.035,
        fill=(34, 197, 94, 255),
    )
    # Біла блискавка по центру
    cx = s * 0.50
    bolt = [
        (cx + s * 0.04, s * 0.30),
        (cx - s * 0.11, s * 0.55),
        (cx - s * 0.01, s * 0.55),
        (cx - s * 0.05, s * 0.74),
        (cx + s * 0.11, s * 0.48),
        (cx + s * 0.01, s * 0.48),
    ]
    d.polygon(bolt, fill=(255, 255, 255, 255))
    return img


def main():
    sizes = [256, 128, 64, 48, 32, 24, 16]
    # Важливо: зберігаємо від найбільшого 256x256, інакше Pillow ігнорує більші розміри!
    base = draw(256)
    base.save("icon.ico", format="ICO", sizes=[(s, s) for s in sizes])
    print("icon.ico создан (multi-size 16..256)")


if __name__ == "__main__":
    main()
