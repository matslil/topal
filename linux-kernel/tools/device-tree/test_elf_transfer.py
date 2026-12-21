"""TK-LINUX-ELF-TRANSFER-001. Verify reader data before any staging proposal."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import POLICY
from test_elf_loads import LOADS
from test_elf_session import CONTENT, COPY, DIRECT, FAILED, FILES, PAIR


TRANSFER = """
admit-load is policy elf-loads load-program
stage-read is policy elf-loads load-stage
staging is policy elf-loads load-transfer
receive is policy elf-loads load-receive
no-ticket : Optional (Int, Int, Int, Int, Int) is None
no-source is (ticket is no-ticket, bytes is missing-bytes)
"""
START = """
phase is admit-load ((inputs, space), (copied, live, 11, 15, 256))
first-read is next-load (phase, live)
answer is (ticket is first-read read, bytes is Some body)
front is stage-read ((phase, live), answer)
first-copy is staging (front, live)
first-receipt is (part is first-copy part, observed is Some body)
after-a is receive ((front, live), first-receipt)
tail is stage-read ((after-a, live), no-source)
fill is staging (tail, live)
second-receipt is (part is fill part, observed is Some zeros)
after-b is receive ((tail, live), second-receipt)
second-read is next-load (after-b, live)
other is (ticket is second-read read, bytes is Some ok)
peer-read is stage-read ((after-b, live), other)
peer-copy is staging (peer-read, live)
third-receipt is (part is peer-copy part, observed is Some ok)
after-c is receive ((peer-read, live), third-receipt)
last is stage-read ((after-c, live), no-source)
final-copy is staging (last, live)
after-d is receive ((last, live), second-receipt with (part is final-copy part))
loaded is finish-load (after-d, live)
"""
NONE = "NoLoadTransfer"


class ElfTransfer(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        source = COPY + FILES + CONTENT + TRANSFER + START + setup
        body = source + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, POLICY, [LOADS], "(" + ", ".join(expected) + ")", check_file=True)

    def test_pair(self):
        self.compare_rows([
            ("first-copy part", display(Some((11, 8, 41, 0, 0, 232, False)))),
            ("first-copy bytes", display(Some(b"abcdefgh" * 29))),
            ("first-copy destination", display(Some((12288, 4096, 0, 4)))),
            ("fill part", display(Some((12, 8, 41, 2, 0, 2, True)))),
            ("fill bytes", "None"),
            ("fill destination", display(Some((20480, 4096, 1, 5)))),
            ("peer-copy part", display(Some((13, 5, 42, 0, 0, 2, False)))),
            ("peer-copy bytes", display(Some(b"ok"))),
            ("peer-copy destination", display(Some((28672, 4096, 0, 5)))),
            ("final-copy part", display(Some((14, 5, 42, 0, 2, 2, True)))),
            ("final-copy bytes", "None"),
            ("final-copy destination", display(Some((28672, 4096, 2, 5)))),
            ("loaded proposal", display(PAIR)),
            ("stage-read ((after-d, live), no-source)", NONE),
        ])

    def test_direct(self):
        self.compare_rows([
            ("direct-result proposal", display(DIRECT)),
            ("admit-load ((inputs, space), (copied, only, 11, 15, 256))", FAILED),
            ("admit-load ((inputs, overlap), (copied, live, 11, 15, 256))", FAILED),
            ("admit-load ((solo, gap), (copied, live, 11, 15, 256))", FAILED),
            ("loaded proposal", display(PAIR)),
        ], """
only is live with (files is main-key)
overlap is space with (low is 28672)
direct is admit-load ((solo, gap), (copied, only, 21, 23, 256))
direct-read is next-load (direct, only)
direct-first is stage-read ((direct, only), answer with (ticket is direct-read read))
direct-copy is staging (direct-first, only)
direct-next is receive ((direct-first, only), first-receipt with (part is direct-copy part))
direct-tail is stage-read ((direct-next, only), no-source)
direct-fill is staging (direct-tail, only)
complete is receive ((direct-tail, only), second-receipt with (part is direct-fill part))
direct-result is finish-load (complete, only)
""")

    def test_admission(self):
        self.compare_rows([
            ("stage-read ((after-b, live), no-source)", NONE),
            ("stage-read ((after-b, live), answer)", NONE),
            ("stage-read ((after-b, live), other with (ticket is no-ticket))", NONE),
            ("stage-read ((after-b, live), other with (bytes is missing-bytes))", NONE),
            ("stage-read ((after-b, live), other with (bytes is Some short))", NONE),
            ("stage-read ((after-b, live), other with (bytes is Some long))", NONE),
            ("stage-read ((after-b, live), other with (bytes is Some invalid))", NONE),
            ("stage-read ((after-a, live), no-source with (ticket is first-read read))", NONE),
            ("stage-read ((after-a, live), no-source with (bytes is Some blank))", NONE),
            ("stage-read ((after-a, live), no-source with (bytes is Some zeros))", NONE),
            ("peer-copy bytes", display(Some(b"ok"))),
        ], """
blank : List Int is Empty
short is blank append 111
long is ok append 0
invalid is short append 256
""")

    def test_receipt(self):
        self.compare_rows([
            ("stage-read ((after-b, stale), other)", NONE),
            ("unavailable part", "None"),
            ("unavailable bytes", "None"),
            ("unavailable destination", "None"),
            ("missing part", "None"),
            ("missing bytes", "None"),
            ("missing destination", "None"),
            ("receive ((rejected, live), third-receipt)", FAILED),
            ("receive ((peer-read, stale), third-receipt)", FAILED),
            ("receive ((peer-read, live), third-receipt with (observed is Some zeros))", FAILED),
            ("receive ((peer-read, live), third-receipt with (observed is missing-bytes))", FAILED),
            ("receive ((peer-read, live), third-receipt with (part is first-copy part))", FAILED),
            ("receive ((last, live), second-receipt)", FAILED),
            ("receive ((tail, live), second-receipt with (observed is Some ok))", FAILED),
            ("loaded proposal", display(PAIR)),
        ], """
stale is live with (successor is Some (31, 9))
rejected is stage-read ((after-b, live), answer)
unavailable is staging (peer-read, live with (files is main-key))
missing is staging (rejected, live)
""")


if __name__ == "__main__":
    unittest.main()
