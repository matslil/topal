"""LK-X64-ELF-001. Interpreter selection on invented metadata and names."""

import struct
import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display


SELECTION = KERNEL / "kernel/policy/elf-interpreter.t"
TABLE = KERNEL / "kernel/arch/x86_64/linux/elf64-programs.t"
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
file is (8, 41)
absent : Optional List Int is None
none : Optional Int is None
"""
UNKNOWN = "MissingProgramEvidence"
FORMAT = "ProgramError -8"
DIRECT = "NoProgramName (8, 41)"


def row(kind, offset, size):
    # One metadata record. Distinct ignored fields detect wrong offsets.
    return struct.pack("<II6Q", kind, 6, offset, 11, 12, size, 13, 16)


def table_read(count, offset=88):
    return "ReadProgramTable " + display(((8, 41), offset, count * 56))


def name_read(offset, size):
    return "ReadProgramName " + display(((8, 41), offset, size))


def name(value):
    return "ProgramName " + display(((8, 41), value))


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
(a, b, c, d, e)
""", [table_read(1), DIRECT, table_read(2), name_read(500, 4), name(b"ldx")])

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


if __name__ == "__main__":
    unittest.main()
