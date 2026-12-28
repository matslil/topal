"""TK-X64-EXEC-INSPECT-001. Ordinary program startup over invented data."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_auxiliary import AUXILIARY, NATIVE
from test_elf_interpreter import FILE, SELECTION, TABLE
from test_exec_image import ADAPTER, INPUT, LIBRARIES, MODULES
from test_exec_lookup import CALLER, LINK, LOOKUP, SEARCH, START, TREE
from test_main_file import BACKING
from test_program_attempt import LOCAL, START as ATTEMPT
from test_program_open import KEY, PENDING, QUERIES, RESOLVED


COPY = """
entry-stack is linux elf64-auxiliary image-stack
codec is policy exec-auxiliary encode-auxv
collect-input is policy exec-input copy-input
derive is startup lookup program-input
still-current is startup lookup program-current
submit is startup exec request-input
no-vector : Optional (List (List Int, Optional Boolean), Optional Boolean) is None
empty-rows : List (List Int, Optional Boolean) is Empty
faulty is Some (empty-rows, Some false)
minimal is (no-vector, no-vector)
limits is (caller, 8388608, 8388608)
owned is identity main
live is (opening, owned)
bound is still-current (opening, (owned, caller))
admission is derive (live, limits)
copied is submit (admission, minimal)
"""
TARGET = (5, 41, 64)
UNKNOWN = "UnconfirmedRequest"
INSPECT = """
permit is startup exec request-inspect
file-for is startup exec inspection-file
owner is (checked is selection opening, status is Some 0)
allow-read is permit ((copied, bound), owner)
approved is file-for allow-read
"""
UNCLEAR = "UnknownInspection"
READ = INSPECT + """
select-name is policy elf-interpreter select-interpreter
issue is linux elf64-programs program-prefix-for
observe is linux elf64-programs program-observe-for
review is linux elf64-programs program-prefix-check
decide is linux elf64-programs program-format
issued is issue approved
front is inspect (main, (256, issued))
seen is observe (approved, (front, absent))
reviewed is review seen
hooks is Some (5, 41, 1)
"""
READ_MODULES = [NATIVE, TABLE, SELECTION, AUXILIARY, INPUT, ADAPTER]
TICKET = (6, 5, 41, 0, 256)


def copied(size=64):
    return "CopiedRequest " + display((CALLER, (5, 41, size), bytes(1), b"", LINK + bytes(1)))


def failed(code):
    return "RequestError " + display((CALLER, code))


class ProgramInput(PublishedComparison):
    def compare_input(self, cases, setup="", *, source=PENDING, modules=MODULES, backing=BACKING):
        calls, expected = zip(*cases, strict=True)
        body = source + backing + COPY + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES + VFS_LIBRARY, [*modules, LOOKUP, FILE, TREE],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_links(self):
        self.compare_input([
            ("bound", display(Some(KEY))),
            ("admission source", display(Some(CALLER))),
            ("admission target", display(Some(TARGET))),
            ("admission filename", display(LINK + bytes(1))),
            ("copied", copied()),
        ], source=START + SEARCH + QUERIES)

    def test_caller(self):
        self.compare_input([
            ("lost source", "None"),
            ("lost target", "None"),
            ("lost filename", "Empty"),
            ("submit (lost, minimal)", UNKNOWN),
            ("submit (derive (live, (changed, 8388608, 8388608)), minimal)", UNKNOWN),
            ("submit (derive ((denied, owned), limits), minimal)", UNKNOWN),
            ("submit (derive ((opening, released), limits), (faulty, no-vector))", UNKNOWN),
            ("copied", copied()),
        ], """
not-ready : Optional (Int, Int, Int, Int, Int, Int) is None
lost is derive (live, (not-ready, 8388608, 8388608))
changed is Some (31, 8, 42, 47, 8, 32768)
denied is authorize (request, refuse)
released is identity (drop main)
""")

    def test_file(self):
        edits = ["other, prefix, 5, 64, 365, 41", "original, direct, 5, 64, 365, 41",
                 "original, prefix, 6, 64, 365, 41", "original, prefix, 5, 63, 365, 41",
                 "original, prefix, 5, 64, 493, 41", "original, prefix, 5, 64, 365, 42"]
        self.compare_input([
            (f"still-current (opening, (Some ({fields}), caller))", "None") for fields in edits
        ] + [("bound", display(Some(KEY)))], f"""
