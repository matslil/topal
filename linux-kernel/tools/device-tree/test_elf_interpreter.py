"""LK-X64-ELF-001. Interpreter selection on invented metadata and names."""

import struct
import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY, PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display


SELECTION = KERNEL / "kernel/policy/elf-interpreter.t"
TABLE = KERNEL / "kernel/arch/x86_64/linux/elf64-programs.t"
FILE = KERNEL / "kernel/vfs/immutable-file.t"
POLICY = "use library policy (version is v0.1)\n"
SELECT = """
select-name is policy elf-interpreter select-interpreter
path is policy elf-interpreter interpreter-name
rows : List (Int, Int, Int) is Empty
empty : List Int is Empty
"""
PROGRAM = SELECT + """
begin is linux elf64-programs program-table
answer is linux elf64-programs program-read
for-lookup is linux elf64-programs interpreter-lookup
file is (8, 41)
absent : Optional List Int is None
none : Optional Int is None
"""
WINDOW = """
start is linux elf64-programs program-start
request is linux elf64-programs program-request
accept is linux elf64-programs program-window
retain is vfs immutable-file file-open
state is vfs immutable-file file-state
reply is vfs immutable-file file-reply
window is vfs immutable-file file-window
take is vfs immutable-file file-read
seek is vfs immutable-file file-seek-start
share is vfs immutable-file file-duplicate
drop is vfs immutable-file file-close
ref is (41, 1)
limit is 65536
"""
UNKNOWN = "MissingProgramEvidence"
FORMAT = "ProgramError -8"
DIRECT = "NoInterpreterRequested (8, 41)"


def row(kind, offset, size):
    # One metadata record. Distinct ignored fields detect wrong offsets.
    return struct.pack("<II6Q", kind, 6, offset, 11, 12, size, 13, 16)


def table_read(count, offset=88):
    return "ReadProgramTable " + display(((8, 41), offset, count * 56))


def name_read(offset, size):
    return "ReadInterpreterName " + display(((8, 41), offset, size))


def name(value):
    return "InterpreterPath " + display(((8, 41), value))


def fields(offset, width, count):
    # No identification, code or loadable file. Supply the three
    # metadata fields amid distinguishable unrelated bytes.
    return b"m" * 32 + struct.pack("<Q14sHH", offset, b"f" * 14, width, count) + b"p" * 6


