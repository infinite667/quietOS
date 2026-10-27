import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = "resources/theme/quietOS.png"
FINAL_W, FINAL_H = 1920, 1080
S = 2                                   # supersample factor
W, H = FINAL_W * S, FINAL_H * S

TEAL = (34, 199, 154)
OFFWHITE = (236, 239, 242)
GRAY = (142, 149, 160)

FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-%s.ttc"


def font(weight, px):
    return ImageFont.truetype(FONT_PATH % weight, int(px * S))


# --- background: near-black with a very soft lift behind the mark, dithered to avoid banding
cx, cy = FINAL_W / 2 * S, 440 * S
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
dist = np.sqrt(((xx - cx) / (W * 0.62)) ** 2 + ((yy - cy) / (H * 0.78)) ** 2)
t = np.clip(1.0 - dist, 0, 1) ** 1.8
center = np.array([14, 18, 21], np.float32)
edge = np.array([3, 4, 5], np.float32)
bg = edge[None, None, :] + (center - edge)[None, None, :] * t[:, :, None]
rng = np.random.default_rng(7)
bg += rng.normal(0, 0.85, size=bg.shape).astype(np.float32)
img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

# --- logo mark: a "q" ring with faint echo rings (quiet waves) and a teal core
mx, my = FINAL_W / 2 * S, 330 * S
R = 62 * S
stroke = 7 * S

glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.ellipse([mx - 34 * S, my - 34 * S, mx + 34 * S, my + 34 * S], fill=TEAL + (150,))
glow = glow.filter(ImageFilter.GaussianBlur(26 * S))
img = Image.alpha_composite(img, glow)

layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(layer)
for k, a in ((1, 62), (2, 30)):                 # echo rings fade outward
    rr = R + k * 27 * S
    d.ellipse([mx - rr, my - rr, mx + rr, my + rr], outline=OFFWHITE + (a,), width=int(2 * S))
img = Image.alpha_composite(img, layer)

layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(layer)
d.ellipse([mx - R, my - R, mx + R, my + R], outline=OFFWHITE + (255,), width=stroke)
sx = mx + R - stroke / 2                          # stem of the q, flush with the ring's right edge
d.rounded_rectangle([sx - stroke / 2, my, sx + stroke / 2, my + R + 36 * S], radius=stroke // 2, fill=OFFWHITE + (255,))
d.ellipse([mx - 15 * S, my - 15 * S, mx + 15 * S, my + 15 * S], fill=TEAL + (255,))
img = Image.alpha_composite(img, layer)


def tracked_width(text, f, tr):
    return sum(f.getlength(c) + tr for c in text) - tr


def draw_tracked(draw, x, y, text, f, fill, tr):
    for c in text:
        draw.text((x, y), c, font=f, fill=fill)
        x += f.getlength(c) + tr
    return x


# --- wordmark: quiet (light, off-white) + OS (medium, teal)
layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(layer)
f_light, f_med = font("Light", 84), font("Medium", 84)
tr = 2.0 * S
w1, w2 = tracked_width("quiet", f_light, tr), tracked_width("OS", f_med, tr)
total = w1 + tr + w2
x0 = (W - total) / 2
base_y = 548 * S
asc = f_light.getmetrics()[0]
x = draw_tracked(d, x0, base_y - asc, "quiet", f_light, OFFWHITE + (255,), tr)
draw_tracked(d, x + tr, base_y - asc, "OS", f_med, TEAL + (255,), tr)

# --- short rule + slogan
ry = 626 * S
d.rounded_rectangle([W / 2 - 22 * S, ry, W / 2 + 22 * S, ry + 2 * S], radius=S, fill=TEAL + (200,))
f_s = font("DemiLight", 22)
slogan = "The quieter we become, the more we perform."
tr_s = 1.5 * S
sw = tracked_width(slogan, f_s, tr_s)
sa = f_s.getmetrics()[0]
draw_tracked(d, (W - sw) / 2, 668 * S - sa, slogan, f_s, GRAY + (255,), tr_s)
img = Image.alpha_composite(img, layer)

final = img.convert("RGB").resize((FINAL_W, FINAL_H), Image.LANCZOS)
final.save(OUT, "PNG", optimize=True)
print(final.size, OUT)
