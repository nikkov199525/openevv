#!/usr/bin/env python3
"""Check Russian speech targets with the default voice, without Praat.

Run python3 test/ruru-acoustics.py <probe with ruru>. The matrix holds the
waveforms. These checks say which part of a transition must stay distinct.
"""

import csv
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


def measure(rows, name, start, stop):
    values = []
    t = 0
    for row in rows:
        if start <= t < stop:
            values.append(row[name])
        t += row["step"]
    return median(values)


def check(probe, work):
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
    print("ruru: vowel transitions, ф / х and ш / щ passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        check(Path(sys.argv[1]).resolve(), Path(work))
