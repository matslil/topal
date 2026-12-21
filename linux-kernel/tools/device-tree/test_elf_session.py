"""TK-LINUX-ELF-LOAD-SESSION-001. Numeric layouts and invented text only."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import POLICY
from test_elf_loads import LOADS
from test_elf_placement import MAIN, PEER, source_rows
from test_elf_reservation import OFFERS


SOURCE = (31, 7, 42, 42, 5, 2024544)
TARGET = (8, 41, 32768)
MAIN_ROWS = [(0, 4, 0, 4096, 232, 232, 4096), (2, 5, 4097, 12289, 0, 2, 8192)]
PEER_ROWS = [(0, 5, 0, 8192, 2, 4, 4096)]
PAIR = Some((SOURCE, *TARGET, (31, 8, 4096, 20481, 12352, 3, 28674, 20480)))
DIRECT = Some((SOURCE, *TARGET, (31, 8, 4096, 20481, 12352, 3, 20481, 0)))
FAILED = "NoLoadSession"
FILE_INPUTS = f"""
empty-rows : List (Int, Int, Int, Int, Int, Int, Int) is Empty
unused : List (Int, Int) is Empty
no-offer : Optional (Int, Int, Int) is None
no-input : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)) is None
main is {source_rows(MAIN, MAIN_ROWS)}
peer is {source_rows(PEER, PEER_ROWS)}
one is unused append (8, 41)
both is one append (5, 42)
first is Some (8, 41, 12288)
second is Some (5, 42, 28672)
""" + OFFERS
FILES = FILE_INPUTS + """
start-load is policy elf-loads load-begin
next-load is policy elf-loads load-next
accept-load is policy elf-loads load-confirm
finish-load is policy elf-loads load-result
live is (running is original, successor is Some (31, 8), files is files)
"""
RESERVED = "reserved is joint (inputs, space)\n"
COPY = f"""
original is {display(Some(SOURCE))}
choice is {display(Some((SOURCE, *TARGET)))}
arg : List Int is {display(b"x" + bytes(1))}
env : List Int is {display(b"K=A" + bytes(1))}
path : List Int is {display(b"/bin/demo" + bytes(1))}
copied is (selection is choice, arguments is arg, environment is env, filename is path)
"""
CONTENT = f"""
eight : List Int is {display(b"abcdefgh")}
sixteen is eight concat eight
chunk32 is sixteen concat sixteen
block is chunk32 concat chunk32
body is (block concat block) concat (block concat (chunk32 concat eight))
ok : List Int is {display(b"ok")}
zeros : List Int is {display(bytes(2))}
missing-bytes : Optional List Int is None
"""
PIECES = CONTENT + """
phase is start-load ((reserved, copied), (live, 11, 15, 256))
a is next-load (phase, live)
first-report is (part is a part, ticket is a read, bytes is Some body, observed is Some body)
after-a is accept-load ((phase, live), first-report)
b is next-load (after-a, live)
tail is (part is b part, ticket is b read, bytes is missing-bytes, observed is Some zeros)
after-b is accept-load ((after-a, live), tail)
c is next-load (after-b, live)
third-report is (part is c part, ticket is c read, bytes is Some ok, observed is Some ok)
after-c is accept-load ((after-b, live), third-report)
d is next-load (after-c, live)
last-report is tail with (part is d part)
after-d is accept-load ((after-c, live), last-report)
loaded is finish-load (after-d, live)
"""


class ElfSession(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        body = COPY + FILES + RESERVED + PIECES + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, POLICY, [LOADS], "(" + ", ".join(expected) + ")", check_file=True)

    def test_pair(self):
        self.compare_rows([
            ("a read", display(Some((11, 8, 41, 0, 232)))),
            ("b part", display(Some((12, 8, 41, 2, 0, 2, True)))),
            ("b read", "None"),
            ("c read", display(Some((13, 5, 42, 0, 2)))),
            ("d part", display(Some((14, 5, 42, 0, 2, 2, True)))),
            ("d read", "None"),
            ("loaded proposal", display(PAIR)),
            ("loaded low", "65040"),
            ("loaded high", "65536"),
            ("loaded arguments", display(b"x\0")),
            ("loaded environment", display(b"K=A\0")),
            ("loaded filename", display(b"/bin/demo\0")),
            ("past part", "None"),
            ("accept-load ((after-d, live), last-report)", FAILED),
        ], "past is next-load (after-d, live)\n")

    def test_direct(self):
        self.compare_rows([
            ("single-a read", display(Some((21, 8, 41, 0, 232)))),
            ("single-b part", display(Some((22, 8, 41, 2, 0, 2, True)))),
            ("single-result proposal", display(DIRECT)),
            ("single-result low", "16384"),
            ("single-result high", "20480"),
            ("start-load ((reserved, copied), (only, 11, 15, 256))", FAILED),
            ("start-load ((single, copied), (live, 11, 15, 256))", FAILED),
        ], """
