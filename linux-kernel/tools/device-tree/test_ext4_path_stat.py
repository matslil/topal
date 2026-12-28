"""TK-EXT4-STAT-PATH-001. Observe invented ext4 members without an open."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import USED, marked
from test_ext4_component_continue import CHILD, FILE, FOLDER, ROOT
from test_ext4_component_load import LOAD, PAGE, RECORD
from test_ext4_descent import directory
from test_ext4_extents import leaf
from test_ext4_follow import NAMES
from test_ext4_inode import GENERATION, inode
from test_ext4_iteration import plan
from test_ext4_link import link_inode
from test_ext4_lookup import MEMBERS, ONE, LookupComparison


START = """
start-stat is filesystems ext4 stat-root
request is filesystems ext4 component-stat-request
descend is filesystems ext4 component-stat-descend
opening is filesystems ext4 component-delegation
root-grant is Some (q, root-id)
walk is start-stat (entry, (Some q, root-grant))
initial is begin (walk, budget)
"""
END = """
complete is accept (found, (waiting is false, delivered is Some (facts, 20, 11264, 256, file-data)))
"""
OBSERVE = """
inspect-stat is filesystems ext4 component-stat
stat-fields is filesystems ext4 path-stat-fields
stat-error is filesystems ext4 path-stat-error
no-grant : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
stat-codes is (-2, -20)
other is (7, path, true, 3)
"""


class StatComparison(LookupComparison):
    show_stages = True

    def compare_path(self, cases, extra="", *, path=b"bin//shell", stop=21,
                     block=ONE, follow=False, allowance=3, file_id=FILE, mount=7):
        setup = self.bind("path", path) + self.bind_block("first", block)
        setup += LOAD + f"""
q is ({mount}, path, {display(follow)}, {allowance})
budget is (15, {stop}, 1024)
root-id is {display(ROOT)}
folder-id is {display(FOLDER)}
file-id is {display(file_id)}
""" + START + PAGE
        self.root_entry(cases, bits=MEMBERS, prefix=marked(USED | {27, 30}), extra=setup + extra)

    def folder(self, *, sectors=2, flags=0x80000):
        item = inode(11, size=1024, sectors=sectors, flags=flags, mapping=leaf((0, 1, 27)))
        return self.bind("directory", item) + RECORD

    def child(self, *, mode=0o644, size=5):
        item = inode(13, mode=0o100000 | mode, size=size, sectors=2, mapping=leaf((0, 1, 30)))
        return (self.folder() + self.bind_block("second", directory())
                + self.bind("file-data", item) + CHILD + END)


class Ext4PathStat(StatComparison):
    def test_child(self):
        request = display(Some((7, b"bin//shell", False, 3)))
        self.compare_path([
            ("query initial", plan(15, 3)),
            ("request searched", "None"),
            ("request done", request),
            ("opening done", "None"),
            ("query child", plan(18, 3)),
            ("query checked", plan(19, 27)),
            ("query found", display(Some((REGION, (20, 11264, 256, 1024))))),
            ("phase complete", "ComponentReady"),
            ("request complete", request),
            ("opening complete", "None"),
            ("filesystems ext4 target-path (target complete)", display(Some(b"bin/shell"))),
            ("filesystems ext4 member-view (target complete)", display(Some(FILE))),
            ("query (descend (complete, Some (q, file-id)))", "None"),
        ], self.child())

    def test_admission(self):
        unavailable = "ComponentUnavailable"
        self.compare_path([
            ("phase (begin (wrong-root, budget))", unavailable),
            ("phase (begin (changed, budget))", unavailable),
            ("phase (begin (invalid, budget))", unavailable),
            ("phase (begin (negative, budget))", unavailable),
            ("phase (begin (ungranted, budget))", unavailable),
            ("phase (descend (done, Some (q, root-id)))", unavailable),
            ("phase (descend (done, Some (renamed, folder-id)))", unavailable),
            ("phase (descend (done, Some (policy, folder-id)))", unavailable),
            ("phase (descend (done, Some (allowance, folder-id)))", unavailable),
            ("phase (descend (cancel searched, Some (q, folder-id)))", unavailable),
            ("phase (descend (independent, Some (q, folder-id)))", unavailable),
            ("request independent", "None"),
            ("request done", display(Some((7, b"bin//shell", False, 3)))),
            ("query (descend (done, Some (q, folder-id)))", plan(18, 3)),
        ], self.folder() + self.bind("shorter", b"bin/shell") + self.bind("name", b"bin") + """
