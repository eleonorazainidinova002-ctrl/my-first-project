"""Версия без голоса для озвучки в TikTok: та же картинка, дорожка только с музыкой и звуками,
плюс текст для начитки с таймингом. Запуск: node dump.js | python3 novoice.py"""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from voice import segments  # те же фразы, что и в озвучке
HERE = os.path.dirname(os.path.abspath(__file__)); VID = os.path.join(HERE, "..", "video")
os.makedirs(os.path.join(VID, "bez-golosa"), exist_ok=True)
WHO = {"narr": "Рассказчик", "vera": "Вера", "lisa": "Лиза", "gordey": "Гордей", "kirill": "Кирилл"}
film = json.load(sys.stdin)
md = ["# «Последняя частота»: текст для озвучки в TikTok", "",
      "Время — когда начинать фразу в ролике из папки `bez-golosa`. Голоса персонажей можно сделать разными голосами TikTok.", ""]
for pi, part in enumerate(film):
    tmp = tempfile.mkdtemp(); js = os.path.join(tmp, "p.json"); wav = os.path.join(tmp, "p.wav")
    json.dump({**part, "pi": pi}, open(js, "w"))
    subprocess.run([sys.executable, os.path.join(HERE, "audio.py"), js, wav], check=True, env={**os.environ, "NOVOICE": "1"})
    src = os.path.join(VID, f"chast-{pi + 1}.mp4"); out = os.path.join(VID, "bez-golosa", f"chast-{pi + 1}-bez-golosa.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], check=True)
    md += [f"## Часть {pi + 1}. {part['name'].capitalize()}", "", "| Время | Кто | Текст |", "|---|---|---|"]
    for s in part["sc"]:
        segs = segments(s, pi, part["name"]); tot = sum(len(x) for _, x in segs) or 1; done = 0
        for who, txt in segs:
            t = s["st"] + 0.25 + (s.get("v") or 0) * done / tot; done += len(txt)
            md.append(f"| {int(t // 60)}:{t % 60:04.1f} | {WHO[who]} | {txt} |")
    md.append("")
    print("готово", out)
open(os.path.join(VID, "bez-golosa", "tekst-dlya-ozvuchki.md"), "w").write("\n".join(md))
