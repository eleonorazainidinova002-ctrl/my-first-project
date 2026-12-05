"""Озвучка нейроголосами Microsoft (edge-tts, по умолчанию) или Piper (TTS_ENGINE=piper): рассказчик и голоса персонажей, по одному файлу на сцену.
Пишет film/vo/p{часть}s{сцена}.wav (44.1 кГц) и .mp3, затем вставляет длительности в shorts.html."""
import json, re, subprocess, sys, wave, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); VO = os.path.join(HERE, "..", "vo"); os.makedirs(VO, exist_ok=True)
SR = 44100
PIPER = os.environ.get("PIPER_DIR", "/home/user/piper")
# голос: (модель Piper, скорость речи length_scale, сдвиг высоты тона)
VOICES = {"narr": ("dmitri", 0.95, 1.0), "vera": ("irina", 0.95, 1.0), "lisa": ("irina", 1.05, 1.28),
          "gordey": ("ruslan", 1.08, 0.9), "kirill": ("denis", 0.97, 1.0)}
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

ENGINE = os.environ.get("TTS_ENGINE", "edge")
# голос: (голос Microsoft, скорость, высота)
EDGE = {"narr": ("ru-RU-DmitryNeural", "+6%", "+0Hz"), "vera": ("ru-RU-SvetlanaNeural", "+4%", "+0Hz"),
        "lisa": ("ru-RU-SvetlanaNeural", "-6%", "+45Hz"), "gordey": ("ru-RU-DmitryNeural", "-8%", "-18Hz"),
        "kirill": ("ru-RU-DmitryNeural", "-2%", "+12Hz")}

def synth_edge(who, text):
    v, rate, pitch = EDGE[who]
    tmp = os.path.join(VO, "_tmp.mp3"); tmp2 = os.path.join(VO, "_tmp2.wav")
    cmd = ["edge-tts", "--voice", v, f"--rate={rate}", f"--pitch={pitch}", "--text", text, "--write-media", tmp]
    if os.environ.get("HTTPS_PROXY"): cmd[1:1] = ["--proxy", os.environ["HTTPS_PROXY"]]
    import time
    time.sleep(0.8)  # не частить: сервис обрывает соединение при частых запросах
    for attempt in range(15):
        r = subprocess.run(cmd, capture_output=True)
        if r.returncode == 0 and os.path.getsize(tmp) > 1000: break
        time.sleep(min(30, 3 * (attempt + 1)))
    else: raise RuntimeError(r.stderr.decode()[-500:])
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-ar", str(SR), "-ac", "1", tmp2], check=True)
    with wave.open(tmp2) as w: x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
    os.remove(tmp); os.remove(tmp2)
    nz = np.nonzero(np.abs(x) > 0.01)[0]
    return x[max(0, nz[0] - 800): nz[-1] + 2000] if len(nz) else x

def synth(who, text):
    if ENGINE == "edge": return synth_edge(who, text)
    v, ls, pitch = VOICES[who]
    tmp = os.path.join(VO, "_tmp.wav"); tmp2 = os.path.join(VO, "_tmp2.wav")
    subprocess.run([sys.executable, "-m", "piper", "-m", os.path.join(PIPER, f"ru_RU-{v}-medium.onnx"), "--length-scale", str(ls), "-f", tmp],
                   input=text.encode(), capture_output=True, check=True)
    af = f"asetrate={int(22050 * pitch)},aresample={SR},atempo={1 / pitch:.4f}" if pitch != 1 else f"aresample={SR}"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-af", af, "-ac", "1", tmp2], check=True)
    with wave.open(tmp2) as w: x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
    os.remove(tmp); os.remove(tmp2)
    nz = np.nonzero(np.abs(x) > 0.01)[0]
    return x[max(0, nz[0] - 800): nz[-1] + 2000] if len(nz) else x

def main():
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

if __name__ == "__main__":
    main()
