"""TK-X64-EXEC-STACK-001. Independent observations of fixed stack lists."""

import struct
import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_exec_image import LIBRARIES, PLANS, PROGRAM
from test_exec_loaded import KEY
from test_stack_pages import ZERO_PAGE, expected_pages


OPERATIONS = """
make-plan is startup exec plan-loaded-stack
plan-entry is startup exec stack-entry
begin-stack is startup exec stack-begin
ask-stack is startup exec stack-next
write-stack is startup exec stack-stage
show-stack is startup exec stack-offer
slot-stack is startup exec stack-slot
accept-stack is startup exec stack-confirm
approve-stack is startup exec stack-approval
expected-access is startup exec stack-access
"""
START = f"""
copied is startup exec request-load program
loaded is (proposal is proposal, low is 56848, high is 65536, arguments is copied arguments, environment is copied environment, filename is copied filename)
machine-report is (owner is (31, 8), adjustment is 8191, machine is cpu, task is ids, entropy is random)
supply is Some (31, 8, 4096, 71, 74, 3)
empty-layout : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
header-row is (8, 41, 0, 0, 232, 300, 12288, 4096, 4)
text-row is (8, 41, 2, 4097, 2, 4096, 20481, 4096, 5)
loader-row is (5, 42, 0, 0, 64, 120, 28672, 4096, 5)
image-rows is empty-layout append header-row append text-row append loader-row
storage is Some (31, 8, 63, 4)
delivery is (loaded is loaded, supply is supply, files is files, rows is image-rows, storage is storage)
chosen is make-plan ((program, delivery), machine-report)
initial is begin-stack chosen
granted is {display(KEY)}
lost : Optional (Int, Int, Int, Int) is None
unknown : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
"""
KEYS = [(31, 8, 71, 53248), (31, 8, 72, 57344), (31, 8, 73, 61440)]
FAILED = "NoStackLoad"
NO_CHANGE = "NoStackChange"


def with_supply(grant):
    return f"make-plan ((program, delivery with (supply is {grant})), machine-report)"


def bind_observation(case, label, page, bindings):
    """Keep long runs of outer zeros out of the generated caller literals."""
    assert len(page) == 4096
    if not any(page):
        return "pad4096"
    first = 4096 - len(page.lstrip(b"\0"))
    end = len(page.rstrip(b"\0"))
    data = case.bind_bytes(label, page[first:end], bindings)
    return (f"((pad4096 select-index (0 .. {first})) concat {data})"
            f" concat (pad4096 select-index ({end} .. 4096))")


