"""TK-DEC-823. The first regular file read on an invented three-group mount."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4_blocks import marked
from test_ext4_descriptor import SEED
from test_ext4_root_load import request
from test_ext4_root_prepare import MEMBER, OPEN
from test_ext4_root_session import SESSION, FirstReadFixture, deliveries


MOUNT = """
pin is filesystems ext4 root-issue-file
file is pin ((lookup4, 7, assigned), file-grant)
describe is filesystems ext4 root-file-backing
outcome is filesystems ext4 root-file-outcome
begin-read is filesystems ext4 root-file-read
read-request is filesystems ext4 root-read-request
read-phase is filesystems ext4 root-read-phase
read-report is filesystems ext4 root-read-return
read-piece is filesystems ext4 root-read-piece
stop-read is filesystems ext4 cancel-root-read
missing-source : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
withdrawn is (7, missing-source)
overlap is (7, Some (facts, 12, 25, 1024))
"""

WINDOW = f"""
version is {display(MEMBER)}
call is Some (1, version, 2, 3)
"""


class MountedFixture(FirstReadFixture):
    def mounted(self, *, end=23, opening=OPEN, window=WINDOW):
        used = marked({150, *range(186, 193)}, first=129)
        return (self.member_records(25, file_crc=crc32c(used, SEED), opening=opening)
                + SESSION + self.bind("used", used) + f"""
lookup0 is issue ((session, assigned, 17, {end}), authorization)
""" + deliveries("lookup", 17) + MOUNT + window + """
ready is begin-read ((file, live), call)
file-map is used concat (ones9 select-index (8 .. 1024))
bitmap-report is (waiting is false, delivered is Some (facts, 21, 44032, 1024, file-map))
""")

    def data(self):
        return self.bind("contents", b"mountEXTRA") + """
payload is contents concat (pad9 select-index (10 .. 1024))
data-report is (waiting is false, delivered is Some (facts, 22, 153600, 1024, payload))
located is read-report ((ready, live), bitmap-report)
offering is read-report ((located, live), data-report)
"""


class Ext4MountedRead(MountedFixture):
    def test_assignment(self):
        self.compare_read([
            ("describe (file, live)", display(Some((1, MEMBER, MEMBER)))),
            ("answer selected", "Some 1"),
            ("hidden selected", "None"),
            ("describe (file, overlap)", "None"),
            ("describe (file, (8, assigned))", "None"),
            ("describe (file, withdrawn)", "None"),
            ("describe (file, (7, Some (facts, 11, 25, 2048)))", "None"),
            ("describe (file, (7, Some (facts, 11, 26, 1024)))", "None"),
            ("read-request (ready, live)", request(21, 44032, 1024)),
            ("read-request (ready, overlap)", "None"),
            ("read-request (begin-read ((file, overlap), call), live)", "None"),
            ("read-request (begin-read ((file, live), Some (2, version, 2, 3)), live)", "None"),
            ("read-request (begin-read ((denied, live), call), live)", "None"),
            ("budget (successor lookup4, live)", "Some (23, 25, 1024)"),
        ], self.mounted() + """
answer is outcome ((file, live), (-40, -20))
hidden is outcome ((file, overlap), (-40, -20))
denied is pin ((lookup4, 7, assigned), permit)
""")

    def test_withdrawal(self):
        self.compare_read([
            ("read-request (delayed, live)", request(21, 44032, 1024)),
            ("read-request (located, live)", request(22, 153600, 1024)),
            ("read-request (located, withdrawn)", "None"),
            ("read-phase (lost, live)", "FileLoadCancelled"),
            ("read-phase (crossed, live)", "FileLoadCancelled"),
            ("read-phase (late, live)", "FileLoadCancelled"),
            ("read-piece (late, live)", "None"),
            ("read-phase (failed, live)", "FileLoadReadFailed"),
            ("read-phase (stop-read failed, live)", "FileLoadReadFailed"),
            ("read-phase (offering, live)", "FileLoadOffering"),
            ("read-piece (offering, live)", display(Some((MEMBER, 2, b"unt")))),
            ("read-piece (offering, overlap)", "None"),
            ("read-piece (stop-read offering, live)", "None"),
            ("read-phase (discarded, live)", "FileLoadCancelled"),
        ], self.mounted() + self.data() + """
delayed is read-report ((ready, live), waiting)
lost is read-report ((delayed, withdrawn), waiting)
crossed is read-report ((located, overlap), data-report)
late is read-report ((crossed, live), data-report)
failed is read-report ((ready, live), failure)
discarded is read-report ((offering, (8, assigned)), waiting)
""")

    def test_exhausted(self):
        self.compare_read([
            ("read-request (ready, live)", request(21, 44032, 1024)),
            ("read-phase (short, live)", "FileLoadUnavailable"),
            ("read-request (short, live)", "None"),
            ("read-piece (short, live)", "None"),
            ("budget (successor lookup4, live)", "Some (22, 25, 1024)"),
        ], self.mounted(end=22) + "short is read-report ((ready, live), bitmap-report)\n")


if __name__ == "__main__":
    unittest.main()
