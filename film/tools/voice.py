"""Озвучка через RHVoice: рассказчик и голоса персонажей, по одному файлу на сцену.
Пишет film/vo/p{часть}s{сцена}.wav (44.1 кГц) и .mp3, затем вставляет длительности в shorts.html."""
import json, re, subprocess, sys, wave, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); VO = os.path.join(HERE, "..", "vo"); os.makedirs(VO, exist_ok=True)
SR = 44100
VOICES = {"narr": ("aleksandr-hq", 104, 100), "vera": ("anna", 102, 100), "lisa": ("victoria", 88, 135),
          "gordey": ("yuriy", 92, 90), "kirill": ("mikhail", 96, 97)}
ORD = ["первая", "вторая", "третья", "четвёртая"]

def clean(t):
    t = t.replace("*", "").replace("…", "...").replace(" — ", ", ").replace("—", ",")
    t = t.replace("Ве-ра", "Ве... ра")
    return re.sub(r"\s+", " ", t).strip(" ,")

def segments(s, pi, name):
    if s["k"] == "cover":
        tail = "Финал." if pi == 3 else f"{name.capitalize()}."
        return [("narr", f"Последняя частота. Часть {ORD[pi]}. {tail}")]
    if s["k"] == "end":
        txt = " ".join(l.replace("*", "") for l in s["lines"])
        if s["fin"]: return [("narr", txt), ("narr", "Конец.")]
        m = re.match(r"(ЧАСТЬ \d|ФИНАЛ) (.*)", txt)
        head = "Финал." if txt.startswith("ФИНАЛ") else f"Часть {ORD[int(txt[6]) - 1]}."
        return [("narr", f"{head} {m.group(2).capitalize()}."), ("narr", "Подпишись, чтобы не пропустить.")]
    if not s["sp"]: return [("narr", clean(s["cap"].replace("«", "").replace("»", "")))]
    out = []
    for i, part in enumerate(re.split(r"[«»]", s["cap"])):
        part = clean(part)
        if not re.search(r"\w", part): continue
        out.append(((s["sp"] or "narr") if i % 2 else "narr", part))
    return out

def synth(who, text):
    v, r, t = VOICES[who]
    raw = subprocess.run(["RHVoice-test", "-p", v, "-r", str(r), "-t", str(t), "-o", "/dev/stdout"], input=text.encode(), capture_output=True, check=True).stdout
    tmp = os.path.join(VO, "_tmp.wav"); open(tmp, "wb").write(raw)
    with wave.open(tmp) as w: sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
    os.remove(tmp)
    x = np.interp(np.arange(int(len(x) * SR / sr)) * sr / SR, np.arange(len(x)), x)
    nz = np.nonzero(np.abs(x) > 0.01)[0]
    return x[max(0, nz[0] - 800): nz[-1] + 2000] if len(nz) else x

film = json.load(sys.stdin); dur = {}
for pi, part in enumerate(film):
    for si, s in enumerate(part["sc"]):
        segs = segments(s, pi, part["name"])
        if not segs: continue
        gap = np.zeros(int(0.22 * SR)); x = np.concatenate([np.concatenate([synth(w, t), gap]) for w, t in segs])[: -len(gap)]
        x = x / max(1e-6, np.abs(x).max()) * 0.9
        base = os.path.join(VO, f"p{pi}s{si}")
        with wave.open(base + ".wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype(np.int16).tobytes())
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", base + ".wav", "-ac", "1", "-b:a", "64k", base + ".mp3"], check=True)
        dur[f"{pi}-{si}"] = round(len(x) / SR, 2)
        print(f"{pi}-{si} {dur[f'{pi}-{si}']}s", " | ".join(f"{w}: {t}" for w, t in segs))
html = os.path.join(HERE, "..", "shorts.html"); h = open(html).read()
h = re.sub(r"/\*VO\*/.*?/\*VO\*/", "/*VO*/" + json.dumps(dur, separators=(",", ":")) + "/*VO*/", h)
open(html, "w").write(h)
