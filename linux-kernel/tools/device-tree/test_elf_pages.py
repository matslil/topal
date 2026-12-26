"""TK-LINUX-ELF-PRIVATE-PAGE-001. Assemble text into small synthetic pages."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import POLICY
from test_elf_loads import LOADS
from test_elf_placement import source_rows
from test_elf_session import COPY, FILES, SOURCE, TARGET


PAGES = """
begin-pages is policy elf-loads page-load-begin
next-page is policy elf-loads page-load-next
stage-page is policy elf-loads page-load-stage
offer-page is policy elf-loads page-load-offer
confirm-page is policy elf-loads page-load-confirm
finish-pages is policy elf-loads page-load-result
handoff is policy elf-loads page-load-handoff
"""
IMAGE = """
begin-image is policy elf-loads private-image-begin
next-image is policy elf-loads private-image-next
image-spans is policy elf-loads private-image-file-spans
stage-image is policy elf-loads private-image-stage
offer-image is policy elf-loads private-image-offer
slot-image is policy elf-loads private-image-slot
confirm-image is policy elf-loads private-image-confirm
check-image is policy elf-loads private-image-handoff
empty-slots : List ((Int, Int, Int, Int), Int, List Int) is Empty
"""
IMAGE_READER = """
read-image is policy elf-loads private-image-read
zero-image is policy elf-loads private-image-zero
dispatch-read is vfs immutable-file range-program-image-read
"""
START = f"""
position is {source_rows((*TARGET, 3, 12, 64, 1), [(0, 5, 4, 4, 122, 129, 128)])}
layout is solo with (main is position)
domain is gap with (main is Some (8, 41, 256), page is 128, minimum is 128, ceiling is 768, low is 512, high is 640)
reserved is joint (layout, domain)
current is live with (files is main-key)
absent : Optional List Int is None
"""
BLANK = bytes(128)
LEFT = b"abcdefgh" * 8
RIGHT = b"klmnopqr" * 7 + b"st"
PREFIX = bytes(4) + LEFT + bytes(60)
PAGE = bytes(4) + LEFT + RIGHT + bytes(2)
PROPOSAL = Some((SOURCE, *TARGET, (31, 8, 128, 268, 320, 1, 268, 0)))
KEY = (31, 8, 21, 256)
LAST = (31, 8, 24, 384)
ROW = (8, 41, 0, 4, 122, 129, 260, 128, 5)
HELD = f"""
empty-set : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
last is {display(LAST)}
extent is {display(ROW)}
rows is empty-set append extent
held is (receipt is Some (last, 24, 512, 640), rows is rows)
accepted is handoff ((after3, current), held)
"""
PARTS = [
    (21, 8, 41, 0, 0, 64, False),
    (22, 8, 41, 0, 64, 58, False),
    (23, 8, 41, 0, 122, 2, True),
    (24, 8, 41, 0, 124, 5, True),
]
DESTINATIONS = [(256, 128, 4, 5), (256, 128, 68, 5), (256, 128, 126, 5), (384, 128, 0, 5)]
NO_CHANGE = "NoPageChange"
FAILED = "NoPageLoad"


def direct_pages(case, *, image, stop=25, slots=2):
    """Deliver identical independent observations to either page owner."""
    bindings = [COPY, FILES, PAGES, START]
    if image:
        bindings.extend([IMAGE, f"initial is begin-image ((reserved, copied), (current, 21, {stop}, 64, {slots}))"])
    else:
        bindings.append("initial is begin-pages ((reserved, copied), (current, 21, 25, 64))")
    for label, data in [("blank", BLANK), ("left", LEFT), ("right", RIGHT),
                        ("prefix", PREFIX), ("page", PAGE)]:
        case.bind_bytes(label, data, bindings)
    owner = "image" if image else "page"
    prior = "initial"
    for i, (part, dest, content, before, after) in enumerate(zip(
            PARTS, DESTINATIONS, ["Some sampleleft", "Some sampleright", "absent", "absent"],
            ["blank", "prefix", "page", "blank"], ["prefix", "page", "page", "blank"], strict=True)):
        key = KEY if i < 3 else LAST
        receipt = f"((31, 8, 21, {0 if i < 3 else 1}), observed{i})" if image else f"observed{i}"
        bindings.extend([
            f"request{i} is next-{owner} ({prior}, current)",
            f"answer{i} is (ticket is request{i} read, bytes is {content})",
            f"backing{i} is ({display(key)}, sample{before})",
            f"change{i} is stage-{owner} (({prior}, current), (answer{i}, backing{i}))",
            f"observed{i} is Some ({display(key)}, {display(part)}, {display(dest)}, sample{after})",
            f"after{i} is confirm-{owner} ((change{i}, current), {receipt})",
        ])
        prior = f"after{i}"
    return "\n".join(bindings) + "\n"


class ElfPages(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        source = direct_pages(self, image=False) + "loaded is finish-pages (after3, current)\n"
        body = source + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, POLICY, [LOADS], "(" + ", ".join(expected) + ")", check_file=True)

    def test_file_spans(self):
        # TK-DEC-629. One stored interval produces two file reads and
        # two zero pieces. The paired layout has a zero-only row.
        direct = Some((*TARGET, 128, 64, [(4, 122)]))
        main = Some((*TARGET, 4096, 256, [(0, 232), (4097, 0)]))
        peer = Some((5, 42, 4096, 4096, 256, [(0, 2)]))
        self.compare_rows([
            ("pair (spans (initial, current))", display((direct, None))),
            ("pair (spans (both-pages, live))", display((main, peer))),
            *((f"pair (spans ({state}, {owner}))", "(None, None)") for state, owner in (
                ("initial", "lost"), ("initial", "changed"), ("initial", "missing"),
                ("initial", "stale"), ("initial", "live"), ("both-pages", "current"),
                ("short", "current"), ("after0", "current"), ("after2", "current"),
                ("after3", "current"),
            )),
            ("request0 read", display(Some((21, 8, 41, 4, 64)))),
            ("loaded proposal", display(PROPOSAL)),
        ], """
