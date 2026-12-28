"""TK-EXT4-PROGRAM-MAP-001. Prepare a private file from synthetic block replies."""

import unittest

from test_device_tree import Some, display
from test_ext4_extents import leaf
from test_ext4_indexed_file import external
from test_ext4_inode import inode
from test_ext4_interpreter import VIEW
from test_ext4_iteration import plan
from test_ext4_renewal import OBSERVE
from test_ext4_storage import IDLE_CALLS, STORAGE_SOURCE, refusals
from test_ext4_storage_pair import PAIR, RootFileComparison
from test_ext4_tree import TREE, index


PREPARE = """
prepare-map is filesystems ext4 program-idle-index
index-phase is filesystems ext4 program-index-phase
ask-index is filesystems ext4 program-index-request
advance-index is filesystems ext4 program-index-return
cancel-index is filesystems ext4 cancel-program-index
finish-index is filesystems ext4 program-index-finish
need is filesystems ext4 program-idle-demand
primary-id is (101, 41)
job is (primary-id, (0, 120))
original is store (provider, (101, 18, 22, 1024))
held is as-idle original
started is prepare-map ((held, single), primary-id)
bitmap-reply is (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap))
node-reply is (waiting is false, delivered is Some (facts, 19, 27648, 1024, child))
allocated is advance-index (started, bitmap-reply)
completed is advance-index (allocated, node-reply)
ready is finish-index (completed, single)
"""


PAIRED = PAIR + """
peer-id is (101, 42)
peer-job is (peer-id, (0, 120))
pair-files is as-idle (join-files (original, second-store))
peer-start is prepare-map ((pair-files, both), peer-id)
peer-map is advance-index (peer-start, (waiting is false, delivered is Some (facts, 25, 3072, 1024, bitmap)))
peer-done is advance-index (peer-map, (waiting is false, delivered is Some (facts, 26, 27648, 1024, child)))
peer-ready is finish-index (peer-done, both)
main-start is prepare-map ((peer-ready, both), primary-id)
main-map is advance-index (main-start, bitmap-reply)
main-done is advance-index (main-map, node-reply)
pair-ready is finish-index (main-done, both)
"""


class IndexedProgramComparison(RootFileComparison):
    libraries = ""
    sources = ()

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + self.libraries, [*modules, TREE, *self.sources],
                             answer, check_file=check_file)

    def compare_indexed(self, cases, extra="", *, owner=13, inline=False, observation=OBSERVE):
        mapping = leaf((0, 1, 30)) if inline else index((0, 27))
        data = inode(13, mode=0o100555, size=120, sectors=2 if inline else 4, mapping=mapping)
        setup = self.bind("data", data) + self.bind("child", external([(0, 1, 30)], owner=owner))
        setup += """
complete is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, data)))
no-ranges : List (Int, Int) is Empty
invalid is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, no-ranges))
""" + STORAGE_SOURCE + IDLE_CALLS + observation + PREPARE + extra
        control = ("filesystems ext4-tree tree-request invalid", "None")
        self.compare_path([control, *cases], setup, path=b"shell", stop=18, mount=8,
                          follow=True, allowance=40, file_id=VIEW)


