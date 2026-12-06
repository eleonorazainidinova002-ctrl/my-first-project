# -*- coding: utf-8 -*-
"""Цветные фоны со светом и силуэтами людей (процедурно, без нейросетей)."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1280, 720
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)


# ---------------------------------------------------------------- помощники
def grad(top, bottom):
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    return np.broadcast_to(np.array(top, np.float32) * (1 - t) + np.array(bottom, np.float32) * t, (H, W, 3)).copy()


def glow(a, cx, cy, r, color, k=1.0, sy=1.0):
    d2 = ((XX - cx) ** 2 + ((YY - cy) / sy) ** 2) / (r * r)
    a += np.exp(-d2)[..., None] * np.array(color, np.float32) * k
    return a


def cone(a, x0, y0, spread, length, color, k=1.0):
    """Конус света от лампы вниз."""
    dy = (YY - y0).clip(0)
    width = 10 + dy * spread
    m = np.exp(-((XX - x0) / width) ** 2) * (dy > 0) * np.exp(-dy / length)
    a += m[..., None] * np.array(color, np.float32) * k
    return a


def to_img(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def text_glow(img, xy, txt, size, color, glow_col, r=14, font=FONT_MONO):
    f = ImageFont.truetype(font, size)
    layer = Image.new("RGB", img.size)
    ImageDraw.Draw(layer).text(xy, txt, font=f, fill=glow_col, anchor="mm")
    layer = layer.filter(ImageFilter.GaussianBlur(r))
    out = to_img(np.asarray(img, np.float32) + np.asarray(layer, np.float32))
    ImageDraw.Draw(out).text(xy, txt, font=f, fill=color, anchor="mm")
    return out


def person_mask(x, feet, h, hair="long", dress=False, arms_out=False, hunch=0.0):
    """Маска силуэта человека: x — центр, feet — уровень ног, h — рост в пикселях."""
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    u = h / 8.0  # «голова» как модуль
    top = feet - h
    hx = x + hunch * u
    # голова
    d.ellipse((hx - 0.48 * u, top, hx + 0.48 * u, top + 1.15 * u), fill=255)
    # волосы
    if hair == "long":
        d.polygon([(hx - 0.55 * u, top + 0.3 * u), (hx + 0.55 * u, top + 0.3 * u),
                   (hx + 0.75 * u, top + 2.6 * u), (hx - 0.75 * u, top + 2.6 * u)], fill=255)
    elif hair == "bun":
        d.ellipse((hx - 0.3 * u, top - 0.35 * u, hx + 0.3 * u, top + 0.2 * u), fill=255)
    # шея и плечи
    d.rectangle((hx - 0.18 * u, top + 1.0 * u, hx + 0.18 * u, top + 1.5 * u), fill=255)
    sh = top + 1.45 * u
    if dress:
        d.polygon([(hx - 0.95 * u, sh + 0.2 * u), (hx + 0.95 * u, sh + 0.2 * u),
                   (x + 1.5 * u, feet - 0.3 * u), (x - 1.5 * u, feet - 0.3 * u)], fill=255)
    else:
        d.polygon([(hx - 0.95 * u, sh + 0.2 * u), (hx + 0.95 * u, sh + 0.2 * u),
                   (x + 0.75 * u, top + 4.3 * u), (x - 0.75 * u, top + 4.3 * u)], fill=255)
        d.polygon([(x - 0.8 * u, top + 4.2 * u), (x + 0.8 * u, top + 4.2 * u),
                   (x + 0.55 * u, feet), (x + 0.1 * u, feet), (x, top + 5.2 * u),
                   (x - 0.1 * u, feet), (x - 0.55 * u, feet)], fill=255)
    d.ellipse((hx - 0.95 * u, sh, hx - 0.45 * u, sh + 0.6 * u), fill=255)
    d.ellipse((hx + 0.45 * u, sh, hx + 0.95 * u, sh + 0.6 * u), fill=255)
    # руки
    if arms_out:
        d.line((hx - 0.8 * u, sh + 0.3 * u, x - 1.9 * u, sh + 2.2 * u), fill=255, width=int(0.32 * u))
        d.line((hx + 0.8 * u, sh + 0.3 * u, x + 1.9 * u, sh + 2.2 * u), fill=255, width=int(0.32 * u))
    else:
        d.line((hx - 0.82 * u, sh + 0.3 * u, x - 1.0 * u, top + 4.3 * u), fill=255, width=int(0.3 * u))
        d.line((hx + 0.82 * u, sh + 0.3 * u, x + 1.0 * u, top + 4.3 * u), fill=255, width=int(0.3 * u))
    return m.filter(ImageFilter.GaussianBlur(1.2))


def add_person(a, mask, body=(6, 5, 7), rim=(255, 200, 120), rim_dx=6, rim_k=1.0, eyes=None):
    """Тёмный силуэт с контровым светом (rim) со стороны rim_dx."""
    m = np.asarray(mask, np.float32)[..., None] / 255
    shifted = np.roll(np.asarray(mask, np.float32), -rim_dx, axis=1)[..., None] / 255
    rim_m = np.clip(m - shifted, 0, 1)
    rim_m = np.asarray(Image.fromarray((rim_m[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)),
                       np.float32)[..., None] / 255
    a = a * (1 - m) + np.array(body, np.float32) * m
    a += rim_m * np.array(rim, np.float32) * rim_k
    if eyes:
        for ex, ey, col in eyes:
            glow(a, ex, ey, 4, col, 1.6)
            glow(a, ex, ey, 14, col, 0.35)
    return a


def fog(a, k=18, color=(90, 100, 130), seed=0):
    rng = np.random.default_rng(seed)
    n = rng.random((H // 40 + 2, W // 40 + 2)).astype(np.float32)
    n = np.asarray(Image.fromarray((n * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
                   .filter(ImageFilter.GaussianBlur(40)), np.float32)[..., None] / 255
    return a + n * np.array(color, np.float32) * (k / 100)


def floor_reflect(a, y0, k=0.25):
    part = a[2 * y0 - H:y0][::-1] if 2 * y0 - H >= 0 else None
    if part is not None:
        fade = np.linspace(k, 0, H - y0, dtype=np.float32)[:, None, None]
        a[y0:] = a[y0:] * (1 - fade) + part * fade
    return a


# ---------------------------------------------------------------- сцены
def bg_black():
    a = grad((14, 6, 22), (30, 6, 12))
    glow(a, 640, 300, 420, (70, 10, 30), 0.8)
    return to_img(fog(a, 20, (60, 40, 90), 1))


def bg_hallway():
    """Подъездный коридор: жёлтая лампа, зелёные стены, двери по бокам."""
    a = grad((18, 30, 26), (8, 12, 12))
    img = to_img(a)
    d = ImageDraw.Draw(img)
    vx, vy = 640, 330
    d.polygon([(0, 0), (vx - 120, vy - 110), (vx - 120, vy + 110), (0, H)], fill=(30, 58, 48))
    d.polygon([(W, 0), (vx + 120, vy - 110), (vx + 120, vy + 110), (W, H)], fill=(26, 50, 42))
    d.polygon([(0, H), (vx - 120, vy + 110), (vx + 120, vy + 110), (W, H)], fill=(40, 28, 22))
    d.rectangle((vx - 120, vy - 110, vx + 120, vy + 110), fill=(10, 12, 14))
    for i, (x1, x2) in enumerate(((120, 260), (330, 400))):  # двери слева/справа
        y1, y2 = vy - 110 + (vx - 120 - x1) * -0.0 - (400 - x1) * 0.5, vy + 110 + (400 - x1) * 0.9
        d.polygon([(x1, 120 + i * 90), (x2, 180 + i * 60), (x2, 560 - i * 60), (x1, 640 - i * 80)], fill=(70, 30, 22))
        d.polygon([(W - x1, 120 + i * 90), (W - x2, 180 + i * 60), (W - x2, 560 - i * 60), (W - x1, 640 - i * 80)],
                  fill=(64, 28, 20))
    a = np.asarray(img, np.float32)
    glow(a, vx, 120, 30, (255, 230, 150), 1.4)
    cone(a, vx, 130, 0.9, 420, (255, 200, 110), 0.55)
    glow(a, vx, vy + 40, 160, (20, 60, 40), 0.6)
    a = add_person(a, person_mask(vx, vy + 105, 150, hair="long", dress=True), rim=(120, 255, 170), rim_dx=3,
                   rim_k=0.6, eyes=[(vx - 6, vy - 26, (255, 40, 30)), (vx + 6, vy - 26, (255, 40, 30))])
    return to_img(fog(a, 16, (80, 110, 90), 2))


def bg_room():
    """Квартира Анны: коробки, тёплая лампа, синее окно."""
    a = grad((22, 16, 30), (12, 8, 14))
    img = to_img(a)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 470, W, H), fill=(42, 28, 22))  # пол
    d.rectangle((820, 80, 1140, 400), fill=(30, 50, 110))  # окно
    d.line((980, 80, 980, 400), fill=(16, 16, 24), width=10)
    d.line((820, 240, 1140, 240), fill=(16, 16, 24), width=10)
    for bx, by, bw, bh, c in ((120, 380, 220, 150, (120, 82, 48)), (300, 420, 200, 120, (140, 96, 56)),
                              (170, 290, 160, 100, (110, 74, 44)), (560, 450, 160, 90, (130, 88, 50))):
        d.rectangle((bx, by, bx + bw, by + bh), fill=c)
        d.line((bx, by + 18, bx + bw, by + 18), fill=(170, 150, 110), width=6)
    d.polygon([(720, 470), (760, 300), (800, 470)], fill=(50, 30, 24))  # торшер
    a = np.asarray(img, np.float32)
    glow(a, 980, 240, 260, (40, 80, 200), 0.6)
    glow(a, 760, 280, 60, (255, 200, 120), 1.0)
    glow(a, 760, 360, 300, (180, 110, 50), 0.45)
    return to_img(fog(a, 10, (70, 70, 120), 3))


def bg_anna():
    """Анна у окна: синий лунный свет, красный отблеск домофона."""
    a = grad((10, 14, 34), (6, 6, 12))
    img = to_img(a)
    d = ImageDraw.Draw(img)
    d.rectangle((700, 60, 1120, 460), fill=(40, 70, 150))
    d.line((910, 60, 910, 460), fill=(10, 12, 20), width=12)
    d.line((700, 250, 1120, 250), fill=(10, 12, 20), width=12)
    d.rectangle((0, 520, W, H), fill=(16, 14, 22))
    a = np.asarray(img, np.float32)
    glow(a, 910, 250, 300, (50, 100, 230), 0.7)
    glow(a, 120, 330, 160, (230, 30, 40), 0.5)
    a = add_person(a, person_mask(560, 640, 440, hair="long"), body=(8, 8, 14), rim=(120, 170, 255), rim_dx=-7,
                   rim_k=1.2)
    a = add_person(a, Image.new("L", (W, H), 0), rim=(0, 0, 0))
    glow(a, 560, 560, 220, (20, 30, 70), 0.3)
    return to_img(fog(a, 12, (60, 80, 160), 4))


def bg_landlady():
    """Хозяйка в дверном проёме, красный контровой свет, связка ключей."""
    a = grad((8, 4, 6), (4, 2, 3))
    img = to_img(a)
    d = ImageDraw.Draw(img)
    d.rectangle((440, 40, 840, 700), fill=(150, 20, 24))  # освещённый проём
    a = np.asarray(img, np.float32)
    glow(a, 640, 300, 260, (255, 60, 40), 0.7)
    a = add_person(a, person_mask(640, 700, 560, hair="bun", dress=True), body=(10, 3, 4), rim=(255, 120, 80),
                   rim_dx=8, rim_k=1.3, eyes=[(626, 220, (255, 230, 200)), (654, 220, (255, 230, 200))])
    img = to_img(a)
    d = ImageDraw.Draw(img)
    for i in range(4):  # ключи
        d.line((770, 470, 760 + i * 9, 520 + i * 6), fill=(230, 190, 90), width=4)
    d.ellipse((760, 455, 785, 480), outline=(230, 190, 90), width=4)
    return img


def bg_annas():
    """Ряд седых Анн в тёмной квартире 47."""
    a = grad((14, 10, 16), (4, 3, 5))
    glow(a, 640, 260, 380, (120, 20, 30), 0.5)
    for i, (x, h) in enumerate(((240, 360), (420, 400), (640, 440), (860, 400), (1040, 360))):
        a = add_person(a, person_mask(x, 600 + (i % 2) * 20, h, hair="long", dress=True), body=(14, 12, 16),
                       rim=(220, 220, 235), rim_dx=5 if x < 640 else -5, rim_k=0.9,
                       eyes=[(x - h / 8 * 0.18, 600 + (i % 2) * 20 - h + h / 8 * 0.55, (230, 240, 255)),
                             (x + h / 8 * 0.18, 600 + (i % 2) * 20 - h + h / 8 * 0.55, (230, 240, 255))])
    return to_img(fog(a, 22, (120, 110, 140), 5))


def bg_clock():
    a = grad((20, 2, 6), (8, 1, 3))
    glow(a, 640, 300, 360, (200, 0, 20), 0.35)
    return text_glow(to_img(a), (640, 300), "3:17", 230, (255, 40, 40), (200, 0, 0), 26)


def bg_intercom():
    a = grad((12, 22, 20), (6, 10, 10))
    img = to_img(a)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((470, 40, 810, 470), 18, fill=(48, 50, 54), outline=(90, 92, 96), width=3)
    d.rectangle((510, 80, 770, 250), fill=(4, 30, 12))
    for i in range(12):
        x, y = 525 + (i % 4) * 62, 285 + (i // 4) * 55
        d.rounded_rectangle((x, y, x + 46, y + 38), 6, fill=(70, 72, 78))
    a = np.asarray(img, np.float32)
    glow(a, 640, 165, 260, (20, 200, 80), 0.45)
    return text_glow(to_img(a), (640, 165), "47", 120, (120, 255, 150), (0, 200, 70), 16)


def draw_door(img, num, ajar=False, plate=(210, 180, 110)):
    d = ImageDraw.Draw(img)
    d.rectangle((440, 30, 840, 720), fill=(92, 46, 30), outline=(130, 80, 50), width=6)
    for y0 in (90, 380):
        d.rectangle((490, y0, 790, y0 + 250), outline=(70, 34, 22), width=5)
    d.ellipse((620, 150, 660, 190), fill=(20, 16, 12), outline=(200, 170, 90), width=3)
    d.rounded_rectangle((585, 60, 695, 110), 6, fill=plate)
    d.text((640, 85), num, font=ImageFont.truetype(FONT_SERIF_B, 36), fill=(40, 20, 10), anchor="mm")
    d.rectangle((760, 400, 800, 420), fill=(220, 190, 100))
    if ajar:
        d.polygon([(840, 30), (880, 50), (880, 700), (840, 720)], fill=(255, 40, 30))
    return img


def bg_door():
    a = grad((30, 40, 36), (14, 18, 16))
    img = draw_door(to_img(a), "46")
    a = np.asarray(img, np.float32)
    glow(a, 640, 0, 70, (255, 230, 160), 1.2)
    cone(a, 640, 0, 0.7, 500, (255, 200, 120), 0.35)
    glow(a, 640, 716, 220, (255, 210, 120), 0.6, sy=0.05)  # свет из-под двери
    # мокрые следы босых ног
    img = to_img(a)
    d = ImageDraw.Draw(img)
    for k, (fx, fy) in enumerate(((560, 700), (600, 690), (380, 705), (300, 695), (200, 708))):
        d.ellipse((fx, fy - 12, fx + 22, fy), fill=(40, 70, 90))
    return img


def bg_door47():
    a = grad((30, 4, 6), (10, 2, 3))
    img = draw_door(to_img(a), "47", ajar=True, plate=(200, 40, 40))
    a = np.asarray(img, np.float32)
    glow(a, 860, 380, 120, (255, 40, 30), 0.9, sy=3)
    glow(a, 640, 0, 60, (255, 120, 90), 1.0)
    return to_img(fog(a, 14, (120, 40, 50), 6))


def bg_tape():
    a = grad((26, 20, 14), (12, 8, 6))
    img = to_img(a)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((330, 80, 950, 460), 22, fill=(40, 36, 34), outline=(120, 110, 100), width=4)
    d.rectangle((390, 120, 890, 210), fill=(235, 215, 170))
    d.rectangle((390, 120, 890, 140), fill=(200, 50, 40))
    d.text((640, 172), "14.XI.1987", font=ImageFont.truetype(FONT_MONO, 48), fill=(60, 30, 25), anchor="mm")
    d.rounded_rectangle((440, 240, 840, 360), 50, fill=(14, 12, 12))
    for cx in (520, 760):
        d.ellipse((cx - 45, 255, cx + 45, 345), fill=(110, 70, 40))
        d.ellipse((cx - 16, 284, cx + 16, 316), fill=(240, 240, 230))
    a = np.asarray(img, np.float32)
    glow(a, 1000, 80, 380, (255, 170, 80), 0.45)
    glow(a, 1180, 560, 16, (255, 30, 30), 1.5)  # огонёк записи REC
    img = to_img(a)
    ImageDraw.Draw(img).text((1150, 600), "REC", font=ImageFont.truetype(FONT_MONO, 30), fill=(255, 60, 60))
    return img


def bg_oldwoman():
    a = grad((8, 8, 6), (4, 4, 3))
    img = to_img(a)
    d = ImageDraw.Draw(img)
    d.rectangle((520, 0, 760, 720), fill=(170, 130, 60))
    a = np.asarray(img, np.float32)
    glow(a, 640, 200, 200, (255, 200, 110), 0.6)
    a = add_person(a, person_mask(640, 760, 560, hair="bun", hunch=0.4), body=(10, 8, 6), rim=(255, 220, 150),
                   rim_dx=6, rim_k=1.0, eyes=[(628, 248, (240, 240, 220)), (660, 248, (240, 240, 220))])
    return to_img(fog(a, 8, (90, 80, 60), 7))


def bg_stairs():
    a = grad((10, 14, 18), (4, 5, 7))
    img = to_img(a)
    d = ImageDraw.Draw(img)
    vx, vy = 640, 170
    for i in range(14):
        k = (i / 14) ** 1.6
        y = vy + 20 + k * 560
        half = 40 + k * 560
        c = int(30 + 70 * k)
        d.line((vx - half, y, vx + half, y), fill=(c, c - 8, c - 16), width=max(1, int(1 + k * 5)))
    d.line((vx - 40, vy + 20, 80, 720), fill=(120, 70, 40), width=5)
    d.line((vx + 40, vy + 20, 1200, 720), fill=(120, 70, 40), width=5)
    a = np.asarray(img, np.float32)
    glow(a, vx, vy, 20, (255, 220, 140), 1.5)
    cone(a, vx, vy, 0.8, 300, (255, 190, 100), 0.4)
    a = add_person(a, person_mask(vx, vy + 70, 80, hair="long", dress=True), body=(4, 4, 6), rim=(255, 210, 140),
                   rim_dx=2, rim_k=0.8)
    img = text_glow(to_img(a), (vx, vy - 50), "6", 42, (255, 60, 60), (200, 0, 0), 10, FONT_SERIF_B)
    return img


def bg_window():
    a = grad((8, 12, 30), (3, 4, 10))
    img = to_img(a)
    d = ImageDraw.Draw(img)
    d.rectangle((380, 40, 900, 500), fill=(20, 34, 70), outline=(70, 60, 60), width=12)
    a = np.asarray(img, np.float32)
    glow(a, 780, 420, 60, (255, 190, 90), 0.9)  # фонарь внизу
    glow(a, 780, 470, 140, (255, 150, 60), 0.35, sy=0.4)
    a = add_person(a, person_mask(570, 485, 90, hair="bun", dress=True), body=(6, 2, 2), rim=(255, 60, 40),
                   rim_dx=-3, rim_k=1.4, eyes=[(567, 405, (255, 50, 40)), (575, 405, (255, 50, 40))])
    img = to_img(a)
    d = ImageDraw.Draw(img)
    d.line((640, 40, 640, 500), fill=(70, 60, 60), width=10)
    d.line((380, 270, 900, 270), fill=(70, 60, 60), width=10)
    a = np.asarray(img, np.float32)
    a = add_person(a, person_mask(200, 760, 620, hair="long"), body=(5, 6, 12), rim=(90, 130, 255), rim_dx=-8,
                   rim_k=1.0)
    return to_img(a)


def bg_peephole():
    inner = grad((70, 60, 40), (30, 24, 16))
    glow(inner, 640, 40, 200, (255, 220, 150), 0.6)
    inner = add_person(inner, person_mask(620, 760, 600, hair="long"), body=(12, 10, 10), rim=(255, 220, 160),
                       rim_dx=6, rim_k=0.9)
    img_in = to_img(inner)
    d = ImageDraw.Draw(img_in)
    d.rectangle((760, 430, 960, 600), fill=(150, 104, 60))
    d.line((760, 450, 960, 450), fill=(200, 180, 140), width=6)
    # «рыбий глаз»
    a = np.asarray(img_in, np.float32)
    r = np.sqrt((XX - 640) ** 2 + (YY - 360) ** 2) / 340
    sx = np.clip(640 + (XX - 640) * (0.6 + 0.4 * r), 0, W - 1).astype(int)
    sy = np.clip(360 + (YY - 360) * (0.6 + 0.4 * r), 0, H - 1).astype(int)
    a = a[sy, sx]
    mask = np.clip((1 - r) * 6, 0, 1)[..., None]
    return to_img(a * mask)


BG = {k[3:]: v for k, v in dict(globals()).items() if k.startswith("bg_")}

if __name__ == "__main__":
    import sys
    names = sys.argv[1:] or list(BG)
    thumbs = [BG[n]().resize((426, 240)) for n in names]
    sheet = Image.new("RGB", (426 * 3, 240 * ((len(thumbs) + 2) // 3)))
    for i, t in enumerate(thumbs):
        sheet.paste(t, ((i % 3) * 426, (i // 3) * 240))
    sheet.save("/tmp/claude-0/s/771796809942/scratchpad/bgs.png")
    print(names)
