"""TK-X64-ELF-STACK-PAGE-001. A page is an invented byte list throughout."""

import struct
import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_auxiliary import FULL
from test_elf_stack import PAYLOADS, WORDS, auxiliary
from test_exec_image import LIBRARIES, PLANS, PROGRAM


ZERO_PAGE = "pad1 is empty append 0\n" + "".join(
    f"pad{2 * size} is pad{size} concat pad{size}\n" for size in (2**i for i in range(12))
)
PAGES = """
area is startup exec entry-stack-pages
build is startup exec entry-stack-page
owner is (31, 8)

check-padding is fn (data : List Int, (low : Int, high : Int)) -> Optional List Int
  missing : Optional List Int is None
  before is data select-index (0 .. low)
  after is data select-index (high .. 4096)
  correct is (before concat after) fold true { ok, byte } ok and (byte = 0)
  correct
    false then missing
    true then Some (data select-index (low .. high))

check-length is fn (data : List Int, window : (Int, Int)) -> Optional List Int
  missing : Optional List Int is None
  (entry-count data) = 4096
    false then missing
    true then check-padding (data, window)

checked is fn (page : Optional List Int, window : (Int, Int)) -> Optional List Int
  missing : Optional List Int is None
  page
    None then missing
    Some data then check-length (data, window)
"""


def expected_pages(shift, gap):
    # Offsets come from the worked layout. Shifting the high boundary
    # changes all pointers. An alignment adjustment moves only the lower
    # frame, entropy and platform. The strings remain next to the top.
    bottom = shift - gap
    slots = [value + shift if i in (1, 2, 4, 5) else value for i, value in enumerate(WORDS)]
    saved = auxiliary(FULL, 65481 + bottom, 65526 + shift, 65497 + bottom)
    data = [(65040 + bottom, struct.pack("<7Q", *slots)), (65096 + bottom, saved)]
    data.extend((start + bottom, payload) for start, payload in PAYLOADS[:2])
    data.extend((start + shift, payload) for start, payload in PAYLOADS[2:])
    first = (65040 + bottom) // 4096 * 4096
    high = 65536 + shift
    stop = (high + 4095) // 4096 * 4096
    memory = bytearray(stop - first)
    for start, part in data:
        memory[start - first:start - first + len(part)] = part
    return first, stop, memory


class StackPages(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        body = PROGRAM + ZERO_PAGE + PAGES + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, PLANS, display(expected), check_file=True)

    def compare_pages(self, shift, adjustment=0, gap=0):
        first, stop, memory = expected_pages(shift, gap)
        cases = [("area chosen", Some((31, 8, first, stop)))]
        for base in range(first, stop, 4096):
            page = bytes(memory[base - first:base - first + 4096])
            # Compare every byte, returning only the occupied span. The
            # caller checks both surrounding zero runs before returning.
            low = 4096 - len(page.lstrip(b"\0"))
            high = max(low, len(page.rstrip(b"\0")))
            cases.append((f"checked (build (chosen, (owner, {base}, pad4096)), ({low}, {high}))",
                          Some(page[low:high])))
        self.compare_rows(cases, f"""
window is observed with (low is {first}, high is {65536 + shift}, adjustment is {adjustment})
chosen is stage ((program, proposal), window)
""")

    def test_exact(self):
        self.compare_pages(0)

    def test_words(self):
        self.compare_pages(480)

    def test_vector(self):
        self.compare_pages(160)

    def test_entropy(self):
        self.compare_pages(48)

    def test_arguments(self):
        self.compare_pages(16)

    def test_gap(self):
        self.compare_pages(0, 8191, 8192)

    def test_refusal(self):
        self.compare_rows([
            ("area ready", Some((31, 8, 61440, 65536))),
            ("area failed", None),
            ("build (failed, (owner, 61440, pad4096))", None),
            ("build (ready, ((31, 9), 61440, pad4096))", None),
            ("build (ready, ((32, 8), 61440, pad4096))", None),
            ("build (ready, (owner, 57344, pad4096))", None),
            ("build (ready, (owner, 61441, pad4096))", None),
            ("build (ready, (owner, 65536, pad4096))", None),
            ("build (ready, (owner, 61440, short))", None),
            ("build (ready, (owner, 61440, pad4096 append 0))", None),
            ("build (ready, (owner, 61440, short append 1))", None),
        ], """
failed is stage ((program, proposal), observed with (low is 65041))
short is pad4096 select-index (0 .. 4095)
""")


if __name__ == "__main__":
    unittest.main()
