# -*- coding: utf-8 -*-
"""Режет озвучку глав voice/chN.mp3 на реплики по сценам (по N-1 самым длинным паузам)."""
import subprocess
import numpy as np
import narration

SR = 44100


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def spoken_len(t):
    import re
    return max(3, len(re.sub(r"\[[^\]]*\]", "", t).strip()))


def segments(x, texts, frame=0.02):
    """Выбирает разрезы среди пауз так, чтобы длины кусков соответствовали длинам реплик (DP)."""
    n = len(texts)
    hop = int(SR * frame)
    rms = np.sqrt(np.convolve(x ** 2, np.ones(hop) / hop, "same")[::hop])
    thr = max(rms.max() * 0.03, 1e-4)
    loud = rms > thr
    idx = np.flatnonzero(loud)
    first, last = idx[0], idx[-1] + 1
    gaps, i = [], first
    while i < last:
        if not loud[i]:
            j = i
            while j < last and not loud[j]:
                j += 1
            if j - i >= 5:  # >= 0.1 c
                gaps.append((i, j))
            i = j
        else:
            i += 1
    lens = np.array([spoken_len(t) for t in texts], float)
    total = last - first - sum(b - a for a, b in gaps) * 0.5
    exp = lens / lens.sum() * total
    G = len(gaps)
    INF = 1e18
    # dp[k][g]: k-й разрез на паузе g
    def seg_cost(a, b, k):
        d = max(b - a, 1)
        return np.log(d / exp[k]) ** 2

    dp = np.full((n, G + 1), INF)
    prev = np.zeros((n, G + 1), int)
    for g in range(G):
        dp[0][g] = seg_cost(first, gaps[g][0], 0) - 0.15 * np.log(gaps[g][1] - gaps[g][0])
    for k in range(1, n - 1):
        for g in range(G):
            best, arg = INF, -1
            for h in range(g):
                if dp[k - 1][h] < INF:
                    c = dp[k - 1][h] + seg_cost(gaps[h][1], gaps[g][0], k)
                    if c < best:
                        best, arg = c, h
            dp[k][g] = best - 0.15 * np.log(gaps[g][1] - gaps[g][0])
            prev[k][g] = arg
    if n == 1:
        chosen = []
    else:
        best, arg = INF, -1
        for g in range(G):
            c = dp[n - 2][g] + seg_cost(gaps[g][1], last, n - 1)
            if c < best:
                best, arg = c, g
        chosen = [arg]
        for k in range(n - 2, 0, -1):
            chosen.append(prev[k][chosen[-1]])
        chosen = chosen[::-1]
    bounds, start = [], first
    for g in chosen:
        bounds.append((start, gaps[g][0]))
        start = gaps[g][1]
    bounds.append((start, last))
    pad = 4
    return ([x[max(0, a - pad) * hop: (b + pad) * hop] for a, b in bounds],
            [(a * frame, b * frame) for a, b in bounds])


def scene_clips():
    clips = {}
    for n, ch in enumerate(narration.chapters()):
        voiced, _ = narration.chapter_prompt(ch)
        x = load(f"voice/ch{n}.mp3")
        segs, times = segments(x, [narration.say(i) for i in voiced])
        for i, s, t in zip(voiced, segs, times):
            clips[i] = s
    return clips


if __name__ == "__main__":
    for n, ch in enumerate(narration.chapters()):
        voiced, _ = narration.chapter_prompt(ch)
        try:
            _, times = segments(load(f"voice/ch{n}.mp3"), [narration.say(i) for i in voiced])
        except Exception as e:
            print(n, "skip", e); continue
        print(n, [f"{a:.2f}-{b:.2f}" for a, b in times])
