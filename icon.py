from PIL import Image, ImageDraw


def make_icon_image(size=256):
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=s // 5, fill=(99, 102, 241, 255))
    w = max(2, s // 12)
    cx, cy, r = int(s * 0.34), int(s * 0.5), int(s * 0.17)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline="white", width=w)
    d.rectangle([cx + r - w // 2, cy - w // 2, int(s * 0.84), cy + w // 2], fill="white")
    d.rectangle([int(s * 0.64), cy, int(s * 0.64) + w, cy + int(s * 0.14)], fill="white")
    d.rectangle([int(s * 0.76), cy, int(s * 0.76) + w, cy + int(s * 0.10)], fill="white")
    return img


def save_ico(path):
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    make_icon_image(256).save(path, sizes=sizes)


if __name__ == "__main__":
    save_ico("icon.ico")
