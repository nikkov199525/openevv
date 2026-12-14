#!/usr/bin/env python3
"""Russian pronunciation and US English in one ECI library.

Run with python test/lib/ruru.py <eci.dll or libeci.so>.
"""

import os
import string
import sys

import builtin
import langs


RU, EN = 0x120000, 0x10000
INPUT_TYPE, TEXT_MODE = 1, 2
LANGUAGE = 9


def samples(dll, lang, text):
    voice = langs.Voice(dll, lang)
    try:
        voice.speak(text)
        if not any(voice.said):
            raise SystemExit("silent: %s" % text)
        return bytes(voice.said)
    finally:
        voice.close()


def check_keyboard(dll):
    # NVDA sends the mode changes as separate eciAddText calls. Spelling
    # 12 should give two digit names and ordinary text should give twelve.
    reader = builtin.Reader(dll, lang=RU)
    try:
        names = "ноль один два три четыре пять шесть семь восемь девять".split()
        digits = {str(n).encode(): reader.read(name.encode("utf-8"))
                  for n, name in enumerate(names)}
        twelve = reader.read("двенадцать".encode("utf-8"))
        marks = {
            "-": "дефи́с", "‐": "дефи́с", "‑": "дефи́с", "−": "ми́нус",
            "–": "тире́", "—": "тире́", "‒": "тире́", "―": "тире́",
            "+": "плюс", "=": "равно", "<": "меньше", ">": "больше",
            ".": "то́чка", ",": "запята́я", ":": "двоето́чие",
            ";": "то́чка с запято́й", "…": "многото́чие",
            "!": "восклица́тельный знак", "?": "вопроси́тельный знак",
            "(": "ле́вая ско́бка", ")": "пра́вая ско́бка",
            "[": "ле́вая квадра́тная ско́бка", "]": "пра́вая квадра́тная ско́бка",
            "{": "ле́вая фигу́рная ско́бка", "}": "пра́вая фигу́рная ско́бка",
            "«": "открыва́ющая кавы́чка", "»": "закрыва́ющая кавы́чка",
            '"': "кавы́чка", "'": "апостро́ф", "#": "решётка", "@": "собака",
            "*": "звёздочка", "&": "амперсанд", "_": "подчёркивание",
            "/": "слэш", "\\": "обратный слэш", "|": "вертикальная черта́",
            "~": "тильда", "^": "крышка", "%": "проце́нт", "‰": "проми́лле",
            "`": "обра́тная кавы́чка",
            "§": "пара́граф", "°": "гра́дус", "•": "то́чка спи́ска", "·": "то́чка",
            "¶": "абза́ц", "µ": "ми́кро", "¬": "отрица́ние",
            "¡": "перевёрнутый восклица́тельный знак",
            "¿": "перевёрнутый вопроси́тельный знак",
            "©": "копира́йт", "®": "зарегистри́рованный знак", "™": "торговая марка",
            "$": "доллар", "£": "фунт", "€": "е́вро", "¢": "цент", "¥": "ие́на",
            "×": "умно́жить на", "÷": "раздели́ть на", "±": "плюс ми́нус",
            "¼": "одна́ че́тверть", "½": "одна́ втора́я", "¾": "три че́тверти",
            "¹": "пе́рвая сте́пень",
            "²": "в квадра́те", "³": "в ку́бе", "№": "номер", "₽": "рубль",
        }
        for signs, first in [("„‟“‹", "«"), ("”›", "»"), ("‘’", "'")]:
            marks.update(dict.fromkeys(signs, marks[first]))
        if set(string.punctuation) - set(marks):
            raise SystemExit("missing ASCII punctuation test")
        single = {mark: reader.read(name.encode("utf-8"))
                  for mark, name in marks.items()}
        for mode in (0, 1, 2, 3):
            dll.eciSetParam(reader.h, TEXT_MODE, mode)
            for digit, expected in digits.items():
                if not expected or reader.read(digit) != expected:
                    raise SystemExit("wrong digit %s in text mode %d" % (digit, mode))
        dll.eciSetParam(reader.h, TEXT_MODE, 0)
        dll.eciSetParam(reader.h, INPUT_TYPE, 1)
        digits[b"12"] = digits[b"1"] + b"`2 " + digits[b"2"]
        for digit, expected in digits.items():
            dll.eciAddText(reader.h, b"`ts1 ")
            dll.eciAddText(reader.h, digit)
            if reader.read(b"`ts0 ") != expected:
                raise SystemExit("wrong Russian keyboard echo for %s" % digit)
        if not twelve or reader.read(b"12") != twelve:
            raise SystemExit("spelling leaked into ordinary text")
        # Submit each mark separately, including a literal backtick. It
        # would start an annotation if joined to text following it.
        for mode in (1, 2):
            for mark, expected in single.items():
                dll.eciAddText(reader.h, b"`ts%d " % mode)
                dll.eciAddText(reader.h, mark.encode("utf-8"))
                got = reader.read(b"`ts0 ")
                if not got or got != expected:
                    raise SystemExit("wrong keyboard echo for %s in ts%d: %r"
                                     % (mark, mode, got))
        if reader.read(b"1 - 2") != digits[b"1"] + single["-"] + b"`2 " + digits[b"2"]:
            raise SystemExit("wrong name for a spoken hyphen in running text")
        for negative in ("-1", "−1"):
            if reader.read(negative.encode("utf-8")) != single["−"] + b"`2 " + digits[b"1"]:
                raise SystemExit("missing negative sign in " + negative)
    finally:
        reader.close()