original is {display(CALLER)}
other is (31, 7, 42, 48, 8, 32768)
direct : List Int is {display(b"/usr/lib/ld")}
""")

    def test_copy(self):
        self.compare_input([
            ("submit (admission, (faulty, no-vector))", failed(-14)),
            ("submit (admission, (no-vector, faulty))", failed(-14)),
            ("limited soft", "1234"),
            ("limited staging", "1000"),
            ("submit (limited, minimal)", failed(-7)),
            ("copied", copied()),
        ], "limited is derive (live, (caller, 1234, 1000))\n")


    def test_owner(self):
        self.compare_input([
            ("allow-read", "InspectFile (5, 41)"),
            ("approved", "Some (5, 41)"),
            ("rejected", "InspectionError " + display((CALLER, -13))),
            ("file-for rejected", "None"),
            ("permit ((copied, bound), owner with (status is Some (-4095)))",
             "InspectionError " + display((CALLER, -4095))),
            ("permit ((copied, bound), owner with (status is Some (-4096)))", UNCLEAR),
            ("permit ((copied, bound), owner with (status is Some 1))", UNCLEAR),
            ("permit ((copied, bound), owner with (status is absent))", UNCLEAR),
            ("permit ((copied, bound), owner with (checked is missing))", UNCLEAR),
            ("permit ((copied, bound), owner with (checked is stale))", UNCLEAR),
            ("permit ((copied, bound), negative with (checked is stale))", UNCLEAR),
        ], INSPECT + f"""
negative is owner with (status is Some (-13))
rejected is permit ((copied, bound), negative)
missing is identity (drop main)
stale is Some ({display(CALLER)}, prefix, 5, 64, 365, 42)
""")

    def test_agreement(self):
        edits = ["source is Some (31, 8, 42, 47, 8, 32768)", "filename is direct append 0",
                 "target is Some (5, 42, 64)", "target is Some (6, 41, 64)",
                 "target is Some (5, 41, 63)"]
        self.compare_input([
            (f"permit ((submit (admission with ({edit}), minimal), bound), owner)", UNCLEAR)
            for edit in edits
        ] + [
            ("permit ((copied, moved), owner)", UNCLEAR),
            ("permit ((copied, closed), owner)", UNCLEAR),
            ("permit ((bad, bound), owner)", UNCLEAR),
            ("permit ((bad, bound), owner with (status is Some (-13)))", UNCLEAR),
            ("permit ((unknown, bound), owner)", UNCLEAR),
            ("bad", failed(-14)),
            ("approved", "Some (5, 41)"),
        ], INSPECT + f"""
direct : List Int is {display(b"/usr/lib/ld")}
moved is still-current (opening, (owned, Some (31, 8, 42, 47, 8, 32768)))
closed is still-current (opening, (identity (drop main), caller))
bad is submit (admission, (faulty, no-vector))
not-ready : Optional (Int, Int, Int, Int, Int, Int) is None
unknown is submit (admission with (source is not-ready), minimal)
""")

    def test_prefix(self):
        self.compare_input([
            ("issued", display(Some(TICKET))),
            ("front ticket", display(Some(TICKET))),
            ("reviewed", display(Some((5, 41, b"abcd" * 16)))),
            ("decide (seen, (reviewed, Some 0, hooks))", "DeclinedMainFormat"),
            ("decide (seen, (reviewed, Some (-13), hooks))", "MainFormatFailure -13"),
            ("decide (seen, (reviewed, absent, hooks))", "UnknownMainFormat"),
            ("decide (seen, (Some (5, 41, piece), Some 0, hooks))", "UnknownMainFormat"),
        ], READ, source=START + SEARCH + QUERIES, modules=READ_MODULES)

    def test_mounted_prefix(self):
        # TK-DEC-572. The original alias survives input copying. Only the
        # post-copy approval for this live private file can issue a ticket.
        from test_program_mount import MOUNTED, SUBMITTED
        from test_range_main import BACKING as VIEW, OPEN, PRIVATE

        payload = b"abcde"
        request = (CALLER, (101, 41, 5), bytes(1), b"", SUBMITTED + bytes(1))
        self.show_stages = True
        self.compare_input([
            ("owned", OPEN),
            ("copied", "CopiedRequest " + display(request)),
            ("error", failed(-14)),
            ("issue (file-for after-error)", "None"),
            ("rejection", "InspectionError " + display((CALLER, -13))),
            ("ask blocked-read", "None"),
            ("ask stale-read", "None"),
            ("issued", display(Some((6, 101, 41, 0, 256)))),
            ("ask reading", display(Some((41, VIEW, 0, 5)))),
            ("before bytes", "None"),
            ("observed", display(Some((101, 41, payload)))),
            ("review (observe (file-for rejection, (front, absent)))", "None"),
            ("decide (prefix-result, (observed, Some 0, hooks))", "DeclinedMainFormat"),
            ("decide (prefix-result, (observed, Some (-13), hooks))", "MainFormatFailure -13"),
            ("decide (prefix-result, (Some (101, 41, ld), Some 0, hooks))", "UnknownMainFormat"),
            ("drop complete", "RangeMainReleased"),
        ], f"""
