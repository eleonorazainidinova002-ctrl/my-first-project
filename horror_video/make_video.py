# -*- coding: utf-8 -*-
"""Собирает видео «КВАРТИРА 47» из сценария story.py.

Картинка рисуется процедурно (PIL + numpy), звук синтезируется (numpy),
склейка — ffmpeg. Запуск:  python3 make_video.py  [выходной.mp4]
"""
import math
import os
import subprocess
import sys
import textwrap
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from story import SCENES

W, H, FPS, SR = 1280, 720, 24, 44100
HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "kvartira47.mp4"
FONT_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
FONT_SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
rng = np.random.default_rng(47)


def font(path, size):
    return ImageFont.truetype(path, size)


F_TEXT = font(FONT_SERIF, 40)
F_TITLE = font(FONT_SERIF_B, 120)
F_SUB = font(FONT_SERIF, 46)
F_DIGIT = font(FONT_MONO, 220)

# ------------------------------------------------------------------ тайминг
TYPE_CPS = 30.0


VOICE = {}
if (HERE / "voice" / "ch0.mp3").exists() and not os.environ.get("NOVOICE"):
    from split_voice import scene_clips
    VOICE = scene_clips()


def scene_timing(i, s):
    kind = s.get("kind", "text")
    hold = s.get("hold", 0)
    v = VOICE.get(i)
    vlen = len(v) / SR if v is not None else 0
    if kind == "text":
        cps = TYPE_CPS if v is None else max(12.0, len(s["text"]) / (vlen * 0.95))
        s["_cps"] = cps
        typing = len(s["text"]) / cps
        if v is None:
            dur = 0.5 + typing + 1.6 + len(s["text"]) * 0.025 + hold + 0.5
        else:
            dur = 0.5 + max(typing, vlen) + 1.1 + hold + 0.5
        return dur, 0.5 + typing
    base = {"part": 4.5, "cliff": 3.5, "end": 4.5}.get(kind, 4.0) + hold
    reveal = {"cliff": 0.6, "end": 0.5}.get(kind, 0.3)
    return max(base, 0.4 + vlen + 1.4), reveal


timeline = []
t = 0.0
for i, s in enumerate(SCENES):
    dur, reveal = scene_timing(i, s)
    timeline.append((t, dur, reveal, s))
    if i in VOICE:
        s["_voice_at"] = t + (0.5 if s.get("kind", "text") == "text" else 0.4)
    t += dur
TOTAL = t
NFRAMES = int(TOTAL * FPS)

# ------------------------------------------------------------------ фоны