class IndexedProgram(IndexedProgramComparison):
    def test_map(self):
        demand = display(Some((101, 41, 20, 22, 2)))
        self.compare_indexed([
            ("need ((held, single), job)", "None"),
            ("index-phase started", "ProgramIndexWaiting"),
            ("ask-index started", plan(18, 3)),
            ("ask-index (advance-index (started, waiting))", plan(18, 3)),
            ("ask-index allocated", plan(19, 27)),
            ("idle-versions (finish-index (allocated, single), single)", "Empty"),
            ("index-phase completed", "ProgramIndexReady"),
            ("ask-index completed", "None"),
            ("need ((ready, single), job)", demand),
            ("ask-index again", "None"),
            ("need ((finish-index (again, single), single), job)", demand),
            *refusals("renew ((restore-files ready, single), (primary-id, (20, 22), (18, 20)))"),
        ], """
again is prepare-map ((ready, single), primary-id)
""")

    def test_refusals(self):
        self.compare_indexed([
            ("index-phase (prepare-map ((held, both), primary-id))", "ProgramIndexUnavailable"),
            ("index-phase (prepare-map ((held, single), (102, 41)))", "ProgramIndexUnavailable"),
            ("index-phase (prepare-map ((held, single), (101, 42)))", "ProgramIndexUnavailable"),
            ("index-phase (advance-index (started, failure))", "ProgramIndexFailed"),
            ("index-phase (advance-index (started, contradiction))", "ProgramIndexFailed"),
            ("index-phase (advance-index (allocated, bitmap-reply))", "ProgramIndexUnavailable"),
            ("index-phase (advance-index (cancel-index allocated, node-reply))", "ProgramIndexCancelled"),
            ("ask-index short", plan(18, 3)),
            ("index-phase (advance-index (short, bitmap-reply))", "ProgramIndexUnavailable"),
            *refusals("restore-files (finish-index (completed, both))",
                      "restore-files (finish-index (cancel-index allocated, single))"),
        ], """
contradiction is bitmap-reply with (waiting is true)
short-file is as-idle (store (provider, (101, 18, 19, 1024)))
short is prepare-map ((short-file, single), primary-id)
""")

    def test_metadata_reservations(self):
        # TK-DEC-680. The prefix fits after clipping. The second
        # description spent its entire original grant on its tree.
        def declined(idle, views, ticket, first, stop):
            offer = f"meta-allocate (({idle}, {views}), ({ticket}, {first}, {stop}))"
            return f"meta-reservation ({offer}, ({views}, {ticket}))", "None"

        main = display(Some((101, 41, 20, 22, 2)))
        self.compare_indexed([
            ("meta-reservation (meta-existing, (one-view, meta-prefix-read))", display(Some((7, 3, 22, 22, 22)))),
            ("need ((meta-kept, single), job)", main),
            ("meta-reservation (meta-existing, (one-view, meta-clipped))", "None"),
            ("meta-reservation (meta-offered, (both-views, meta-header-read))", display(Some((7, 3, 27, 29, 32)))),
            ("need ((meta-funded, both), job)", main),
            ("need ((meta-funded, both), peer-job)", display(Some((101, 42, 27, 29, 2)))),
            ("meta-reservation (meta-offered, (one-view, meta-header-read))", "None"),
            ("meta-reservation (meta-offered, (both-views, meta-other-tag))", "None"),
            ("meta-reservation (meta-offered, (both-views, meta-other-start))", "None"),
            ("meta-reservation (meta-offered, (both-views, meta-no-ticket))", "None"),
            ("meta-reservation (meta-overlap, (both-views, meta-header-read))", "None"),
            ("meta-reservation (meta-too-few, (both-views, meta-header-read))", "None"),
            declined("held", "one-view", "meta-prefix-read", 27, 32),
            declined("pair-ready", "both-views", "meta-primary", 27, 32),
            declined("ready", "one-view", "meta-at-end", 22, 24),
            declined("ready", "one-view", "meta-empty-read", 22, 24),
            declined("ready", "one-view", "meta-before", 22, 24),
            declined("ready", "one-view", "meta-prefix-read", 0, 0),
            *refusals(
                "restore-files (meta-approve (meta-existing, (one-view, meta-clipped, meta-unchanged)))",
                "restore-files (meta-approve (meta-offered, (both-views, meta-other-tag, meta-receipt)))",
                "restore-files (meta-approve (meta-offered, (both-views, meta-header-read, Some (7, 4, 27, 29, 32))))",
                "restore-files (meta-approve (meta-offered, (both-views, meta-header-read, Some (7, 3, 27, 30, 32))))",
            ),
        ], PAIRED + """
meta-allocate is filesystems ext4 program-idle-allocate-read
meta-reservation is filesystems ext4 program-read-reservation
meta-approve is filesystems ext4 program-read-accept
meta-prefix-read is (ticket is Some (6, 101, 41, 0, 256), versions is one-file)
meta-clipped is meta-prefix-read with (ticket is Some (6, 101, 41, 0, 120))
meta-primary is meta-prefix-read with (versions is both-files)
meta-at-end is meta-prefix-read with (ticket is Some (2, 101, 41, 120, 56))
meta-empty-read is meta-prefix-read with (ticket is Some (2, 101, 41, 64, 0))
meta-before is meta-prefix-read with (ticket is Some (2, 101, 41, -1, 56))
meta-existing is meta-allocate ((ready, one-view), (meta-prefix-read, 22, 22))
meta-unchanged is Some (7, 3, 22, 22, 22)
meta-kept is meta-approve (meta-existing, (one-view, meta-prefix-read, meta-unchanged))
meta-header-read is (ticket is Some (4, 101, 42, 0, 64), versions is both-files)
meta-absent-ticket : Optional (Int, Int, Int, Int, Int) is None
meta-no-ticket is meta-header-read with (ticket is meta-absent-ticket)
meta-other-tag is meta-header-read with (ticket is Some (5, 101, 42, 0, 64))
meta-other-start is meta-header-read with (ticket is Some (4, 101, 42, 1, 64))
meta-offered is meta-allocate ((pair-ready, both-views), (meta-header-read, 27, 32))
meta-overlap is meta-allocate ((pair-ready, both-views), (meta-header-read, 18, 32))
meta-too-few is meta-allocate ((pair-ready, both-views), (meta-header-read, 27, 28))
meta-receipt is Some (7, 3, 27, 29, 32)
meta-funded is meta-approve (meta-offered, (both-views, meta-header-read, meta-receipt))
""")

    def test_owner(self):
        # The block has a valid checksum for a different inode.
        self.compare_indexed([
            ("ask-index allocated", plan(19, 27)),
            ("index-phase completed", "ProgramIndexUnavailable"),
            ("ask-index completed", "None"),
            *refusals("restore-files ready"),
        ], owner=12)

    def test_leaf(self):
        self.compare_indexed([
            ("index-phase immediate", "ProgramIndexReady"),
            ("ask-index immediate", "None"),
            ("need ((finish-index (immediate, single), single), job)",
             display(Some((101, 41, 18, 18, 2)))),
        ], """
exhausted is as-idle (store (provider, (101, 18, 18, 1024)))
immediate is prepare-map ((exhausted, single), primary-id)
""", inline=True)

    def test_pair(self):
        # Pin the same file twice and prepare the second description first.
        peer = display(Some((101, 42, 27, 27, 2)))
        self.compare_indexed([
            ("ask-index peer-start", plan(25, 3)),
            ("ask-index peer-map", plan(26, 27)),
            ("need ((peer-ready, both), peer-job)", peer),
            ("need ((peer-ready, both), job)", "None"),
            ("ask-index main-start", plan(18, 3)),
            ("ask-index main-map", plan(19, 27)),
            ("need ((pair-ready, both), job)", display(Some((101, 41, 20, 22, 2)))),
            ("need ((pair-ready, both), peer-job)", peer),
            ("idle-versions (pair-ready, reversed-pins)", display([(101, 42, 120), (101, 41, 120)])),
            *refusals("restore-files (finish-index (main-done, reversed-pins))",
                      "restore-files (finish-index (main-done, changed-peer))",
                      "renew ((restore-files pair-ready, both), (primary-id, (20, 22), (25, 27)))"),
        ], PAIRED + f"""
reverse-views is one-view prepend (101, 42, file-id)
reversed-pins is (reverse-views, one-file prepend (101, 42, 120))
changed-peer is (one-view append (101, 42, {display((*VIEW[:-1], 3))}), both-files)
""")


if __name__ == "__main__":
    unittest.main()
