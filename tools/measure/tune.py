#!/usr/bin/env python3
"""Explore a formant transition with probe and klattplay. See docs/russian.md."""

import argparse
from bisect import bisect_left
from itertools import accumulate
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from formants import NAMES


FORMANTS = ("f1", "f2", "f3", "f4")
BANDWIDTHS = ("b1", "b2", "b3", "b4")
LEVELS = ("av", "ah", "af", "a2f", "a3f", "a4f", "a5f", "ab")
PARAMETERS = FORMANTS + BANDWIDTHS + LEVELS


HELP = """text Привет, мир!    новая фраза
range 100 200        выбрать участок от 100 до 200 мс, range all — всё
show                 частоты F1, F2, F3 по кадрам, в герцах
show av af a3f       показать выбранные параметры по кадрам
f2 +100              увеличить F2 на 100 Гц на всём участке
f2 +100 -50          перейти от +100 до -50 Гц, доступны f1–f4
b2 -10               изменить ширину полосы, доступны b1–b4
av -5                уменьшить уровень голоса на 5 дБ
af +2                усилить шум на 2 дБ, также доступны ah, a2f–a5f, ab
+ / -                изменить последний параметр ещё на 25 Гц или 1 дБ
a / b                послушать исходный / изменённый вариант
undo / reset         отменить последнюю правку / все правки
save имя.wav         сохранить WAV и таблицу кадров TSV
help / q             справка / выход"""


def capture(probe, work, language, text):
    # The tap appends. Use a fresh file, including on a second 'text'.
    (work / "case.txt").write_text(text, encoding="utf-8")
    tap = work / "tap.tsv"
    tap.write_bytes(b"")
    subprocess.run([probe, "@case.txt", "case.wav"], cwd=work, check=True,
                   stdout=subprocess.DEVNULL, timeout=30,
                   env=dict(os.environ, EVV_LANGUAGE=language, EVV_KLATT_TAP=tap.name))
    rows = [list(map(int, line.split())) for line in tap.read_text().splitlines()
            if line and not line.startswith(("#", "step"))]
    if not rows or any(len(row) != len(NAMES) or row[0] <= 0 for row in rows):
        raise ValueError("Нет корректных кадров. Проверьте текст и язык сборки.")
    if sum(row[0] for row in rows) > 60000:
        raise ValueError("Выберите фразу короче минуты.")
    return rows


def render(player, work, rows):
    with (work / "edit.tsv").open("w", encoding="ascii") as out:
        print(*NAMES, sep="\t", file=out)
        for row in rows:
            print(*row, sep="\t", file=out)
    subprocess.run([player, "edit.tsv", "edit.wav", "11025"], cwd=work,
                   check=True, timeout=30, stdout=subprocess.DEVNULL)
    return work / "edit.wav"


def listen(wav):
    if os.name == "nt":
        import winsound
        winsound.PlaySound(str(wav), winsound.SND_FILENAME | winsound.SND_NODEFAULT)
        return
    for player in ("pw-play", "paplay", "aplay", "afplay"):
        if shutil.which(player):
            subprocess.run([player, wav], check=True)
            return
    raise OSError("Запустите с --no-play и используйте save для записи WAV.")


def change(rows, times, span, name, offsets):
    # Validate the complete ramp before committing even its first frame.
    column = NAMES.index(name)
    start, end = int(offsets[0]), int(offsets[-1])
    if len(span) == 1 and start != end:
        raise ValueError("Для перехода нужны хотя бы два кадра.")
    changed = rows.copy()
    duration = times[span[-1]] - times[span[0]]
    for i in span:
        row = rows[i].copy()
        elapsed = times[i] - times[span[0]]
        row[column] += start + round((end - start) * elapsed / max(1, duration))
        if name in FORMANTS:
            f1, f2, f3, f4, f5 = (row[NAMES.index("f%d" % k)] for k in range(1, 6))
            if not 50 <= f1 < f2 < f3 < f4 or (name == "f4" and f4 >= f5):
                raise ValueError("Нужно 50 <= F1 < F2 < F3 < F4 < F5, кадр %d мс" % times[i])
        elif name in LEVELS:
            if not 0 <= row[column] <= 80:
                raise ValueError("Уровень должен быть в пределах 0–80 дБ, кадр %d мс" % times[i])
        elif not 1 <= row[column] <= 1000:
            raise ValueError("Ширина полосы должна быть в пределах 1–1000 Гц.")
        changed[i] = row
    return changed


