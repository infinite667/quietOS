#!/usr/bin/env python3
"""Render the quietOS "q" ring mark as playbook.png (256x256) and quietOS.ico."""
import os
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEAL, OFF = (34, 199, 154), (236, 239, 242)
S, N = 4, 256


def mark():
    W = N * S
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, W - 1, W - 1], radius=int(W * 0.22), fill=(11, 13, 15, 255))
    cx, cy, R, st = W * 0.48, W * 0.45, W * 0.25, W * 0.045
    for k, a in ((1, 60), (2, 28)):
        r = R + k * W * 0.075
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=OFF + (a,), width=int(W * 0.008))
    glow = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([cx - W * 0.1, cy - W * 0.1, cx + W * 0.1, cy + W * 0.1], fill=TEAL + (150,))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(W * 0.05)))
    d = ImageDraw.Draw(img)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=OFF, width=int(st))
    sx = cx + R - st / 2
    d.rounded_rectangle([sx - st / 2, cy, sx + st / 2, cy + R + W * 0.13], radius=int(st / 2), fill=OFF)
    d.ellipse([cx - W * 0.055, cy - W * 0.055, cx + W * 0.055, cy + W * 0.055], fill=TEAL)
    return img.resize((N, N), Image.LANCZOS)


if __name__ == "__main__":
    im = mark()
    im.save(os.path.join(ROOT, "playbook", "playbook.png"))
    im.save(os.path.join(ROOT, "resources", "theme", "quietOS.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("icons written")
