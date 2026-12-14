"""Retain both ELF tables as fixed data. No program is loaded or mapped."""

import struct
import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_elf_interpreter import (
    DIRECT, FILE, FORMAT, POLICY, PROGRAM, SELECTION, TABLE, UNKNOWN,
    fields, name, name_read, row,
)
from test_interpreter_header import READER
from test_interpreter_lookup import BINDINGS
from test_interpreter_table import READ, UNKNOWN as NO_TABLE, metadata, ticket
from test_path_search import BASE, TREE


CAPTURE = """
capture is linux elf64-programs program-table-records
finish-name is linux elf64-programs program-name-records
progress is linux elf64-programs program-progress
stack is linux elf64-programs program-stack
plan is linux elf64-programs program-interpreter-table
ask is linux elf64-programs interpreter-table-request
direct is linux elf64-programs program-direct-tables
pair is linux elf64-programs program-paired-tables
"""
MISSING = "MissingTables"
PAIR = READ + """
completed is agree (next, (answer-table, none))
current is held-key held
"""


def second_file(owner, data):
    bindings = []
    other = owner.bind_bytes("other", data, bindings)
    return "\n".join(bindings) + f"""
choose is linux elf64-programs interpreter-resolve
check is linux elf64-programs interpreter-check
allow is linux elf64-programs interpreter-authorize
d is progress named
found is choose (d, (origin is for-lookup d, selected is Some (5, {len(data)}, 365), error is none))
admitted is allow (found, (check found, Some 0))
key is choice (admitted, 42)
held is hold (live, (reference is ref, selection is key, metadata is Some (5, false, {len(data)}, 365, 1), bytes is Some {other}, maximum is 65535, quantum is 1))
pending is prepare (admitted, (42, held-key held))
observed is inspect-held (held, (64, issue pending))
first-read is consume (pending, (observed, none))
next is plan (named, first-read)
issued is ask next
"""


def declaration(flags, kind=0x6474E551):
    # Only the type and flags are present. No load or stack is created.
    return struct.pack("<II48x", kind, flags)


