# -*- coding: utf-8 -*-
"""Текст для озвучки: сцены разбиты на главы, между сценами — [long pause].
SAY переопределяет то, что читает диктор (по индексу сцены), None — сцена без голоса."""
from story import SCENES

SAY = {
    0: "[slowly] [deep voice] Три семнадцать.",
    4: "[dramatically] Квартира сорок семь. [pause] История в четырёх частях.",
    5: "Часть первая. [pause] Звонок.",
    9: "[whispers] «Если ночью позвонят в домофон — не отвечайте».",
    16: "[nervous] И тихий стук. Уже не внизу. [pause] В её дверь.",
    20: "Часть вторая. [pause] Плёнка.",
    27: "[whispers] «Если ты это слушаешь — значит, ты уже переехала. Он проверяет, дома ли ты».",
    29: "[slowly] Голос на записи был её собственным.",
    31: "[whispers] «Сорок семь. Сорок семь. Сорок семь. Сорок семь...»",
    # Часть II сокращена (не хватило кредитов) — эти сцены только текстом:
    21: None, 22: None, 25: None, 26: None, 28: None, 30: None,
    33: "Часть третья. [pause] Соседка.",
    36: "[elderly voice] «Опять ты... Сколько же раз ты будешь возвращаться?»",
    39: "[elderly voice] «Потом въехала новая жиличка. Тоже Анна. Потом ещё одна. Всегда Анна. Всегда с твоим лицом».",
    40: "[whispers] «А где эта сорок седьмая?» — прошептала Анна.",
    41: "[elderly voice] «Между пятым этажом и крышей. Днём её нет».",
    43: "[whispers] «...и не верь Вере. Вера Павловна умерла в восемьдесят седьмом».",
    44: "[slowly] За стеной, в сорок пятой, кто-то тихо засмеялся.",
    46: "Часть четвёртая. [pause] Сорок седьмая.",
    50: "[slowly] В трубке был её голос. Только старый. Очень усталый.",
    51: "[whispers] «Не открывай ей дверь. Поднимайся наверх. Я покажу, как спастись».",
    59: "[elderly voice] «Она приходит за каждой из нас, — сказала старшая. — И забирает тех, кто ей открыл».",
    60: "[elderly voice] «Мы — те, кто не открыл. Мы остались здесь. И предупреждаем следующих».",
    61: "[whispers] «Кто — она?» — спросила Анна.",
    63: "[dramatically] Внизу, у подъезда, стояла хозяйка квартиры. [pause] И смотрела прямо на неё.",
    69: "Эпилог.",
    73: "[whispers] «Если ночью позвонят в домофон — не отвечайте».",
    74: "[slowly] Если ваш домофон звонит в 3:17 — ответьте.",
    75: "[whispers] Возможно, это вы пытаетесь себя спасти.",
    76: "Конец.",
    77: None,
}


def say(i):
    s = SCENES[i]
    if i in SAY:
        return SAY[i]
    if s.get("kind") == "cliff":
        return None
    return s["text"]


def chapters():
    """Списки индексов сцен по главам (разрез по сценам kind == 'part')."""
    chs, cur = [], []
    for i, s in enumerate(SCENES):
        if s.get("kind") == "part" and cur:
            chs.append(cur)
            cur = []
        cur.append(i)
    chs.append(cur)
    return chs


def chapter_prompt(ch):
    voiced = [i for i in ch if say(i)]
    parts, prev_tagged = [], False
    for i in voiced:
        t = say(i)
        tagged = t.startswith("[")
        if not tagged and prev_tagged:
            t = "[tense] " + t  # сбросить шёпот/голос старухи
        parts.append(t)
        prev_tagged = tagged
    return voiced, " [long pause] ".join(parts)


if __name__ == "__main__":
    for n, ch in enumerate(chapters()):
        voiced, p = chapter_prompt(ch)
        print(f"=== chapter {n}: scenes {voiced} ({len(p)} chars)\n{p}\n")