spans is policy elf-loads page-load-file-spans
pair : Function is { report } (report main, report interpreter)
both-pages is begin-pages ((joint (inputs, space), copied), (live, 11, 15, 256))
short is begin-pages ((reserved, copied), (current, 21, 24, 64))
no-source : Optional (Int, Int, Int, Int, Int, Int) is None
no-owner : Optional (Int, Int) is None
lost is current with (running is no-source)
changed is current with (running is Some (31, 7, 42, 42, 5, 2024545))
missing is current with (successor is no-owner)
stale is current with (successor is Some (31, 9))
""")

    def test_build(self):
        cases = []
        for i, data in enumerate([PREFIX, PAGE, PAGE, BLANK]):
            key = KEY if i < 3 else LAST
            result = Some((key, PARTS[i], DESTINATIONS[i], data))
            cases.append((f"offer-page (change{i}, current)", display(result)))
        self.compare_rows(cases + [
            ("request0 read", display(Some((21, 8, 41, 4, 64)))),
            ("request1 read", display(Some((22, 8, 41, 68, 58)))),
            ("request2 read", "None"),
            ("request3 read", "None"),
            ("pending proposal", "None"),
            ("loaded proposal", display(PROPOSAL)),
            ("loaded low", "512"),
            ("loaded high", "640"),
            ("past destination", "None"),
            ("stage-page ((after3, current), (answer3, backing3))", NO_CHANGE),
        ], """
pending is finish-pages (after2, current)
past is next-page (after3, current)
""")

    def test_previous(self):
        cases = []
        for i, value in enumerate(KEY):
            changed = (*KEY[:i], value + 1, *KEY[i + 1:])
            wrong = f"({display(changed)}, sampleblank)"
            cases.append((f"stage-page ((initial, current), (answer0, {wrong}))", NO_CHANGE))
        self.compare_rows(cases + [
            ("stage-page ((initial, current), (answer0, backing1))", NO_CHANGE),
            ("stage-page ((initial, current), (answer0, (key, short)))", NO_CHANGE),
            ("stage-page ((initial, current), (answer0, (key, long)))", NO_CHANGE),
            ("stage-page ((initial, current), (answer0, (key, dirty)))", NO_CHANGE),
            ("stage-page ((initial, current), (answer1, backing0))", NO_CHANGE),
            ("stage-page ((after0, current), (answer1, backing0))", NO_CHANGE),
            ("stage-page ((after0, current), (answer1, (next-key, sampleprefix)))", NO_CHANGE),
            ("stage-page ((after1, current), (answer2, backing1))", NO_CHANGE),
            ("stage-page ((after2, current), (answer3, backing2))", NO_CHANGE),
            ("stage-page ((after2, current), (answer3, (last, samplepage)))", NO_CHANGE),
            ("loaded proposal", display(PROPOSAL)),
        ], f"""