class StackLoad(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        bindings = [PROGRAM, ZERO_PAGE, OPERATIONS, START]
        first, stop, memory = expected_pages(0, 8192)
        self.assertEqual((first, stop), (53248, 65536))
        prior = "initial"
        for i, key in enumerate(KEYS):
            page = bytes(memory[i * 4096:(i + 1) * 4096])
            data = bind_observation(self, f"page{i}", page, bindings)
            bindings.extend([
                f"key{i} is {display(key)}",
                f"slot{i} is (31, 8, 63, {4 + i})",
                f"observed{i} is {data}",
                f"change{i} is write-stack (({prior}, chosen), (key{i}, pad4096))",
                f"after{i} is accept-stack ((change{i}, chosen), (slot{i}, key{i}, observed{i}))",
            ])
            prior = f"after{i}"
        # TK-DEC-634. The independent Python layout supplies every
        # page a second time at handoff, including the alignment gap.
        bindings.append("""
no-pages : List ((Int, Int, Int, Int), List Int) is Empty
bottom is (key0, observed0)
middle is (key1, observed1)
top is (key2, observed2)
stack-pages is no-pages append bottom append middle append top
no-access : List (Int, Int, Boolean, Boolean, Boolean) is Empty
header-access is (12288, 16384, true, false, false)
text-access is (20480, 28672, true, false, true)
loader-access is (28672, 32768, true, false, true)
stack-access is (53248, 65536, true, true, false)
file-access is no-access append header-access append text-access append loader-access
observed-access is file-access append stack-access
no-runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
header-run is no-runs append (31, 8, 63, 0, 12288, 16384, true, false, false)
text-runs is header-run append (31, 8, 63, 1, 20480, 24576, true, false, true) append (31, 8, 63, 2, 24576, 28672, true, false, true)
file-runs is text-runs append (31, 8, 63, 3, 28672, 32768, true, false, true)
first-stack is file-runs append (31, 8, 63, 4, 53248, 61440, true, true, false)
all-runs is first-stack append (31, 8, 63, 6, 61440, 65536, true, true, false)
report is (last is Some key2, pages is stack-pages, access is observed-access, runs is all-runs)
approved is approve-stack ((after2, chosen), (report, granted))
""")
        body = "\n".join(bindings) + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        results = [v if isinstance(v, str) else display(v) for v in expected]
        self.compare_text(body, LIBRARIES, PLANS, "(" + ", ".join(results) + ")", check_file=True)

    def test_delivery(self):
        self.compare_rows([
            ("ask-stack (initial, chosen)", Some(KEYS[0])),
            ("ask-stack (after0, chosen)", Some(KEYS[1])),
            ("ask-stack (after1, chosen)", Some(KEYS[2])),
            ("ask-stack (after2, chosen)", None),
            ("matches? (show-stack (change0, (chosen, key0)), observed0)", True),
            ("matches? (show-stack (change1, (chosen, key1)), pad4096)", True),
            ("matches? (show-stack (change2, (chosen, key2)), observed2)", True),
            ("matches? (show-stack (change0, (chosen, key0)), observed2)", False),
            ("approved", KEY),
        ], """
matches? is fn (page : Optional List Int, expected : List Int) -> Boolean
  page
    None then false
    Some bytes then bytes = expected
""")

    def test_receipt(self):
        self.compare_rows([
            ("accept-stack ((change0, chosen), (slot0, key1, observed0))", FAILED),
            ("accept-stack ((change1, chosen), (slot1, key1, dirty))", FAILED),
            ("accept-stack ((change1, chosen), (slot1, key1, short))", FAILED),
            ("accept-stack ((change1, chosen), (slot1, key1, pad4096 append 0))", FAILED),
            ("accept-stack ((change2, chosen), (slot2, key2, observed0))", FAILED),
            ("accept-stack ((change2, chosen), (slot2, key2, pad4096))", FAILED),
            ("accept-stack ((bad, chosen), (slot1, key1, observed1))", FAILED),
            ("slot-stack (bad, chosen)", None),
            ("show-stack (bad, (chosen, key1))", None),
            ("approved", KEY),
        ], """
short is pad4096 select-index (0 .. 4095)
dirty is short append 1
bad is write-stack ((after0, chosen), (key1, dirty))
""")

    def test_keys(self):
        grants = [display(Some((31, 8, 4096, *grant))) for grant in
                  [(71, 73, 3), (71, 74, 2), (71, 80, 0), (71, 80, -1), (0, 4, 4)]]
        large = with_supply("Some (31, 8, 4096, 71, 80, 18446744073709551616)")
        self.compare_rows([
            *((f"begin-stack ({with_supply(grant)})", FAILED) for grant in grants),
            ("begin-stack failed", FAILED),
            ("plan-entry failed", "NoEntryProposal"),
            ("ask-stack (begin-stack large, large)", Some(KEYS[0])),
            ("write-stack ((after0, chosen), (key0, pad4096))", NO_CHANGE),
            ("write-stack ((after0, chosen), (key2, pad4096))", NO_CHANGE),
            ("write-stack ((after0, chosen), ((31, 8, 72, 61440), pad4096))", NO_CHANGE),
            ("write-stack ((after0, chosen), ((31, 9, 72, 57344), pad4096))", NO_CHANGE),
            ("write-stack ((after2, chosen), (key2, pad4096))", NO_CHANGE),
            ("show-stack (change0, (chosen, key1))", None),
            ("approved", KEY),
        ], f"""
large is {large}
failed is make-plan ((program, delivery with (loaded is loaded with (low is 56849))), machine-report)
""")

    def test_current(self):
        # Both entries have the same descriptor key and different layouts.
        self.compare_rows([
            ("key-of (plan-entry other)", KEY),
            ("key-of (plan-entry chosen)", KEY),
            ("ask-stack (after0, other)", None),
            ("write-stack ((after0, other), (key1, pad4096))", NO_CHANGE),
            ("show-stack (change1, (other, key1))", None),
            ("accept-stack ((change1, other), (slot1, key1, observed1))", FAILED),
            ("approve-stack ((after2, other), (report, granted))", None),
            ("approve-stack ((after1, chosen), (report, granted))", None),
            ("approve-stack ((after2, chosen), (report with (last is Some key1), granted))", None),
            ("approve-stack ((after2, chosen), (report with (last is lost), granted))", None),
            ("approve-stack ((after2, chosen), (report, unknown))", None),
            ("approved", KEY),
        ], """
key-of is startup exec entry-key
other is make-plan ((program, delivery), machine-report with (adjustment is 0))
""")

    def test_supply(self):
        # TK-DEC-636. Even a larger interval cannot replace the original
        # one after the file owner delivered a different reservation.
        changed = [
            "absent-supply", "Some (32, 8, 4096, 71, 74, 3)",
            "Some (31, 9, 4096, 71, 74, 3)", "Some (31, 8, 16384, 71, 74, 3)",
            "Some (31, 8, 4096, 70, 74, 3)", "Some (31, 8, 4096, 71, 75, 3)",
            "Some (31, 8, 4096, 71, 74, 4)",
        ]
        self.compare_rows([
            *((f"begin-stack ({with_supply(grant)})", FAILED) for grant in changed[:4]),
            (f"begin-stack ({with_supply('Some (31, 8, 4096, 71, 71, 3)')})", FAILED),
            *((f"approve-stack ((after2, {with_supply(grant)}), (report, granted))", None)
              for grant in changed),
            ("approved", KEY),
        ], "\nabsent-supply : Optional (Int, Int, Int, Int, Int, Int) is None\n")

    def test_reservation(self):
        # TK-DEC-638. Each alternate plan starts successfully with the
        # same keys and bytes. None can continue the original stack.
        cases = []
        for plan in ("wider", "extra", "earlier"):
            cases.extend([
                (f"compare ((plan-entry chosen, plan-entry {plan}), granted)", KEY),
                (f"ask-stack (begin-stack {plan}, {plan})", Some(KEYS[0])),
                (f"ask-stack (after0, {plan})", None),
                (f"write-stack ((after0, {plan}), (key1, pad4096))", NO_CHANGE),
                (f"show-stack (change1, ({plan}, key1))", None),
                (f"accept-stack ((change1, {plan}), (slot1, key1, observed1))", FAILED),
                (f"approve-stack ((after2, {plan}), (report, granted))", None),
            ])
        self.compare_rows([*cases, ("approved", KEY)], f"""
compare is startup exec entry-approval
wider is make-plan ((program, delivery with (loaded is loaded with (low is 56847))), machine-report)
extra is {with_supply("Some (31, 8, 4096, 71, 74, 4)")}
earlier is make-plan ((program, delivery with (storage is Some (31, 8, 62, 4))), machine-report)
""")

    def test_storage(self):
        # TK-DEC-645. The supply begins at ticket 71. Four file slots
        # need at least four tickets, independently of the stack grant.
        invalid = ["lost", "Some (30, 8, 63, 4)", "Some (31, 9, 63, 4)",
                   "Some (31, 8, 0, 4)", "Some (31, 8, 63, 0)", "Some (31, 8, 68, 4)"]
        self.compare_rows([
            *((f"begin-stack (make-plan ((program, delivery with (storage is {item})), machine-report))", FAILED)
              for item in invalid),
            ("ask-stack (begin-stack exact, exact)", Some(KEYS[0])),
            ("ask-stack (after0, exact)", None),
            ("expected-access (after2, changed)", []),
            ("approve-stack ((after2, changed), (report, granted))", None),
            ("approved", KEY),
        ], """
exact is make-plan ((program, delivery with (storage is Some (31, 8, 67, 4))), machine-report)
changed is make-plan ((program, delivery with (storage is Some (31, 8, 63, 3))), machine-report)
""")

    def test_layout(self):
        # TK-DEC-642. The entry and capacity alone cannot distinguish
        # these two changes to the layout supplied by the file owner.
        cases = []
        for plan in ("resized", "writable"):
            cases.extend([
                (f"compare ((plan-entry chosen, plan-entry {plan}), granted)", KEY),
                (f"ask-stack (begin-stack {plan}, {plan})", Some(KEYS[0])),
                (f"ask-stack (after0, {plan})", None),
                (f"write-stack ((after0, {plan}), (key1, pad4096))", NO_CHANGE),
                (f"show-stack (change1, ({plan}, key1))", None),
                (f"accept-stack ((change1, {plan}), (slot1, key1, observed1))", FAILED),
                (f"approve-stack ((after2, {plan}), (report, granted))", None),
            ])
        self.compare_rows([*cases,
            ("begin-stack missing", FAILED),
            ("begin-stack no-versions", FAILED),
            ("approve-stack ((after2, extra), (report, granted))", None),
            ("approve-stack ((after2, fewer), (report, granted))", None),
            ("approve-stack ((after2, swapped), (report, granted))", None),
            ("approved", KEY),
        ], """
compare is startup exec entry-approval
larger is main-key append (5, 42, 4097)
data-row is (8, 41, 0, 0, 232, 300, 12288, 4096, 6)
different is empty-layout append data-row append text-row append loader-row
reversed is empty-layout append text-row append header-row append loader-row
partial is empty-layout append header-row append text-row
resized is make-plan ((program, delivery with (files is larger)), machine-report)
writable is make-plan ((program, delivery with (rows is different)), machine-report)
missing is make-plan ((program, delivery with (rows is empty-layout)), machine-report)
no-versions is make-plan ((program, delivery with (files is no-files)), machine-report)
extra is make-plan ((program, delivery with (rows is image-rows append loader-row)), machine-report)
fewer is make-plan ((program, delivery with (rows is partial)), machine-report)
swapped is make-plan ((program, delivery with (rows is reversed)), machine-report)
""")

    def test_access(self):
        # TK-DEC-644. Independently supply the whole logical map with
        # the stack observation. Keep every page, ticket and byte fixed.
        bad = [
            "no-access", "file-access", "observed-access append stack-access",
            "no-access append header-access append loader-access append text-access append stack-access",
            "no-access append writable append text-access append loader-access append stack-access",
            "no-access append header-access append short append loader-access append stack-access",
            "no-access append header-access append text-access append no-execute append stack-access",
            "file-access append (57344, 65536, true, true, false)",
            "file-access append (53248, 65536, true, false, false)",
            "file-access append (53248, 65536, true, true, true)",
        ]
        self.compare_rows([
            ("expected-access (initial, chosen)", []),
            ("expected-access (after1, chosen)", []),
            ("expected-access (after2, other)", []),
            ("approve-stack ((after2, other), (report with (access is no-access), granted))", None),
            ("expected-access (after2, chosen)", [
                (12288, 16384, True, False, False), (20480, 28672, True, False, True),
                (28672, 32768, True, False, True), (53248, 65536, True, True, False),
            ]),
            *((f"approve-stack ((after2, chosen), (report with (access is {item}), granted))", None)
              for item in bad),
            ("approved", KEY),
        ], """
writable is (12288, 16384, true, true, false)
short is (20480, 24576, true, false, true)
no-execute is (28672, 32768, true, false, false)
other is make-plan ((program, delivery with (files is main-key)), machine-report)
""")

    @staticmethod
    def expected_requirements():
        return Some((31, 8, 63, 4, 3, [
            (12288, 16384, True, False, False), (20480, 28672, True, False, True),
            (28672, 32768, True, False, True), (53248, 65536, True, True, False),
        ]))

    def test_requirements(self):
        # Capacity includes spare slots and a lower unused page.
        # The request must describe only the held image.
        expected = self.expected_requirements()
        self.compare_rows([
            ("requirements (initial, chosen)", None),
            ("requirements (after0, chosen)", None),
            ("requirements (after1, chosen)", None),
            ("requirements (after2, chosen)", expected),
            ("requirements (after2, larger)", None),
            ("requirements (after2, earlier)", None),
            ("requirements (after2, wider)", None),
            ("requirements (held, chosen)", None),
            ("requirements (held, spare)", expected),
            ("approved", KEY),
        ], """
requirements is startup exec stack-requirements
more is Some (31, 8, 4096, 71, 80, 9)
room is loaded with (low is 49152)
larger is make-plan ((program, delivery with (supply is more)), machine-report)
earlier is make-plan ((program, delivery with (storage is Some (31, 8, 62, 4))), machine-report)
wider is make-plan ((program, delivery with (loaded is room)), machine-report)
spare is make-plan ((program, delivery with (loaded is room, supply is more)), machine-report)
start-spare is begin-stack spare
bottom-spare is write-stack ((start-spare, spare), (key0, pad4096))
one-spare is accept-stack ((bottom-spare, spare), (slot0, key0, observed0))
middle-spare is write-stack ((one-spare, spare), (key1, pad4096))
two-spare is accept-stack ((middle-spare, spare), (slot1, key1, observed1))
top-spare is write-stack ((two-spare, spare), (key2, pad4096))
held is accept-stack ((top-spare, spare), (slot2, key2, observed2))
""")

    def test_slots(self):
        # TK-DEC-647. Four confirmed file pages consume slots 0..3.
        # The amount of file work and remaining ticket range differ.
        self.compare_rows([
            *((f"slot-stack (change{i}, chosen)", Some((31, 8, 63, 4 + i))) for i in range(3)),
            ("slot-stack (change1, earlier)", None),
            *((f"accept-stack ((change{i}, chosen), ({display(slot)}, key{i}, observed{i}))", FAILED)
              for i, slot in [
                  (0, (31, 8, 63, 3)), (0, (31, 8, 71, 4)), (1, (31, 8, 63, 4)),
                  (1, (31, 8, 63, 6)), (2, (31, 7, 63, 6)), (2, (32, 8, 63, 6)),
              ]),
            ("approved", KEY),
        ], """
earlier is make-plan ((program, delivery with (storage is Some (31, 8, 62, 4))), machine-report)
""")

    def test_slot_words(self):
        self.compare_words(False)

    def test_transfer(self):
        self.compare_words(True)

    def compare_words(self, rights):
        # TK-DEC-649. Include the zero alignment page and both occupied ends.
        _, _, memory = expected_pages(0, 8192)
        cases = []
        for i, (_, _, ticket, base) in enumerate(KEYS):
            facts = (31, 8, 63, 4 + i, ticket, base, 4095, ticket)
            page = memory[4096 * i:4096 * (i + 1)]
            words = [(j, 0, int.from_bytes(page[j:j + 8], "little"))
                     for j in range(0, 4096, 8)]
            header = (facts, (True, True, False)) if rights else facts
            cases.append((f"slot-words (change{i}, (chosen, key{i}))", (Some(header), words)))
        action = "stack-slot-transfer" if rights else "stack-slot-words"
        self.compare_rows(cases + [
            ("slot-words (change0, (chosen, key1))", (None, [])),
            ("slot-words (change1, (earlier, key1))", (None, [])),
            ("slot-words (missing, (chosen, key0))", (None, [])),
            ("approved", KEY),
        ], f"""
slot-words is startup exec {action}
earlier is make-plan ((program, delivery with (storage is Some (31, 8, 62, 4))), machine-report)
missing is write-stack ((initial, chosen), (key1, pad4096))
""")

    def held_records(self):
        setup = []
        for i, (_, _, ticket, base) in enumerate(KEYS):
            header = struct.pack("<8Q", 31, 8, 63, 4 + i, ticket, base, ticket, 8192)
            head = self.bind_bytes(f"head{i}", header, setup)
            setup.append(f"record{i} is {head} concat observed{i}")
        return setup

    def launch_inputs(self):
        # TK-DEC-657. The two owners supply a file inventory apiece.
        # These fixtures stand in for the prior file and frame checks.
        setup = self.held_records()
        for i, base in enumerate((12288, 20480, 24576, 28672)):
            ticket = 63 + 2 * i
            data = struct.pack("<8Q", 31, 8, 63, i, ticket, base, ticket + 1, 8192)
            header = self.bind_bytes(f"file{i}", data, setup)
            setup.append(f"slot-file{i} is {header} concat pad4096")
        return "\n" + "\n".join(setup) + """
launch is startup exec stack-launch
held is (after2, chosen)
records : List List Int is Empty
three is records append slot-file0 append slot-file1 append slot-file2
prefix is three append slot-file3
all-slots is prefix append record0 append record1 append record2
owner is Some (31, 8, 63, 73, 91)
missing-owner : Optional (Int, Int, Int, Int, Int) is None
handoff is (records is all-slots, runs is all-runs, owner is owner)
live is (last is Some key2, access is observed-access, files is prefix, approval is granted)
"""

    def test_construction(self):
        # Four file slots and three occupied stack slots. No walk yet.
        expected = self.expected_requirements()
        self.compare_rows([
            ("prepare (held, (space, prefix, all-slots))", expected),
            ("prepare ((after1, chosen), (space, prefix, all-slots))", None),
            ("prepare ((after2, changed), (space, prefix, all-slots))", None),
            ("prepare (held, ((31, 8, 62, 73, 91), prefix, all-slots))", None),
            ("prepare (held, ((31, 8, 63, 73, 0), prefix, all-slots))", None),
            ("prepare (held, (space, three, all-slots))", None),
            ("prepare (held, (space, wrong, all-slots))", None),
            ("prepare (held, (space, stale, all-slots))", None),
            ("prepare (held, (space, prefix, longer))", None),
            ("prepare (held, (space, prefix, shorter))", None),
            ("prepare (held, (space, prefix, dirty))", None),
            ("prepare (held, (space, prefix, swapped))", None),
        ], self.launch_inputs() + self.changed_inventory() + """
prepare is startup exec construction-requirements
space is (31, 8, 63, 73, 91)
earlier is ((slot-file3 select-index (0 .. 48)) append 69) concat (slot-file3 select-index (49 .. 4160))
stale is three append earlier
rotated is (random select-index (1 .. 16)) append 0
changed is make-plan ((program, delivery), machine-report with (entropy is rotated))
""")

    def test_launch(self):
        # Seven native words precede the 24 auxiliary pairs. The
        # interpreter starts first, while AT_ENTRY names the main file.
        first, _, memory = expected_pages(0, 8192)
        start = 56848 - first + 7 * 8
        vector = bytes(memory[start:start + 24 * 16])
        self.assertIn(struct.pack("<QQ", 9, 20481), vector)
        expected = Some((KEY.value, (31, 8, 63, 73, 91), 28674, 56848, vector))
        self.compare_rows([
            ("launch (held, (live, handoff))", expected),
            ("launch ((after1, chosen), (live, handoff))", None),
            ("launch ((after2, changed), (live, handoff))", None),
            ("launch (held, (live with (last is Some key1), handoff))", None),
            ("launch (held, (live with (approval is unknown), handoff))", None),
            ("launch (held, (live with (access is file-access), handoff))", None),
            ("launch (held, (live, handoff with (runs is first-stack)))", None),
            ("launch (held, (live, handoff with (owner is missing-owner)))", None),
        ], self.launch_inputs() + """
rotated is (random select-index (1 .. 16)) append 0
changed is make-plan ((program, delivery), machine-report with (entropy is rotated))
""")

    def test_launch_inventory(self):
        mismatches = [(32, 8, 63, 73, 91), (31, 9, 63, 73, 91), (31, 8, 62, 73, 91),
                      (31, 8, 63, 0, 91), (31, 8, 63, 73, 2**64)]
        self.compare_rows([
            *((f"launch (held, (live, handoff with (owner is Some {display(row)})))", None)
              for row in mismatches),
            ("launch (held, (live with (files is three), handoff))", None),
            ("launch (held, (live with (files is wrong), handoff))", None),
            ("launch (held, (live, handoff with (records is longer)))", None),
            ("launch (held, (live, handoff with (records is shorter)))", None),
            ("launch (held, (live, handoff with (records is dirty)))", None),
            ("launch (held, (live, handoff with (records is swapped)))", None),
        ], self.launch_inputs() + self.changed_inventory())

    @staticmethod
    def changed_inventory():
        return """
wrong is three append ((slot-file3 select-index (0 .. 4159)) append 1)
longer is all-slots append record2
shorter is prefix append record0 append record1
dirty is prefix append record0 append ((record1 select-index (0 .. 4159)) append 1) append record2
swapped is prefix append record1 append record0 append record2
"""

    def test_storage_receipts(self):
        # TK-DEC-650. Each stack page must still have its initial ticket.
        setup = ["stored is startup exec stack-stored", *self.held_records()]
        cases = []
        for name, pos, value in [("prior", 16, 62), ("crossed", 24, 5),
                                 ("later", 48, 72), ("short", 57, 31), ("dirty", 64, 1)]:
            setup.append(f"{name} is ((record0 select-index (0 .. {pos})) append {value})"
                         f" concat (record0 select-index ({pos + 1} .. 4160))")
            cases.append((f"stored ((change0, chosen), {name})", FAILED))
        self.compare_rows(cases + [
            ("ask-stack (stored ((change0, chosen), record0), chosen)", Some(KEYS[1])),
            ("ask-stack (stored ((change1, chosen), record1), chosen)", Some(KEYS[2])),
            ("approve-stack ((complete, chosen), (report, granted))", KEY),
            ("stored ((change0, earlier), record0)", FAILED),
            ("stored ((change1, chosen), record0)", FAILED),
            ("stored ((change2, chosen), record2 select-index (0 .. 4159))", FAILED),
        ], "\n" + "\n".join(setup) + """
complete is stored ((change2, chosen), record2)
earlier is make-plan ((program, delivery with (storage is Some (31, 8, 62, 4))), machine-report)
""")

    def test_storage_inventory(self):
        # TK-DEC-651. A new complete read of every held slot is needed.
        setup = self.held_records()
        cases = []
        for name, pos, value in [("prior", 16, 62), ("crossed", 24, 4),
                                 ("later", 48, 73), ("partial", 57, 31),
                                 ("owner", 8, 9), ("moved", 41, 208)]:
            setup.append(f"{name} is ((record1 select-index (0 .. {pos})) append {value})"
                         f" concat (record1 select-index ({pos + 1} .. 4160))")
            cases.append((f"read-pages (chosen, front append {name} append record2)", []))
        self.compare_rows(cases + [
            ("read-pages (chosen, front append record1)", []),
            ("read-pages (chosen, held append record2)", []),
            ("read-pages (chosen, front append record2 append record1)", []),
            ("read-pages (chosen, front append record1 append record1)", []),
            ("read-pages (chosen, front append shifted append record2)", []),
            ("read-pages (earlier, held)", []),
            ("entry-count dirty-pages", 3),
            ("approve-stack ((after2, chosen), (report with (pages is dirty-pages), granted))", None),
            ("approve-stack ((after2, chosen), (fresh, unknown))", None),
            ("approve-stack ((after2, chosen), (fresh with (last is Some key1), granted))", None),
            ("approve-stack ((after2, chosen), (fresh, granted))", KEY),
        ], "\n" + "\n".join(setup) + """
read-pages is startup exec stack-slot-pages
records : List List Int is Empty
front is records append record0
held is front append record1 append record2
fresh is report with (pages is read-pages (chosen, held))
shifted is ((record1 select-index (0 .. 32)) append 73) concat (later select-index (33 .. 4160))
dirty is (record1 select-index (0 .. 4159)) append 1
dirty-pages is read-pages (chosen, front append dirty append record2)
earlier is make-plan ((program, delivery with (storage is Some (31, 8, 62, 4))), machine-report)
""")

    def test_backing(self):
        # TK-DEC-646. Keep the separately reported rights, all page
        # contents, the final key and the descriptor decision fixed.
        bad = [
            "no-runs", "file-runs", "first-stack",
            "first-stack append (31, 8, 63, 5, 61440, 65536, true, true, false)",
            "first-stack append (31, 8, 62, 6, 61440, 65536, true, true, false)",
            "first-stack append (31, 8, 63, 6, 61440, 65536, true, false, false)",
            "file-runs append (31, 8, 63, 3, 53248, 65536, true, true, false)",
            "all-runs append (31, 8, 63, 7, 65536, 69632, true, true, false)",
        ]
        self.compare_rows([
            *((f"approve-stack ((after2, chosen), (report with (runs is {item}), granted))", None)
              for item in bad),
            ("approve-stack ((after2, chosen), (report with (runs is single-stack-run), granted))", KEY),
            ("approved", KEY),
        ], """
single-stack-run is file-runs append (31, 8, 63, 4, 53248, 65536, true, true, false)
""")

    def test_inventory(self):
        # All three confirmations passed. Keep the final key and
        # owner approval constant while changing the fresh report.
        cases = [
            "no-pages", "no-pages append top", "no-pages append bottom append top",
            "no-pages append bottom append bottom append top",
            "no-pages append middle append bottom append top", "stack-pages append top",
            "no-pages append ((31, 8, 70, 53248), observed0) append middle append top",
            "no-pages append bottom append ((31, 9, 72, 57344), observed1) append top",
            "no-pages append bottom append ((31, 8, 72, 53248), observed1) append top",
            "no-pages append bottom append middle append ((32, 8, 73, 61440), observed2)",
        ]
        self.compare_reports(cases)

    def test_contents(self):
        cases = [
            "no-pages append (key0, changed-word) append middle append top",
            "no-pages append (key0, changed-padding) append middle append top",
            "no-pages append bottom append (key1, dirty-gap) append top",
            "no-pages append bottom append (key1, short) append top",
            "no-pages append bottom append (key1, observed1 append 0) append top",
            "no-pages append bottom append middle append (key2, changed-name)",
        ]
        self.compare_reports(cases, """
changed-word is ((observed0 select-index (0 .. 3600)) append 3) concat (observed0 select-index (3601 .. 4096))
changed-padding is (observed0 select-index (1 .. 4096)) prepend 1
short is observed1 select-index (0 .. 4095)
dirty-gap is short append 1
changed-name is (observed2 select-index (0 .. 4095)) append 1
""")

    def compare_reports(self, cases, setup=""):
        self.compare_rows([
            *((f"approve-stack ((after2, chosen), (report with (pages is {rows}), granted))", None)
              for rows in cases),
            ("approved", KEY),
        ], setup)


if __name__ == "__main__":
    unittest.main()
