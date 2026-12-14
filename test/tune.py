#!/usr/bin/env python3
"""Exercise the console editor without a sound device.

python test/tune.py <probe with ruru> <klattplay>
"""

from pathlib import Path
import subprocess
import sys
import tempfile
import wave


def check(work, probe, player):
    editor = Path(__file__).resolve().parents[1] / "tools" / "measure" / "tune.py"
    commands = """save a.wav
range 310 330
f2 +100 +200
+
save b.wav
undo
undo
f2 +9999
save restored.wav
text мель
save next.wav
q
"""
    subprocess.run([sys.executable, "-X", "utf8", editor, "угол", "--no-play",
                    "--probe", probe, "--player", player], cwd=work, check=True,
                   input=commands.encode("utf-8"), stdout=subprocess.PIPE, timeout=60)

    def frames(name):
        table = (work / (name + ".tsv")).read_text().splitlines()
        return [list(map(int, row.split())) for row in table[1:]]

    def samples(name):
        with wave.open(str(work / (name + ".wav")), "rb") as wav:
            return wav.readframes(wav.getnframes())

    expected = frames("a")
    for frame, delta in zip(range(62, 66), (125, 158, 192, 225)):
        expected[frame][13] += delta
    if frames("b") != expected or samples("b") == samples("a"):
        raise SystemExit("tune: the ramp or the audio is wrong")
    if frames("restored") != frames("a") or samples("restored") != samples("a"):
        raise SystemExit("tune: undo or rejection of an invalid edit changed A")
    if len(frames("next")) >= len(expected) or not any(samples("next")):
        raise SystemExit("tune: new text appended to the old frames or gave silence")
    print("tune: range, ramp, increment, undo, invalid edit, new text and WAV passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        check(Path(work), Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
