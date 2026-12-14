#!/usr/bin/env python3
"""Check Russian speech targets with the default voice, without Praat.

Run python3 test/ruru-acoustics.py <probe with ruru>. The matrix holds the
waveforms. These checks say which part of a transition must stay distinct.
"""

import csv
from itertools import groupby
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile


def frames(probe, work, word):
    tap = work / "frames.tsv"
    tap.write_bytes(b"")
    (work / "word.txt").write_text(word, encoding="utf-8")
    subprocess.run([probe, "@word.txt", "word.wav"], cwd=work, check=True,
                   stdout=subprocess.DEVNULL, timeout=30,
                   env=dict(os.environ, EVV_LANGUAGE="0x120000", EVV_KLATT_TAP=tap.name))
    with tap.open(encoding="ascii") as f:
        return [{key: int(n) for key, n in row.items()}
                for row in csv.DictReader(f, delimiter="\t")]


def interval(rows, start, stop):
    t = 0
    for row in rows:
        if start <= t < stop:
            yield row
        t += row["step"]


def measure(rows, name, start, stop):
    return median(row[name] for row in interval(rows, start, stop))


def check_taps(probe, work):
    # Look for a drop AND recovery of voicing inside р. The unvoiced
    # release of п, к or т before it must not count as a tongue contact.
    for word, start, stop, count in [("пробел", 55, 115, 2),
                                     ("круглая", 105, 165, 2),
                                     ("рама", 0, 60, 2),
                                     ("три", 95, 140, 1),
                                     ("река", 0, 50, 1)]:
        rows = frames(probe, work, word)
        if start and not any(r["af"] or r["ah"] for r in interval(rows, 0, start)):
            raise SystemExit("%s: missing stop release" % word)
        runs = [(closed, sum(r["step"] for r in run))
                for closed, run in groupby(interval(rows, start, stop),
                                            key=lambda r: r["av"] < 38)]
        if ([closed for closed, _ in runs] != [False] + [True, False] * count
                or any(not 10 <= ms <= 20 for closed, ms in runs if closed)):
            raise SystemExit("%s: unexpected tongue contacts %s" % (word, runs))


def check(probe, work):
    check_taps(probe, work)
    # A palatal release alone cannot distinguish the two word endings.
    for hard, soft in [("мел", "мель"), ("угол", "уголь")]:
        low, high = [measure(frames(probe, work, w), "f2", 330, 355)
                     for w in (hard, soft)]
        if not (900 <= low <= 1200 and high >= 1700):
            raise SystemExit("%s / %s: unexpected final F2 (%g, %g)" %
                             (hard, soft, low, high))

    # Sample the start of the vowel, past the consonant. A change to the
    # lateral alone can make the PCM differ while leaving ла and ля with
    # identical vowel targets. The same applies to the nasal in мягкий.
    for hard, soft, start in [("ла", "ля", 90), ("лук", "люк", 80),
                              ("мал", "мял", 135), ("ма", "мягкий", 135)]:
        low, high = [measure(frames(probe, work, w), "f2", start, start + 25)
                     for w in (hard, soft)]
        if high - low < 200:
            raise SystemExit("%s / %s: F2 too close (%g, %g)" % (hard, soft, low, high))

    # Central part of the unvoiced noise in each word. ф has a diffuse
    # bypass component, х is dominated by the second resonator.
    f, x = [frames(probe, work, w) for w in ("дефис", "дехи́с")]
    if not (measure(f, "ab", 160, 210) > measure(f, "a2f", 160, 210)
            and measure(x, "a2f", 160, 210) > measure(x, "ab", 160, 210)):
        raise SystemExit("дефис: missing contrast between ф and х")
    sh, shch = [frames(probe, work, w) for w in ("шить", "щит")]
    if measure(shch, "f3", 35, 95) - measure(sh, "f3", 35, 95) < 250:
        raise SystemExit("шить / щит: F3 too close")
    zh = frames(probe, work, "жук")
    if measure(zh, "av", 10, 55) < 40 or measure(sh, "av", 10, 55):
        raise SystemExit("жук / шить: lost voicing contrast")
    for w, rows in [("жук", zh), ("шить", sh), ("щит", shch)]:
        if measure(rows, "af", 35, 65) <= measure(rows, "af", 0, 15):
            raise SystemExit("%s: missing rise in frication" % w)
    # No closure or extra affricate before the vowel in щит.
    def hiss_length(rows):
        ms = 0
        for r in rows:
            if r["av"] or not r["af"]:
                break
            ms += r["step"]
        return ms

    if hiss_length(sh) < 100 or hiss_length(shch) < hiss_length(sh) + 20:
        raise SystemExit("щит: expected a longer continuous hiss than in шить")
    print("ruru: р, л / ль, vowel transitions, ф / х and ж / ш / щ passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        check(Path(sys.argv[1]).resolve(), Path(work))
