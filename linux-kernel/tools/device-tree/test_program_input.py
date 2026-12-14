"""TK-X64-EXEC-INSPECT-001. Ordinary program startup over invented data."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_interpreter import FILE
from test_exec_image import LIBRARIES, MODULES
from test_exec_lookup import CALLER, LINK, LOOKUP, SEARCH, START, TREE
from test_main_file import BACKING
from test_program_open import KEY, PENDING, QUERIES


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


def copied(size=64):
    return "CopiedRequest " + display((CALLER, (5, 41, size), bytes(1), b"", LINK + bytes(1)))


def failed(code):
    return "RequestError " + display((CALLER, code))


class ProgramInput(PublishedComparison):
    def compare_input(self, cases, setup="", *, source=PENDING, modules=MODULES):
        calls, expected = zip(*cases, strict=True)
        body = source + BACKING + COPY + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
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


if __name__ == "__main__":
    unittest.main()
