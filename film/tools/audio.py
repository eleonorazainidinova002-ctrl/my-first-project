"""Генерирует звуковую дорожку части по таймлайну из JSON (гул, сигнал, удары, помехи)."""
import json, sys, wave
import numpy as np
SR = 44100
part = json.load(open(sys.argv[1]))
n = int(part["len"] * SR) + SR
out = np.zeros(n)
t_all = np.arange(n) / SR

def add(start, sig):
    i = int(start * SR); j = min(n, i + len(sig)); out[i:j] += sig[: j - i]

def env(d, a=0.01, r=0.3):
    t = np.arange(int(d * SR)) / SR
    e = np.minimum(1, t / a) * np.minimum(1, np.maximum(0, (d - t) / r))
    return t, e

def boom(st, v=0.55):
    t, _ = env(1.4)
    f = 35 + 85 * np.exp(-t * 4)
    add(st, v * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.6))
    add(st, 0.12 * np.random.randn(len(t)) * np.exp(-t * 18))

def beep(st, d, v):
    t, e = env(d, 0.05, 0.2)
    add(st, v * e * np.sin(2 * np.pi * 3300 * t) * (0.75 + 0.25 * np.sin(2 * np.pi * 7 * t)))

def noise(st, d=0.4, v=0.18):
    t, e = env(d, 0.005, 0.15)
    x = np.random.randn(len(t)); x = np.convolve(x, np.ones(6) / 6, "same")
    add(st, v * e * x * (np.sin(2 * np.pi * 37 * t) > 0))

def tick(st):
    t, e = env(0.06, 0.002, 0.05)
    add(st, 0.05 * e * np.sin(2 * np.pi * 1400 * t))

# фоновый гул: тёмный по ночам, тёплый аккорд утром, тишина в сцене «Тишина»
dark = np.zeros(n); warm = np.zeros(n)
for s in part["sc"]:
    i, j = int(s["st"] * SR), int((s["st"] + s["d"]) * SR)
    if s["mute"]: continue
    (warm if s["bg"] == "morning" else dark)[i:j] = 1
k = np.ones(int(0.6 * SR)) / int(0.6 * SR)
dark = np.convolve(dark, k, "same"); warm = np.convolve(warm, k, "same")
lfo = 0.8 + 0.2 * np.sin(2 * np.pi * 0.15 * t_all)
dr = sum(np.sin(2 * np.pi * f * t_all) * a for f, a in [(55, 1), (82.4, 0.7), (110, 0.25), (164.8, 0.12)])
out += 0.09 * dark * lfo * dr
out += 0.035 * warm * sum(np.sin(2 * np.pi * f * t_all) for f in [220, 277.2, 329.6, 440])

for s in part["sc"]:
    st = s["st"]
    if s["k"] in ("cover", "end") or s["tw"]: boom(st, 0.6 if s["tw"] else 0.5)
    else: tick(st)
    if s["sig"] and not s["mute"]: beep(st + 0.1, 2.6 if s["sig"] > 1 else 1.6, 0.09 if s["sig"] > 1 else 0.045)
    if s["gl"]: noise(st)

# озвучка: голос сцены с задержкой 0.25 с, фон приглушается под речью
import os
VO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vo")
voice = np.zeros(n)
for si, s in enumerate(part["sc"]):
    p = os.path.join(VO_DIR, f"p{part['pi']}s{si}.wav")
    if os.environ.get("NOVOICE") or not s.get("v") or not os.path.exists(p): continue
    with wave.open(p) as w: x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
    i = int((s["st"] + 0.25) * SR); j = min(n, i + len(x)); voice[i:j] += x[: j - i]
act = np.convolve((np.abs(voice) > 0.02).astype(float), np.ones(int(0.35 * SR)) / int(0.35 * SR), "same")
duck = 1 - 0.6 * np.clip(act * 3, 0, 1)
out = np.tanh(out * duck * 1.2) * 0.6 + voice * 0.95
pcm = (np.clip(out, -1, 1) * 32767).astype(np.int16)
with wave.open(sys.argv[2], "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
