# -*- coding: utf-8 -*-
"""Генерирует icon.ico (батарея с молнией) для приложения. Требует Pillow."""
from PIL import Image, ImageDraw

def draw(size):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size
    # скруглённый фон
    d.rounded_rectangle([s*0.04, s*0.04, s*0.96, s*0.96], radius=s*0.22,
                        fill=(27, 32, 40, 255))
    # корпус батареи
    bx0, by0, bx1, by1 = s*0.26, s*0.22, s*0.74, s*0.80
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=s*0.06,
                        outline=(82, 196, 26, 255), width=max(2, int(s*0.04)))
    # контакт
    d.rounded_rectangle([s*0.42, s*0.14, s*0.58, s*0.22], radius=s*0.02,
                        fill=(82, 196, 26, 255))
    # уровень заряда
    d.rounded_rectangle([bx0+s*0.05, by0+s*0.28, bx1-s*0.05, by1-s*0.05],
                        radius=s*0.03, fill=(82, 196, 26, 255))
    # молния
    cx = s*0.5
    bolt = [(cx+s*0.04, s*0.30), (cx-s*0.10, s*0.54), (cx, s*0.54),
            (cx-s*0.04, s*0.72), (cx+s*0.12, s*0.46), (cx+s*0.02, s*0.46)]
    d.polygon(bolt, fill=(255, 255, 255, 255))
    return img

def main():
    sizes = [16, 24, 32, 48, 64, 128, 256]
    imgs = [draw(s) for s in sizes]
    imgs[0].save("icon.ico", sizes=[(s, s) for s in sizes],
                 append_images=imgs[1:])
    print("icon.ico создан")

if __name__ == "__main__":
    main()
