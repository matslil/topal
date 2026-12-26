"""TK-EXT4-ROOT-SESSION-001. Repeated searches over a synthetic directory."""

import unittest

from test_device_tree import display
from test_ext4 import REGION
from test_ext4_integrity import sealed
from test_ext4_root_load import request
from test_ext4_root_prepare import OPEN, ROOT, START, THREE, PreparedFixture


SESSION = """
retain is filesystems ext4 root-session
budget is filesystems ext4 root-session-grant
issue is filesystems ext4 root-session-open
successor is filesystems ext4 root-issue-session
reader is filesystems ext4 root-issue-load
abort is filesystems ext4 cancel-component
assigned is Some (facts, 11, 25, 1024)
live is (7, volume)
session is retain ((done, assigned), 7)
prefix is (session, volume, 17, 21)
"""
BEFORE = "Some (17, 25, 1024)"
AFTER = "Some (21, 25, 1024)"
EMPTY = "Some (25, 25, 1024)"


class Ext4RootSession(PreparedFixture):
    def compare_session(self, cases, extra=""):
        setup = (START.format(stop=25) + self.records() + self.bind("name", b"hello")
                 + OPEN + SESSION + extra)
        self.compare_headers(cases, setup, fields={"header": sealed(THREE)})

    def test_pin(self):
        cases = []
        for i, value in enumerate(REGION):
            moved = (*REGION[:i], value + 1, *REGION[i+1:])
            cases.append((f"budget (session, (7, Some {display(moved)}))", "None"))
        self.compare_session(cases + [
            ("budget (session, live)", BEFORE),
            ("budget (session, (8, volume))", "None"),
            ("budget (session, (7, absent))", "None"),
            ("budget (retain ((next, assigned), 7), live)", "None"),
            ("budget (retain ((done, changed), 7), live)", "None"),
            ("budget (retain ((done, assigned), 0), (0, volume))", "None"),
        ], """
absent : Optional (Int, Int, Int, Int, Int, Int) is None
changed is Some (facts, 11, 24, 1024)
""")

    def test_refusals(self):
        old = (*ROOT[:5], ROOT[5] - 1, *ROOT[6:])
        self.compare_session([
            ("budget (successor wrong-mount, live)", BEFORE),
            ("query (reader wrong-mount)", "None"),
            ("budget (successor stale, live)", BEFORE),
            ("query (reader stale)", "None"),
            ("budget (successor denied, live)", BEFORE),
            ("query (reader denied)", "None"),
            ("budget (successor mismatch, live)", BEFORE),
            ("query (reader mismatch)", "None"),
        ], f"""
other is (8, Some name, 1, false, false, true, 3)
wrong-mount is issue (prefix, (Some other, Some (other, root-id)))
stale is issue ((session, Some (7, 2, 1048576, 2097152, 512, 512), 17, 21), authorization)
denied is issue (prefix, (Some intent, Some (intent, {display(old)})))
mismatch is issue (prefix, (Some intent, Some (other, root-id)))
""")

    def test_bounds(self):
        cases = []
        for first, end in [(16, 20), (18, 21), (17, 17), (17, 16), (17, 26)]:
            action = f"issue ((session, volume, {first}, {end}), authorization)"
            cases.append((f"budget (successor ({action}), live)", BEFORE))
            cases.append((f"query (reader ({action}))", "None"))
        self.compare_session(cases)

    def test_reuse(self):
        self.compare_session([
            ("query (reader a)", request(17, 25600, 1024)),
            ("budget (remaining, live)", AFTER),
            ("status cancelled", "ComponentCancelled"),
            ("query (advance (cancelled, failure))", "None"),
            ("query (reader replay)", "None"),
            ("budget (successor replay, live)", AFTER),
            ("query (reader b)", request(21, 25600, 1024)),
            ("status (advance (reader b, failure))", "ComponentReadFailed"),
            ("budget (spent, live)", EMPTY),
            ("query (reader (issue ((spent, volume, 25, 26), authorization)))", "None"),
        ], """
a is issue (prefix, authorization)
cancelled is abort (reader a)
remaining is successor a
replay is issue ((remaining, volume, 17, 21), authorization)
second is (7, Some name, 2, false, false, true, 3)
b is issue ((successor replay, volume, 21, 25), (Some second, Some (second, root-id)))
spent is successor b
""")


if __name__ == "__main__":
    unittest.main()
