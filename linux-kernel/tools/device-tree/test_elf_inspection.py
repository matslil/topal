"""TK-X64-ELF-INSPECTION-001. Main metadata transactions without load segments."""

import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_elf_files import header, single
from test_elf_interpreter import POLICY, SELECTION, TABLE, row


START = """
inspect is linux elf64-programs inspection-begin
request is linux elf64-programs inspection-request
receive is linux elf64-programs inspection-return
check is linux elf64-programs inspection-policy
decide is linux elf64-programs inspection-decide
main-step is linux elf64-programs inspection-main
direct is linux elf64-programs inspection-direct
none : Optional Int is None
absent : Optional List Int is None
no-file : Optional (Int, Int) is None
no-ticket : Optional (Int, Int, Int, Int, Int) is None
no-hooks : Optional (Int, Int, Int) is None
image is Some (8, 41)
hooks is Some (8, 41, 1)
initial is inspect image
"""
OPEN = """
first is (ticket is request initial, bytes is Some prefix)
pending is receive (initial, (first, none))
approval is (check pending, Some 0, hooks)
ready is decide (pending, approval)
second is (ticket is request ready, bytes is Some table)
observed is receive (ready, (second, none))
"""
NAME = """
third is (ticket is request observed, bytes is Some spelling)
named is receive (observed, (third, none))
"""
MISSING = "NoInspection"
UNKNOWN = "MissingProgramEvidence"
DIRECT = "NoInterpreterRequested (8, 41)"
PREFIX = display(Some((6, 8, 41, 0, 256)))


class InspectionComparison(PublishedComparison):
    show_stages = True

    def compare_inspection(self, cases, setup="", *, prefix, table, **data):
        bindings = []
        for label, blob in dict(prefix=prefix, table=table, **data).items():
            name = self.bind_bytes(label, blob, bindings)
            bindings.append(f"{label} is {name}")
        # Select the policy module explicitly in both entry modes.
        control = ("policy elf-interpreter interpreter-name (probe, 4096)", display(Some(b"p")))
        bindings.append("probe : List Int is Entry (112, Entry (0, Empty))")
        calls, expected = zip(control, *cases, strict=True)
        source = START + "\n".join(bindings) + OPEN + setup
        source += "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(source, LINUX_LIBRARY + POLICY, [TABLE, SELECTION],
                          "(" + ", ".join(expected) + ")", check_file=True)