other is (8, path, false, 3)
renamed is (7, shorter, false, 3)
policy is (7, path, true, 3)
allowance is (7, path, false, 2)
no-owner is (0, path, false, 3)
bad is (7, path, false, -1)
absent : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
wrong-root is start-stat (entry, (Some q, Some (q, folder-id)))
changed is start-stat (entry, (Some other, root-grant))
invalid is start-stat (entry, (Some no-owner, Some (no-owner, root-id)))
negative is start-stat (entry, (Some bad, Some (bad, root-id)))
ungranted is start-stat (entry, (Some q, absent))
plain is begin (filesystems ext4 root-search (entry, name), budget)
independent is accept (accept (accept (plain, mask), page), receipt)
""")

    def test_exhaustion(self):
        self.compare_path([
            ("phase done", "ComponentReady"),
            ("request done", display(Some((7, b"bin//shell", False, 3)))),
            ("phase (descend (done, Some (q, folder-id)))", "ComponentUnavailable"),
        ], self.folder(), stop=18)

    def test_observe(self):
        request = (7, b"bin//shell", False, 3)
        details = (request, 8, FILE, (0, 0, 1024, 2), (0, 0, 0, 0, 0, 0))
        self.compare_path([
            ("stat-fields received", display(Some(details))),
            ("stat-error (received, stat-codes)", "None"),
            ("inspect-stat ((complete, Some other), (Some file-id, true))", "UnavailablePathStat"),
            ("inspect-stat ((complete, Some q), (Some folder-id, true))", "UnavailablePathStat"),
            ("inspect-stat ((complete, Some q), (no-grant, true))", "UnavailablePathStat"),
            ("inspect-stat ((complete, Some q), (Some file-id, false))", "UnavailablePathStat"),
            ("inspect-stat ((done, Some q), (Some folder-id, true))", "UnavailablePathStat"),
            ("inspect-stat ((found, Some q), (Some file-id, true))", "UnavailablePathStat"),
        ], self.child() + OBSERVE + """
received is inspect-stat ((complete, Some q), (Some file-id, true))
""")

    def test_program_file(self):
        # TK-DEC-573. Retain the completed lookup. The private owner
        # supplies a separate description and a fresh block ticket grant.
        version = (*FILE[:7], 0o755, FILE[8])
        older = (*version[:5], version[5] - 1, *version[6:])
        payload = self.bind_block("payload", b"abcdeTAIL" + bytes(1015))
        denied = [
            "retain (found, (permit, true))", "retain (cancel found, (permit, true))",
            "retain (complete, (permit, false))", "retain (complete, (absent, true))",
            "retain (complete, (Some (q, 0, file-id), true))",
            "retain (complete, (Some (q, 41, older), true))",
            "retain (complete, (Some ((8, path, true, 3), 41, file-id), true))",
            "retain (complete, (Some ((7, path, true, 2), 41, file-id), true))",
            "retain (complete, (Some ((7, path, false, 3), 41, file-id), true))",
        ]
        self.compare_path([
            ("opening complete", "None"),
            ("request complete", display(Some((7, b"bin//shell", True, 3)))),
            *((call, "NoProgramFile") for call in denied),
            ("select-block (load ((held, none), tickets))", "None"),
            ("select-block (load ((held, Some (42, file-id, 0, 5)), tickets))", "None"),
            ("select-block (load ((held, Some (41, older, 0, 5)), tickets))", "None"),
            ("select-block (load ((held, Some (41, file-id, 1, 5)), tickets))", "None"),
            ("select-block (load ((held, window), (20, 25, 1024)))", "None"),
            ("select-block (load ((held, window), (21, 25, 1023)))", "None"),
            ("select-block planned", plan(21, 3)),
            ("select-block content", plan(22, 30)),
            ("piece ready", display(Some((version, 0, b"abcde")))),
            ("filesystems ext4 file-collection-reply accepted",
             display((Some((41, 0, 5)), Some((version, 0, b"abcde")), None))),
            ("select-block (again (accepted, Some (41, file-id, 2, 1)))", plan(23, 3)),
            ("select-block (again (accepted, Some (42, file-id, 2, 1)))", "None"),
            ("select-block (again (rejected, window))", "None"),
        ], self.child(mode=0o755) + payload + f"""
