#!/usr/bin/env python3
"""Render the same Russian words with OpenEVV and ru_tts for use in Praat.

python3 tools/measure/russian.py --out build/comparison ла ля мал мял лук люк

The two engines have different timing. Keep both time axes, and a copy
of the Klatt frames for identifying the transition in the OpenEVV wave.
"""

import argparse
import os
from pathlib import Path
import subprocess
import wave


def compare(args, directory, text):
    # ru_tts takes KOI8-R and emits signed 8-bit PCM at 10 kHz. A WAV with
    # one byte per sample uses unsigned values. Do not resample either voice.
    raw = subprocess.run([args.ru_tts], input=(text + "\n").encode("koi8-r"),
                         check=True, stdout=subprocess.PIPE, timeout=30).stdout
    if not any(raw):
        raise ValueError("ru_tts gave no sound for %r" % text)
    directory.mkdir()
    with wave.open(str(directory / "ru_tts.wav"), "wb") as wav:
        wav.setparams((1, 1, 10000, 0, "NONE", ""))
        wav.writeframes(raw.translate(bytes(i ^ 128 for i in range(256))))

    (directory / "word.txt").write_text(text, encoding="utf-8")
    subprocess.run([args.probe, "@word.txt", "openevv.wav"], cwd=directory,
                   check=True, timeout=30, stdout=subprocess.DEVNULL,
                   env=dict(os.environ, EVV_LANGUAGE="0x120000", EVV_KLATT_TAP="targets.tsv"))
    script = Path(__file__).with_name("formants.praat").resolve()
    for engine in ("openevv", "ru_tts"):
        path = (directory / (engine + ".wav")).resolve()
        with path.with_suffix(".tsv").open("wb") as out:
            subprocess.run([args.praat, "--run", script, path, "5000"],
                           stdout=out, check=True, timeout=60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", type=Path, default=Path("build/probe-enus-ruru"))
    parser.add_argument("--ru-tts", default="ru_tts")
    parser.add_argument("--praat", default="praat")
    parser.add_argument("--out", type=Path, required=True, help="a new directory")
    parser.add_argument("words", nargs="+")
    args = parser.parse_args()
    args.probe = args.probe.resolve()
    if args.out.exists():
        parser.error("choose a new output directory")
    args.out.mkdir(parents=True)
    for i, word in enumerate(args.words, 1):
        directory = args.out / ("%03d" % i)
        print(directory, word)
        compare(args, directory, word)


if __name__ == "__main__":
    main()
