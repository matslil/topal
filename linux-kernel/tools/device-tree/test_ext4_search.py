"""TK-EXT4-SEARCH-001. Compare name search and iteration on invented records."""

import unittest

from test_device_tree import Some, display
from test_ext4_blocks import USED, marked
from test_ext4_descent import CHILD, directory
from test_ext4_directory import DirectoryComparison, record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, inode
from test_ext4_iteration import DATA_ONE, DATA_TWO, HEAD, MAP_ONE, MAP_TWO, TAIL, plan
from test_ext4_lookup import MEMBERS, ONE, LookupComparison, request
from test_ext4_walk import HISTORY, VERSION


class Ext4SearchPolicy(DirectoryComparison):
    show_stages = True

    def test_feature(self):
        setup = self.bind("name", b"bin") + """
iterate? is filesystems ext4-directory linear?
can-search? is filesystems ext4-directory searchable?
"""
        self.compare_directory([
            ("iterate? ((1024, 60, 66), (1024, 524288))", "false"),
            ("iterate? ((1024, 28, 66), (1024, 524288))", "true"),
            ("iterate? ((1024, 60, 66), (2048, 524288))", "true"),
            ("can-search? ((66, 524288), name)", "true"),
            ("can-search? ((64, 524288), name)", "false"),
            ("can-search? ((4162, 524288), name)", "false"),
            *[(f"can-search? ((66, {0x80000 | mask}), name)", "false")
              for mask in (0x800, 0x1000, 0x10000000, 0x40000000, 2**32)],
        ], setup)

    def test_match(self):
        rows = [(11, 24, 2, b"bin"), (13, 36, 1, b"shell"), (14, 48, 7, b"link")]
        setup = (self.bind_rows("rows", rows) + "\n" + self.bind_rows("again", rows + rows)
                 + "\nfind is filesystems ext4-directory search-starts\n")
        cases = []
        for i, (name, answer) in enumerate((
            (b"bin", "Some (true, 11, 4)"), (b"shell", "Some (true, 13, 8)"),
            (b"link", "Some (true, 14, 10)"), (b"Bin", "Some (false, 0, 0)"),
            (b"", "None"), (b".", "None"), (b"..", "None"),
            (b"bin/shell", "None"), (b"bin\0", "None"),
        )):
            setup += self.bind(f"name{i}", name)
            cases.append((f"find (rows, name{i})", answer))
        self.compare_directory(cases + [("find (again, name0)", "None")], setup)


SEARCH = """
list-root is filesystems ext4 root-walk
search is filesystems ext4 root-search
ask is filesystems ext4 root-walk-read
receive is filesystems ext4 root-walk-return
visible is filesystems ext4 root-walk-rows
failed? is filesystems ext4 root-walk-failed?
lookup is filesystems ext4 lookup-root
match-name is filesystems ext4 search-result
found? is filesystems ext4 member-found?
slot is filesystems ext4 member-read
start is search (entry, wanted)
"""


class SearchComparison(LookupComparison):
    show_stages = True

    def search(self, cases, extra="", *, name=b"bin", last=None, bits=MEMBERS, blocks=()):
        # 0x3c includes the compatible directory index feature. Neither
        # plain inode has an index flag. All positions are synthetic.
        used = USED.union(blocks)
        source = self.bind("wanted", name) + SEARCH
        source += self.bind_block("first", ONE if last is None else HEAD) + MAP_ONE + DATA_ONE
        root = None
        if last is not None:
            root = inode(mapping=leaf((0, 1, 25), (1, 1, 29)), size=2048, sectors=4)
            used.add(29)
            source += self.bind_block("second", last) + MAP_TWO + DATA_TWO
        self.small(cases, bits=bits, prefix=marked(used), compatible=0x3C, root=root,
                   extra=source + extra)

    def child(self, cases, extra="", *, data=None):
        item = inode(CHILD, size=1024, sectors=2, mapping=leaf((0, 1, 27)))
        source = self.bind("child-record", item) + self.bind("shell", b"shell") + f"""
inspect-target is filesystems ext4 member-target
find-child is filesystems ext4 member-search
parent-name is match-name read-one
child is inspect-target ((parent-name, 17, 256), Some (facts, 17, 10752, 256, child-record))
grant is {display(Some(VERSION))}
"""
        if data is not None:
            source += self.bind_block("child-data", data) + """
pending is find-child (child, (grant, shell))
checked is receive ((pending, 18, 1024), Some (facts, 18, 3072, 1024, bitmap))
done is receive ((checked, 19, 1024), Some (facts, 19, 27648, 1024, child-data))
file is match-name done
"""
        self.search(cases, source + extra, blocks=(27,))


