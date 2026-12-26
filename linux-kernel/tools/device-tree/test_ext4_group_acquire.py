"""TK-EXT4-PROGRAM-ACQUIRE-001. Read a grouped file through the VFS owner."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_exec_lookup import CALLER, LOOKUP, TREE
from test_ext4_blocks import marked
from test_ext4_descriptor import SEED
from test_ext4_group_child import FILE as CHILD_FILE
from test_ext4_group_child import FOLDER, GroupChildComparison
from test_ext4_group_program import FILE, MOUNT, ROOT, GroupProgramComparison
from test_ext4_iteration import plan
from test_ext4_program_acquire import root_file
from test_ext4_program_ranges import NO_REPORTS, confirm_window
from test_ext4_program_search import ADMIT, START
from test_ext4_storage import IDLE_CALLS, TRANSFER_CALLS
from test_immutable_file import FILE as IMMUTABLE
from test_program_ranges import READERS


PATH = b"/tmp/shell"
KEY = (Some((31, 7, PATH)), (7, b"shell", True, 40), 101, 41, FILE)
CHILD_KEY = (Some((31, 7, b"/tmp/bin/sh")), (7, b"bin/sh", True, 40), 101, 41, CHILD_FILE)
ACQUIRE = READERS + root_file(first=21, stop=23) + """
absent? is filesystems ext4 program-storage-absent?
"""


class Ext4GroupAcquire(GroupProgramComparison, GroupChildComparison):
    sources = [LOOKUP, IMMUTABLE, TREE]

    def test_binding(self):
        # The mount and the storage owner independently confirm
        # the same file. Even a matching pair of stale views fails.
        bad = [
            "((allocated, requested), (binding, grant))",
            "((selected, old), (binding, grant))",
            "((selected, requested), (redirected, grant))",
            "((selected, requested), (crossed, other))",
            "((selected, requested), (binding, other))",
            "((selected, requested), (binding, grant with (stable is false)))",
            "((selected, requested), (binding, grant with (first is 20)))",
            "((selected, requested), (binding, grant with (first is 10)))",
        ]
        self.compare_program([
            ("permission", display(Some((CALLER, PATH, 101, 5, 0o555)))),
            ("binding", display(Some(KEY))),
            ("absent? storage", "false"),
            *[(f"absent? (reserve {call})", "true") for call in bad],
        ], ACQUIRE + """
old is Some (Some (31, 8, spelling), 40, q)
redirected is Some (task origin, (7, name, true, 39), 101, 41, file-id)
crossed is Some (task origin, q, 101, 41, root-id)
other is grant with (confirmed is Some (101, 41, root-id))
""")

    def window(self, key, first, block):
        # The VFS asks for 256 bytes. The selected file has five.
        # The block still has nonzero bytes after the file.
        view = key[-1]
        ticket = (6, 101, 41, 0, 256)
        cases = [
            ("binding", display(Some(key))),
            ("front-request", display(Some((41, view, 0, 5)))),
            ("front-report initial", plan(first, 43)),
            ("front-report prior", plan(first + 1, block)),
            ("front-piece", display(Some((view, 0, b"hello")))),
            ("front-answer ticket", display(Some(ticket))),
            ("front-answer bytes", display(Some(b"hello"))),
            ("absent? (restore-files front-idle)", "false"),
            ("provider (front-next, 41)", "None"),
            ("provider (stop-read front-next, 41)", display(Some(key))),
            ("close-files front-next", "ProgramCloseResults (RangeMainReleased, NoRangeRetention)"),
        ]
        source = IDLE_CALLS + TRANSFER_CALLS + NO_REPORTS + self.bind("text", b"helloTAIL")
        return cases, source + f"""
