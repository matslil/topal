"""LK-PROC-ROOT-001. Synthetic directories and process numbers only."""

import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_namespace import BOOT


KEY = b"device-tree"
LIMIT = 4194304
END = 4194562
ROWS = [
    (1, 1, 4, b"."), (1, 2, 4, b".."),
    (31, 3, 4, b"sys"), (32, 4, 8, b"stat"), (65001, 256, 10, KEY),
    (40, 257, 10, b"self"), (41, 259, 10, b"thread-self"),
    (51, 330, 4, b"1"), (52, 1261, 4, b"72"), (53, END, 4, b"1003"),
]
INVENTORY = f"""
make-proc is linux boot-namespace boot-proc-root
proc-rows is linux boot-namespace boot-proc-rows
no-publication : Optional (Int, Int) is None
sys : List Int is {display(b"sys")}
stat-key : List Int is {display(b"stat")}
dt-key : List Int is {display(KEY)}
no-fixed : List (Int, Int, List Int) is Empty
no-groups : List (Int, Int) is Empty
static is no-fixed append (31, 4, sys) append (32, 8, stat-key)
registered is static append (65001, 10, dt-key)
visible is no-groups append (1, 51) append (72, 52) append (1003, 53)
inventory is (registered, 40, 41, visible)
mounted-proc is (7, 9, {LIMIT}, Some (65001, 101))
proc-view is make-proc (mounted-proc, inventory)
"""


