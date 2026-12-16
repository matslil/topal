"""LK-X64-STACK-001. All addresses, strings and observations are invented."""

import unittest

from auxiliary_records import CALLER, GROUP, encoded
from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_auxiliary import (
    BASE, BINDINGS, BOOT, CORE, END, FIELDS, FULL, IMAGE, LIBRARIES, MODULES, OPTIONAL, START,
)


VECTORS = FIELDS + """
words is linux elf64-auxiliary stack-vector-words
empty : List Int is Empty
blank is empty append 0
"""
ARGUMENTS = bytes([0, 255, 128, 0])
ENVIRONMENT = b"K=A\0\0"
FILENAME = b"/bin/demo\0"
RANDOM = bytes(range(16))
WORDS = [2, 65517, 65518, 0, 65521, 65525, 0]
INPUT = OPTIONAL + f"""
plan is linux elf64-auxiliary image-stack
save is linux elf64-auxiliary stack-auxv
arguments : List Int is {display(ARGUMENTS)}
environment : List Int is {display(ENVIRONMENT)}
spelling : List Int is {display(FILENAME)}
random : List Int is {display(RANDOM)}
copied is (machine is cpu, task is ids, arguments is arguments, environment is environment, filename is spelling, entropy is random)
larger is copied with (machine is featureful, task is delegated)
"""
STARTUP = BASE + INPUT + f"""
image is Some {display((31, 8, *START))}
window is (image, (31, 8), 61440, 65536, 0)
"""
PLACEMENT = IMAGE + INPUT + """
reserved is unused append (61440, 65536)
region is (first, Some (5, 42, 28672), 4096, 4096, 65536, reserved)
positions is layout ((both, main, peer), region)
current is associate (positions, receipt)
ready is plan ((current, (31, 8), 61440, 65536, 0), larger)
"""


def auxiliary(pairs, random=65481, filename=65526, platform=65497):
    locations = {25: random, 31: filename, 15: platform}
    return encoded([(tag, locations.get(tag, value)) for tag, value in pairs])


def frame(position, words, vector, payloads):
    return "StackImage " + display(((31, 8), position, words, vector, payloads))


PAYLOADS = [(65481, RANDOM), (65497, b"x86_64\0"), (65517, ARGUMENTS),
            (65521, ENVIRONMENT), (65526, FILENAME)]
SMALL = frame(65104, WORDS, auxiliary(CORE + END), PAYLOADS)
LARGE = frame(65040, WORDS, auxiliary(FULL), PAYLOADS)


