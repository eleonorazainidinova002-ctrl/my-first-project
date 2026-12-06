#!/usr/bin/env python3
"""Build subtitles.srt from scenes.tsv (draft timing = scene durations).
After the real voiceover exists, re-time with: python3 make_srt.py --durations clips/"""
import csv, sys, textwrap
def ts(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h):02}:{int(m):02}:{int(s):02},{int(round((s-int(s))*1000)):03}"
rows = [r for r in csv.reader(open("scenes.tsv"), delimiter="\t") if r and not r[0].startswith("#")]
out, t, n = [], 0.0, 1
for r in rows:
    dur, text = float(r[1]), r[2]
    # split long lines into chunks of ~6 words for TikTok-style readable subs
    words = text.split(); chunks = [" ".join(words[i:i+6]) for i in range(0, len(words), 6)]
    total = sum(len(c) for c in chunks)
    for c in chunks:
        d = dur * len(c) / total
        out.append(f"{n}\n{ts(t)} --> {ts(t+d-0.05)}\n{c}\n"); t += d; n += 1
open("subtitles.srt", "w").write("\n".join(out))
print(f"{n-1} subtitle lines, {t:.1f}s")
