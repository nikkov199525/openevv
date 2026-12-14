#!/usr/bin/env python3
"""An explicit place in a letter rule must never capture an if's exit."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "rules"))
import upper


with tempfile.TemporaryDirectory() as work:
    source = Path(work) / "places.up"
    source.write_text("""rule places takes 2 from et_phone.obj
  bare
  afresh
  if arg 1 is 0
    go to after1
  end
  answer 1
  place after1
    answer 2
end
""", encoding="utf-8")
    [(_, rule, _)] = upper.compile_file(str(source))
    labels = [label for label, _, _ in rule.blocks]
    if len(labels) != len(set(labels)):
        raise SystemExit("upper: two different jump targets have the same label")
    print("upper: distinct targets for the if and the named place")