retain is filesystems ext4 component-program-file
load is filesystems ext4 program-file-load
select-block is filesystems ext4 file-load-request
deliver is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
collect-piece is filesystems ext4 file-load-collect
again is filesystems ext4 file-collection-next
older is {display(older)}
absent : Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
none : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
permit is Some (q, 41, file-id)
held is retain (complete, (permit, true))
tickets is (21, 25, 1024)
window is Some (41, file-id, 0, 5)
planned is load ((held, window), tickets)
content is deliver (planned, (waiting is false, delivered is Some (facts, 21, 3072, 1024, bitmap)))
ready is deliver (content, (waiting is false, delivered is Some (facts, 22, 30720, 1024, payload)))
no-more : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
accepted is collect-piece (ready, (Some (41, 0, 5), piece ready, no-more))
rejected is collect-piece (ready, (Some (42, 0, 5), piece ready, no-more))
""", follow=True, file_id=version)

    def test_program_nofollow(self):
        self.compare_path([
            ("phase complete", "ComponentReady"),
            ("request complete", display(Some((7, b"bin//shell", False, 3)))),
            ("filesystems ext4 component-program-file (complete, (Some (q, 41, file-id), true))",
             "NoProgramFile"),
        ], self.child())

    def test_program_directory(self):
        self.compare_path([
            ("phase done", "ComponentReady"),
            ("filesystems ext4 component-program-file (done, (Some (q, 41, folder-id), true))",
             "NoProgramFile"),
        ], self.folder(), path=b"bin", follow=True)

    def test_program_trailing(self):
        self.compare_path([
            ("phase complete", "ComponentReady"),
            ("filesystems ext4 component-program-file (complete, (Some (q, 41, file-id), true))",
             "NoProgramFile"),
        ], self.child(), path=b"bin//shell/", follow=True)

    def compare_directory(self, path, *, supported=True, **options):
        # TK-DEC-560. The inode is the last available ticket.
        request = (7, path, False, 3)
        details = (request, 4, FOLDER, (0, 0, 1024, 2), (0, 0, 0, 0, 0, 0))
        self.compare_path([
            ("phase done", "ComponentReady"),
            ("request done", display(Some(request))),
            ("stat-fields received", display(Some(details)) if supported else "None"),
            ("stat-error (received, stat-codes)", "None"),
            ("inspect-stat ((done, Some q), (Some file-id, true))", "UnavailablePathStat"),
            ("inspect-stat ((done, Some q), (no-grant, true))", "UnavailablePathStat"),
            ("inspect-stat ((done, Some q), (Some folder-id, false))", "UnavailablePathStat"),
            ("inspect-stat ((done, Some other), (Some folder-id, true))", "UnavailablePathStat"),
        ], self.folder(**options) + OBSERVE + """
