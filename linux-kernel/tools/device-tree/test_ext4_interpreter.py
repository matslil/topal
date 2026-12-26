"""TK-EXT4-PROGRAM-LOAD-001. Two private reads of numbered bytes on a second mount."""

import unittest

from published_directory import VFS_LIBRARY
from test_device_tree import Some, display
from test_ext4_component_continue import FILE
from test_ext4_iteration import plan
from test_ext4_path_stat import StatComparison
from test_immutable_file import FILE as IMMUTABLE
from test_range_main import SAMPLE
from test_range_retained_window import WINDOW
from test_range_retention import RETAIN


DATA = bytes(range(120))
VIEW = (*FILE[:6], len(DATA), 0o555, FILE[8])
PATH = b"/disk/bin//shell"
KEY = (101, 41, PATH, 102, len(DATA), 0o555, 42)


class Ext4Interpreter(StatComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, IMMUTABLE],
                             answer, check_file=check_file)

    def test_windows(self):
        # The main file is on mount 7. A completed walk on mount 8
        # supplies the second pin. Only four unused block tickets remain.
        hold = SAMPLE + self.bind("spelling", PATH) + """
final is q
peer is file-id
member-stat is filesystems ext4 component-stat ((complete, Some q), (Some file-id, true))
details is filesystems ext4 path-stat-fields member-stat
other is pin (details, Some (Some (101, 41, spelling), q, 8, file-id, 102))
key is Some (101, 41, spelling, 102, 120, 365, 42)
""" + RETAIN + WINDOW
        payload = self.bind("payload", DATA + b"TAIL" + bytes(900))
        self.compare_path([
            ("request complete", display(Some((8, b"bin//shell", True, 40)))),
            ("held-key held", display(Some(KEY))),
            ("ask-held start-header", display(Some((42, VIEW, 0, 64)))),
            ("select-block wrong", "None"),
            ("select-block first-load", plan(21, 3)),
            ("select-block header-data", plan(22, 30)),
            ("header-reply selection", display(Some(KEY))),
            ("header-reply ticket", display(Some((4, 102, 42, 0, 64)))),
            ("header-reply bytes", display(Some(DATA[:64]))),
            ("ask-held start-table", display(Some((42, VIEW, 64, 56)))),
            ("select-block second-load", plan(23, 3)),
            ("select-block table-data", plan(24, 30)),
            ("piece stale", "None"),
            ("table-reply selection", display(Some(KEY))),
            ("table-reply ticket", display(Some((5, 102, 42, 64, 56)))),
            ("table-reply bytes", display(Some(DATA[64:]))),
            ("select-block (again (last-collection, ask-held start-header))", "None"),
            ("release table-read", "RangeRetentionReleased"),
            ("drop main", "RangeMainReleased"),
        ], self.child(mode=0o555, size=len(DATA)) + hold + payload + """
program is filesystems ext4 component-program-file
load is filesystems ext4 program-file-load
select-block is filesystems ext4 file-load-request
deliver is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
collect-piece is filesystems ext4 file-load-collect
confirm is filesystems ext4 file-collection-reply
again is filesystems ext4 file-collection-next
provider is program (complete, (Some (q, 42, file-id), true))
different is program (complete, (Some (q, 41, file-id), true))
tickets is (21, 25, 1024)
start-header is inspect-held (held, (64, Some (4, 102, 42, 0, 64)))
wrong is load ((different, ask-held start-header), tickets)
first-load is load ((provider, ask-held start-header), tickets)
header-data is deliver (first-load, (waiting is false, delivered is Some (facts, 21, 3072, 1024, bitmap)))
earlier is (waiting is false, delivered is Some (facts, 22, 30720, 1024, payload))
head-ready is deliver (header-data, earlier)
head-piece is piece head-ready
first-collection is collect-piece (head-ready, report-held (start-header, head-piece))
header-read is advance-held ((start-header, head-piece), confirm first-collection)
header-reply is answer-held header-read
start-table is inspect-held (stop-held header-read, (56, Some (5, 102, 42, 64, 56)))
second-load is again (first-collection, ask-held start-table)
table-data is deliver (second-load, (waiting is false, delivered is Some (facts, 23, 3072, 1024, bitmap)))
stale is deliver (table-data, earlier)
table-ready is deliver (table-data, (waiting is false, delivered is Some (facts, 24, 30720, 1024, payload)))
table-piece is piece table-ready
last-collection is collect-piece (table-ready, report-held (start-table, table-piece))
table-read is advance-held ((start-table, table-piece), confirm last-collection)
table-reply is answer-held table-read
""", mount=8, follow=True, allowance=40, file_id=VIEW)


if __name__ == "__main__":
    unittest.main()