single is joint (solo, gap)
only is live with (files is main-key)
single-plan is start-load ((single, copied), (only, 21, 23, 256))
single-a is next-load (single-plan, only)
single-first is first-report with (part is single-a part, ticket is single-a read)
one-done is accept-load ((single-plan, only), single-first)
single-b is next-load (one-done, only)
all-done is accept-load ((one-done, only), tail with (part is single-b part))
single-result is finish-load (all-done, only)
""")

    def test_admission(self):
        short = source_rows(MAIN, [(0, 4, 0, 4096, 231, 232, 4096), MAIN_ROWS[1]])
        self.compare_rows([
            ("start-load ((overlap, copied), (live, 11, 15, 256))", FAILED),
            ("start-load ((partial, copied), (live, 11, 15, 256))", FAILED),
            ("start-load ((reserved, unselected), (live, 11, 15, 256))", FAILED),
            ("start-load ((reserved, changed), (live, 11, 15, 256))", FAILED),
            ("start-load ((reserved, copied), (old, 11, 15, 256))", FAILED),
            ("start-load ((reserved, copied), (live, 11, 11, 256))", FAILED),
            ("start-load ((reserved, copied), (live, 11, 15, 0))", FAILED),
            ("loaded proposal", display(PAIR)),
        ], f"""
missing-choice : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
unselected is copied with (selection is missing-choice)
changed is copied with (selection is Some ({display(SOURCE)}, 8, 43, 32768))
old is live with (successor is Some (31, 7))
overlap is joint (inputs, space with (low is 28672))
short is {short}
partial is joint (inputs with (main is short), space)
""")

    def test_freshness(self):
        changes = ["running is no-source", "successor is no-owner", "successor is Some (31, 9)",
                   "successor is Some (32, 8)", "files is main-key", "files is main-key append (5, 42, 4095)"]
        for i, value in enumerate(SOURCE):
            stale = (*SOURCE[:i], value + 1, *SOURCE[i + 1:])
            changes.append(f"running is {display(Some(stale))}")
        setup = ["no-source : Optional (Int, Int, Int, Int, Int, Int) is None",
                 "no-owner : Optional (Int, Int) is None"]
        cases = []
        for i, edit in enumerate(changes):
            setup.extend([f"live{i} is live with ({edit})", f"query{i} is next-load (after-b, live{i})",
                          f"end{i} is finish-load (after-d, live{i})"])
            cases.extend([(f"query{i} read", "None"), (f"query{i} part", "None"),
                          (f"accept-load ((after-b, live{i}), third-report)", FAILED),
                          (f"end{i} proposal", "None")])
        self.compare_rows(cases + [("loaded proposal", display(PAIR))], "\n".join(setup))

    def test_withheld(self):
        cases = []
        for label in ["pending", "lost", "failed"]:
            cases.extend((f"{label} {key}", value) for key, value in [
                ("proposal", "None"), ("low", "0"), ("high", "0"),
                ("arguments", "Empty"), ("environment", "Empty"), ("filename", "Empty"),
            ])
        self.compare_rows(cases + [
            ("accept-load ((mismatch, live), third-report)", FAILED),
            ("accept-load ((after-c, live), tail)", FAILED),
            ("loaded proposal", display(PAIR)),
        ], """
pending is finish-load (after-c, live)
lost is finish-load (after-d, live with (successor is Some (31, 9)))
mismatch is accept-load ((after-b, live), third-report with (observed is Some zeros))
failed is finish-load (mismatch, live)
""")


if __name__ == "__main__":
    unittest.main()