class ElfInterpreter(PublishedComparison):
    def compare_selection(self, body, expected):
        self.compare_text(SELECT + body, POLICY, [SELECTION], expected, check_file=True)

    def test_order(self):
        # TK-LINUX-ELF-INTERPRETER-001. Table order wins over file offset.
        self.compare_selection("""
other is rows append (1, 0, 7)
first is other append (3, 900, 12)
later is first append (3, 20, 2)
wrong is other append (3, 900, 1)
(
  select-name (other, 12), select-name (first, 12),
  select-name (later, 12), select-name (later, 11),
  select-name (wrong append (3, 20, 2), 12),
  select-name (first append (3, 20, 0), 12),
  select-name (rows append (3, 0, 2), 2)
)
""", "(NoInterpreter, InterpreterRange (900, 12), InterpreterRange (900, 12), "
             "BadInterpreterSize, BadInterpreterSize, InterpreterRange (900, 12), "
             "InterpreterRange (0, 2))")

    def test_names(self):
        self.compare_selection("""
single is empty append 0
two is single append 0
early is ((empty append 255) append 0) append 98
ok is early append 0
bad is (two append 256) append 0
(
  path (empty, 4), path (single, 4), path (two, 4),
  path (early, 4), path (ok, 4), path (ok, 3), path (bad, 4),
  path (((empty append 128) append 0), 2)
)
""", display((None, None, Some(b""), None, Some(b"\xff"), None, None, Some(b"\x80"))))

    def compare_program(self, bindings, body, expected):
        self.compare_text(PROGRAM + "\n".join(bindings) + "\n" + body, LINUX_LIBRARY + POLICY,
                          [TABLE, SELECTION], "(" + ", ".join(expected) + ")", check_file=True)

    def test_table(self):
        bindings = []
        first = self.bind_bytes(0, row(1, 0, 0), bindings)
        second = self.bind_bytes(1, row(3, 500, 4), bindings)
        self.compare_program(bindings, f"""
a is begin (file, (88, 56, 1))
b is answer (a, (false, file, 88, 56, Some {first}, none))
c is begin (file, (88, 56, 2))
d is answer (c, (false, file, 88, 112, Some ({first} concat {second}), none))
relative is (((empty append 108) append 100) append 120) append 0
e is answer (d, (true, file, 500, 4, Some relative, none))
(a, b, c, d, e, for-lookup a, for-lookup b, for-lookup d, for-lookup e)
""", [table_read(1), DIRECT, table_read(2), name_read(500, 4), name(b"ldx"),
             "None", "None", "None", display(Some((8, 41, b"ldx")))])

    def test_geometry(self):
        word = 2**64 - 1
        self.compare_program([], f"""
(
  begin (file, (88, 56, 1170)), begin (file, (88, 56, 1171)),
  begin (file, (88, 56, 0)), begin (file, (88, 55, 1)),
  begin (file, (88, 57, 1)), begin (file, ({word}, 56, 1)),
  begin (file, ({word + 1}, 56, 1)), begin (file, (-1, 56, 1)),
  begin (file, (88, 65536, 1)), begin (file, (88, 56, 65536)),
  begin ((0, 41), (88, 56, 1)), begin ((8, 0), (88, 56, 1))
)
""", [table_read(1170), *([FORMAT] * 4), table_read(1, word), *([UNKNOWN] * 6)])

    def test_multiple(self):
        bindings = []
        high = 2**64 - 17
        a = self.bind_bytes(0, row(3, high, 4096), bindings)
        b = self.bind_bytes(1, row(3, 10, 2), bindings)
        c = self.bind_bytes(2, row(3, 20, 2**32 + 2), bindings)
        # A non-interpreter whose low byte is 3 and a 64-bit size with
        # low word 2 catch narrowing before classification.
        d = self.bind_bytes(3, row(259, 30, 2), bindings)
        self.compare_program(bindings, f"""
request is begin (file, (88, 56, 2))
(
  answer (request, (false, file, 88, 112, Some ({a} concat {b}), none)),
  answer (request, (false, file, 88, 112, Some ({c} concat {b}), none)),
  answer (request, (false, file, 88, 112, Some ({b} concat {c}), none)),
  answer (request, (false, file, 88, 112, Some ({d} concat {a}), none)),
  answer (request, (false, file, 88, 112, Some ({d} concat {d}), none))
)
""", [name_read(high, 4096), FORMAT, name_read(10, 2), name_read(high, 4096), DIRECT])

    def test_sizes(self):
        bindings = []
        lengths = [0, 1, 2, 4096, 4097]
        chunks = [self.bind_bytes(i, row(3, 112, n), bindings) for i, n in enumerate(lengths)]
        calls = [f"answer (a, (false, file, 88, 56, Some {chunk}, none))" for chunk in chunks]
        self.compare_program(bindings, "a is begin (file, (88, 56, 1))\n(" + ",\n".join(calls) + ")\n",
                             [FORMAT, FORMAT, name_read(112, 2), name_read(112, 4096), FORMAT])

    def test_errors(self):
        bindings = []
        entry = self.bind_bytes(0, row(3, 500, 4), bindings)
        self.compare_program(bindings, f"""
a is begin (file, (88, 56, 2))
b is begin (file, (88, 56, 1))
c is answer (b, (false, file, 88, 56, Some {entry}, none))
short is ((empty append 97) append 98) append 0
partial is short append 99
exact is short append 0
(
  answer (a, (false, file, 88, 112, Some {entry}, none)),
  answer (a, (false, file, 88, 112, absent, Some -12)),
  answer (c, (true, file, 500, 4, Some short, none)),
  answer (c, (true, file, 500, 4, absent, Some -12)),
  answer (c, (true, file, 500, 4, Some partial, none)),
  answer (c, (true, file, 500, 4, Some exact, none))
)
""", [FORMAT, FORMAT, "ProgramError -5", "ProgramError -12", FORMAT, name(b"ab")])

    def test_binding(self):
        bindings = []
        # Identical offset and count for both reads. Phase, identity
        # and generation must still be checked before interpreting data.
        entry = self.bind_bytes(0, row(3, 88, 56), bindings)
        calls = []
        for phase, step in (("false", "a"), ("true", "b")):
            other = "true" if phase == "false" else "false"
            for fields in [f"{other}, file, 88, 56", f"{phase}, (9, 41), 88, 56",
                           f"{phase}, (8, 42), 88, 56", f"{phase}, file, 89, 56",
                           f"{phase}, file, 88, 55"]:
                calls.append(f"answer ({step}, ({fields}, absent, Some -12))")
        self.compare_program(bindings, f"""
a is begin (file, (88, 56, 1))
b is answer (a, (false, file, 88, 56, Some {entry}, none))
c is answer (b, (true, file, 88, 56, absent, Some -12))
(
  {", ".join(calls)}, b, c,
  answer (c, (true, file, 88, 56, absent, Some -12))
)
""", [*([UNKNOWN] * len(calls)), name_read(88, 56), "ProgramError -12", UNKNOWN])

    def test_evidence(self):
        bindings = []
        entry = self.bind_bytes(0, row(3, 500, 2), bindings)
        self.compare_program(bindings, f"""
a is begin (file, (88, 56, 1))
b is answer (a, (false, file, 88, 56, Some {entry}, none))
valid is (empty append 200) append 0
invalid is (empty append 256) append 0
(
  answer (a, (false, file, 88, 56, absent, none)),
  answer (a, (false, file, 88, 56, Some {entry}, Some -8)),
  answer (a, (false, file, 88, 56, Some ({entry} append 0), none)),
  answer (a, (false, file, 88, 56, Some (empty append -1), none)),
  answer (b, (true, file, 500, 2, absent, none)),
  answer (b, (true, file, 500, 2, Some valid, Some -12)),
  answer (b, (true, file, 500, 2, Some (valid append 0), none)),
  answer (b, (true, file, 500, 2, Some invalid, none)),
  answer (b, (true, file, 500, 2, absent, Some 0)),
  answer (b, (true, file, 500, 2, absent, Some -4096)),
  answer (b, (true, file, 500, 2, absent, Some -4095)),
  answer (b, (true, file, 500, 2, Some valid, none))
)
""", [*([UNKNOWN] * 10), "ProgramError -4095", name(b"\xc8")])

    def compare_file(self, sample, body, expected):
        bindings = []
        data = self.bind_bytes(0, sample, bindings)
        bindings.append(f"opened is retain ((41, 65535, 2), (Some (8, false, {len(sample)}, 365, 1), Some {data}))")
        bindings.append("live is state opened")
        app = PROGRAM + WINDOW + "\n".join(bindings) + "\n" + body
        self.compare_text(app, LINUX_LIBRARY + POLICY + VFS_LIBRARY, [TABLE, SELECTION, FILE],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_reader(self):
        # TK-X64-ELF-WINDOW-001. The actual ticket selects each window.
        sample = fields(64, 56, 1) + row(3, 120, 4) + b"abc\0"
        self.compare_file(sample, """
alias is (41, 2)
pinned is state (share (live, ref))
held is state (seek (pinned, (ref, 120)))
a is start file
b is accept (a, window (held, (ref, limit, request a)))
c is accept (b, window (held, (alias, limit, request b)))
d is accept (c, window (held, (ref, limit, request c)))
after is take (held, (alias, none, 8, Some 2))
(request a, request b, request c, d, request d, for-lookup d, reply after)
""", [display(Some((1, 8, 41, 32, 26))), display(Some((2, 8, 41, 64, 56))),
             display(Some((3, 8, 41, 120, 4))), name(b"abc"), "None",
             display(Some((8, 41, b"abc"))), "FileData " + display((120, b"ab", 122))])

    def test_windows(self):
        # TK-VFS-IMMUTABLE-WINDOW-001. Missing observation versus EOF.
        self.compare_file(b"abcd", """
valid is Some (4, 8, 41, 1, 5)
stale is Some (4, 8, 42, 1, 5)
wrong is Some (4, 7, 41, 1, 5)
observed is window (live, (ref, 5, valid))
other is window (live, (ref, 5, wrong))
old is window (live, (ref, 5, stale))
limited is window (live, (ref, 4, valid))
empty-read is window (live, (ref, 5, Some (4, 8, 41, 1, 0)))
eof is window (live, (ref, 5, Some (4, 8, 41, 65534, 1)))
past is window (live, (ref, 5, Some (4, 8, 41, 65535, 1)))
negative is window (live, (ref, 5, Some (4, 8, 41, -1, 1)))
invalid is window (live, (ref, 5, Some (4, 8, 41, 1, -1)))
bad is window (live, (ref, 0, Some (4, 8, 41, 0, 0)))
(
  observed ticket, observed bytes, other bytes, old bytes, limited bytes,
  empty-read bytes, eof bytes, past bytes, negative bytes, invalid bytes, bad bytes
)
""", [display(item) for item in (
            Some((4, 8, 41, 1, 5)), Some(b"bcd"), None, None, None,
            Some(b""), Some(b""), None, None, None, None,
        )])

    def test_lifetime(self):
        self.compare_file(fields(64, 56, 1) + row(1, 0, 0), """
alias is (41, 2)
pinned is state (share (live, ref))
holding is state (drop (pinned, ref))
closed is state (drop (holding, alias))
a is start file
original is window (pinned, (ref, limit, request a))
old is window (holding, (ref, limit, request a))
remaining is window (holding, (alias, limit, request a))
gone is window (closed, (alias, limit, request a))
b is accept (a, remaining)
c is accept (b, window (holding, (alias, limit, request b)))
changed is start (8, 42)
unknown is start (9, 41)
(
  accept (a, old), accept (a, gone), b, c, request c,
  accept (changed, original), accept (unknown, original), accept (b, original),
  accept (c, remaining), accept (a, window (pinned, (ref, 25, request a)))
)
""", [UNKNOWN, UNKNOWN, table_read(1, 64), DIRECT, "None", *([UNKNOWN] * 5)])

    def test_truncated(self):
        self.compare_file(fields(64, 56, 1) + row(3, 120, 4) + b"ab\0", """
a is start file
observed is window (live, (ref, limit, request a))
b is accept (a, observed)
c is accept (b, window (live, (ref, limit, request b)))
d is accept (c, window (live, (ref, limit, request c)))
bad is begin (file, (64, 56, 2))
unrelated is begin (file, (500, 56, 1))
(
  accept (a, observed with (bytes is Some empty)),
  b, c, d, accept (bad, window (live, (ref, limit, request bad))),
  accept (unrelated, window (live, (ref, limit, request unrelated)))
)
""", [UNKNOWN, table_read(1, 64), name_read(120, 4), "ProgramError -5", FORMAT, FORMAT])

    def test_geometry_bytes(self):
        # Full-width fields at their actual relative offsets. The
        # retained file cannot serve the deliberately distant table.
        high = 2**40 + 64
        self.compare_file(fields(high, 56, 257), """
a is start file
original is window (live, (ref, limit, request a))
b is accept (a, original)
bad is original with (ticket is Some (1, 8, 41, 32, 25))
prior is original with (ticket is Some (2, 8, 41, 32, 26))
later is original with (ticket is Some (1, 8, 41, 33, 26))
(
  b, accept (b, window (live, (ref, limit, request b))),
  accept (a, bad), accept (a, prior), accept (a, later),
  start (0, 41), start (8, -1)
)
""", [table_read(257, high), *([UNKNOWN] * 6)])

    def test_owner(self):
        # A generated file with a reported size of zero is a different
        # backing kind, even with the same object and owner numbers.
        self.compare_file(b"abcd", """
snapshot is vfs immutable-file file-open-snapshot
payload is (empty append 120) append 121
generated is state (snapshot ((65535, 2), Some (41, 8, payload)))
ticket is Some (1, 8, 41, 0, 2)
no-ticket : Optional (Int, Int, Int, Int, Int) is None
missing is window (live, (ref, 2, no-ticket))
foreign is window (live, ((42, 1), 2, ticket))
rejected is window (generated, (ref, 2, ticket))
ordinary is window (live, (ref, 2, ticket))
(missing ticket, missing bytes, foreign bytes, rejected bytes, ordinary bytes)
""", ["None", "None", "None", "None", display(Some(b"ab"))])

    def test_lookup(self):
        bindings = []
        entry = self.bind_bytes(0, row(3, 500, 2), bindings)
        self.compare_program(bindings, f"""
a is begin (file, (88, 56, 1))
b is answer (a, (false, file, 88, 56, Some {entry}, none))
zero is (empty append 0) append 0
blank is answer (b, (true, file, 500, 2, Some zero, none))
failed is answer (b, (true, file, 500, 2, absent, Some -5))
stale is answer (b, (true, (8, 42), 500, 2, Some zero, none))
(blank, for-lookup blank, failed, for-lookup failed, stale, for-lookup stale)
""", [name(b""), display(Some((8, 41, b""))), "ProgramError -5", "None", UNKNOWN, "None"])

    def test_maximum(self):
        # 4096 bytes in the known record, with a short visible prefix.
        # Avoid a proportional literal and keep the compared reply small.
        bindings = []
        entry = self.bind_bytes(0, row(3, 500, 4096), bindings)
        bindings.append("part0 is (empty append 112) append 0")
        for index in range(1, 12):
            bindings.append(f"part{index} is part{index-1} concat part{index-1}")
        self.compare_program(bindings, f"""
a is begin (file, (88, 56, 1))
b is answer (a, (false, file, 88, 56, Some {entry}, none))
prefix is part11 select-index (0 .. 4095)
(
  b,
  answer (b, (true, file, 500, 4096, Some part11, none)),
  answer (b, (true, file, 500, 4096, Some (prefix append 112), none))
)
""", [name_read(500, 4096), name(b"p"), FORMAT])


if __name__ == "__main__":
    unittest.main()