def glow_text(img, xy, text, fnt, color, glow, radius=12, anchor="mm"):
    layer = Image.new("RGB", img.size, (0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text(xy, text, font=fnt, fill=glow, anchor=anchor)
    layer = layer.filter(ImageFilter.GaussianBlur(radius))
    img = Image.fromarray(np.clip(np.asarray(img, np.int16) + np.asarray(layer, np.int16), 0, 255).astype(np.uint8))
    ImageDraw.Draw(img).text(xy, text, font=fnt, fill=color, anchor=anchor)
    return img


def base(c1=(6, 6, 8), c2=(16, 14, 18)):
    y = np.linspace(0, 1, H)[:, None, None]
    arr = np.array(c1)[None, None, :] * (1 - y) + np.array(c2)[None, None, :] * y
    return Image.fromarray(np.broadcast_to(arr, (H, W, 3)).astype(np.uint8))


def bg_black():
    return base()


def bg_clock():
    img = base((4, 2, 2), (10, 4, 4))
    return glow_text(img, (W // 2, H // 2 - 60), "3:17", F_DIGIT, (120, 10, 10), (110, 0, 0), 25)


def bg_intercom():
    img = base((5, 6, 7), (12, 13, 15))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((470, 40, 810, 470), 18, fill=(28, 28, 30), outline=(55, 55, 58), width=3)
    d.rectangle((510, 80, 770, 250), fill=(2, 14, 6))
    for i in range(12):  # кнопки
        x, y = 525 + (i % 4) * 62, 285 + (i // 4) * 55
        d.rounded_rectangle((x, y, x + 46, y + 38), 6, fill=(40, 40, 44))
    img = glow_text(img, (640, 165), "47", font(FONT_MONO, 120), (60, 220, 110), (0, 120, 40), 14)
    return img


def draw_door(d, num, ajar=False):
    d.rectangle((440, 30, 840, 720), fill=(22, 16, 13), outline=(45, 34, 28), width=6)
    for y0 in (90, 380):
        d.rectangle((490, y0, 790, y0 + 250), outline=(34, 25, 20), width=4)
    d.ellipse((620, 150, 660, 190), fill=(10, 10, 10), outline=(70, 60, 45), width=3)  # глазок
    d.rounded_rectangle((585, 60, 695, 110), 6, fill=(60, 52, 38))
    d.text((640, 85), num, font=font(FONT_SERIF_B, 36), fill=(20, 16, 12), anchor="mm")
    d.rectangle((760, 400, 800, 420), fill=(80, 70, 50))
    if ajar:
        d.polygon([(840, 30), (870, 50), (870, 700), (840, 720)], fill=(70, 8, 8))


def bg_door():
    img = base((6, 5, 5), (14, 11, 10))
    draw_door(ImageDraw.Draw(img), "46")
    d = ImageDraw.Draw(img)
    d.rectangle((440, 712, 840, 720), fill=(120, 100, 60))  # свет из-под двери
    return img.filter(ImageFilter.GaussianBlur(1))


def bg_door47():
    img = base((5, 2, 2), (14, 5, 5))
    draw_door(ImageDraw.Draw(img), "47", ajar=True)
    return img.filter(ImageFilter.GaussianBlur(1))


def bg_tape():
    img = base((6, 6, 5), (13, 12, 10))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((330, 80, 950, 460), 22, fill=(30, 28, 26), outline=(60, 56, 50), width=4)
    d.rectangle((390, 120, 890, 210), fill=(150, 135, 105))
    d.text((640, 165), "14.XI.1987", font=font(FONT_MONO, 48), fill=(50, 30, 25), anchor="mm")
    d.rounded_rectangle((440, 240, 840, 360), 50, fill=(12, 12, 12))
    for cx in (520, 760):
        d.ellipse((cx - 45, 255, cx + 45, 345), fill=(55, 40, 30))
        d.ellipse((cx - 16, 284, cx + 16, 316), fill=(15, 15, 15))
    return img


def bg_oldwoman():
    img = base((4, 4, 5), (10, 10, 12))
    d = ImageDraw.Draw(img)
    d.rectangle((520, 0, 760, 720), fill=(28, 24, 18))  # щель приоткрытой двери
    d.ellipse((575, 150, 705, 300), fill=(8, 8, 9))  # голова
    d.polygon([(540, 720), (560, 330), (720, 330), (740, 720)], fill=(8, 8, 9))
    d.ellipse((605, 205, 619, 215), fill=(170, 170, 160))  # глаза
    d.ellipse((661, 205, 675, 215), fill=(170, 170, 160))
    return img.filter(ImageFilter.GaussianBlur(2))


def bg_stairs():
    img = base((3, 3, 4), (9, 9, 11))
    d = ImageDraw.Draw(img)
    vx, vy = 640, 170
    for i in range(14):
        k = (i / 14) ** 1.6
        y = vy + 20 + k * 560
        half = 40 + k * 560
        c = int(10 + 35 * k)
        d.line((vx - half, y, vx + half, y), fill=(c, c, c + 2), width=max(1, int(1 + k * 4)))
    d.line((vx - 40, vy + 20, 80, 720), fill=(40, 40, 42), width=3)
    d.line((vx + 40, vy + 20, 1200, 720), fill=(40, 40, 42), width=3)
    d.ellipse((vx - 6, vy - 6, vx + 6, vy + 6), fill=(140, 120, 70))  # последняя лампа
    return glow_text(img, (vx, vy - 40), "6", font(FONT_SERIF_B, 40), (60, 15, 15), (40, 0, 0), 8)


def bg_window():
    img = base((5, 6, 10), (2, 2, 4))
    d = ImageDraw.Draw(img)
    d.rectangle((380, 40, 900, 500), fill=(12, 16, 26), outline=(40, 40, 44), width=10)
    d.line((640, 40, 640, 500), fill=(40, 40, 44), width=8)
    d.line((380, 260, 900, 260), fill=(40, 40, 44), width=8)
    d.ellipse((740, 380, 780, 470), fill=(150, 140, 100))  # фонарь
    d.ellipse((560, 405, 578, 423), fill=(1, 1, 2))  # фигура внизу
    d.polygon([(555, 480), (562, 422), (576, 422), (583, 480)], fill=(1, 1, 2))
    return img.filter(ImageFilter.GaussianBlur(1.5))


def bg_peephole():
    img = Image.new("RGB", (W, H), (0, 0, 0))
    inner = base((20, 18, 14), (8, 7, 6))
    d = ImageDraw.Draw(inner)
    d.ellipse((560, 150, 720, 330), fill=(4, 4, 4))  # силуэт
    d.polygon([(470, 720), (520, 340), (760, 340), (810, 720)], fill=(4, 4, 4))
    d.rectangle((700, 470, 820, 560), fill=(60, 45, 30))  # коробка для переезда
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).ellipse((640 - 330, 360 - 330, 640 + 330, 360 + 330), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(30))
    img.paste(inner, (0, 0), mask)
    return img


GRAIN = [np.repeat(np.repeat(rng.standard_normal((H // 3 + 1, W // 3 + 1, 1)).astype(np.float32), 3, 0), 3, 1)[:H, :W] * 5
         for _ in range(6)]
BG = {k[3:]: v for k, v in globals().items() if k.startswith("bg_")}
from backgrounds import BG as _COLOR_BG
BG.update(_COLOR_BG)
BG_CACHE = {k: np.asarray(f(), np.float32) for k, f in BG.items()}

yy, xx = np.mgrid[0:H, 0:W]
VIGNETTE = (1 - 0.6 * (((xx - W / 2) / (W / 1.6)) ** 2 + ((yy - H / 2) / (H / 1.4)) ** 2)).clip(0.08, 1)[..., None].astype(np.float32)

# ------------------------------------------------------------------ звук
N = int(TOTAL * SR) + SR
audio = np.zeros(N, np.float32)
ts = np.arange(N) / SR


def smooth(x, n):
    k = np.ones(n, np.float32) / n
    return np.convolve(x, k, mode="same")


def add(sig, at):
    i = int(at * SR)
    sig = sig[: max(0, N - i)]
    audio[i: i + len(sig)] += sig


def env(n, attack=0.01, decay=1.0):
    tt = np.arange(n) / SR
    return np.minimum(tt / attack, 1) * np.exp(-tt / decay)


# фон: низкий гул + «ветер»
drone = 0.10 * np.sin(2 * np.pi * 41 * ts) + 0.07 * np.sin(2 * np.pi * 55.3 * ts + 2 * np.sin(2 * np.pi * 0.05 * ts))
drone += 0.03 * np.sin(2 * np.pi * 82.7 * ts) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.11 * ts))
wind = smooth(rng.standard_normal(N).astype(np.float32), 300)
wind = smooth(wind, 300) * 4.0 * (0.4 + 0.6 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.03 * ts)))
audio += (drone + wind).astype(np.float32) * 0.8


def sfx_heart():
    n = int(0.25 * SR)
    tt = np.arange(n) / SR
    beat = np.sin(2 * np.pi * 52 * tt) * env(n, 0.005, 0.06)
    out = np.zeros(int(5 * SR), np.float32)
    for b in range(5):
        for off, amp in ((0.0, 0.7), (0.18, 0.5)):
            i = int((b * 0.9 + off) * SR)
            out[i:i + n] += amp * beat
    return out


def sfx_buzz():
    out = np.zeros(int(2.8 * SR), np.float32)
    n = int(0.55 * SR)
    tt = np.arange(n) / SR
    tone = np.sign(np.sin(2 * np.pi * 420 * tt)) * 0.6 + np.sin(2 * np.pi * 840 * tt) * 0.3
    tone *= np.minimum(1, np.minimum(tt, tt[-1] - tt) / 0.01) * 0.10
    for k in range(3):
        i = int(k * 0.9 * SR)
        out[i:i + n] += tone
    return out


def sfx_knock():
    out = np.zeros(int(2 * SR), np.float32)
    n = int(0.3 * SR)
    tt = np.arange(n) / SR
    k = (np.sin(2 * np.pi * 110 * tt) * 0.7 + smooth(rng.standard_normal(n).astype(np.float32), 40) * 3) * env(n, 0.002, 0.05)
    for off in (0.0, 0.35, 0.7):
        i = int(off * SR)
        out[i:i + n] += k * 0.9
    return out


def sfx_sting():
    n = int(3.0 * SR)
    tt = np.arange(n) / SR
    cluster = sum(np.sin(2 * np.pi * f * tt) for f in (987, 1046, 1479, 1568, 2217)) / 5
    cluster *= (0.6 + 0.4 * np.sin(2 * np.pi * 11 * tt)) * env(n, 0.01, 0.7) * 0.35
    boom = np.sin(2 * np.pi * (60 * np.exp(-tt * 3) + 28) * tt) * env(n, 0.003, 0.9) * 0.9
    noise = rng.standard_normal(n).astype(np.float32) * env(n, 0.002, 0.08) * 0.25
    return (cluster + boom + noise).astype(np.float32)


def sfx_tape():
    n = int(4 * SR)
    hiss = rng.standard_normal(n).astype(np.float32)
    hiss = (hiss - smooth(hiss, 8)) * 0.05
    tt = np.arange(n) / SR
    wow = 0.02 * np.sin(2 * np.pi * 70 * tt * (1 + 0.01 * np.sin(2 * np.pi * 0.7 * tt)))
    fade = np.minimum(1, np.minimum(tt, tt[-1] - tt) / 0.3)
    return ((hiss + wow) * fade).astype(np.float32)


def sfx_laugh():
    n = int(2.0 * SR)
    tt = np.arange(n) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    band = smooth(noise, 6) - smooth(noise, 30)
    am = np.clip(np.sin(2 * np.pi * 4.5 * tt), 0, 1) ** 2 * np.exp(-tt * 1.2)
    return (band * am * 0.6).astype(np.float32)


def sfx_key():
    out = np.zeros(int(1.5 * SR), np.float32)
    n = int(0.06 * SR)
    tt = np.arange(n) / SR
    click = (np.sin(2 * np.pi * 3200 * tt) + np.sin(2 * np.pi * 4700 * tt)) * env(n, 0.001, 0.012) * 0.25
    for off in (0.0, 0.25, 0.32, 0.9):
        i = int(off * SR)
        out[i:i + n] += click
    return out


SFX = {"heart": sfx_heart, "buzz": sfx_buzz, "knock": sfx_knock, "sting": sfx_sting,
       "tape": sfx_tape, "laugh": sfx_laugh, "key": sfx_key}
GLITCHES = []
for start, dur, reveal, s in timeline:
    for name in s.get("sfx", []):
        at = start + (reveal if name == "sting" and s.get("kind", "text") == "text" else 0.2)
        add(SFX[name](), at)
        if name == "sting":
            GLITCHES.append(at)

audio = np.tanh(audio * 1.2) * 0.85
if VOICE:
    voice = np.zeros(N, np.float32)
    for i, s in enumerate(SCENES):
        if i in VOICE:
            clip = VOICE[i]
            k = int(s["_voice_at"] * SR)
            clip = clip[: N - k]
            voice[k:k + len(clip)] += clip
    peak = np.percentile(np.abs(voice[voice != 0]), 99.9) if voice.any() else 1
    voice *= 0.8 / peak
    room = voice.copy()  # лёгкое эхо подъезда
    for d, g in ((0.07, 0.22), (0.16, 0.12), (0.29, 0.06)):
        n = int(d * SR)
        room[n:] += voice[:-n] * g
    env_v = np.convolve(np.abs(voice), np.ones(SR // 5) / (SR // 5), "same")
    duck = 1 - 0.45 * np.clip(env_v / (env_v.max() * 0.3 + 1e-9), 0, 1)
    audio = np.tanh(audio * duck * 0.55 + room * 0.95) * 0.95
wav_path = HERE / "_audio.wav"
with wave.open(str(wav_path), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((audio * 32767).astype(np.int16).tobytes())

# ------------------------------------------------------------------ кадры


def wrap(text, width=38):
    return "\n".join(textwrap.wrap(text, width))


def render_scene_frame(s, lt, dur, reveal):
    kind = s.get("kind", "text")
    fade = min(1.0, lt / 0.5, max(0.0, (dur - lt) / 0.5))
    bg = BG_CACHE[s["bg"]]
    zoom = 1 + 0.04 * (lt / dur)
    if zoom > 1.001:
        cw, ch = int(W / zoom), int(H / zoom)
        x0, y0 = (W - cw) // 2, (H - ch) // 2
        bgimg = Image.fromarray(bg[y0:y0 + ch, x0:x0 + cw].astype(np.uint8)).resize((W, H), Image.BILINEAR)
    else:
        bgimg = Image.fromarray(bg.astype(np.uint8))
    dim = 1.0 if kind == "text" else 0.95
    frame = Image.fromarray((np.asarray(bgimg, np.float32) * dim).astype(np.uint8))
    d = ImageDraw.Draw(frame)

    if kind == "text":
        full = wrap(s["text"])
        nchar = int(max(0, lt - 0.5) * s.get("_cps", TYPE_CPS))
        shown, count = [], 0
        for ch in full:
            if ch != "\n":
                if count >= nchar:
                    break
                count += 1
            shown.append(ch)
        txt = "".join(shown)
        lines = full.count("\n") + 1
        y = H - 90 - lines * 26
        box_h = lines * 52 + 40
        overlay = Image.new("L", (W, H), 0)
        ImageDraw.Draw(overlay).rectangle((0, y - box_h // 2 - 10, W, y + box_h // 2 + 10), fill=150)
        overlay = overlay.filter(ImageFilter.GaussianBlur(30))
        frame = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), frame, overlay)
        d = ImageDraw.Draw(frame)
        # невидимый полный текст задаёт выравнивание, печатаем по-символьно
        full_lines, shown_lines = full.split("\n"), txt.split("\n")
        lh = 52
        top = y - (len(full_lines) * lh) / 2
        for i, sl in enumerate(shown_lines):
            fl = full_lines[i]
            lw = d.textlength(fl, font=F_TEXT)
            d.text(((W - lw) / 2 + 2, top + i * lh + 2), sl, font=F_TEXT, fill=(0, 0, 0))
            d.text(((W - lw) / 2, top + i * lh), sl, font=F_TEXT, fill=(225, 218, 205))
        if lt < reveal and int(lt * 3) % 2 == 0 and shown_lines:  # курсор
            i = len(shown_lines) - 1
            lw = d.textlength(full_lines[i], font=F_TEXT)
            x = (W - lw) / 2 + d.textlength(shown_lines[-1], font=F_TEXT) + 4
            d.rectangle((x, top + i * lh + 6, x + 16, top + i * lh + 46), fill=(160, 20, 20))
    elif kind in ("title", "part", "end"):
        big = s["text"]
        col = (170, 12, 12) if kind != "end" else (200, 190, 180)
        fnt = F_TITLE if len(big) > 3 else font(FONT_MONO, 260)
        jitter = int(rng.integers(-3, 4)) if rng.random() < 0.25 else 0
        frame = glow_text(frame, (W // 2 + jitter, H // 2 - (30 if s.get("sub") else 0)), big, fnt, col, (90, 0, 0), 20)
        if s.get("sub"):
            ImageDraw.Draw(frame).text((W // 2, H // 2 + 85), s["sub"], font=F_SUB, fill=(200, 195, 185), anchor="mm")
    elif kind == "cliff":
        d.text((W // 2, H // 2), s["text"], font=F_SUB, fill=(150, 140, 130), anchor="mm")
    return np.asarray(frame, np.float32), fade


def postprocess(arr, gt, fade):
    grain = GRAIN[int(gt * FPS) % len(GRAIN)]
    flicker = 1.0 - (0.25 if rng.random() < 0.03 else 0.0) - 0.04 * rng.random()
    arr = (arr * flicker + grain) * VIGNETTE * fade
    for g in GLITCHES:
        if 0 <= gt - g < 0.4:
            shift = int(rng.integers(10, 40))
            arr[..., 0] = np.roll(arr[..., 0], shift, axis=1)
            for _ in range(6):
                y0 = int(rng.integers(0, H - 40))
                h = int(rng.integers(5, 40))
                arr[y0:y0 + h] = np.roll(arr[y0:y0 + h], int(rng.integers(-80, 80)), axis=1)
            if gt - g < 0.08:
                arr = arr * 0.3 + np.array([200, 0, 0], np.float32) * 0.4
    return np.clip(arr, 0, 255).astype(np.uint8)


import os
if os.environ.get("PREVIEW"):
    for tt in map(float, os.environ["PREVIEW"].split(",")):
        si = max(i for i, x in enumerate(timeline) if x[0] <= tt)
        st, du, rv, sc = timeline[si]
        a, fd = render_scene_frame(sc, tt - st, du, rv)
        Image.fromarray(postprocess(a, tt, fd)).save(HERE / f"_prev_{tt:.0f}.png")
    print("total", TOTAL); sys.exit()
cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
       "-r", str(FPS), "-i", "-", "-i", str(wav_path), "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-tune", "grain",
       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(OUT)]
proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
si = 0
for f in range(NFRAMES):
    gt = f / FPS
    while si + 1 < len(timeline) and gt >= timeline[si + 1][0]:
        si += 1
    start, dur, reveal, s = timeline[si]
    arr, fade = render_scene_frame(s, gt - start, dur, reveal)
    proc.stdin.write(postprocess(arr, gt, fade).tobytes())
    if f % (FPS * 30) == 0:
        print(f"{gt:6.1f}s / {TOTAL:.1f}s", flush=True)
proc.stdin.close()
proc.wait()
wav_path.unlink()
print("готово:", OUT, f"({TOTAL / 60:.1f} мин)")
