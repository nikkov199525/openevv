#!/usr/bin/env python3
"""Post UTF-8 fragments while the synthesis thread is recoding them.

Run with python test/lib/utf8-queue.py <eci.dll or libeci.so> containing
Russian. A lost update to the pending count strands eciSynchronize even
when the worker has finished. The timing varies from run to run.
"""

import ctypes
import faulthandler
import os
import sys

import langs


def check(dll):
    langs.declare(dll)
    dll.eciSynchronize.argtypes = [ctypes.c_void_p]
    voice = langs.Voice(dll, 0x120000)
    try:
        # Vary the number of messages that race the worker. Use one
        # instance throughout so a stale count affects the next phrase.
        parts = ["Пробел, левая круглая скобка. ", "Щука, жук, шишка. ",
                 "Нажмите Enter, чтобы продолжить. ", "Правая скобка. "]
        for i in range(240):
            if i % 20 == 0:
                faulthandler.dump_traceback_later(30, exit=True)
            voice.said.clear()
            for text in parts[:1 + i % len(parts)]:
                if not dll.eciAddText(voice.h, text.encode("utf-8")):
                    raise SystemExit("eciAddText failed on phrase %d" % (i + 1))
            if not dll.eciSynthesize(voice.h) or not dll.eciSynchronize(voice.h):
                raise SystemExit("synthesis failed on phrase %d" % (i + 1))
            if not any(voice.said):
                raise SystemExit("silent phrase %d" % (i + 1))
    finally:
        voice.close()
        faulthandler.cancel_dump_traceback_later()
    print("utf8-queue: 240 utterances completed on one instance")


if __name__ == "__main__":
    check(langs.LOADER(os.path.abspath(sys.argv[1])))
