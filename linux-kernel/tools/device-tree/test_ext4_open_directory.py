"""TK-EXT4-OPEN-DIR-001. Open a retained listing on invented ext4 media."""

import unittest

from test_device_tree import Some, display
from test_ext4_descent import directory
from test_ext4_directory import DirectoryComparison
from test_ext4_follow import PAIR, checked_page, page
from test_ext4_iteration import plan
from test_ext4_lookup import ONE
from test_ext4_path import CHILD_VIEW, ROOT_VIEW, DirectoryPath


IDENTITY = """
select-id is filesystems ext4-directory listing-id
mount-key : Optional List Int is None
empty : List Int is Empty
mount is (7, mount-key, 9, false, false, true, 0)
"""


class DirectoryEndpoint(DirectoryComparison):
    show_stages = True

    def test_mount(self):
        setup = IDENTITY + """
no-request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
empty-path is (7, Some empty, 9, false, false, true, 0)
"""
        cases = [
            ("select-id ((mount-key, Some mount), mount)", "Some 9"),
            ("select-id ((mount-key, no-request), mount)", "None"),
            ("select-id ((mount-key, Some mount), empty-path)", "None"),
            ("select-id ((mount-key, Some empty-path), mount)", "None"),
            ("select-id ((mount-key, Some empty-path), empty-path)", "None"),
        ]
        for i, fields in enumerate((
            "0, mount-key, 9, false, false, true, 0",
            "7, mount-key, 0, false, false, true, 0",
            "7, mount-key, 9, true, false, true, 0",
            "7, mount-key, 9, false, false, true, -1",
        )):
            setup += f"bad{i} is ({fields})\n"
            cases.append((f"select-id ((mount-key, Some bad{i}), bad{i})", "None"))
        self.compare_directory(cases, setup)

    def test_grant(self):
        cases = []
        setup = IDENTITY
        for i, fields in enumerate((
            "8, mount-key, 9, false, false, true, 0",
            "7, mount-key, 8, false, false, true, 0",
            "7, mount-key, 9, false, true, true, 0",
            "7, mount-key, 9, false, false, false, 0",
            "7, mount-key, 9, false, false, true, 1",
        )):
            setup += f"q{i} is ({fields})\n"
            cases.append((f"select-id ((mount-key, Some q{i}), mount)", "None"))
            cases.append((f"select-id ((mount-key, Some q{i}), q{i})", "Some 8" if i == 1 else "Some 9"))
        self.compare_directory(cases, setup)

    def test_member(self):
        setup = self.bind("selected", b"usr/bin") + IDENTITY
        cases = []
        for i, path in enumerate((
            b"usr/bin", b"usr//bin/", b"usr/bin///", b"usr/bin/x", b"usr/bin/.",
            b"usr/bin//..", b"usr/binary", b"usr", b"/usr/bin", b"usr/bin/\0",
        )):
            setup += self.bind(f"path{i}", path)
            setup += f"q{i} is (7, Some path{i}, 9, false, true, false, 0)\n"
            cases.append((f"select-id ((Some selected, Some q{i}), q{i})", "Some 9" if i < 3 else "None"))
        self.compare_directory(cases + [
            ("select-id ((Some selected, Some q1), q0)", "None"),
            ("select-id ((Some selected, Some mount), mount)", "None"),
            ("select-id ((mount-key, Some q0), q0)", "None"),
            ("select-id ((Some empty, Some q0), q0)", "None"),
        ], setup)


KEY = """
missing : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
mount-key : Optional List Int is None
mount is (7, mount-key, 9, false, false, true, 0)
"""
LIST = KEY + """
list-mount is filesystems ext4 open-root-listing
reading is list-mount (entry, (Some mount, Some (mount, root-id)))
"""


class DirectoryRead(DirectoryPath):
    def test_mount(self):
        self.mounted([
            ("ask (reading, (14, 1024))", "None"),
            ("ask (reading, (15, 1024))", plan(15, 3)),
            ("failed? (list-mount (entry, (Some mount, missing)))", "true"),
            ("failed? (list-mount (entry, (Some mount, Some (mount, version))))", "true"),
            ("failed? (list-mount (entry, (Some q, grant)))", "true"),
            ("failed? (list-mount (entry, (Some mount, grant)))", "true"),
            ("failed? (start (entry, (Some mount, Some (mount, root-id))))", "true"),
        ], LIST, compatible=0x1C)

    def test_hash_order(self):
        # A plain one-block directory can answer an exact search even
        # when this reader does not support its enumeration order.
        self.mounted([
            ("failed? reading", "true"),
            ("ask (reading, (15, 1024))", "None"),
            ("ask (start (entry, (Some q, grant)), (15, 1024))", plan(15, 3)),
        ], LIST, compatible=0x3C)

    def test_child_grants(self):
        self.child([
            ("refusals", display([True] * 4 + [False])),
        ], KEY + """
list-child is filesystems ext4 open-child-listing
more is (7, Some (path append 120), 9, false, false, false, 0)
inputs : List (Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int))) is Empty
wrong is inputs append (Some q, missing) append (Some q, grant)
names is wrong append (Some more, Some (more, version)) append (Some mount, Some (mount, version))
all is names append (Some q, Some (q, version))
initial : List Boolean is Empty
refusals is all fold initial { seen, pair } seen append (failed? (list-child (folder, pair)))
""", path=b"bin//", compatible=0x1C)

    def test_child_plan(self):
        self.child([
            ("failed? (child-search (folder, (Some q, Some (q, version))))", "true"),
            ("ask (child, (17, 1024))", "None"),
            ("ask (child, (18, 1024))", plan(18, 3)),
        ], """
child is filesystems ext4 open-child-listing (folder, (Some q, Some (q, version)))
""", path=b"bin//", compatible=0x1C)

    def test_private(self):
        self.mounted([
            ("failed? ready", "false"),
            ("ask (ready, (17, 1024))", "None"),
            ("filesystems ext4 root-walk-rows ready", "None"),
            ("found? (filesystems ext4 lookup-root (ready, path))", "None"),
            ("found? (result ready)", "None"),
            ("filesystems ext4 missed-open ready", "None"),
        ], self.bind_block("first", ONE) + LIST + PAIR
            + checked_page("ready", "reading", 15, 25600, "first"),
           path=b"bin", compatible=0x1C)


