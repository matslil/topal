"""TK-LINUX-ELF-PRIVATE-IMAGE-001. Recheck all logical pages at handoff."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import POLICY
from test_elf_loads import LOADS
from test_elf_pages import BLANK, DESTINATIONS, KEY, LAST, PAGE, PARTS, PREFIX, PROPOSAL, ROW, direct_pages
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
        # TK-DEC-649. Bytes 64..67 share a word with the second read.
        cases = []
        for i, (prior, after) in enumerate(((BLANK, PREFIX), (PREFIX, PAGE),
                                             (PAGE, PAGE), (BLANK, BLANK))):
            slot, page, base = (0, 21, 256) if i < 3 else (1, 24, 384)
            facts = (31, 8, 21, slot, page, base, 127, 21 + i)
            words = [(j, int.from_bytes(prior[j:j + 8], "little"),
                      int.from_bytes(after[j:j + 8], "little")) for j in range(0, 128, 8)]
            cases.append((f"slot-words (change{i}, current)", display((Some(facts), words))))
        self.compare_rows(cases + [
            ("slot-words (initial, current)", "(None, Empty)"),
            ("slot-words (change1, expired)", "(None, Empty)"),
            ("slot-words (change3, live)", "(None, Empty)"),
            ("slot-words (after3, current)", "(None, Empty)"),
            ("ready proposal", display(PROPOSAL)),
        ], """
slot-words is policy elf-loads private-image-words
expired is current with (successor is Some (31, 9))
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