class ElfInspection(InspectionComparison):
    def test_direct(self):
        table = bytes(56)
        prefix = header() + table
        self.compare_inspection([
            ("inspect no-file", MISSING),
            ("inspect (Some (0, 41))", MISSING),
            ("inspect (Some (8, 0))", MISSING),
            ("request initial", PREFIX),
            ("check initial", "None"),
            ("check pending", display(Some((8, 41, prefix)))),
            ("request pending", "None"),
            ("request ready", display(Some((2, 8, 41, 64, 56)))),
            ("check ready", "None"),
            ("main-step ready", UNKNOWN),
            ("direct ready", "UnknownFiles"),
            ("request observed", "None"),
            ("main-step observed", DIRECT),
            ("direct observed", single(table, offset=64)),
            ("receive (observed, (second, none))", MISSING),
            ("decide (observed, approval)", MISSING),
        ], prefix=prefix, table=table)

    def test_policy(self):
        table = bytes(56)
        self.compare_inspection([
            ("receive (initial, (first with (ticket is no-ticket), none))", MISSING),
            ("receive (initial, (failed, Some (-8)))", "InspectionFailure -8"),
            ("receive (initial, (first, Some (-8)))", MISSING),
            ("receive (pending, (first, none))", MISSING),
            ("decide (initial, approval)", MISSING),
            ("decide (pending, (Some (8, 41, stale), Some 0, hooks))", MISSING),
            ("decide (pending, (check pending, Some (-8), no-hooks))", "InspectionFailure -8"),
            ("decide (pending, (check pending, Some 0, no-hooks))", MISSING),
            ("decide (pending, (check pending, Some 0, Some (8, 41, 0)))", "InspectionDeclined"),
            ("decide (pending, (check pending, Some 0, Some (8, 42, 1)))", MISSING),
            ("decide (text-file, (check text-file, Some 0, no-hooks))", "InspectionDeclined"),
            ("main-step observed", DIRECT),
        ], """
failed is first with (bytes is absent)
text-file is receive (initial, (first with (bytes is Some note), none))
""", prefix=header(), table=table, stale=header(machine=0), note=b"text")

    def test_errors(self):
        table = row(3, 300, 3)
        self.compare_inspection([
            ("receive (ready, (first, none))", MISSING),
            ("receive (ready, (second with (ticket is no-ticket), none))", MISSING),
            ("receive (ready, (wrong-tag, Some (-13)))", MISSING),
            ("receive (ready, (failed, Some (-13)))", "InspectionFailure -8"),
            ("receive (ready, (failed, Some (-4096)))", MISSING),
            ("receive (ready, (second, Some (-13)))", MISSING),
            ("receive (ready, (second with (bytes is Some short), none))", "InspectionFailure -8"),
            ("receive (ready, (second with (bytes is Some long), none))", MISSING),
            ("receive (ready, (second with (bytes is Some invalid), none))", MISSING),
            ("request observed", display(Some((3, 8, 41, 300, 3)))),
            ("main-step observed", UNKNOWN),
            ("receive (observed, (failed, Some (-13)))", MISSING),
            ("receive (observed, (missing, Some (-13)))", "InspectionFailure -13"),
            ("receive (observed, (missing, none))", MISSING),
            ("receive (observed, (third, Some (-13)))", MISSING),
            ("receive (observed, (third with (bytes is Some short-name), none))", "InspectionFailure -5"),
            ("receive (observed, (third with (bytes is Some bad-name), none))", "InspectionFailure -8"),
            ("main-step named", f"InterpreterPath ((8, 41), {display(b'ld')})"),
            ("direct named", "UnknownFiles"),
        ], NAME + """
failed is second with (bytes is absent)
wrong-tag is failed with (ticket is Some (1, 8, 41, 64, 56))
short is table select-index (0 .. 55)
invalid is short append 256
long is table append 0
missing is third with (bytes is absent)
short-name is spelling select-index (0 .. 2)
bad-name is short-name append 1
""", prefix=header(), table=table, spelling=b"ld\0")

    def test_prefix_overlap(self):
        # A change after the first NUL leaves the visible name unchanged.
        spelling = b"ld\0x\0"
        table = row(3, 120, len(spelling))
        self.compare_inspection([
            ("request observed", display(Some((3, 8, 41, 120, 5)))),
            ("main-step named", f"InterpreterPath ((8, 41), {display(b'ld')})"),
            ("receive (ready, (second with (bytes is Some other-row), none))", MISSING),
            ("receive (observed, (third with (bytes is Some changed), none))", MISSING),
            ("receive (observed, (moved, none))", MISSING),
        ], NAME + """
other-row is (table select-index (0 .. 55)) append 1
moved is third with (ticket is Some (3, 8, 41, 121, 5))
""", prefix=header() + table + spelling, table=table, spelling=spelling, changed=b"ld\0y\0")

    def test_table_overlap(self):
        # The name ends inside the table, beyond the prefix.
        table = row(3, 298, 4)
        spelling = b"ld" + table[:2]
        self.compare_inspection([
            ("request observed", display(Some((3, 8, 41, 298, 4)))),
            ("main-step named", f"InterpreterPath ((8, 41), {display(spelling[:-1])})"),
            ("receive (observed, (third with (bytes is Some changed), none))", MISSING),
        ], NAME, prefix=header(offset=300), table=table, spelling=spelling, changed=b"ldx\0")

    def test_inside_table(self):
        # A large offset is a field value only. The name occupies
        # two bytes already observed in the last word of the table.
        offset = 2**63 + 44
        table = row(3, offset + 48, 2)
        self.compare_inspection([
            ("request ready", display(Some((2, 8, 41, offset, 56)))),
            ("request observed", display(Some((3, 8, 41, offset + 48, 2)))),
            ("main-step named", f"InterpreterPath ((8, 41), {display(bytes([16]))})"),
            ("receive (observed, (third with (bytes is Some changed), none))", MISSING),
        ], NAME, prefix=header(offset=offset), table=table,
            spelling=bytes([16, 0]), changed=bytes([17, 0]))


if __name__ == "__main__":
    unittest.main()