class ProgramRecords(PublishedComparison):
    def compare_records(self, body, expected):
        self.compare_text(PROGRAM + READER + CAPTURE + body, LINUX_LIBRARY + POLICY + VFS_LIBRARY,
                          [TABLE, SELECTION, FILE], "(" + ", ".join(expected) + ")", check_file=True)

    def main_records(self, records, tail=b""):
        # Filler in place of identification. The table starts at offset 64.
        sample = fields(64, 56, len(records)) + b"".join(records) + tail
        bindings = []
        data = self.bind_bytes("main", sample, bindings)
        return "\n".join(bindings) + f"""
live is state (retain ((41, 65535, 2), (Some (8, false, {len(sample)}, 365, 1), Some {data})))
a is start file
b is accept (a, window (live, (ref, limit, request a)))
table-view is window (live, (ref, limit, request b))
records is capture (b, table-view)
step is progress records
name-view is window (live, (ref, limit, request step))
named is finish-name (records, name-view)
"""

    def test_direct(self):
        item = row(0, 0, 0)
        self.compare_records(self.main_records([item]) + """
(records, step, request step, progress named)
""", [f"MainReady ({DIRECT}, {display((64, item))})", DIRECT, "None", UNKNOWN])

    def test_named(self):
        item = row(3, 120, 3)
        self.compare_records(self.main_records([item], b"ld\0") + """
d is progress named
(step, for-lookup step, named, d, for-lookup d, progress (finish-name (named, name-view)))
""", [name_read(120, 3), "None", f"MainReady ({name(b'ld')}, {display((64, item))})",
             name(b"ld"), display(Some((8, 41, b"ld"))), UNKNOWN])

    def test_windows(self):
        self.compare_records(self.main_records([row(3, 120, 3)], b"ld\0") + """
stale is table-view with (ticket is Some (2, 8, 42, 64, 56))
late is name-view with (ticket is Some (3, 9, 41, 120, 3))
(
  progress (capture (a, table-view)), progress (capture (b, stale)),
  progress (capture (b, table-view with (bytes is absent))),
  progress (capture (b, table-view with (bytes is Some empty))),
  progress (capture (step, name-view)), progress (finish-name (records, table-view)),
  progress (finish-name (records, late)), progress (finish-name (records, name-view with (bytes is absent))),
  progress (finish-name (records, name-view with (bytes is Some empty))),
  progress (finish-name (records, name-view with (bytes is Some (((empty append 1) append 2) append 3))))
)
""", [UNKNOWN, UNKNOWN, UNKNOWN, FORMAT, *([UNKNOWN] * 4), "ProgramError -5", FORMAT])

    def test_window_fields(self):
        # The same fields must match on both table and name windows.
        bindings = []
        calls = []
        for position, (step, view, expected) in enumerate([
            ("b", "table-view", (2, 8, 41, 64, 56)),
            ("step", "name-view", (3, 8, 41, 120, 3)),
        ]):
            for index in range(len(expected)):
                changed = list(expected)
                changed[index] += 1
                label = f"answer{position}x{index}"
                bindings.append(f"{label} is {view} with (ticket is Some {display(tuple(changed))})")
                calls.append(f"accept ({step}, {label})")
        self.compare_records(self.main_records([row(3, 120, 3)], b"ld\0") + "\n".join(bindings) + """
(
  step, progress named,
  """ + ",\n  ".join(calls) + "\n)\n", [name_read(120, 3), name(b"ld"), *([UNKNOWN] * len(calls))])

    def test_stack(self):
        # The last matching record wins even after the name. An explicit
        # zero is different from the absence of a stack declaration.
        rows = [declaration(7), row(3, 288, 3), declaration(0), declaration(7, 0x6474E553)]
        self.compare_records(self.main_records(rows, b"ld\0") + """
(stack records, stack named, progress named)
""", ["UnknownStack", "OrdinaryStack 0", name(b"ld")])

    def test_default(self):
        rows = [declaration(1, 0x70000000), declaration(7, 0x7FFFFFFF), declaration(7, 0x6474E553)]
        self.compare_records(self.main_records(rows) + """
(stack records, stack named, step)
""", ["DefaultStack", "UnknownStack", DIRECT])

    def test_stack_limit(self):
        rows = [declaration(6), declaration(0x80000007)]
        self.compare_records(self.main_records(rows) + """
(stack records, step)
""", ["UnsupportedStack 2147483655", DIRECT])

    def both_files(self, data, extra=()):
        # Name and table windows come from the same main description.
        start = 64 + 56 * (1 + len(extra))
        main = self.main_records([row(3, start, 3), *extra], b"ld\0")
        return main + second_file(self, data)

    def test_matching(self):
        self.compare_records(self.both_files(metadata()) + """
other-name is (empty append 120) append 0
other-view is name-view with (bytes is Some (other-name append 0))
other is finish-name (records, other-view)
another is begin ((8, 43), (64, 56, 1))
different is capture (another, table-view with (ticket is request another))
changed is finish-name (different, name-view with (ticket is request (progress different)))
(
  issued, progress other, progress changed,
  plan (records, first-read), plan (other, first-read), plan (changed, first-read),
  plan (named, pending)
)
""", [ticket(64, 1), name(b"x"), "InterpreterPath " + display(((8, 43), b"ld")), *([NO_TABLE] * 4)])

    def test_order(self):
        self.compare_records(self.both_files(b"short") + """
(next, plan (records, first-read), issued, release held)
""", ["InterpreterTableFailure -5", "InterpreterTableFailure -5", "None", "RetentionReleased"])

    def test_direct_tables(self):
        item = declaration(6)
        self.compare_records(self.main_records([item]) + """
(direct records, direct named)
""", [f"DirectTables ((8, 41), {display((64, item))}, OrdinaryStack 6)", MISSING])

    def test_pair(self):
        # A declaration in the interpreter cannot override the main one.
        head = metadata()
        second = declaration(7)
        data = head + second
        key = (8, 41, b"ld", 5, len(data), 365, 42)
        main = row(3, 176, 3) + declaration(6)
        self.compare_records(self.both_files(data, [declaration(6)]) + PAIR + """
complete is pair (named, (completed, current))
closed is release held
(
  complete, direct named, pair (records, (completed, current)),
  pair (named, (next, current)), pair (named, (completed, held-key closed)), closed
)
""", [f"PairedTables ({display(key)}, {display((64, main))}, {display(head)}, {display(second)}, OrdinaryStack 6)",
             *([MISSING] * 4), "RetentionReleased"])

    def test_pair_binding(self):
        self.compare_records(self.both_files(metadata() + bytes(56)) + PAIR + """
ld : List Int is (empty append 108) append 100
other-name is (empty append 120) append 0
other is finish-name (records, name-view with (bytes is Some (other-name append 0)))
different is begin ((9, 41), (64, 56, 1))
changed is capture (different, table-view with (ticket is request different))
foreign is finish-name (changed, name-view with (ticket is request (progress changed)))
(
  issued, progress foreign, plan (foreign, first-read), pair (foreign, (completed, current)),
  pair (other, (completed, current)),
  pair (named, (completed, Some (8, 41, ld, 5, 120, 365, 43))),
  pair (named, (completed, Some (8, 41, ld, 6, 120, 365, 42))),
  pair (named, (completed, Some (8, 41, ld, 5, 120, 420, 42))),
  pair (named, (completed, Some (8, 41, ld, 5, 121, 365, 42)))
)
""", [ticket(64, 1), "InterpreterPath " + display(((9, 41), b"ld")), NO_TABLE, *([MISSING] * 6)])

    def test_stack_profile(self):
        self.compare_records(self.both_files(metadata() + declaration(6), [declaration(7)]) + PAIR + """
(issued, stack named, pair (named, (completed, current)), release held)
""", [ticket(64, 1), "UnsupportedStack 7", "OutsideStackProfile 7", "RetentionReleased"])

    def test_direct_profile(self):
        self.compare_records(self.main_records([declaration(7)]) + """
(stack records, direct records)
""", ["UnsupportedStack 7", "OutsideStackProfile 7"])

    def test_from_namespace(self):
        # The local file and both links are part of the invented tree.
        # Neither sample contains an image type, code or loadable segments.
        spelling = b"/lib64/loader"
        main = [row(3, 176, len(spelling) + 1), declaration(5, 0x6474E553)]
        head = metadata()
        second = declaration(7)
        data = head + second
        key = (8, 41, spelling, 9, len(data), 365, 42)
        bindings = []
        payload = self.bind_bytes("other", data, bindings)
        source = BASE + BINDINGS + READER + CAPTURE + """
file is image
""" + self.main_records(main, spelling + b"\0") + "\n".join(bindings) + f"""
soname : List Int is {display(b"loader")}
local : List Int is {display(b"data")}
extended is make-tree (all-rows append (9, 4, local, false, false, {len(data)}, 365), 8)
process is at-root extended
prepared-view is view ((process, Some (names append (4, soname, local))), (rights, blank))
d is progress named
found is choose (d, observe (prepared-view, query d))
admitted is allow (found, (check found, Some 0))
key is choice (admitted, 42)
held is hold (live, (reference is ref, selection is key, metadata is Some (9, false, {len(data)}, 365, 1), bytes is Some {payload}, maximum is 65535, quantum is 1))
pending is prepare (admitted, (42, held-key held))
observed is inspect-held (held, (64, issue pending))
first-read is consume (pending, (observed, no-error))
next is plan (named, first-read)
issued is ask next
agree is linux elf64-programs interpreter-table-read
answer-table is inspect-held (held, (limit, issued))
completed is agree (next, (answer-table, no-error))
current is held-key held
complete is pair (named, (completed, current))
(issued, complete, release held)
"""
        expected = (f"PairedTables ({display(key)}, {display((64, b''.join(main)))}, "
                    f"{display(head)}, {display(second)}, DefaultStack)")
        self.compare_text(source, LINUX_LIBRARY + POLICY + VFS_LIBRARY,
                          [TABLE, SELECTION, FILE, TREE],
                          f"({display(Some((5, 9, 42, 64, 56)))}, {expected}, RetentionReleased)",
                          check_file=True)


if __name__ == "__main__":
    unittest.main()