permit is startup exec request-inspect
file-for is startup exec inspection-file
inspect-owner is (checked is approved, status is Some 0)
error is submit (admission, (faulty, no-vector))
after-error is permit ((error, bound), inspect-owner)
rejection is permit ((copied, bound), inspect-owner with (status is Some (-13)))
released is still-current (opening, (identity closed, caller))
stale is permit ((copied, released), inspect-owner)
allowed-read is file-for (permit ((copied, bound), inspect-owner))
select-name is policy elf-interpreter select-interpreter
issue is linux elf64-programs program-prefix-for
observe is linux elf64-programs program-observe-for
review is linux elf64-programs program-prefix-check
decide is linux elf64-programs program-format
window is vfs immutable-file range-main-window
ask is vfs immutable-file range-main-request
answer-window is vfs immutable-file range-main-answer
advance is vfs immutable-file range-main-advance
blocked-read is window (main, (256, issue (file-for rejection)))
stale-read is window (main, (256, issue (file-for stale)))
issued is issue allowed-read
reading is window (main, (256, issued))
before is answer-window reading
content : List Int is {display(payload)}
piece is Some (backing, 0, content)
done : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
complete is advance ((reading, piece), (Some (41, 0, 5), piece, done))
front is answer-window complete
prefix-result is observe (allowed-read, (front, absent))
observed is review prefix-result
hooks is Some (101, 41, 1)
""", source=MOUNTED, modules=READ_MODULES, backing="approved is selection opening\n" + PRIVATE)

    def test_attempt(self):
        # A previous approval cannot substitute for a fresh process limit
        # decision, including when a later argument slot is unreadable.
        self.compare_input([
            ("clear denied", "None"),
            ("selection failed-open", "None"),
            ("failed-main", "NoMainFile"),
            ("skipped", UNKNOWN),
            ("issue skipped-read", "None"),
            ("clear allowed", display(Some(CALLER))),
            ("owned", display(Some(KEY))),
            ("copied", copied()),
            ("front ticket", display(Some(TICKET))),
            ("reviewed", display(Some((5, 41, b"abcd" * 16)))),
            ("decide (seen, (reviewed, Some 0, hooks))", "DeclinedMainFormat"),
            ("drop main", "MainReleased"),
        ], READ + """
failed-target is find (denied, (missing, listing))
failed-open is finish ((failed-target, caller), grant)
failed-main is acquire (selection failed-open, backing)
early is (failed-open, identity failed-main)
skipped is submit (derive (early, limits), (faulty, no-vector))
skipped-read is file-for (permit ((skipped, bound), owner))
""", source=ATTEMPT + LOCAL, modules=READ_MODULES)

    def test_late(self):
        self.compare_input([
            ("issue denied", "None"),
            ("issue later", "None"),
            ("issue fault", "None"),
            ("late bytes", "None"),
            ("observe (denied, (front, absent))", "UnknownPrefix"),
            ("observe (later, (front, absent))", "UnknownPrefix"),
            ("observe (later, (late, Some (-5)))", "UnknownPrefix"),
            ("observe (fault, (front, absent))", "UnknownPrefix"),
            ("observe (approved, (stale, absent))", "UnknownPrefix"),
            ("issued", display(Some(TICKET))),
        ], READ + """
denied is file-for (permit ((copied, bound), owner with (status is Some (-13))))
closed is drop main
after-drop is still-current (opening, (identity closed, caller))
later is file-for (permit ((copied, after-drop), owner))
bad is submit (admission, (faulty, no-vector))
fault is file-for (permit ((bad, bound), owner))
late is inspect (closed, (256, issued))
stale is front with (ticket is Some (6, 5, 42, 0, 256))
""", modules=READ_MODULES)

    def test_empty(self):
        zero = START + RESOLVED.replace("(5, 64, 365)", "(5, 0, 365)") + QUERIES
        backing = BACKING.replace("false, 64", "false, 0").replace("bytes is Some data",
                                                                    "bytes is Some vacant")
        self.compare_input([
            ("copied", copied(0)),
            ("submit (admission, (faulty, no-vector))", failed(-14)),
            ("issued", display(Some(TICKET))),
            ("reviewed", "Some (5, 41, Empty)"),
            ("decide (seen, (reviewed, Some 0, hooks))", "DeclinedMainFormat"),
            ("drop main", "MainReleased"),
        ], READ, source=zero, modules=READ_MODULES, backing="vacant : List Int is Empty\n" + backing)


if __name__ == "__main__":
    unittest.main()