key is {display(KEY)}
last is {display(LAST)}
next-key is (31, 8, 22, 256)
short is sampleblank select-index (0 .. 127)
long is sampleblank append 0
dirty is short append 1
""")

    def test_identity(self):
        cases = []
        for position, fields in enumerate((KEY, PARTS[1], DESTINATIONS[1])):
            for i, value in enumerate(fields):
                altered = [KEY, PARTS[1], DESTINATIONS[1]]
                altered[position] = (*fields[:i], not value if type(value) is bool else value + 1,
                                     *fields[i + 1:])
                report = ", ".join(display(row) for row in altered)
                cases.append((f"confirm-page ((change1, current), Some ({report}, samplepage))", FAILED))
        self.compare_rows(cases + [("loaded proposal", display(PROPOSAL))])

    def test_confirmation(self):
        cases = []
        for data in ["short", "long", "prefix", "prior", "inside", "padding"]:
            cases.append((f"confirm-page ((change1, current), Some (key, piece, at, {data}))", FAILED))
        self.compare_rows(cases + [
            ("confirm-page ((change1, current), missing)", FAILED),
            ("confirm-page ((change2, current), observed1)", FAILED),
            ("loaded proposal", display(PROPOSAL)),
        ], f"""
key is {display(KEY)}
piece is {display(PARTS[1])}
at is {display(DESTINATIONS[1])}
missing : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int), List Int) is None
short is samplepage select-index (0 .. 127)
long is samplepage append 0
prefix is sampleprefix
prior is ((samplepage select-index (0 .. 4)) append 0) concat (samplepage select-index (5 .. 128))
inside is ((samplepage select-index (0 .. 68)) append 0) concat (samplepage select-index (69 .. 128))
padding is short append 1
""")

    def test_owner(self):
        self.compare_rows([
            ("stage-page ((after0, stale), (answer1, backing1))", NO_CHANGE),
            ("offer-page (missing, current)", "None"),
            ("confirm-page ((missing, current), observed1)", FAILED),
            ("offer-page (change1, stale)", "None"),
            ("offer-page (change1, live)", "None"),
            ("rejected", FAILED),
            ("failed proposal", "None"),
            ("next part", "None"),
            ("gone proposal", "None"),
            ("gone filename", "Empty"),
            ("confirm-page ((change0, current), observed1)", FAILED),
            ("loaded proposal", display(PROPOSAL)),
        ], """
stale is current with (successor is Some (31, 9))
missing is stage-page ((after0, current), (answer1, backing0))
rejected is confirm-page ((change1, stale), observed1)
failed is finish-pages (rejected, current)
next is next-page (rejected, current)
gone is finish-pages (after3, stale)
""")

    def test_handoff(self):
        self.compare_rows([
            ("accepted proposal", display(PROPOSAL)),
            ("accepted low", "512"),
            ("accepted high", "640"),
            ("accepted arguments", display(b"x\0")),
            ("accepted environment", display(b"K=A\0")),
            ("accepted filename", display(b"/bin/demo\0")),
            ("pending proposal", "None"),
            ("expired proposal", "None"),
            ("lost proposal", "None"),
            ("failed proposal", "None"),
            ("denied proposal", "None"),
            ("denied low", "0"),
            ("denied high", "0"),
            ("denied arguments", "Empty"),
            ("denied environment", "Empty"),
            ("denied filename", "Empty"),
        ], HELD + """
none : Optional ((Int, Int, Int, Int), Int, Int, Int) is None
pending is handoff ((after2, current), held with (receipt is Some ((31, 8, 21, 256), 23, 512, 640)))
expired is handoff ((after3, current with (successor is Some (31, 9))), held)
lost is handoff ((after3, live), held)
rejected is confirm-page ((change3, current), observed2)
failed is handoff ((rejected, current), held)
denied is handoff ((after3, current), held with (receipt is none))
""")

    def test_layout(self):
        setup = [HELD]
        cases = []
        reports = [
            "receipt is Some (last, 23, 512, 640)",
            "receipt is Some ((31, 8, 21, 256), 24, 512, 640)",
            "receipt is Some (last, 24, 513, 640)",
            "receipt is Some (last, 24, 512, 639)",
            "rows is empty-set",
            "rows is rows append extent",
        ]
        for i, value in enumerate(ROW):
            changed = (*ROW[:i], value + 1, *ROW[i + 1:])
            reports.append(f"rows is empty-set append {display(changed)}")
        for i, report in enumerate(reports):
            setup.append(f"changed{i} is handoff ((after3, current), held with ({report}))")
            cases.append((f"changed{i} proposal", "None"))
        self.compare_rows(cases + [("accepted proposal", display(PROPOSAL))], "\n".join(setup))


if __name__ == "__main__":
    unittest.main()