class ProcDirectory(PublishedComparison):
    def compare_rows(self, caller, expected):
        self.compare_text(INVENTORY + caller, LINUX_LIBRARY, [BOOT], display(expected), check_file=True)

    def test_positions(self):
        self.compare_rows("proc-rows proc-view\n", Some(ROWS))

    def test_no_groups(self):
        # The last static entry and thread-self both cross a position gap.
        rows = [
            (1, 1, 4, b"."), (1, 2, 4, b".."),
            (31, 3, 4, b"sys"), (32, 256, 8, b"stat"),
            (40, 257, 10, b"self"), (41, END, 10, b"thread-self"),
        ]
        self.compare_rows(f"""
bare is make-proc ((7, 9, {LIMIT}, no-publication), (static, 40, 41, no-groups))
proc-rows bare
""", Some(rows))

    def test_boundary(self):
        # The process limit belongs to the selected configuration.
        rows = ROWS[:6] + [
            (41, 33025, 10, b"thread-self"), (51, 33026, 4, b"32767"),
        ]
        self.compare_rows("""
groups is no-groups append (32767, 51)
view is make-proc ((7, 9, 32768, Some (65001, 101)), (registered, 40, 41, groups))
proc-rows view
""", Some(rows))

    def reject(self, cases, setup=""):
        calls = ["proc-rows (make-proc (" + c + "))" for c in cases]
        self.compare_rows(setup + "(\n  " + ",\n  ".join(calls) + "\n)\n", (None,) * len(cases))

    def test_publication(self):
        self.reject([
            f"(7, 9, {LIMIT}, no-publication), inventory",
            f"(7, 9, {LIMIT}, Some (65002, 101)), inventory",
            f"(7, 9, {LIMIT}, Some (65001, 0)), inventory",
            "mounted-proc, (static, 40, 41, visible)",
            "mounted-proc, (wrong-kind, 40, 41, visible)",
            "mounted-proc, (no-fixed, 40, 41, visible)",
        ], "wrong-kind is static append (65001, 8, dt-key)\n")

    def test_inodes(self):
        self.reject([
            "mounted-proc, (registered, 40, 40, visible)",
            "mounted-proc, (registered, 40, 1, visible)",
            "mounted-proc, (registered, 40, 4294967296, visible)",
            "mounted-proc, (registered, 40, 31, visible)",
            "mounted-proc, (registered, 40, 41, visible append (1004, 65001))",
            "mounted-proc, (registered, 40, 41, visible append (1004, 51))",
        ])

    def test_groups(self):
        self.reject([
            "mounted-proc, (registered, 40, 41, no-groups append (0, 51))",
            "mounted-proc, (registered, 40, 41, visible append (1003, 54))",
            "mounted-proc, (registered, 40, 41, visible append (1002, 54))",
            f"mounted-proc, (registered, 40, 41, visible append ({LIMIT}, 54))",
            f"(7, 9, {LIMIT + 1}, Some (65001, 101)), inventory",
            "(7, 9, 1, Some (65001, 101)), inventory",
        ])

    def test_names(self):
        self.reject([
            "mounted-proc, (static append (33, 4, sys) append link, 40, 41, visible)",
            "mounted-proc, (static append (33, 4, stat-key) append link, 40, 41, visible)",
            "mounted-proc, (static append (33, 8, early) append link, 40, 41, visible)",
            "mounted-proc, (static append (33, 10, special) append link, 40, 41, visible)",
            "mounted-proc, (static append (33, 8, pid-name) append link, 40, 41, visible)",
            "mounted-proc, (static append (33, 8, slash) append link, 40, 41, visible)",
            "mounted-proc, (static append (33, 8, stat-key append 0) append link, 40, 41, visible)",
        ], f"""
link is (65001, 10, dt-key)
early : List Int is {display(b"star")}
special : List Int is {display(b"self")}
pid-name : List Int is {display(b"12345")}
slash : List Int is {display(b"stat/")}
""")

    def test_unsigned_order(self):
        names = [b"a\x7f", b"a\x80", b"b\x01"]
        expected = ROWS[:2] + [
            (11, 3, 8, names[0]), (12, 4, 8, names[1]), (13, 256, 8, names[2]),
            (40, 257, 10, b"self"), (41, 259, 10, b"thread-self"),
            (51, 4194561, 4, b"1"), (52, END, 4, b"4194303"),
        ]
        self.compare_rows(f"""
left : List Int is {display(names[0])}
middle : List Int is {display(names[1])}
right : List Int is {display(names[2])}
names is no-fixed append (11, 8, left) append (12, 8, middle) append (13, 8, right)
groups is no-groups append (1, 51) append (4194303, 52)
view is make-proc ((7, 9, {LIMIT}, no-publication), (names, 40, 41, groups))
proc-rows view
""", Some(expected))

    def test_components(self):
        self.reject([
            "mounted-proc, (registered append (99, 8, large), 40, 41, visible)",
            "mounted-proc, (registered append (99, 0, label), 40, 41, visible)",
            "mounted-proc, (registered append (99, 8, label append 256), 40, 41, visible)",
            "mounted-proc, (registered append (99, 10, reserved), 40, 41, visible)",
            "mounted-proc, (no-fixed append (9, 4, dot) append link, 40, 41, visible)",
            "mounted-proc, (no-fixed append (9, 4, dot append 46) append link, 40, 41, visible)",
        ], f"""
label : List Int is {display(b"a" * 16)}
reserved : List Int is {display(b"thread-self")}
dot : List Int is {display(b".")}
link is (65001, 10, dt-key)
twice is label concat label
four is twice concat twice
eight is four concat four
large is eight concat eight
""")

    def test_identity(self):
        self.reject([
            f"(0, 9, {LIMIT}, Some (65001, 101)), inventory",
            f"(7, 0, {LIMIT}, Some (65001, 101)), inventory",
            f"(7, 9, {LIMIT}, Some (65001, 101)), (registered append extra, 40, 41, visible)",
        ], f"""
name : List Int is {display(b"z" * 12)}
extra is (0, 8, name)
""")

    def test_registered_count(self):
        # Make 255 valid, increasing two-byte names from a 16 by 16
        # alphabet. Position 256 belongs to self, leaving 254 places.
        self.compare_rows("""
letters is fn (high : Int, low : Int) -> List Int
  empty : List Int is Empty
  empty append (80 + high) append (80 + low)

item is fn (i : Int) -> (Int, Int, List Int)
  (100 + i, 8, letters (i /% 16))

summary is fn (rows : Optional List (Int, Int, Int, List Int)) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  rows
    None then absent
    Some data then Some (data fold (0, 0, 0) { state, (inode, cookie, kind, key) } observe (state, cookie))

observe is fn ((index : Int, previous : Int, last : Int), cookie : Int) -> (Int, Int, Int)
  index = 255
    true then (index + 1, cookie, last)
    false then (index + 1, previous, cookie)

indices is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 254))
full is indices fold no-fixed { rows, i } rows append (item i)
excess is full append (item 254)
source is (7, 9, 4194304, no-publication)
accepted is make-proc (source, (full, 40, 41, no-groups))
refused is make-proc (source, (excess, 40, 41, no-groups))
(summary (proc-rows accepted), summary (proc-rows refused))
""", (Some((258, 256, END)), None))


if __name__ == "__main__":
    unittest.main()