payload is text concat (pad9 select-index (9 .. 1024))
front-read is begin-read (readers, (256, {display(Some(ticket))}))
front-request is ask-read front-read
reports is no-reports append (facts, {first}, 44032, 1024, last-bitmap) append (facts, {first + 1}, {block * 1024}, 1024, payload)
returned is read-idle (as-idle storage, (answer-read front-read, front-request, reports))
front-report is filesystems ext4 program-window-report returned
front-offer is active-transfer returned
front-piece is front-report piece
""" + confirm_window("front", transfer=True)

    def test_read(self):
        last = marked({150, *range(186, 193)}, first=129)
        cases, source = self.window(KEY, 21, 150)
        setup = ACQUIRE + self.bind("last-prefix", last) + """
last-bitmap is last-prefix concat (ones9 select-index (8 .. 1024))
"""
        self.compare_program(cases, setup + source, last_crc=crc32c(last, SEED))

    def nested(self, cases, extra=""):
        setup = self.bind("spelling", b"/tmp/bin/sh") + self.bind("name", b"bin/sh")
        self.tree(cases, setup + MOUNT + ADMIT + START + f"""
pending is first-walk
requested is vfs namespace namespace-search-request pending
open-search is filesystems ext4 grouped-program-search-begin
component is filesystems ext4 program-search-load
query is filesystems ext4 component-request
advance is filesystems ext4 program-search-return
descend is filesystems ext4 program-search-descend
root-id is {display(ROOT)}
folder-id is {display(FOLDER)}
file-id is {display(CHILD_FILE)}
q is (7, name, true, 40)
root-grant is Some (q, root-id)
initial is open-search ((done, requested), (root-grant, (17, 25, 1024)))
mapped is advance (initial, (waiting is false, delivered is Some (facts, 17, 25600, 1024, middle-bitmap)))
searched is advance (mapped, (waiting is false, delivered is Some (facts, 18, 102400, 1024, root-page)))
folder-map is advance (searched, (waiting is false, delivered is Some (facts, 19, 45056, 8, last-inodes)))
folder is advance (folder-map, (waiting is false, delivered is Some (facts, 20, 49152, 256, directory)))
child is descend (folder, Some (q, folder-id))
checked is advance (child, (waiting is false, delivered is Some (facts, 21, 44032, 1024, last-bitmap)))
found is advance (checked, (waiting is false, delivered is Some (facts, 22, 153600, 1024, child-page)))
allocated is advance (found, (waiting is false, delivered is Some (facts, 23, 26624, 8, middle-inodes)))
selected is advance (allocated, (waiting is false, delivered is Some (facts, 24, 30208, 256, file-data)))
""" + READERS + root_file(first=25, stop=27) + """
absent? is filesystems ext4 program-storage-absent?
""" + extra)

    def test_child_binding(self):
        request = (Some((31, 7, b"/tmp/bin/sh")), 40, (7, b"bin/sh", True, 40))
        self.nested([
            ("requested", display(Some(request))),
            ("query (component (descend (folder, root-grant)))", "None"),
            ("query (component child)", plan(21, 43)),
            ("permission", display(Some((CALLER, b"/tmp/bin/sh", 101, 5, 0o555)))),
            ("binding", display(Some(CHILD_KEY))),
            ("absent? storage", "false"),
            ("absent? (reserve ((folder, requested), (binding, grant)))", "true"),
            ("absent? (reserve ((selected, shortened), (binding, grant)))", "true"),
            ("absent? (reserve ((selected, requested), (binding, crossed)))", "true"),
            ("absent? (reserve ((selected, requested), (binding, grant with (stop is 26))))", "false"),
            *((f"absent? (reserve ((selected, requested), "
               f"(binding, grant with (first is {n}, stop is {n + 1}))))", "true")
              for n in range(11, 25)),
        ], """
shortened is Some (task origin, 40, (7, sh, true, 40))
crossed is grant with (confirmed is Some (101, 41, folder-id))
""")

    def test_child_read(self):
        cases, source = self.window(CHILD_KEY, 25, 151)
        self.nested(cases, source)


if __name__ == "__main__":
    unittest.main()
