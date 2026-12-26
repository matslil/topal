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
RENEW = """
propose is filesystems ext4 root-session-reservation
renew is filesystems ext4 root-session-renew
reserve is drivers block-tickets reserve-on-device
previous is issue (prefix, authorization)
remaining is successor previous
owner is (remaining, live)
needed is (29, 40, 5)
proposal is propose (owner, needed)
allocated is reserve ((7, 3, 29, 40), proposal)
renewed is renew (owner, (needed, allocated receipt))
"""


class Ext4RootSession(PreparedFixture):
    def compare_session(self, cases, extra="", *, tickets=False):
        setup = (START.format(stop=25) + self.records() + self.bind("name", b"hello")
                 + OPEN + SESSION + extra)
        self.compare_headers(cases, setup, fields={"header": sealed(THREE)}, tickets=tickets)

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

    def test_renew(self):
        self.compare_session([
            ("budget (remaining, live)", AFTER),
            ("proposal", "Some (7, 3, 29, 34, 40)"),
            ("allocated remaining", "(7, 3, 34, 40)"),
            ("budget (renewed, live)", "Some (29, 34, 1024)"),
            ("query (reader old)", "None"),
            ("query (reader current-open)", request(29, 25600, 1024)),
            ("budget (spent, live)", "Some (34, 34, 1024)"),
            ("budget (replayed, live)", "Some (34, 34, 1024)"),
            ("propose (next-owner, (34, 40, 6))", "Some (7, 3, 34, 40, 40)"),
            ("budget (final-session, live)", "Some (34, 40, 1024)"),
            ("final-reservation remaining", "(7, 3, 40, 40)"),
        ], RENEW + """
old is issue ((renewed, volume, 21, 25), authorization)
current-open is issue ((successor old, volume, 29, 34), authorization)
spent is successor current-open
next-owner is (spent, live)
replayed is renew (next-owner, (needed, allocated receipt))
amount is (34, 40, 6)
final-reservation is reserve (allocated remaining, propose (next-owner, amount))
final-session is renew (next-owner, (amount, final-reservation receipt))
""", tickets=True)

    def test_proposal(self):
        high = 2 ** 64
        self.compare_session([
            ("propose (owner, (25, 40, 4))", "None"),
            ("propose (owner, (25, 40, 0))", "None"),
            ("propose (owner, (25, 40, -1))", "None"),
            ("propose (owner, (24, 40, 5))", "None"),
            ("propose (owner, (25, 29, 5))", "None"),
            ("propose (owner, (25, 30, 5))", "Some (7, 3, 25, 30, 30)"),
            ("propose ((remaining, (8, volume)), needed)", "None"),
            (f"propose (owner, ({high-1}, {high+4}, 5))",
             f"Some (7, 3, {high-1}, {high+4}, {high+4})"),
            ("budget (renew ((session, live), (needed, allocated receipt)), live)", BEFORE),
        ], RENEW, tickets=True)

    def test_receipt(self):
        proposal = (7, 3, 29, 34, 40)
        cases = []
        for i, value in enumerate(proposal):
            crossed = (*proposal[:i], value + 1, *proposal[i+1:])
            cases.append((f"budget (renew (owner, (needed, Some {display(crossed)})), live)", AFTER))
        self.compare_session(cases + [
            ("refused receipt", "None"),
            ("refused remaining", "(7, 4, 29, 40)"),
            ("budget (renew (owner, (needed, refused receipt)), live)", AFTER),
            ("budget (renew (stale, (needed, allocated receipt)), live)", AFTER),
            ("budget (renew (owner, ((29, 41, 5), allocated receipt)), live)", AFTER),
            ("allocated remaining", "(7, 3, 34, 40)"),
        ], RENEW + """
refused is reserve ((7, 4, 29, 40), proposal)
stale is (remaining, (7, Some (7, 4, 1048576, 2097152, 512, 512)))
""", tickets=True)


if __name__ == "__main__":
    unittest.main()
