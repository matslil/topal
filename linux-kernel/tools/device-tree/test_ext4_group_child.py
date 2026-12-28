"""TK-EXT4-DESCENT-001. Follow synthetic directories across three block groups."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import ONES, marked
from test_ext4_descriptor import SEED
from test_ext4_directory import DirectoryComparison, record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_groups import GroupVolume
from test_ext4_inode import GENERATION, descriptor, inode, inode_seed
from test_ext4_iteration import plan


FOLDER = (*REGION[:4], 141, GENERATION, 1024, 0o755, 2)
FILE = (*REGION[:4], 75, GENERATION, 5, 0o555, 2)
ROOT_PAGE = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2) + record(141, b"bin", 2, 988))
ROOT_SEARCH = f"""
query is filesystems ext4 root-walk-read
advance is filesystems ext4 root-walk-return
failed? is filesystems ext4 root-walk-failed?
result is filesystems ext4 search-result
found? is filesystems ext4 member-found?
map-query is filesystems ext4 member-map-read
allocate is filesystems ext4 member-map-return
slot is filesystems ext4 member-read
inspect-target is filesystems ext4 member-target
folder-view is filesystems ext4 directory-view
file-view is filesystems ext4 member-view
path is filesystems ext4 target-path
descend is filesystems ext4 member-search
folder-id is {display(FOLDER)}
grant is Some folder-id
root-walk is filesystems ext4 grouped-root-search (done, bin)
root-map is advance ((root-walk, 17, 1024), Some (facts, 17, 25600, 1024, middle-bitmap))
root-end is advance ((root-map, 18, 1024), Some (facts, 18, 102400, 1024, root-page))
selected is allocate ((result root-end, 19, 8), Some (facts, 19, 45056, 8, last-inodes))
folder is inspect-target ((selected, 20, 256), Some (facts, 20, 49152, 256, directory))
child is descend (folder, (grant, sh))
"""
CHILD_SEARCH = """
child-map is advance ((child, 21, 1024), Some (facts, 21, 44032, 1024, last-bitmap))
child-end is advance ((child-map, 22, 1024), Some (facts, 22, 153600, 1024, child-page))
hit is result child-end
file-selected is allocate ((hit, 23, 8), Some (facts, 23, 26624, 8, middle-inodes))
member is inspect-target ((file-selected, 24, 256), Some (facts, 24, 30208, 256, file-data))
"""


def directory_page(current=141, parent=2, *, owner=141, number=75, name=b"sh", kind=1):
    return sealed_leaf(record(current, b".", 2) + record(parent, b"..", 2)
                       + record(number, name, kind, 988), inode_seed(owner, GENERATION))


class GroupChildComparison(GroupVolume):
    def tree(self, cases, extra, *, mapping=None, sectors=2, flags=0x80000,
             file_block=151, child_block=None, occupied=True, compatible=0x3C,
             root_block=ROOT_PAGE, directory_size=1024, extra_last=()):
        # The root uses block 100 in group 1. By default 'bin' selects inode
        # 141 in group 2. That directory uses block 150 and names inode
        # 75 in group 1. All three groups keep their bitmaps in group 0.
        middle = marked({65, 66, 100, 101}, first=65)
        last = marked({150, 151, *extra_last, *range(186, 193)}, first=129)
        middle_inodes = marked({11, 64} if occupied else {12, 64})
        last_inodes = marked({13, 14, 64})
        one = descriptor(1, bitmap=25, allocation=26, start=27, width=32,
                         bitmap_crc=crc32c(middle_inodes, SEED), block_crc=crc32c(middle, SEED))
        two = descriptor(2, bitmap=43, allocation=44, start=45, width=32,
                         bitmap_crc=crc32c(last_inodes, SEED), block_crc=crc32c(last, SEED))
        if mapping is None:
            mapping = leaf((0, 1, 150))
        child = inode(141, size=directory_size, sectors=sectors, flags=flags, mapping=mapping)
        item = inode(75, mode=0o100555, size=5, sectors=2, mapping=leaf((0, 1, file_block)))
        fields = {
            "one": one, "two": two, "middle-inodes": middle_inodes, "last-inodes": last_inodes,
            "middle-prefix": middle, "last-prefix": last, "bin": b"bin", "sh": b"sh",
            "directory": child, "file-data": item,
        }
        setup = "".join(self.bind(label, data) for label, data in fields.items())
        setup += DirectoryComparison.bind_block(self, "root-page", root_block)
        setup += DirectoryComparison.bind_block(self, "child-page", child_block or directory_page())
        self.volume(cases, setup + ONES + """