SELECT = """
choose is filesystems ext4 listing-open
listing is filesystems ext4 open-rows
outcome is filesystems ext4 open-outcome
stat is filesystems ext4 listing-stat
"""


def directory_attributes(rows, view):
    observed = ((7, view), (0, 0, 1024, 2), (0, 0, 0, 0, 0, 0))
    return display(Some((9, rows, observed)))


class DirectorySelection(DirectoryPath):
    def test_request(self):
        rows = [(2, 12, 4, b"."), (2, 24, 4, b".."), (11, 36, 4, b"bin"),
                (13, 52, 8, b"shell"), (13, 1024, 0, b"alt")]
        self.mounted([
            ("listing (choose (reading, (Some mount, Some 9)))", "None"),
            ("listing (choose (ready, (Some different, Some 9)))", "None"),
            ("listing (choose (ready, (Some mount, Some 10)))", "None"),
            ("listing (choose (ready, (Some mount, no-id)))", "None"),
            ("listing (choose (ready, (no-request, Some 9)))", "None"),
            ("response selected", "Some 9"),
            ("response lookup-error", "None"),
            ("filesystems ext4 open-backing picked", "None"),
            ("filesystems ext4 open-redirect picked", "None"),
            ("stat (picked, true)", directory_attributes(rows, ROOT_VIEW)),
            ("stat (picked, false)", "None"),
            ("stat (choose (reading, (Some mount, Some 9)), true)", "None"),
            ("stat (choose (ready, (Some mount, Some 10)), true)", "None"),
        ], self.bind_block("first", ONE) + LIST + PAIR + SELECT
            + page("ready", "reading", 15, 25600, "first") + """
no-id : Optional Int is None
no-request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
different is (7, mount-key, 9, false, false, false, 0)
picked is choose (ready, (Some mount, Some 9))
response is outcome (picked, (-40, -20))
""", compatible=0x1C)

    def test_independent(self):
        # The independent walk completes. The open's own bitmap read fails.
        self.mounted([
            ("found? (filesystems ext4 lookup-root (ready, path))", "Some true"),
            ("listing (choose (ready, (Some mount, Some 9)))", "None"),
            ("failed? failed", "true"),
            ("listing rejected", "None"),
            ("stat (rejected, true)", "None"),
            ("stat (choose (ready, (Some mount, Some 9)), true)", "None"),
            ("response selected", "None"),
            ("response lookup-error", "None"),
        ], self.bind_block("first", ONE) + LIST + PAIR + SELECT + """
other is filesystems ext4 root-walk entry
""" + page("ready", "other", 15, 25600, "first") + """
no-data : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
failed is receive ((reading, 15, 1024), no-data)
rejected is choose (failed, (Some mount, Some 9))
response is outcome (rejected, (-40, -20))
""", path=b"bin", compatible=0x1C)

    def test_child(self):
        rows = [(11, 12, 4, b"."), (2, 24, 0, b".."), (13, 1024, 8, b"shell")]
        self.child([
            ("listing (choose (complete, (Some q, Some 9)))", "None"),
            ("listing (choose (ready, (Some alternate, Some 9)))", "None"),
            ("listing picked", display(Some(rows))),
            ("response selected", "Some 9"),
            ("stat (picked, true)", directory_attributes(rows, CHILD_VIEW)),
            ("stat (picked, false)", "None"),
            ("stat (choose (ready, (Some alternate, Some 9)), true)", "None"),
        ], self.bind_block("second", directory()) + self.bind("short", b"bin/") + SELECT + """
reading is filesystems ext4 open-child-listing (folder, (Some q, Some (q, version)))
""" + page("ready", "reading", 18, 27648, "second") + """
alternate is (7, Some short, 9, false, false, false, 0)
picked is choose (ready, (Some q, Some 9))
response is outcome (picked, (-40, -20))
""", path=b"bin//", compatible=0x1C)


if __name__ == "__main__":
    unittest.main()