def session(args, work):
    history = []
    original = None
    parameter = "f2"
    first = True
    print(HELP)
    while True:
        command = "text " + args.text if first else input("> ").lstrip("\ufeff").strip()
        first = False
        try:
            words = command.split()
            if not words:
                continue
            action, values = words[0].lower(), words[1:]
            if action in ("+", "-") and not values:
                step = "1" if parameter in LEVELS else "25"
                action, values = parameter, [action + step]
            if action == "q":
                return
            if action == "text" and values:
                original = capture(args.probe, work, args.language, command.split(None, 1)[1])
                rows = original
                history.clear()
                times = [0, *accumulate(row[0] for row in rows)]
                span = range(len(rows))
                print("Длина %d мс, кадров %d" % (times[-1], len(rows)))
            elif original is None:
                print("Введите text и фразу.")
                continue
            elif action == "range":
                if values == ["all"]:
                    span = range(len(rows))
                else:
                    lo, hi = map(int, values)
                    start, end = bisect_left(times, lo), bisect_left(times, hi)
                    if not (0 <= lo < hi <= times[-1]) or start == end:
                        raise ValueError("Нужен участок с хотя бы одним началом кадра.")
                    span = range(start, end)
                print("Участок %d–%d мс" % (times[span.start], times[span.stop]))
                continue
            elif action == "show":
                names = [name.lower() for name in values] or FORMANTS[:3]
                if any(name not in PARAMETERS for name in names):
                    raise ValueError("Доступные параметры " + " ".join(PARAMETERS))
                print("мс", *(name.upper() for name in names))
                for i in span:
                    print(times[i], *(rows[i][NAMES.index(name)] for name in names))
                continue
            elif action in PARAMETERS and len(values) in (1, 2):
                edited = change(rows, times, span, action, values)
                history.append(rows)
                rows = edited
                parameter = action
                column = NAMES.index(action)
                unit = "дБ" if action in LEVELS else "Гц"
                print("%s, начало %d %s, конец %d %s" %
                      (action, rows[span[0]][column], unit, rows[span[-1]][column], unit))
            elif action == "undo" and not history:
                print("Нет изменений.")
                continue
            elif action == "undo" and history:
                rows = history.pop()
            elif action == "reset":
                rows = original
                history.clear()
            elif action == "save" and values:
                path = Path(command.split(None, 1)[1]).with_suffix(".wav")
                table = path.with_suffix(".tsv")
                if path.exists() or table.exists():
                    raise ValueError("Файл уже существует. Выберите другое имя.")
                wav = render(args.player, work, rows)
                shutil.copyfile(wav, path)
                shutil.copyfile(wav.with_suffix(".tsv"), table)
                print(path, table)
                continue
            elif action not in ("a", "b"):
                print(HELP)
                continue
            wav = render(args.player, work, original if action == "a" else rows)
            if not args.no_play:
                listen(wav)
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
            print(error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("text", nargs="?", default="Привет, мир!")
    parser.add_argument("--probe", type=Path, default=Path("build/probe-enus-ruru"))
    parser.add_argument("--player", type=Path, default=Path("build/klattplay"))
    parser.add_argument("--language", default="0x120000")
    parser.add_argument("--no-play", action="store_true")
    args = parser.parse_args()
    args.probe, args.player = args.probe.resolve(), args.player.resolve()
    with tempfile.TemporaryDirectory() as work:
        try:
            session(args, Path(work))
        except (EOFError, KeyboardInterrupt):
            print()


if __name__ == "__main__":
    main()
