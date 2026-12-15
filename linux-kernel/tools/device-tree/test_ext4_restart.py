"""TK-EXT4-OPEN-RESTART-001. Absolute links on synthetic directory records."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_follow import FollowComparison, NAMES
from test_ext4_inode import GENERATION


CONTINUE = """
reply is filesystems ext4 open-continuation
"""


class Ext4Restart(FollowComparison):
    def test_absolute(self):
        text = b"//usr/\xff"
        request = (7, Some(b"sh"), 3, False, False, True, 1)
        self.listing([
            ("reply picked", display(Some((request, text, b"")))),
            ("failed? (restart picked)", "true"),
            ("next-request picked", "None"),
            ("backing picked", "None"),
            ("choice selected", "None"),
            ("choice lookup-error", "None"),
        ], self.link(text) + CONTINUE + """
initial is (7, Some key, 3, false, false, true, 1)
picked is select-member (link, (Some initial, Some (initial, version)))
choice is outcome (picked, (-40, -20))
""", data=NAMES)

    def test_checks(self):
        text = b"/"
        stale = (*REGION[:4], 13, GENERATION + 1, len(text), 0o777, 1)
        request = (7, Some(b"sh//"), 3, False, True, False, 1)
        self.listing([
            ("reply stopped", "None"),
            ("denied lookup-error", "Some -40"),
            ("reply refused", "None"),
            ("directory lookup-error", "Some -20"),
            ("reply limit", "None"),
            ("exhausted lookup-error", "Some -40"),
            ("reply expired", "None"),
            ("reply wrong", "None"),
            ("reply good", display(Some((request, text, b"//")))),
        ], self.link(text) + CONTINUE + f"""
direct is (7, Some key, 3, false, false, false, 1)
folder is (7, Some key, 3, false, true, false, 1)
spent is (7, Some key, 3, false, true, true, 0)
trailing is (7, Some (key append 47 append 47), 3, false, true, false, 1)
stopped is select-member (link, (Some direct, Some (direct, version)))
refused is select-member (link, (Some folder, Some (folder, version)))
limit is select-member (link, (Some spent, Some (spent, version)))
expired is select-member (link, (Some trailing, Some (trailing, {display(stale)})))
wrong is select-member (link, (Some trailing, Some (folder, version)))
good is select-member (link, (Some trailing, Some (trailing, version)))
denied is outcome (stopped, (-40, -20))
directory is outcome (refused, (-40, -20))
exhausted is outcome (limit, (-40, -20))
""", data=NAMES)


if __name__ == "__main__":
    unittest.main()