next is finish (start, Some (facts, 15, 2080, 32, one))
done is finish (next, Some (facts, 16, 2112, 32, two))
middle-bitmap is middle-prefix concat (ones9 select-index (8 .. 1024))
last-bitmap is last-prefix concat (ones9 select-index (8 .. 1024))
""" + extra, physical=100, changes={92: compatible})


class Ext4GroupChild(GroupChildComparison):
    def test_child(self):
        self.tree([
            ("folder-view folder", display(Some(FOLDER))),
            ("path folder", display(Some(b"bin"))),
            ("query (child, (21, 1024))", plan(21, 43)),
            ("query (child-map, (22, 1024))", plan(22, 150)),
            ("map-query (hit, (23, 8))", display(Some((REGION, (23, 26624, 8, 8))))),
            ("slot (file-selected, (24, 256))", display(Some((REGION, (24, 30208, 256, 256))))),
            ("path member", display(Some(b"bin/sh"))),
            ("file-view member", display(Some(FILE))),
            ("failed? (descend (member, (grant, sh)))", "true"),
        ], ROOT_SEARCH + CHILD_SEARCH)

    def test_grant_and_tickets(self):
        older = (*FOLDER[:5], GENERATION - 1, *FOLDER[6:])
        self.tree([
            ("failed? (descend (folder, (absent, sh)))", "true"),
            ("failed? (descend (folder, (Some stale, sh)))", "true"),
            ("failed? (descend (folder, (grant, bad-name)))", "true"),
            ("query (child, (21, 1024))", plan(21, 43)),
            ("query (child, (21, 1023))", "None"),
            *((f"query (child, ({ticket}, 1024))", "None") for ticket in range(11, 21)),
            ("query (child-map, (21, 1024))", "None"),
            ("map-query (hit, (16, 8))", "None"),
            ("map-query (hit, (20, 8))", "None"),
            ("map-query (hit, (22, 8))", "None"),
            ("slot (file-selected, (20, 256))", "None"),
            ("slot (file-selected, (23, 256))", "None"),
            ("slot (file-selected, (24, 256))", display(Some((REGION, (24, 30208, 256, 256))))),
        ], ROOT_SEARCH + CHILD_SEARCH + self.bind("bad-name", b"a/b") + f"""
absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
stale is {display(older)}
""")

    def test_directory_checks(self):
        # Seal every independent candidate, including the ones with
        # incorrect anchors. Only the last one uses the wrong seed.
        source = ROOT_SEARCH + CHILD_SEARCH
        cases = [("failed? child-end", "false")]
        for label, page in (("bad-self", directory_page(current=142)),
                            ("bad-parent", directory_page(parent=141)),
                            ("bad-seed", directory_page(owner=2))):
            source += DirectoryComparison.bind_block(self, label, page)
            source += (f"{label}-end is advance ((child-map, 22, 1024), "
                       f"Some (facts, 22, 153600, 1024, {label}))\n")
            cases.extend([(f"failed? {label}-end", "true"),
                          (f"found? (result {label}-end)", "None")])
        self.tree(cases, source)

    def test_visited(self):
        source = ROOT_SEARCH + CHILD_SEARCH
        cases = [("map-query (hit, (23, 8))", display(Some((REGION, (23, 26624, 8, 8)))))]
        for label, number in (("here", 141), ("ancestor", 2)):
            page = directory_page(number=number, kind=2)
            source += DirectoryComparison.bind_block(self, label, page)
            source += (f"{label}-end is advance ((child-map, 22, 1024), "
                       f"Some (facts, 22, 153600, 1024, {label}))\n")
            cases.extend([(f"map-query (result {label}-end, (23, 8))", "None"),
                          (f"found? (result {label}-end)", "None")])
        self.tree(cases, source)

    def test_child_reservations(self):
        # The first block alone would pass. Even an unwritten second
        # run cannot alias an ancestor or volume metadata.
        source = ROOT_SEARCH
        cases = [("query (child, (21, 1024))", plan(21, 43))]
        for label, count, block in (("parent", 1, 100), ("unwritten", 0x8001, 100),
                                    ("table", 1, 45), ("backup", 1, 65)):
            image = inode(141, size=1024, sectors=4, mapping=leaf((0, 1, 150), (1, count, block)))
            source += self.bind(label, image)
            source += (f"{label}-target is inspect-target ((selected, 20, 256), "
                       f"Some (facts, 20, 49152, 256, {label}))\n")
            cases.extend([(f"folder-view {label}-target", display(Some(FOLDER))),
                          (f"failed? (descend ({label}-target, (grant, sh)))", "true")])
        self.tree(cases, source)

    def test_missing(self):
        self.tree([
            ("failed? child-end", "false"),
            ("found? hit", "Some false"),
            ("map-query (hit, (23, 8))", "None"),
            ("file-view member", "None"),
        ], ROOT_SEARCH + CHILD_SEARCH, child_block=directory_page(name=b"no"))

    def test_unallocated(self):
        self.tree([
            ("map-query (hit, (23, 8))", display(Some((REGION, (23, 26624, 8, 8))))),
            ("found? file-selected", "None"),
            ("slot (file-selected, (24, 256))", "None"),
            ("path member", "None"),
        ], ROOT_SEARCH + CHILD_SEARCH, occupied=False)

    def test_child_data(self):
        # The file belongs to inode group 1 and uses data group 2.
        self.tree([
            *((f"request (reading, ({ticket}, 1024))", "None") for ticket in range(11, 25)),
            ("request (reading, (25, 1024))", plan(25, 43)),
            ("request (verified, (25, 1024))", "None"),
            ("request (verified, (26, 1024))", plan(26, 151)),
            ("result-bytes verified", "None"),
            ("result-bytes received", display(Some((0, b"hello")))),
        ], ROOT_SEARCH + CHILD_SEARCH + self.bind("data-head", b"helloTAIL") + """
payload is data-head concat (pad9 select-index (9 .. 1024))
read-file is filesystems ext4 file-read
request is filesystems ext4 file-request
reply is filesystems ext4 file-return
result-bytes is filesystems ext4 file-bytes
reading is read-file (member, (0, 5))
verified is reply ((reading, 25, 1024), Some (facts, 25, 44032, 1024, last-bitmap))
received is reply ((verified, 26, 1024), Some (facts, 26, 154624, 1024, payload))
""")

    def test_file_reservations(self):
        source = ROOT_SEARCH + CHILD_SEARCH + """
read-file is filesystems ext4 file-read
unavailable? is filesystems ext4 file-failed?
"""
        cases = [("unavailable? (read-file (member, (0, 5)))", "false")]
        view = (*FILE[:6], 2048, *FILE[7:])
        for label, block in (("root-alias", 100), ("parent-alias", 150), ("inode-table", 45)):
            image = inode(75, mode=0o100555, size=2048, sectors=4,
                          mapping=leaf((0, 1, 151), (1, 1, block)))
            source += self.bind(label, image)
            source += (f"{label}-target is inspect-target ((file-selected, 24, 256), "
                       f"Some (facts, 24, 30208, 256, {label}))\n")
            cases.extend([(f"file-view {label}-target", display(Some(view))),
                          (f"unavailable? (read-file ({label}-target, (0, 5)))", "true")])
        self.tree(cases, source)


if __name__ == "__main__":
    unittest.main()