received is inspect-stat ((done, Some q), (Some folder-id, true))
""", path=path, stop=18)

    def test_directory(self):
        self.compare_directory(b"bin")

    def test_directory_slashes(self):
        self.compare_directory(b"bin///")

    def test_directory_dot(self):
        self.compare_directory(b"bin//.", supported=False)

    def test_directory_unallocated(self):
        self.compare_directory(b"bin", sectors=0, supported=False)

    def test_directory_flags(self):
        self.compare_directory(b"bin", flags=0x81000, supported=False)

    def compare_link(self, path, *, follow=False, allowance=0, text=b"busybox", selected=False):
        # TK-DEC-564. Ticket 17 is the link inode. There is no ticket
        # for the target, even when the name is present in the same block.
        request = (7, path, follow, allowance)
        link = (*REGION[:4], 13, GENERATION, len(text), 0o777, 1)
        details = (request, 10, link, (0, 0, 1024, 0), (0,) * 6)
        stale = (*link[:5], GENERATION + 1, *link[6:])
        self.compare_path([
            ("phase done", "ComponentReady"),
            ("request done", display(Some(request))),
            ("query done", "None"),
            ("opening done", "None"),
            ("stat-fields received", display(Some(details)) if selected else "None"),
            ("stat-error (received, stat-codes)", "None"),
            ("inspect-stat ((done, Some q), (Some stale-id, true))", "UnavailablePathStat"),
            ("inspect-stat ((done, Some q), (Some link-id, false))", "UnavailablePathStat"),
            ("inspect-stat ((done, Some q), (no-grant, true))", "UnavailablePathStat"),
            ("inspect-stat ((done, Some changed), (Some link-id, true))", "UnavailablePathStat"),
        ], self.bind("link-data", link_inode(text, flags=0xC0)) + OBSERVE + f"""
link-id is {display(link)}
stale-id is {display(stale)}
changed is (7, path, {display(not follow)}, {allowance})
done is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, link-data)))
received is inspect-stat ((done, Some q), (Some link-id, true))
""", path=path, stop=18, block=NAMES, follow=follow, allowance=allowance)

    def test_link(self):
        self.compare_link(b"sh", selected=True)

    def test_link_missing_target(self):
        self.compare_link(b"sh", text=b"x" * 59, selected=True)

    def test_link_follow(self):
        self.compare_link(b"sh", follow=True, allowance=1)

    def test_link_slash(self):
        self.compare_link(b"sh/", allowance=1)

    def test_link_middle(self):
        self.compare_link(b"sh/other", allowance=1)

    def test_link_text(self):
        self.compare_link(b"sh", text=b"bad\0end")

    def test_not_directory(self):
        data = inode(13, mode=0o100644, size=5, sectors=2, mapping=leaf((0, 1, 30)))
        self.compare_path([
            ("base-error", "StatBaseFile"),
            ("stat-fields base-error", "None"),
            ("stat-error (base-error, stat-codes)", "Some -20"),
            ("inspect-stat ((done, Some q), (Some file-id, true))", "UnavailablePathStat"),
            ("inspect-stat ((done, Some other), (no-grant, true))", "UnavailablePathStat"),
        ], self.bind("file-data", data) + OBSERVE + """
done is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, file-data)))
base-error is inspect-stat ((done, Some q), (no-grant, true))
""", path=b"shell/")

    def test_miss(self):
        self.compare_path([
            ("phase searched", "ComponentMissing"),
            ("request mapped", "None"),
            ("request searched", display(Some((7, b"lost/child", False, 3)))),
            ("opening searched", "None"),
            ("filesystems ext4 missed-open (miss searched)", "None"),
            ("request (accept (mapped, failure))", "None"),
            ("request (cancel mapped)", "None"),
            ("query searched", "None"),
            ("stat-error (absent-file, stat-codes)", "Some -2"),
            ("stat-fields absent-file", "None"),
            ("inspect-stat ((searched, Some other), (no-grant, true))", "UnavailablePathStat"),
            ("inspect-stat ((searched, Some q), (Some file-id, true))", "UnavailablePathStat"),
            ("inspect-stat ((mapped, Some q), (no-grant, true))", "UnavailablePathStat"),
            ("inspect-stat ((cancel mapped, Some q), (no-grant, true))", "UnavailablePathStat"),
        ], OBSERVE + """
absent-file is inspect-stat ((searched, Some q), (no-grant, true))
""", path=b"lost/child")


if __name__ == "__main__":
    unittest.main()
