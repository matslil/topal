"""TK-VFS-RANGE-MAIN-001. A private file over synthetic mount observations."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_exec_lookup import CALLER, LIBRARIES, LOOKUP, TREE
from test_immutable_file import FILE
from test_program_mount import CHECK, MOUNTED, SUBMITTED
from test_search_member import BACKING


KEY = (*CHECK, 41)
OPEN = display(Some(KEY))
NONE = "NoRangeMain"


def selection(key):
    source, spelling, *file = key
    variable = {SUBMITTED: "name", b"ld": "suffix"}[spelling]
    return f"Some ({display(source)}, {variable}, {', '.join(map(str, file))})"


PRIVATE = """
acquire is vfs immutable-file range-open-main
identity is vfs immutable-file range-main-key
drop is vfs immutable-file range-release-main
owner is (confirmed is approved, query is prior, view is backing, maximum is 4096, capacity is 256)
main is acquire ((member, approved), owner)
closed is drop main
"""
SAMPLE = f"""
pin is vfs immutable-file range-pin-member
name : List Int is {display(SUBMITTED)}
suffix : List Int is {display(b"ld")}
origin is Some (31, 7, name)
prior is (7, suffix, true, 39)
backing is {display(BACKING)}
storage is (10, 11, 1024, 2)
times is (0, 0, 0, 0, 0, 0)
seen is Some (prior, 8, backing, storage, times)
member is pin (seen, Some (origin, prior, 8, backing, 101))
approved is {selection(KEY)}
""" + PRIVATE


class MainComparison(PublishedComparison):
    show_stages = True

    def compare_main(self, cases, setup="", *, source=SAMPLE, libraries=VFS_LIBRARY, modules=(FILE,)):
        calls, expected = zip(*cases, strict=True)
        body = source + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, libraries, modules, "(" + ", ".join(expected) + ")", check_file=True)


class RangeMain(MainComparison):
    def test_acquire(self):
        source = MOUNTED + "approved is selection opening\n" + PRIVATE
        self.compare_main([
            ("identity main", OPEN),
            ("request-copy target", display(Some((101, 41, 5)))),
            ("request-copy filename", display(SUBMITTED + bytes(1))),
            ("changed target", "None"),
            ("acquire ((member, refused), owner)", NONE),
            ("closed", "RangeMainReleased"),
            ("identity closed", "None"),
            ("finished target", "None"),
            ("drop closed", NONE),
        ], """
copy is startup lookup program-input
request-copy is copy ((opening, identity main), (caller, 8192, 8192))
changed is copy ((opening, identity main), (other, 8192, 8192))
finished is copy ((opening, identity closed), (caller, 8192, 8192))
refused is selection (finish ((target, caller), refuse))
""", source=source, libraries=LIBRARIES, modules=(LOOKUP, FILE, TREE))

    def test_storage(self):
        edits = ["maximum is 4", "capacity is 0", "confirmed is absent", "query is (8, suffix, true, 39)",
                 "query is (7, name, true, 39)", "query is (7, suffix, false, 39)", "query is (7, suffix, true, 38)"]
        for i, value in enumerate(BACKING):
            changed = (*BACKING[:i], value + 1, *BACKING[i + 1:])
            edits.append("view is " + display(changed))
        self.compare_main([
            *((f"acquire ((member, approved), owner with ({edit}))", NONE) for edit in edits),
            ("acquire ((member, absent), owner)", NONE),
            ("identity main", OPEN),
        ], """
absent : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int) is None
""")

    def test_approval(self):
        changed = []
        for i, value in enumerate(CALLER):
            source = (*CALLER[:i], value + 1, *CALLER[i + 1:])
            changed.append((source, *KEY[1:]))
        for i, replacement in enumerate((b"ld", 13, 6, 0o644, 42), start=1):
            changed.append((*KEY[:i], replacement, *KEY[i + 1:]))
        self.compare_main([
            *((f"acquire ((member, approved), owner with (confirmed is {selection(key)}))", NONE)
              for key in changed),
            ("identity main", OPEN),
        ])

    def test_member(self):
        # Even two agreeing reports must match the pinned regular member.
        bad = [(CALLER, b"ld", *KEY[2:]), ((32, *CALLER[1:]), *KEY[1:]),
               (*KEY[:2], 13, *KEY[3:]), (*KEY[:3], 6, *KEY[4:]), (*KEY[:4], 420, 41), (*KEY[:5], 0)]
        self.compare_main([
            *((f"acquire ((member, {selection(key)}), owner with (confirmed is {selection(key)}))", NONE)
              for key in bad),
            ("acquire ((directory, approved), owner)", NONE),
            ("acquire ((missing, approved), owner)", NONE),
            ("identity vacant", display(Some((*KEY[:3], 0, *KEY[4:])))),
            ("drop vacant", "RangeMainReleased"),
        ], f"""
directory is pin (Some (prior, 4, backing, storage, times), Some (origin, prior, 4, backing, 101))
missing is pin (seen, Some (origin, prior, 4, backing, 101))
zero is {display((*BACKING[:6], 0, *BACKING[7:]))}
small is pin (Some (prior, 8, zero, (10, 11, 1024, 0), times), Some (origin, prior, 8, zero, 101))
short is {selection((*KEY[:3], 0, *KEY[4:]))}
vacant is acquire ((small, short), owner with (confirmed is short, view is zero))
""")


if __name__ == "__main__":
    unittest.main()