class Ext4Search(SearchComparison):
    def test_root(self):
        self.search([
            ("failed? (list-root entry)", "true"),
            ("ask (start, (15, 1024))", plan(15, 3)),
            ("found? (match-name mapped-one)", "None"),
            ("visible read-one", "None"),
            ("found? (lookup (read-one, wanted))", "None"),
            ("found? (lookup (read-one, alt))", "None"),
            ("found? chosen", "Some true"),
            ("slot (chosen, (16, 256))", "None"),
            ("slot (chosen, (17, 256))", request(11, 17)),
            ("ask (read-one, (17, 1024))", "None"),
        ], self.bind("alt", b"alt") + "chosen is match-name read-one\n")

    def test_absent(self):
        self.search([
            ("found? (match-name start)", "None"),
            ("found? (match-name read-one)", "Some false"),
            ("visible read-one", "None"),
            ("slot (match-name read-one, (17, 256))", "None"),
        ], name=b"Bin")

    def test_unallocated(self):
        self.search([
            ("failed? read-one", "false"),
            ("found? (match-name read-one)", "None"),
        ], bits=marked({2, 13}))

    def test_indexed(self):
        indexed = inode(size=1024, sectors=2, flags=0x81000, mapping=leaf((0, 1, 25)))
        self.small([
            ("failed? start", "true"),
            ("ask (start, (15, 1024))", "None"),
            ("found? (match-name start)", "None"),
        ], root=indexed, bits=MEMBERS, extra=self.bind("wanted", b"bin") + SEARCH)

    def test_invalid(self):
        self.small([
            ("failed? start", "false"),
            ("failed? (search (entry, empty))", "true"),
            ("failed? (search (entry, dot))", "true"),
            ("failed? (search (entry, wanted append 47))", "true"),
            ("found? (match-name (list-root entry))", "None"),
        ], bits=MEMBERS, compatible=0x1C, extra=self.bind("wanted", b"bin") + SEARCH + """
empty : List Int is Empty
dot is empty append 46
""")

    def test_complete(self):
        self.search([
            ("found? (match-name read-one)", "None"),
            ("ask (read-one, (17, 1024))", plan(17, 3)),
            ("visible read-two", "None"),
            ("found? (match-name read-two)", "Some true"),
            ("slot (match-name read-two, (19, 256))", request(11, 19)),
        ], last=TAIL)

    def test_duplicate(self):
        self.search([
            ("found? (match-name read-one)", "None"),
            ("failed? read-two", "true"),
            ("found? (match-name read-two)", "None"),
        ], last=sealed_leaf(record(13, b"bin", 1, 1012)))

    def test_child(self):
        self.child([
            ("ask (pending, (17, 1024))", "None"),
            ("ask (pending, (18, 1024))", plan(18, 3)),
            ("ask (checked, (19, 1024))", plan(19, 27)),
            ("found? (match-name checked)", "None"),
            ("visible done", "None"),
            ("found? (lookup (done, shell))", "None"),
            ("found? file", "Some true"),
            ("refusals", display([True] * 9 + [False])),
            ("slot (file, (20, 256))", request(13, 20)),
        ], HISTORY, data=directory())

    def test_grant(self):
        # Use the same search call for the missing and stale grants,
        # malformed name and working control. Keep each result visible.
        stale = (*VERSION[:5], GENERATION + 1, *VERSION[6:])
        self.child([
            ("filesystems ext4 directory-view child", display(Some(VERSION))),
            ("failed? (filesystems ext4 member-walk (child, grant))", "true"),
            ("refusals", display([True, True, True, False])),
        ], f"""
absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
old is {display(Some(stale))}
inputs : List (Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int), List Int) is Empty
missing is inputs append (absent, shell)
outdated is missing append (old, shell)
invalid is outdated append (grant, shell append 47)
control is invalid append (grant, shell)
answers : List Boolean is Empty
refusals is control fold answers {{ results, pair }} results append (failed? (find-child (child, pair)))
""")

    def test_target(self):
        # A regular-file hint cannot override the delivered inode mode.
        item = inode(13, generation=76)
        meta = (4, 0o40755, 2, 4096, 0x80000, 76)
        self.child([
            ("filesystems ext4 target-info object", display(Some((b"shell", 13, 8, meta)))),
            ("filesystems ext4 target-path child", display(Some(b"bin"))),
            ("filesystems ext4 target-path object", display(Some(b"bin/shell"))),
            ("filesystems ext4 member-view object", "None"),
        ], self.bind("record", item) + """
object is inspect-target ((file, 20, 256), Some (facts, 20, 11264, 256, record))
""", data=directory())

    def test_alias(self):
        # A listing can also supply the selection. Both names refer to
        # one slot. Only the completed lookup determines the suffix.
        self.selected([
            ("path main", display(Some(b"shell"))),
            ("path alias", display(Some(b"alt"))),
            ("path missing", "None"),
        ], self.bind("record", inode(13)) + """
path is filesystems ext4 target-path
inspect-target is filesystems ext4 member-target
received is Some (facts, 17, 11264, 256, record)
main is inspect-target ((selected, 17, 256), received)
alias is inspect-target ((lookup (complete, alt), 17, 256), received)
missing is inspect-target ((lookup (complete, other), 17, 256), received)
""")


if __name__ == "__main__":
    unittest.main()
