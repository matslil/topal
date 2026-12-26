"""TK-LINUX-ELF-PRIVATE-IMAGE-001. Recheck all logical pages at handoff."""

import struct
import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import POLICY
from test_elf_loads import LOADS
from test_elf_pages import BLANK, DESTINATIONS, KEY, LAST, PAGE, PARTS, PREFIX, PROPOSAL, ROW, direct_pages
from test_elf_placement import source_rows
from test_elf_session import TARGET


REPORT = f"""
empty-set : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
first-key is {display(KEY)}
last-key is {display(LAST)}
front is (first-key, 23, samplepage)
tail-page is (last-key, 24, sampleblank)
snapshots is empty-slots append front append tail-page
rows is empty-set append {display(ROW)}
report is (receipt is Some (last-key, 24, 512, 640), rows is rows, pages is snapshots)
ready is check-image ((after3, current), report)
"""
FAILED = "NoPrivateImage"


class ElfImage(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, extra="", *, stop=25, slots=2):
        calls, expected = zip(*cases, strict=True)
        source = direct_pages(self, image=True, stop=stop, slots=slots)
        body = source + REPORT + extra + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, POLICY, [LOADS], "(" + ", ".join(expected) + ")", check_file=True)

    def test_steps(self):
        # TK-DEC-639. The same absent read occurs at each zero piece,
        # during confirmation, at completion and on owner loss.
        cases = []
        for i, state in enumerate(("initial", "after0", "after1", "after2")):
            cases.extend([
                (f"step ({state}, current)", "ReadImageFile" if i < 2 else "FillImageZeros"),
                (f"step (change{i}, current)", "ObserveImagePage"),
                (f"step ({state}, stale)", "ImageUnavailable"),
                (f"step (change{i}, stale)", "ImageUnavailable"),
            ])
        self.compare_rows([*cases,
            ("step (after3, current)", "ObserveImageStorage"),
            ("step (after3, stale)", "ImageUnavailable"),
            ("step (after3, live)", "ImageUnavailable"),
            ("step (after3, absent-source)", "ImageUnavailable"),
            ("step (denied, current)", "ImageDiscarded"),
            ("step (rejected, current)", "ImageDiscarded"),
            ("rejected", FAILED),
            ("failed proposal", "None"),
            ("ready proposal", display(PROPOSAL)),
        ], """
step is policy elf-loads private-image-step
stale is current with (successor is Some (31, 9))
missing : Optional (Int, Int, Int, Int, Int, Int) is None
absent-source is current with (running is missing)
denied is begin-image ((reserved, copied), (current, 21, 24, 64, 2))
rejected is confirm-image ((change3, current), ((31, 8, 21, 1), observed2))
failed is check-image ((after3, current), report with (pages is empty-slots))
""")

    def test_dispatch(self):
        # TK-DEC-640. Zero fills preserve the earlier file bytes on a
        # partial page and require a fresh observation on a blank one.
        self.compare_rows([
            ("read-pair (read-image (initial, current))", display(([TARGET], Some((21, 8, 41, 4, 64))))),
            ("read-pair (read-image (after0, current))", display(([TARGET], Some((22, 8, 41, 68, 58))))),
            *((f"read-pair (read-image ({state}, {owner}))", "(Empty, None)") for state, owner in (
                ("initial", "live"), ("after0", "stale"), ("change1", "current"),
                ("after1", "current"), ("pending", "current"), ("filled", "current"),
                ("complete", "current"), ("rejected", "current"),
            )),
            ("rejected", FAILED),
            ("zero-image ((after1, stale), backing2)", FAILED),
            ("zero-image ((after1, current), backing3)", FAILED),
            ("zero-image ((pending, current), backing2)", FAILED),
            ("zero-image ((complete, current), backing3)", FAILED),
            ("offer-image (pending, current)", display(Some((KEY, PARTS[2], DESTINATIONS[2], PAGE)))),
            ("offer-image (tail, current)", display(Some((LAST, PARTS[3], DESTINATIONS[3], BLANK)))),
            ("held-back proposal", "None"),
            ("loaded proposal", display(PROPOSAL)),
        ], """
read-image is policy elf-loads private-image-read
read-pair : Function is { request } (request files, request ticket)
zero-image is policy elf-loads private-image-zero
stale is current with (successor is Some (31, 9))
rejected is zero-image ((initial, current), backing0)
pending is zero-image ((after1, current), backing2)
filled is confirm-image ((pending, current), ((31, 8, 21, 0), observed2))
tail is zero-image ((filled, current), backing3)
held-back is check-image ((tail, current), report)
complete is confirm-image ((tail, current), ((31, 8, 21, 1), observed3))
loaded is check-image ((complete, current), report)
""")

    def test_slots(self):
        # TK-DEC-647. Two reads and a zero tail share the first slot.
        # Only the last zero fill starts a different page.
        self.compare_rows([
            ("slot-image (initial, current)", "None"),
            *((f"slot-image (change{i}, current)", display(Some((31, 8, 21, slot))))
              for i, slot in enumerate((0, 0, 0, 1))),
            ("slot-image (change3, expired)", "None"),
            ("slot-image (after3, current)", "None"),
            *((f"confirm-image ((change{i}, current), ({display(slot)}, observed{i}))", FAILED)
              for i, slot in [
                  (0, (31, 8, 21, 1)), (1, (31, 8, 22, 0)), (2, (31, 8, 21, 1)),
                  (3, (31, 8, 21, 0)), (3, (31, 8, 24, 1)), (3, (30, 8, 21, 1)),
                  (3, (31, 7, 21, 1)),
              ]),
            ("ready proposal", display(PROPOSAL)),
        ], "\nexpired is current with (successor is Some (31, 9))\n")

    def test_slot_words(self):
        self.compare_words(False)

    def test_transfer(self):
        self.compare_words(True)

    def compare_words(self, rights):
        # TK-DEC-649. Bytes 64..67 share a word with the second read.
        cases = []
        for i, (prior, after) in enumerate(((BLANK, PREFIX), (PREFIX, PAGE),
                                             (PAGE, PAGE), (BLANK, BLANK))):
            slot, page, base = (0, 21, 256) if i < 3 else (1, 24, 384)
            facts = (31, 8, 21, slot, page, base, 127, 21 + i)
            words = [(j, int.from_bytes(prior[j:j + 8], "little"),
                      int.from_bytes(after[j:j + 8], "little")) for j in range(0, 128, 8)]
            header = (facts, (True, False, True)) if rights else facts
            cases.append((f"slot-words (change{i}, current)", display((Some(header), words))))
        action = "private-image-transfer" if rights else "private-image-words"
        self.compare_rows(cases + [
            ("slot-words (initial, current)", "(None, Empty)"),
            ("slot-words (change1, expired)", "(None, Empty)"),
            ("slot-words (change3, live)", "(None, Empty)"),
            ("slot-words (after3, current)", "(None, Empty)"),
            ("ready proposal", display(PROPOSAL)),
        ], f"""
slot-words is policy elf-loads {action}
expired is current with (successor is Some (31, 9))
""")

    def test_transfer_flags(self):
        # TK-DEC-662. The entry stays in the second segment. All
        # first transfers have exactly the same base, ticket and data.
        setup = [
            "transfer is policy elf-loads private-image-transfer",
            "window is domain with (ceiling is 1024, low is 768, high is 896)",
        ]
        words = [(j, 0, int.from_bytes(PREFIX[j:j + 8], "little")) for j in range(0, 128, 8)]
        header = (31, 8, 21, 0, 21, 256, 127, 21)
        cases = []
        for i, flags in enumerate([*range(8), 0x80000002, 0xfffffffd, -1, 2**32]):
            rows = [(0, flags, 4, 4, 200, 252, 128), (1, 5, 256, 256, 1, 1, 128)]
            main = source_rows((*TARGET, 3, 256, 64, 2), rows)
            setup.extend([
                f"plan{i} is joint (solo with (main is {main}), window)",
                f"state{i} is begin-image ((plan{i}, copied), (current, 21, 40, 64, 3))",
                f"pending{i} is stage-image ((state{i}, current), (answer0, backing0))",
            ])
            expected = (None, [])
            if 0 <= flags < 2**32 and flags & 3 != 3:
                rights = tuple(bool(flags & mask) for mask in (4, 2, 1))
                expected = (Some((header, rights)), words)
            cases.append((f"transfer (pending{i}, current)", display(expected)))
        self.compare_rows(cases, "\n" + "\n".join(setup))

    def backing_records(self):
        setup = [
            "backing is policy elf-loads private-image-backing",
            "prepare is policy elf-loads private-image-prepare",
            "step is policy elf-loads private-image-step",
            "stale is current with (successor is Some (31, 9))",
        ]
        for i, data in enumerate(("prefix", "page", "page", "blank")):
            slot, page, base = (0, 21, 256) if i < 3 else (1, 24, 384)
            header = struct.pack("<8Q", 31, 8, 21, slot, page, base, 21 + i, 256)
            head = self.bind_bytes(f"prior{i}", header, setup)
            setup.append(f"record{i} is {head} concat sample{data}")
        return setup

    def test_backing_requests(self):
        # TK-DEC-665. The second read and the first zero fill keep
        # the same page. Only the prior receipt's ticket advances.
        cases = []
        for i, state in enumerate(("initial", "after0", "after1", "after2")):
            key = KEY if i < 3 else LAST
            previous = (0, 21, 22, 0)[i]
            cases.extend([
                (f"backing ({state}, current)", display(Some((key, 128, previous)))),
                (f"backing ({state}, stale)", "None"),
                (f"backing ({state}, live)", "None"),
                (f"backing (change{i}, current)", "None"),
            ])
        self.compare_rows(cases + [
            ("backing (after3, current)", "None"),
            ("backing (initial, lost)", "None"),
            ("backing (failed, current)", "None"),
        ], """
backing is policy elf-loads private-image-backing
stale is current with (successor is Some (31, 9))
missing : Optional (Int, Int) is None
lost is current with (successor is missing)
failed is stage-image ((initial, current), (answer1, backing0))
""")

    def test_backing_records(self):
        setup = self.backing_records()
        cases = []
        for i, state in enumerate(("initial", "after0", "after1", "after2")):
            key = "first-key" if i < 3 else "last-key"
            data = ("sampleblank", "record0", "record1", "sampleblank")[i]
            setup.append(f"pending{i} is prepare (({state}, current), (answer{i}, {key}, {data}))")
            cases.append((f"step (pending{i}, current)", "ObserveImagePage"))
        # Keep every byte of the payload fixed when changing a header field.
        for label, field, value in [("reservation", 2, 20), ("slot", 3, 1),
                                    ("ticket", 6, 21), ("progress", 7, 255)]:
            fields = [31, 8, 21, 0, 21, 256, 22, 256]
            fields[field] = value
            head = self.bind_bytes(label, struct.pack("<8Q", *fields), setup)
            setup.append(f"{label} is {head} concat samplepage")
        for state, owner, answer, key, data in [
                ("initial", "current", 0, "last-key", "sampleblank"),
                ("initial", "current", 0, "first-key", "samplepage"),
                ("initial", "current", 0, "first-key", "record0"),
                ("after0", "current", 1, "first-key", "sampleprefix"),
                ("after0", "stale", 1, "first-key", "record0"),
                ("after0", "current", 0, "first-key", "record0"),
                ("after1", "current", 1, "first-key", "record1"),
                ("after1", "current", 2, "last-key", "record1"),
                ("after2", "current", 3, "last-key", "record2"),
                ("pending0", "current", 1, "first-key", "record0"),
                ("after3", "current", 3, "last-key", "sampleblank"),
                *(("after1", "current", 2, "first-key", value) for value in
                  ("reservation", "slot", "ticket", "progress", "record0", "record2",
                   "samplepage", "(sampleprior1 concat sampleprefix)")),
        ]:
            cases.append((f"prepare (({state}, {owner}), (answer{answer}, {key}, {data}))", FAILED))
        self.compare_rows(cases, "\n" + "\n".join(setup) + "\n")

    def test_write_sequence(self):
        # TK-DEC-666. Neither piece nor destination comes back from storage.
        setup = self.backing_records() + [
            "begin-write is policy elf-loads image-write-begin",
            "transfer is policy elf-loads image-write-transfer",
            "finish-write is policy elf-loads image-write-finish",
        ]
        prior = "initial"
        for i, data in enumerate(("sampleblank", "record0", "record1", "sampleblank")):
            key = "first-key" if i < 3 else "last-key"
            setup.extend([
                f"write{i} is begin-write (({prior}, current), (answer{i}, {key}, {data}))",
                f"done{i} is finish-write (write{i}, (current, record{i}))",
            ])
            prior = f"done{i}"
        setup.extend([
            "loaded is check-image ((done3, current), report)",
            "wrong is begin-write ((done0, current), (answer1, first-key, sampleprefix))",
            "late is begin-write ((done3, current), (answer3, last-key, sampleblank))",
            "changed is sampleprior1 concat sampleprefix",
        ])
        header = ((31, 8, 21, 0, 21, 256, 127, 23), (True, False, True))
        words = [(j, int.from_bytes(PAGE[j:j + 8], "little")) for j in range(0, 128, 8)]
        self.compare_rows([
            ("step (done0, current)", "ReadImageFile"),
            ("step (done1, current)", "FillImageZeros"),
            ("step (done2, current)", "FillImageZeros"),
            ("step (done3, current)", "ObserveImageStorage"),
            ("loaded proposal", display(PROPOSAL)),
            ("transfer (write2, current)", display((Some(header), [(j, w, w) for j, w in words]))),
            ("transfer (write1, stale)", "(None, Empty)"),
            ("transfer (wrong, current)", "(None, Empty)"),
            ("transfer (late, current)", "(None, Empty)"),
            *((f"finish-write ({write}, ({owner}, {record}))", FAILED)
              for write, owner, record in [
                  ("write0", "stale", "record0"), ("write1", "live", "record1"),
                  ("write1", "current", "changed"), ("write1", "current", "record2"),
                  ("write2", "current", "record1"), ("write3", "current", "sampleblank"),
                  ("wrong", "current", "record1"), ("late", "current", "record3"),
              ]),
        ], "\n" + "\n".join(setup) + "\n")

    def test_storage_receipts(self):
        # TK-DEC-650. The zero tail leaves the bytes unchanged. Only
        # the ticket distinguishes the two complete observations.
        setup = ["stored is policy elf-loads private-image-stored",
                 "step is policy elf-loads private-image-step",
                 "stale is current with (successor is Some (31, 9))"]
        for i, data in enumerate(("prefix", "page", "page", "blank")):
            slot, page, base = (0, 21, 256) if i < 3 else (1, 24, 384)
            header = struct.pack("<8Q", 31, 8, 21, slot, page, base, 21 + i, 256)
            head = self.bind_bytes(f"head{i}", header, setup)
            setup.extend([f"record{i} is {head} concat sample{data}",
                          f"part{i} is {display(PARTS[i])}",
                          f"dest{i} is {display(DESTINATIONS[i])}"])
        cases = [
            (f"step (stored ((change{i}, current), (part{i}, dest{i}, record{i})), current)", step)
            for i, step in enumerate(("ReadImageFile", "FillImageZeros", "FillImageZeros",
                                      "ObserveImageStorage"))
        ]
        for name, pos, value in [
                ("owner", 8, 9), ("reservation", 16, 20), ("slot", 24, 2),
                ("address", 40, 0), ("crossed", 32, 23), ("partial", 57, 0),
                ("past", 56, 8), ("large", 7, 256), ("padding", 64, 1),
                ("negative", 65, "(0 - 1)")]:
            setup.append(f"{name} is ((record3 select-index (0 .. {pos})) append {value})"
                         f" concat (record3 select-index ({pos + 1} .. 192))")
            cases.append((f"stored ((change3, current), (part3, dest3, {name}))", FAILED))
        self.compare_rows(cases + [
            ("stored ((change2, current), (part2, dest2, record1))", FAILED),
            ("stored ((change1, current), (part1, dest1, record2))", FAILED),
            ("stored ((change2, current), (part1, dest2, record1))", FAILED),
            ("stored ((change2, current), (part2, dest1, record2))", FAILED),
            ("stored ((change3, stale), (part3, dest3, record3))", FAILED),
            ("stored ((change3, current), (part3, dest3, record3 append 0))", FAILED),
            ("stored ((change3, current), (part3, dest3, record3 select-index (0 .. 191)))", FAILED),
            ("invalid facts", "None"), ("invalid bytes", "Empty"),
            ("bad-header facts", "None"), ("bad-header bytes", "Empty"),
            ("bad-data facts", "None"), ("bad-data bytes", "Empty"),
            ("approved proposal", display(PROPOSAL)),
            ("missing proposal", "None"), ("dirty proposal", "None"),
            ("old proposal", "None"),
            *((f"read-pages (128, raw {items})", "Empty") for items in (
                "append record3 append record2", "append record2 append record2",
                "append record2 append reservation", "append record2 append partial append record3")),
        ], "\n" + "\n".join(setup) + """
observe is policy elf-loads observe-slot
invalid is observe (128, partial)
bad-header is observe (128, large)
bad-data is observe (128, negative)
raw : List List Int is Empty
read-pages is policy elf-loads private-slot-pages
front-only is raw append record2
all-pages is read-pages (128, front-only append record3)
approved is check-image ((after3, current), report with (pages is all-pages))
missing is check-image ((after3, current), report with (pages is read-pages (128, front-only)))
dirty is check-image ((after3, current), report with (pages is read-pages (128, front-only append padding)))
old is check-image ((after3, current), report with (pages is read-pages (128, raw append record1 append record3)))
""")

    def test_word_bounds(self):
        # A value outside one byte or one unsigned fact must refuse the
        # entire offer, even when truncating it would give a valid input.
        maximum = 2**64 - 1
        good = (31, 8, 21, 0)
        key = (31, 8, 21, 256)
        rejected = [
            ((0, 8, 21, 0), (0, 8, 21, 256), 8, "eight"),
            ((31, maximum + 1, 21, 0), (31, maximum + 1, 21, 256), 8, "eight"),
            ((31, 8, 21, -1), key, 8, "eight"),
            ((31, 8, 21, 2), (31, 8, 22, 256), 8, "eight"),
            (good, (30, 8, 21, 256), 8, "eight"),
            (good, (31, 8, 21, 257), 8, "eight"),
            (good, (31, 8, 21, maximum - 7), 8, "eight"),
            (good, key, 4, "four"), (good, key, 16, "eight"),
            (good, (31, 8, 21, 0), 24, "many"),
            (good, key, 8, "high"), (good, key, 8, "negative"),
        ]
        self.compare_rows([
            *((f"fresh (({display(slot)}, {display(page)}), ({width}, {data}))", "(None, Empty)")
              for slot, page, width, data in rejected),
            ("fresh (((31, 8, 21, 0), (31, 8, 21, 256)), (8, eight))",
             display((Some((31, 8, 21, 0, 21, 256, 7, 21)), [(0, 0, maximum)]))),
        ], """
fresh is policy elf-loads fresh-slot-words
four is sampleblank select-index (0 .. 4)
many is sampleblank select-index (0 .. 24)
seven is sampleblank select-index (0 .. 7)
high is seven append 256
negative is seven append (0 - 1)
one-byte : List Int is Empty
pair is one-byte append 255 append 255
eight is (pair concat pair) concat (pair concat pair)
""")

    def test_receipt_limits(self):
        # A minimal page at the top of the unsigned range exercises
        # header decoding independently of the ELF example.
        maximum = 2**64 - 1
        base = maximum - 15
        first = maximum - 2
        header = (maximum, 1, first, 0, first, base, maximum, 16)
        payload = bytes(range(248, 256))
        setup = ["observe is policy elf-loads observe-slot"]
        cases = []
        for i, (position, value) in enumerate([
                (7, 16), (7, 8), (7, 24), (5, base + 8), (5, base + 1),
                (2, 0), (3, 1), (6, first - 1), (0, 0)]):
            fields = list(header)
            fields[position] = value
            data = self.bind_bytes(f"limit{i}", struct.pack("<8Q", *fields) + payload, setup)
            setup.append(f"result{i} is observe (8, {data})")
            facts = Some((*header[:6], 7, maximum)) if i == 0 else None
            cases.extend([(f"result{i} facts", display(facts)),
                          (f"result{i} bytes", display(payload if i == 0 else []))])
        self.compare_text("\n".join(setup) + "\n(" + ", ".join(q for q, _ in cases) + ")\n",
                          POLICY, [LOADS], "(" + ", ".join(v for _, v in cases) + ")", check_file=True)

    def test_supply(self):
        # TK-DEC-635. Four pieces occupy only two pages. A zero fill
        # advances the ticket even when the last page remains blank.
        self.compare_rows([
            ("delivered supply", display(Some((31, 8, 128, 25, 31, 5)))),
            ("delivered storage", display(Some((31, 8, 21, 2)))),
            *((f"{state} storage", "None")
              for state in ("pending", "staging", "stale", "wrong", "changed")),
            ("delivered files", display([TARGET])),
            ("delivered rows", display([ROW])),
            *((f"{state} {field}", "Empty")
              for state in ("pending", "staging", "stale", "wrong", "changed")
              for field in ("files", "rows")),
            ("result proposal", display(PROPOSAL)),
            ("result low", "512"),
            ("result high", "640"),
            ("result filename", display(b"/bin/demo\0")),
            ("pending supply", "None"),
            ("staging supply", "None"),
            ("stale supply", "None"),
            ("wrong supply", "None"),
            ("changed supply", "None"),
            ("denied proposal", "None"),
            ("denied filename", "Empty"),
        ], """
deliver is policy elf-loads private-image-delivery
delivered is deliver ((after3, current), report)
result is delivered loaded
pending is deliver ((after2, current), report)
staging is deliver ((change3, current), report)
stale is deliver ((after3, current with (successor is Some (31, 9))), report)
wrong is deliver ((after3, current), report with (receipt is Some (last-key, 23, 512, 640)))
dirty is (samplepage select-index (1 .. 128)) prepend 1
altered is empty-slots append (first-key, 23, dirty) append tail-page
changed is deliver ((after3, current), report with (pages is altered))
denied is changed loaded
""", stop=31, slots=7)

    def test_inventory_request(self):
        # TK-DEC-668. Three pieces fit one page. Four occupy two.
        # Both plans have spare slots and the same first ticket.
        single = source_rows((*TARGET, 3, 12, 64, 1), [(0, 5, 4, 4, 122, 124, 128)])
        self.compare_rows([
            ("ask (after3, current)", display(Some(((31, 8, 21, 2), 128)))),
            ("ask (single-page, current)", display(Some(((31, 8, 21, 1), 128)))),
            ("ask (single-page, stale)", "None"),
            ("ask (after3, stale)", "None"),
            ("ask (after3, live)", "None"),
            *((f"ask ({state}, current)", "None") for state in
              ("initial", "after0", "after1", "after2", "change3", "refused", "last-change")),
        ], f"""
ask is policy elf-loads private-image-inventory
stale is current with (successor is Some (31, 9))
refused is stage-image ((initial, current), (answer1, backing0))
plan is joint (solo with (main is {single}), domain)
start is begin-image ((plan, copied), (current, 21, 31, 64, 7))
front-change is stage-image ((start, current), (answer0, backing0))
first-page is confirm-image ((front-change, current), ((31, 8, 21, 0), observed0))
middle-change is stage-image ((first-page, current), (answer1, backing1))
middle-page is confirm-image ((middle-change, current), ((31, 8, 21, 0), observed1))
last-change is stage-image ((middle-page, current), (answer2, backing2))
single-page is confirm-image ((last-change, current), ((31, 8, 21, 0), observed2))
""", stop=31, slots=7)

    def test_receive_inventory(self):
        setup = self.backing_records() + [
            "receive is policy elf-loads private-image-receive",
            "empty-records : List List Int is Empty",
            "first-only is empty-records append record2",
            "observations is first-only append record3",
            "held is (receipt is report receipt, rows is rows, records is observations)",
            "finished is receive ((after3, current), held)",
            "result is finished loaded",
            "dirty is (samplepage select-index (1 .. 128)) prepend 1",
            "altered is empty-records append (sampleprior2 concat dirty) append record3",
            "changed is receive ((after3, current), held with (records is altered))",
            "missing is changed loaded",
        ]
        variants = [
            "first-only", "observations append record3", "empty-records append record3 append record2",
            "first-only append record2", "empty-records append record1 append record3",
            "first-only append sampleblank", "first-only append (record3 append 0)",
        ]
        for i, records in enumerate(variants):
            setup.append(f"bad{i} is receive ((after3, current), held with (records is {records}))")
        self.compare_rows([
            ("finished storage", display(Some((31, 8, 21, 2)))),
            ("finished supply", display(Some((31, 8, 128, 25, 31, 5)))),
            ("finished rows", display([ROW])),
            ("finished files", display([TARGET])),
            ("result proposal", display(PROPOSAL)),
            ("result filename", display(b"/bin/demo\0")),
            ("changed storage", "None"),
            ("changed supply", "None"),
            ("changed rows", "Empty"),
            ("changed files", "Empty"),
            ("missing proposal", "None"),
            ("missing filename", "Empty"),
            *((f"bad{i} storage", "None") for i in range(len(variants))),
            ("pending storage", "None"),
            ("stopped storage", "None"),
            ("wrong storage", "None"),
            ("no-layout storage", "None"),
        ], "\n" + "\n".join(setup) + """
pending is receive ((after2, current), held)
stopped is receive ((after3, stale), held)
wrong is receive ((after3, current), held with (receipt is Some (last-key, 23, 512, 640)))
no-layout is receive ((after3, current), held with (rows is empty-set))
""", stop=31, slots=7)

    def test_inventory(self):
        self.compare_rows([
            ("spent supply", display(Some((31, 8, 128, 25, 25, 0)))),
            ("spent storage", display(Some((31, 8, 21, 2)))),
            ("spans main", display(Some((8, 41, 32768, 128, 64, [(4, 122)])))),
            ("busy main", "None"),
            ("advanced main", "None"),
            ("request0 read", display(Some((21, 8, 41, 4, 64)))),
            ("request1 read", display(Some((22, 8, 41, 68, 58)))),
            ("request2 read", "None"),
            ("request3 read", "None"),
            ("offer-image (change2, current)", display(Some((KEY, PARTS[2], DESTINATIONS[2], PAGE)))),
            ("offer-image (change3, current)", display(Some((LAST, PARTS[3], DESTINATIONS[3], BLANK)))),
            ("ready proposal", display(PROPOSAL)),
            ("ready low", "512"),
            ("ready high", "640"),
            ("ready filename", display(b"/bin/demo\0")),
            ("pending proposal", "None"),
            ("writing proposal", "None"),
            ("blocked read", "None"),
            ("begin-image ((reserved, copied), (current, 21, 25, 64, 1))", FAILED),
            ("begin-image ((reserved, copied), (current, 21, 24, 64, 2))", FAILED),
            ("begin-image ((reserved, copied), (live, 21, 25, 64, 2))", FAILED),
        ], """
pending is check-image ((after2, current), report)
spent is policy elf-loads private-image-delivery ((after3, current), report)
writing is check-image ((change3, current), report)
spans is image-spans (initial, current)
busy is image-spans (change0, current)
advanced is image-spans (after0, current)
blocked is next-image (change0, current)
""")

    def test_snapshot(self):
        # Even with an unchanged final receipt and segment row, every
        # earlier ticket, key and byte must be checked again.
        setup = ["""
dirty is (samplepage select-index (1 .. 128)) prepend 1
changed is ((samplepage select-index (0 .. 64)) append 1) concat (samplepage select-index (65 .. 128))
short is sampleblank select-index (0 .. 127)
"""]
        cases = []
        bad = [
            "empty-slots", "empty-slots append tail-page", "snapshots append tail-page",
            "empty-slots append tail-page append front", "empty-slots append front append front",
            "empty-slots append (first-key, 22, samplepage) append tail-page",
            "empty-slots append ((31, 8, 22, 256), 23, samplepage) append tail-page",
            "empty-slots append (first-key, 23, dirty) append tail-page",
            "empty-slots append (first-key, 23, changed) append tail-page",
            "empty-slots append (first-key, 23, sampleprefix) append tail-page",
            "empty-slots append front append (last-key, 24, short)",
            "empty-slots append front append (last-key, 24, short append 1)",
        ]
        for i, slots in enumerate(bad):
            setup.append(f"bad{i} is check-image ((after3, current), report with (pages is {slots}))")
            cases.append((f"bad{i} proposal", "None"))
        self.compare_rows(cases + [
            ("bad7 low", "0"), ("bad7 high", "0"), ("bad7 arguments", "Empty"),
            ("bad7 environment", "Empty"), ("bad7 filename", "Empty"),
            ("ready proposal", display(PROPOSAL)),
        ], "\n".join(setup))

    def test_ownership(self):
        self.compare_rows([
            ("stage-image ((initial, current), (answer0, backing1))", FAILED),
            ("stage-image ((change0, current), (answer0, backing0))", FAILED),
            ("confirm-image ((initial, current), ((31, 8, 21, 0), observed0))", FAILED),
            ("confirm-image ((change1, current), ((31, 8, 21, 0), observed0))", FAILED),
            ("confirm-image ((change3, stale), ((31, 8, 21, 1), observed3))", FAILED),
            ("offer-image (change3, stale)", "None"),
            ("denied proposal", "None"),
            ("expired proposal", "None"),
            ("lost proposal", "None"),
            ("short-stack proposal", "None"),
            ("missing-row proposal", "None"),
            ("ready proposal", display(PROPOSAL)),
        ], """
stale is current with (successor is Some (31, 9))
rejected is confirm-image ((change3, current), ((31, 8, 21, 1), observed2))
denied is check-image ((rejected, current), report)
expired is check-image ((after3, stale), report)
lost is check-image ((after3, live), report)
short-stack is check-image ((after3, current), report with (receipt is Some (last-key, 24, 513, 640)))
missing-row is check-image ((after3, current), report with (rows is empty-set))
""")


if __name__ == "__main__":
    unittest.main()