class ElfStack(PublishedComparison):
    def compare_words(self, cases, setup=""):
        source = VECTORS + setup + "(\n" + ",\n".join(call for call, _ in cases) + ")\n"
        expected = tuple(reply for _, reply in cases)
        self.compare_text(source, LIBRARIES, MODULES, display(expected), check_file=True)

    def test_packed(self):
        self.compare_words([
            ("words ((64, 65), (blank, empty))", Some([1, 64, 0, 0])),
            ("words ((64, 66), (blank, blank))", Some([1, 64, 0, 65, 0])),
            ("words ((64, 73), (args, env))", Some([2, 64, 65, 0, 68, 72, 0])),
            ("words ((64, 73), (env, args))", Some([2, 64, 68, 0, 69, 70, 0])),
        ], f"""
args : List Int is {display(bytes([0, 255, 128, 0]))}
env : List Int is {display(b'K=A' + bytes(2))}
""")

    def test_termination(self):
        self.compare_words([
            ("words ((48, 49), (empty, blank))", None),
            ("words ((48, 50), (partial, blank))", None),
            ("words ((48, 50), (blank, partial))", None),
            ("words ((48, 51), (blank, invalid))", None),
            ("words ((48, 51), (negative, blank))", None),
            ("words ((48, 51), (valid, blank))", Some([1, 48, 0, 50, 0])),
        ], """
partial is empty append 1
invalid is (empty append 256) append 0
negative is (empty append (-1)) append 0
valid is partial append 0
""")

    def test_bounds(self):
        self.compare_words([
            ("words ((0, 1), (blank, empty))", None),
            ("words ((-1, 1), (blank, blank))", None),
            ("words ((1, 2), (blank, blank))", None),
            ("words ((1, 4), (blank, blank))", None),
            ("words ((high - 1, high), (blank, empty))", None),
            ("words ((high - 2, high - 1), (blank, empty))", Some([1, 2**64 - 2, 0, 0])),
        ], "high is 18446744073709551616\n")

    def compare_frames(self, cases, setup=""):
        calls, replies = zip(*cases, strict=True)
        body = STARTUP + setup + "(\n" + ",\n".join(calls) + ")\n"
        self.compare_text(body, LIBRARIES, MODULES, "(" + ", ".join(replies) + ")", check_file=True)

    def test_sizes(self):
        self.compare_frames([
            ("plan (window, copied)", SMALL),
            ("plan (window, larger)", LARGE),
        ])

    def test_alignment(self):
        # Before alignment the short frame would start at 65105.
        self.compare_frames([
            ("plan ((image, (31, 8), 65104, 65536, 0), copied)", SMALL),
            ("plan ((image, (31, 8), 65105, 65536, 0), copied)", "NoImageStack"),
            ("plan ((image, (31, 8), 65104, 65536, 0), larger)", "NoImageStack"),
            ("plan ((image, (31, 8), 65040, 65536, 0), larger)", LARGE),
        ])

    def test_adjustment(self):
        changed = auxiliary(CORE + END, random=65465, platform=65481)
        payloads = [(65465, RANDOM), (65481, b"x86_64\0"), *PAYLOADS[2:]]
        shifted = frame(65088, WORDS, changed, payloads)
        self.compare_frames([
            ("plan ((image, (31, 8), 61440, 65536, 13), copied)", SMALL),
            ("plan ((image, (31, 8), 61440, 65536, 14), copied)", shifted),
            ("plan ((image, (31, 8), 61440, 65536, -1), copied)", "NoImageStack"),
        ])

    def test_window(self):
        changed = auxiliary(FULL, random=57289, platform=57305)
        payloads = [(57289, RANDOM), (57305, b"x86_64\0"), *PAYLOADS[2:]]
        shifted = frame(56848, WORDS, changed, payloads)
        self.compare_frames([
            ("plan ((image, (31, 8), 56848, 65536, 8191), larger)", shifted),
            ("plan ((image, (31, 8), 56848, 65536, 8192), larger)", "NoImageStack"),
            ("plan ((image, (31, 8), 0, 65536, 0), larger)", "NoImageStack"),
            ("plan ((image, (31, 8), 1, 16, 0), larger)", "NoImageStack"),
            ("plan ((image, (31, 8), 1, 18446744073709551616, 0), larger)", "NoImageStack"),
        ])

    def test_empty(self):
        payloads = [(65497, RANDOM), (65513, b"x86_64\0"), (65525, bytes(1)),
                    (65526, b""), (65526, FILENAME)]
        vector = auxiliary(FULL, random=65497, platform=65513)
        self.compare_frames([
            ("plan (window, one)", frame(65072, [1, 65525, 0, 0], vector, payloads)),
            ("plan (window, one with (arguments is empty))", "NoImageStack"),
            ("plan (window, one with (arguments is partial))", "NoImageStack"),
            ("plan (window, one with (environment is partial))", "NoImageStack"),
        ], """
empty : List Int is Empty
partial is empty append 255
one is larger with (arguments is empty append 0, environment is empty)
""")

    def test_capacity(self):
        # 27 words + 24 pairs occupy 600 bytes before the alignment gap.
        words = [8, *range(65502, 65510), 0, *range(65510, 65526), 0]
        payloads = [(65465, RANDOM), (65481, b"x86_64\0"), (65502, bytes(8)),
                    (65510, bytes(16)), (65526, FILENAME)]
        vector = auxiliary(FULL, random=65465, platform=65481)
        self.compare_frames([
            ("plan ((image, (31, 8), 64864, 65536, 0), many)", frame(64864, words, vector, payloads)),
            ("plan ((image, (31, 8), 64865, 65536, 0), many)", "NoImageStack"),
        ], f"""
eight : List Int is {display(bytes(8))}
many is larger with (arguments is eight, environment is eight concat eight)
""")

    def test_filename(self):
        self.compare_frames([
            ("plan (window, copied with (filename is empty))", "NoImageStack"),
            ("plan (window, copied with (filename is blank))", "NoImageStack"),
            ("plan (window, copied with (filename is extra))", "NoImageStack"),
            ("plan (window, copied with (filename is partial))", "NoImageStack"),
            ("plan (window, copied with (filename is bad))", "NoImageStack"),
            ("plan (window, copied)", SMALL),
        ], """
empty : List Int is Empty
blank is empty append 0
extra is spelling append 0
partial is empty append 47
bad is (empty append 256) append 0
""")

    def test_entropy(self):
        self.compare_frames([
            ("plan (window, copied with (entropy is short))", "NoImageStack"),
            ("plan (window, copied with (entropy is random append 0))", "NoImageStack"),
            ("plan (window, copied with (entropy is short append 256))", "NoImageStack"),
            ("plan (window, copied with (entropy is short append (-1)))", "NoImageStack"),
            ("plan (window, copied with (entropy is short append 15))", SMALL),
        ], f"short : List Int is {display(RANDOM[:-1])}\n")

    def test_receipt(self):
        self.compare_frames([
            ("plan ((absent, (31, 8), 61440, 65536, 0), copied)", "NoImageStack"),
            ("plan ((image, (30, 8), 61440, 65536, 0), copied)", "NoImageStack"),
            ("plan ((image, (31, 9), 61440, 65536, 0), copied)", "NoImageStack"),
            ("plan (window, copied with (machine is no-machine))", "NoImageStack"),
            ("plan (window, copied with (task is no-task))", "NoImageStack"),
            ("plan (window, copied)", SMALL),
        ], "absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int) is None\n")

    def test_placement(self):
        # The placement fixture reserves the last page for the stack.
        self.compare_text(PLACEMENT + """
stale is associate (positions, receipt with (files is main-key))
lost is plan ((stale, (31, 8), 61440, 65536, 0), larger)
(ready, save ready, lost, save lost)
""", LIBRARIES, BINDINGS,
                          "(" + LARGE + ", " + display(Some((31, 8, auxiliary(FULL))))
                          + ", NoImageStack, None)", check_file=True)

    def test_reserved(self):
        # The same proposed interpreter page fits without the reservation.
        self.compare_text(PLACEMENT + """
at-stack is Some (5, 42, 61440)
open-area is (first, at-stack, 4096, 4096, 65536, unused)
held-area is (first, at-stack, 4096, 4096, 65536, reserved)
fits is associate (layout ((both, main, peer), open-area), receipt)
overlap is associate (layout ((both, main, peer), held-area), receipt)
refused is plan ((overlap, (31, 8), 61440, 65536, 0), larger)
(fits, overlap, save refused)
""", LIBRARIES, BINDINGS,
                          display((Some((31, 8, 4096, 20481, 12352, 3, 61442, 53248)), None, None)),
                          check_file=True)

    def test_snapshot(self):
        self.compare_text(PLACEMENT + CALLER + f"""
access is Some ({display(GROUP)}, (31, 8, 72, true))
denied is Some ({display(GROUP)}, (31, 8, 72, false))
short is plan ((current, (31, 8), 65041, 65536, 0), larger)
(
  backing (authorize (selected, (active, access, save ready))),
  backing (authorize (selected, (active, denied, save ready))),
  backing (authorize (selected, (active, access, save short)))
)
""", LIBRARIES, [BOOT, *BINDINGS],
                          display((Some((5, 72, auxiliary(FULL))), None, None)), check_file=True)


if __name__ == "__main__":
    unittest.main()