def check(dll):
    check_keyboard(dll)
    # Keep the stress marks here. A missing syllable, a letter pronounced
    # twice or an inserted glide should move the answer too.
    cases = {
        "лес": ".1lEs", "сел": ".1sEl", "съел": ".1syEl",
        "подъезд": ".0pH.1dyEst", "семья": ".0sI.1mya",
        "соловьи": ".0sx.0lH.1vyi", "вьюга": ".1vyu.0gx",
        "кровь": ".1krof", "тетрадь": ".0tI.1trat",
        "просьба": ".1proz.0bx", "поезд": ".1po.0yIst",
        "мозг": ".1mosk", "дождь": ".1doSt", "свет": ".1svEt",
        "щука": ".1Su.0kx", "борщ": ".1boFrS", "хлеб": ".1QlEp",
        "сегодня": ".0sI.1vod.0nx", "много": ".1mno.0gx",
        "строго": ".1stro.0gx", "нового": ".1no.0vx.0vx",
        "привет": ".0prI.1vEt", "дефис": ".0dI.1fis",
        "пробел": ".0prH.1bEl", "круглая": ".1kru.0glx.0yx",
        "река": ".0rI.1ka", "горка": ".1goFr.0kx", "дверь": ".1dvEFr",
        "чаща": ".1Ca.0Sx", "чаще": ".1Ca.0SI",
        "дача": ".1da.0Cx", "дачи": ".1da.0CI",
        "роща": ".1ro.0Sx", "рощи": ".1ro.0SI",
        "мягкий": ".1maQ.0kIy", "мягче": ".1maQ.0CI",
        "лёгкие": ".1loQ.0kI.0yI", "легче": ".1lEQ.0CI",
        "мужчина": ".0mU.1Si.0nx", "шишка": ".1SXS.0kx",
        "вокзал": ".0vHg.1zal", "футбол": ".0fUd.1bol",
        "ложка": ".1loS.0kx", "нож": ".1noS", "сдать": ".1zdat",
        "озвучивание": ".0Hz.1vu.0CI.0vx.0nI.0yI",
        "озвучивает": ".0Hz.1vu.0CI.0vx.0yIt",
    }
    reader = builtin.Reader(dll, lang=RU)
    try:
        def expect(text, wanted):
            got = reader.read(text.encode("utf-8"))
            if got != wanted:
                raise SystemExit("%s: got %r, expected %r" % (text, got, wanted))

        for word, phones in cases.items():
            expect(word, ("`[" + phones + "]").encode("ascii"))
        expect("кот дома", b"`[.1kod]`2 `[.1do.0mx]")
        expect("кот и дом", b"`[.1kot]`[.1I]`2 `[.1dom]")
        expect("кот open", b"`[.1kot]`2 `[.1o.0pxn]")
        expect("луг, дом", b"`[.1luk],`[.1dom]")
        expect("из школы", b"`[.1IS]`2 `[.1Skol.0X]")
        expect("из жизни", b"`[.1IZ]`2 `[.1ZXz.0nI]")
        expect("без шапки", b"`[.1bIS]`2 `[.1Sap.0kI]")
        expect("под мостом", b"`[.1pxd]`2 `[.0mH.1stom]")
        english = builtin.read(dll, b"hello", lang=EN)
        expect("мир hello мир", b"`[.1miFr]" + english + b"`2 `[.1miFr]")
        for lang, word, wanted in [(EN, "hello", english), (RU, "лес", b"`[.1lEs]")]:
            dll.eciSetParam(reader.h, LANGUAGE, lang)
            if dll.eciGetParam(reader.h, LANGUAGE) != lang:
                raise SystemExit("could not switch to 0x%x" % lang)
            expect(word, wanted)
    finally:
        reader.close()

    # ECI prints a base phone name for both members of a pair. The
    # distinction belongs to the sound. Compare first utterances only.
    for hard, soft in [("угол", "уголь"), ("мел", "мель"), ("кон", "конь"),
                       ("брат", "брать"), ("лук", "люк")]:
        a = samples(dll, RU, hard)
        b = samples(dll, RU, soft)
        if a == b or len(a) != len(b):
            raise SystemExit("%s / %s: expected different sound at equal length"
                             % (hard, soft))
    for text in ("city", "Hello world", "Windows", "open", "red", "Click here",
                 "get it", "fish", "ship", "free", "tree", "press enter",
                 "left", "right", "round", "read more", "clear", "pleasure"):
        if samples(dll, RU, text) != samples(dll, EN, text):
            raise SystemExit("US English samples changed in Russian: " + text)
    print("ruru: digits, symbols, phones, language change, hard/soft pairs and English PCM passed")


if __name__ == "__main__":
    dll = langs.LOADER(os.path.abspath(sys.argv[1]))
    builtin.declare(dll)
    check(dll)
