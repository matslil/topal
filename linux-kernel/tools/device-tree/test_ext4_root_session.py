"""TK-EXT4-ROOT-SESSION-001. Repeated searches over a synthetic directory."""

import unittest

from published_directory import VFS_LIBRARY
from test_crc32c import crc32c
from test_descriptor_handoff import MODULES
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import marked
from test_ext4_descriptor import SEED
from test_ext4_integrity import sealed
from test_ext4_root_load import request
from test_ext4_root_prepare import MEMBER, OPEN, ROOT, START, THREE, PreparedFixture, opening_request
from test_ext4_tree import TREE


SESSION = """
retain is filesystems ext4 root-session
budget is filesystems ext4 root-session-grant
issue is filesystems ext4 root-session-open
successor is filesystems ext4 root-issue-session
pending is filesystems ext4 root-issue-request
progress is filesystems ext4 root-issue-phase
reported is filesystems ext4 root-issue-return
finished-lookup is filesystems ext4 root-issue-result
abort is filesystems ext4 cancel-root-issue
assigned is Some (facts, 11, 25, 1024)
live is (7, assigned)
session is retain ((done, assigned), 7)
prefix is (session, assigned, 17, 21)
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
PLANNED = """
draw is filesystems ext4 root-renewal
order is filesystems ext4 root-renewal-request
remaining is successor (issue (prefix, authorization))
supply is (7, 3, 29, 40)
renewal is draw ((remaining, live, 5), supply)
"""
STAT = """
inspect is filesystems ext4 root-session-stat
inspected is filesystems ext4 component-stat-request
metadata is filesystems ext4 component-stat
attributes is filesystems ext4 path-stat-fields
path is (7, name, false, 3)
access is (Some path, Some (path, root-id))
"""


def deliveries(label, first):
    rows = [(25600, 1024, "mask"), (102400, 1024, "page"),
            (45056, 8, "allocated"), (49152, 256, "object")]
    return "".join(
        f"{label}{i+1} is reported (({label}{i}, live), (waiting is false, delivered is "
        f"Some (facts, {first+i}, {offset}, {length}, {data})))\n"
        for i, (offset, length, data) in enumerate(rows)
    )


class Ext4RootSession(PreparedFixture):
    def compare_session(self, cases, extra="", *, tickets=False):
        setup = (START.format(stop=25) + self.records() + self.bind("name", b"hello")
                 + OPEN + SESSION + extra)
        self.compare_headers(cases, setup, fields={"header": sealed(THREE)}, tickets=tickets)

    def test_pin(self):
        cases = []
        for i, value in enumerate(REGION):
            moved = (*REGION[:i], value + 1, *REGION[i+1:])
            cases.append((f"budget (session, (7, Some ({display(moved)}, 11, 25, 1024)))", "None"))
        self.compare_session(cases + [
            ("budget (session, live)", BEFORE),
            ("budget (session, (8, assigned))", "None"),
            ("budget (session, (7, absent))", "None"),
            ("budget (retain ((next, assigned), 7), live)", "None"),
            ("budget (retain ((done, changed), 7), live)", "None"),
            ("budget (retain ((done, assigned), 0), (0, assigned))", "None"),
        ], """
absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
changed is Some (facts, 11, 24, 1024)
""")

    def test_assignment(self):
        # All three alternatives still cover [17, 21). None owns this scan.
        cases = []
        for selected in ("Some (facts, 12, 25, 1024)", "Some (facts, 11, 26, 1024)",
                         "Some (facts, 11, 25, 2048)", "missing-selection"):
            for operation, grant in (("issue", "authorization"), ("inspect", "access")):
                attempt = f"{operation} ((session, {selected}, 17, 21), {grant})"
                cases.extend([
                    (f"pending ({attempt}, live)", "None"),
                    (f"budget (successor ({attempt}), live)", BEFORE),
                ])
            cases.append((f"budget (session, (7, {selected}))", "None"))
        self.compare_session(cases + [
            ("pending (issue (prefix, authorization), live)", request(17, 25600, 1024)),
            ("pending (inspect (prefix, access), live)", request(17, 25600, 1024)),
        ], STAT + """
missing-selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
""")

    def test_refusals(self):
        old = (*ROOT[:5], ROOT[5] - 1, *ROOT[6:])
        self.compare_session([
            ("budget (successor wrong-mount, live)", BEFORE),
            ("pending (wrong-mount, live)", "None"),
            ("budget (successor stale, live)", BEFORE),
            ("pending (stale, live)", "None"),
            ("budget (successor denied, live)", BEFORE),
            ("pending (denied, live)", "None"),
            ("budget (successor mismatch, live)", BEFORE),
            ("pending (mismatch, live)", "None"),
        ], f"""
other is (8, Some name, 1, false, false, true, 3)
wrong-mount is issue (prefix, (Some other, Some (other, root-id)))
stale is issue ((session, Some ((7, 2, 1048576, 2097152, 512, 512), 11, 25, 1024), 17, 21), authorization)
denied is issue (prefix, (Some intent, Some (intent, {display(old)})))
mismatch is issue (prefix, (Some intent, Some (other, root-id)))
""")

    def test_bounds(self):
        cases = []
        for first, end in [(16, 20), (18, 21), (17, 17), (17, 16), (17, 26)]:
            action = f"issue ((session, assigned, {first}, {end}), authorization)"
            cases.append((f"budget (successor ({action}), live)", BEFORE))
            cases.append((f"pending ({action}, live)", "None"))
        self.compare_session(cases)

    def test_reuse(self):
        self.compare_session([
            ("pending (a, live)", request(17, 25600, 1024)),
            ("budget (remaining, live)", AFTER),
            ("progress (cancelled, live)", "ComponentCancelled"),
            ("pending (reported ((cancelled, live), failure), live)", "None"),
            ("pending (replay, live)", "None"),
            ("budget (successor replay, live)", AFTER),
            ("pending (b, live)", request(21, 25600, 1024)),
            ("progress (reported ((b, live), failure), live)", "ComponentReadFailed"),
            ("budget (spent, live)", EMPTY),
            ("pending (issue ((spent, assigned, 25, 26), authorization), live)", "None"),
        ], """
a is issue (prefix, authorization)
cancelled is abort a
remaining is successor cancelled
replay is issue ((remaining, assigned, 17, 21), authorization)
second is (7, Some name, 2, false, false, true, 3)
b is issue ((successor replay, assigned, 21, 25), (Some second, Some (second, root-id)))
spent is successor b
""")

    def test_issue_owner(self):
        self.compare_session([
            ("pending (busy, live)", request(17, 25600, 1024)),
            ("progress (busy, live)", "SearchingDirectory"),
            ("status (finished-lookup (busy, live))", "ComponentUnavailable"),
            ("pending (busy, changed)", "None"),
            ("pending (busy, (8, assigned))", "None"),
            ("pending (busy, withdrawn)", "None"),
            ("progress (lost, live)", "ComponentCancelled"),
            ("progress (crossed, live)", "ComponentCancelled"),
            ("progress (moved, live)", "ComponentCancelled"),
            ("progress (late, live)", "ComponentCancelled"),
            ("budget (successor late, live)", AFTER),
            ("progress (failed, live)", "ComponentReadFailed"),
            ("progress (reported ((failed, changed), waiting), live)", "ComponentReadFailed"),
            ("pending (refused, live)", "None"),
            ("budget (successor refused, live)", BEFORE),
        ], """
no-board : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
withdrawn is (7, no-board)
changed is (7, Some (facts, 12, 25, 1024))
started is issue (prefix, authorization)
busy is reported ((started, live), waiting)
lost is reported ((busy, withdrawn), waiting)
crossed is reported ((busy, changed), waiting)
moved is reported ((busy, (8, assigned)), failure)
late is reported ((crossed, live), failure)
failed is reported ((busy, live), failure)
refused is reported ((issue ((session, assigned, 18, 21), authorization), live), waiting)
""")

    def test_renew(self):
        self.compare_session([
            ("budget (remaining, live)", AFTER),
            ("proposal", "Some (7, 3, 29, 34, 40)"),
            ("allocated remaining", "(7, 3, 34, 40)"),
            ("budget (renewed, live)", "None"),
            ("budget (renewed, (7, Some (facts, 29, 40, 1024)))", "None"),
            ("budget (renewed, replaced)", "Some (29, 34, 1024)"),
            ("pending (old, replaced)", "None"),
            ("pending (current-open, replaced)", request(29, 25600, 1024)),
            ("budget (spent, replaced)", "Some (34, 34, 1024)"),
            ("budget (replayed, replaced)", "Some (34, 34, 1024)"),
            ("propose (next-owner, (34, 40, 6))", "Some (7, 3, 34, 40, 40)"),
            ("budget (final-session, replaced)", "None"),
            ("budget (final-session, (7, Some (facts, 34, 40, 1024)))", "Some (34, 40, 1024)"),
            ("final-reservation remaining", "(7, 3, 40, 40)"),
        ], RENEW + """
fresh is Some (facts, 29, 34, 1024)
replaced is (7, fresh)
old is issue ((renewed, fresh, 21, 25), authorization)
current-open is issue ((successor old, fresh, 29, 34), authorization)
spent is successor current-open
next-owner is (spent, replaced)
replayed is renew (next-owner, (needed, allocated receipt))
amount is (34, 40, 6)
final-reservation is reserve (allocated remaining, propose (next-owner, amount))
final-session is renew (next-owner, (amount, final-reservation receipt))
""", tickets=True)

    def test_supply(self):
        # TK-DEC-833. The original assignment starts at 11 even
        # though the mount has advanced to 21 and renewal starts at 29.
        self.compare_session([
            ("order renewal", "((7, 3, 29, 40), Some (7, 3, 29, 34, 40))"),
            ("budget (remaining, live)", AFTER),
            ("submitted previous", display(Some((REGION, 11, 25, 1024)))),
            ("submitted request", "((7, 3, 29, 40), Some (7, 3, 29, 34, 40))"),
            ("covered previous", "None"),
            ("covered request", "((7, 3, 29, 40), None)"),
            ("wrong-mount previous", "None"),
            ("wrong-mount request", "((7, 3, 29, 40), None)"),
            ("order (draw ((remaining, live, 11), supply))",
             "((7, 3, 29, 40), Some (7, 3, 29, 40, 40))"),
            ("order (draw ((remaining, live, 12), supply))", "((7, 3, 29, 40), None)"),
            ("order (draw ((remaining, live, 4), supply))", "((7, 3, 29, 40), None)"),
            ("order (draw ((remaining, live, 5), (7, 4, 29, 40)))", "((7, 4, 29, 40), None)"),
            ("order (draw ((remaining, live, 5), (8, 3, 29, 40)))", "((8, 3, 29, 40), None)"),
            ("order (draw ((remaining, live, 5), (7, 3, 24, 40)))", "((7, 3, 24, 40), None)"),
            ("order (draw ((remaining, (8, assigned), 5), supply))", "((7, 3, 29, 40), None)"),
        ], PLANNED + """
submit-order is filesystems ext4 root-renewal-order
submitted is submit-order renewal
covered is submit-order (draw ((remaining, live, 4), supply))
wrong-mount is submit-order (draw ((remaining, (8, assigned), 5), supply))
""")

    def test_confirmation(self):
        cases = [
            ("allocation remaining", "(7, 3, 34, 40)"),
            ("budget (approved, live)", "None"),
            ("budget (approved, (7, fresh))", "Some (29, 34, 1024)"),
            ("budget (finish ((renewal, 8), good), live)", AFTER),
            ("budget (finish ((declined, 7), good), live)", AFTER),
        ]
        for report in ("(unavailable, fresh, allocation)", "(assigned, unavailable, allocation)",
                       "(shifted, fresh, allocation)", "(assigned, larger, allocation)",
                       "(assigned, wider, allocation)", "(assigned, fresh, wrong-limit)",
                       "(assigned, fresh, wrong-cursor)", "(assigned, fresh, wrong-generation)",
                       "(assigned, fresh, no-receipt)", "(assigned, fresh, other-receipt)"):
            cases.append((f"budget (finish ((renewal, 7), observation {report}), live)", AFTER))
        self.compare_session(cases, PLANNED + """
allocation is drivers block-tickets reserve-on-device (order renewal)
finish is filesystems ext4 root-renewal-session
fresh is Some (facts, 29, 34, 1024)
observation is fn ((
  old : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
  new : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
  grant : Record (remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
)) -> Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
  (previous is old, replacement is new, remaining is grant remaining, receipt is grant receipt)
good is observation (assigned, fresh, allocation)
approved is finish ((renewal, 7), good)
declined is draw ((remaining, live, 4), supply)
unavailable : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
shifted is Some (facts, 12, 25, 1024)
larger is Some (facts, 29, 40, 1024)
wider is Some (facts, 29, 34, 2048)
wrong-limit is (remaining is (7, 3, 34, 41), receipt is allocation receipt)
wrong-cursor is (remaining is (7, 3, 33, 40), receipt is allocation receipt)
wrong-generation is (remaining is (7, 4, 34, 40), receipt is allocation receipt)
absent : Optional (Int, Int, Int, Int, Int) is None
no-receipt is (remaining is allocation remaining, receipt is absent)
other-receipt is (remaining is allocation remaining, receipt is Some (7, 3, 29, 34, 41))
""", tickets=True)

    def test_renewal_prefix(self):
        # Open and stat are alternative users of the same starting state.
        self.compare_session([
            ("pending (opened, owner)", request(29, 25600, 1024)),
            ("pending (queried, owner)", request(29, 25600, 1024)),
            ("budget (successor opened, owner)", "Some (34, 34, 1024)"),
            ("budget (successor queried, owner)", "Some (34, 34, 1024)"),
            ("pending (denied, owner)", "None"),
            ("budget (successor denied, owner)", "Some (29, 34, 1024)"),
            ("pending (crossed, live)", "None"),
            ("budget (successor crossed, live)", AFTER),
            ("pending (unneeded, live)", "None"),
            ("budget (successor unneeded, live)", AFTER),
        ], PLANNED + """
allocation is drivers block-tickets reserve-on-device (order renewal)
fresh is Some (facts, 29, 34, 1024)
owner is (7, fresh)
good is (previous is assigned, replacement is fresh, remaining is allocation remaining, receipt is allocation receipt)
absent : Optional (Int, Int, Int, Int, Int) is None
stale is (previous is assigned, replacement is assigned, remaining is allocation remaining, receipt is absent)
open-prefix is filesystems ext4 root-renewal-open
stat-prefix is filesystems ext4 root-renewal-stat
path is (7, name, false, 3)
access is (Some path, Some (path, root-id))
granted is (renewal, 7, good)
opened is open-prefix (granted, authorization)
queried is stat-prefix (granted, access)
other is (7, Some name, 2, false, false, true, 3)
denied is open-prefix (granted, (Some other, permit))
crossed is open-prefix ((renewal, 7, stale), authorization)
enough is draw ((remaining, live, 4), supply)
unneeded is stat-prefix ((enough, 7, good), access)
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
            ("propose ((remaining, (8, assigned)), needed)", "None"),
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
            ("propose (shifted, needed)", "None"),
            ("budget (renew (shifted, (needed, allocated receipt)), live)", AFTER),
            ("budget (renew (owner, ((29, 41, 5), allocated receipt)), live)", AFTER),
            ("allocated remaining", "(7, 3, 34, 40)"),
        ], RENEW + """
refused is reserve ((7, 4, 29, 40), proposal)
stale is (remaining, (7, Some ((7, 4, 1048576, 2097152, 512, 512), 11, 25, 1024)))
shifted is (remaining, (7, Some (facts, 21, 25, 1024)))
""", tickets=True)

    def test_stat_access(self):
        self.compare_session([
            ("pending (denied, live)", "None"),
            ("budget (successor denied, live)", BEFORE),
            ("pending (wrong, live)", "None"),
            ("pending (absent, live)", "None"),
            ("pending (stale, live)", "None"),
            ("pending (started, live)", request(17, 25600, 1024)),
            ("budget (successor started, live)", AFTER),
            ("inspected (finished-lookup (started, live))", "None"),
        ], STAT + """
other is (8, name, false, 3)
missing-request : Optional (Int, List Int, Boolean, Int) is None
denied is inspect (prefix, (Some path, Some ((7, name, true, 3), root-id)))
wrong is inspect (prefix, (Some other, Some (other, root-id)))
absent is inspect (prefix, (missing-request, Some (path, root-id)))
stale is inspect ((session, Some ((7, 4, 1048576, 2097152, 512, 512), 11, 25, 1024), 17, 21), access)
started is inspect (prefix, access)
""")

    def test_short_prefix(self):
        self.compare_headers([
            ("pending (a1, live)", request(18, 102400, 1024)),
            ("progress (withdrawn, live)", "ComponentCancelled"),
            ("pending (reported ((withdrawn, live), prior), live)", "None"),
            ("budget (successor withdrawn, live)", "Some (19, 25, 1024)"),
            ("progress (a2, live)", "ComponentUnavailable"),
            ("inspected (finished-lookup (a2, live))", "None"),
            ("pending (a2, live)", "None"),
            ("budget (successor short, live)", "Some (19, 25, 1024)"),
            ("pending (b0, live)", request(19, 25600, 1024)),
            ("progress (crossed, live)", "ComponentUnavailable"),
            ("pending (crossed, live)", "None"),
        ], self.member_records(25) + SESSION + STAT + """
short is inspect ((session, assigned, 17, 19), access)
prior is (waiting is false, delivered is Some (facts, 17, 25600, 1024, mask))
withdrawn is reported ((short, (7, Some (facts, 11, 26, 1024))), prior)
a1 is reported ((short, live), prior)
a2 is reported ((a1, live), (waiting is false, delivered is Some (facts, 18, 102400, 1024, page)))
b0 is issue ((successor a2, assigned, 19, 23), authorization)
crossed is reported ((b0, live), prior)
""", fields={"header": sealed(THREE)})

    def test_stat_then_open(self):
        path = (7, b"hello", False, 3)
        info = (path, 8, MEMBER, (0, 0, 1024, 2), (0,) * 6)
        setup = self.member_records(25) + SESSION + STAT + f"""
a0 is inspect (prefix, access)
file-id is {display(MEMBER)}
""" + deliveries("a", 17) + """
stat-result is finished-lookup (a4, live)
answer is metadata ((stat-result, Some path), (Some file-id, true))
b0 is issue ((successor a4, assigned, 21, 25), authorization)
""" + deliveries("b", 21) + "open-result is finished-lookup (b4, live)\n"
        self.compare_headers([
            ("inspected stat-result", display(Some(path))),
            ("retained stat-result", "None"),
            ("attributes answer", display(Some(info))),
            ("backing (opening (stat-result, file-grant))", "None"),
            ("pending (b0, live)", request(21, 25600, 1024)),
            ("pending (b3, live)", request(24, 49152, 256)),
            ("inspected open-result", "None"),
            ("attributes (metadata ((open-result, Some path), (Some file-id, true)))", "None"),
            ("backing (opening (open-result, permit))", "None"),
            ("backing (opening (open-result, file-grant))", display(Some((1, MEMBER, MEMBER)))),
            ("budget (successor b4, live)", EMPTY),
        ], setup, fields={"header": sealed(THREE)})


class FirstReadFixture(PreparedFixture):
    with_slots = False

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        sources = [*modules, TREE]
        if self.with_slots:
            libraries += VFS_LIBRARY
            sources.extend(MODULES)
        super().compare_text(body, libraries, sources, answer, check_file=check_file)

    def compare_read(self, cases, setup, *, tickets=False):
        # The same entry checks both a direct leaf and an external tree.
        control = ("filesystems ext4-tree tree-request empty-tree", "None")
        self.compare_headers([control, *cases], setup + """
no-ranges : List (Int, Int) is Empty
empty-tree is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, no-ranges))
""", fields={"header": sealed(THREE)}, tickets=tickets)

    def opened(self, end, *, opening=OPEN, request_source="call is Some (1, version, 1, 3)"):
        used = marked({150, *range(186, 193)}, first=129)
        setup = (self.member_records(25, file_crc=crc32c(used, SEED), opening=opening) + SESSION
                 + self.bind("used", used) + f"""
a0 is issue ((session, assigned, 17, {end}), authorization)
""" + deliveries("a", 17))
        return setup + f"""
select-file is filesystems ext4 component-file
selected-open is filesystems ext4 component-file-open
schedule is filesystems ext4 component-file-load
handoff is filesystems ext4 index-load-file
ask-file is filesystems ext4 file-load-request
deliver is filesystems ext4 file-load-return
offered is filesystems ext4 file-load-piece
state is filesystems ext4 file-load-phase
opening-issue is a4
resolved is finished-lookup (opening-issue, live)
selected is select-file (resolved, file-grant)
version is {display(MEMBER)}
{request_source}
ready is handoff (schedule (selected, call))
file-map is used concat (ones9 select-index (8 .. 1024))
reply is (waiting is false, delivered is Some (facts, 21, 44032, 1024, file-map))
"""

    def data_block(self):
        return self.bind("bytes-read", b"abcdeTAIL") + """
take-piece is filesystems ext4 file-load-collect
after is filesystems ext4 file-collected-load
payload is bytes-read concat (pad9 select-index (9 .. 1024))
located is deliver (ready, reply)
complete is deliver (located, (waiting is false, delivered is Some (facts, 22, 153600, 1024, payload)))
"""


class Ext4FirstRead(FirstReadFixture):
    def test_file_grant(self):
        self.compare_read([
            ("backing (selected-open (select-file (finished-lookup (a3, live), file-grant)))", "None"),
            ("backing (selected-open (select-file (resolved, permit)))", "None"),
            ("backing (selected-open selected)", display(Some((1, MEMBER, MEMBER)))),
            ("backing (selected-open (select-file (hidden, file-grant)))", "None"),
            ("backing (selected-open (select-file (preserved, file-grant)))", display(Some((1, MEMBER, MEMBER)))),
            ("state (handoff (schedule (selected, Some (2, version, 1, 3))))", "FileLoadUnavailable"),
            ("state (handoff (schedule (selected, Some (1, root-id, 1, 3))))", "FileLoadUnavailable"),
            ("state (handoff (schedule (selected, Some (1, version, 4, 2))))", "FileLoadUnavailable"),
            ("ask-file ready", request(21, 44032, 1024)),
        ], self.opened(23) + """
later is (7, Some (facts, 12, 25, 1024))
hidden is finished-lookup (opening-issue, later)
preserved is finished-lookup (reported ((abort opening-issue, later), failure), live)
""")

    def test_file_bound(self):
        self.compare_read([
            ("ask-file ready", request(21, 44032, 1024)),
            ("budget (successor opening-issue, live)", "Some (22, 25, 1024)"),
            ("state stopped", "FileLoadUnavailable"),
            ("ask-file stopped", "None"),
            ("offered stopped", "None"),
        ], self.opened(22) + "stopped is deliver (ready, reply)\n")

    def test_data(self):
        self.compare_read([
            ("budget (successor opening-issue, live)", "Some (23, 25, 1024)"),
            ("ask-file ready", request(21, 44032, 1024)),
            ("ask-file located", request(22, 153600, 1024)),
            ("offered located", "None"),
            ("offered complete", display(Some((MEMBER, 1, b"bcd")))),
            ("state (after (take-piece (complete, wrong)))", "FileLoadUnavailable"),
            ("state (after (take-piece (complete, exact)))", "FileLoadComplete"),
        ], self.opened(23) + self.data_block() + """
no-window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
wrong is (Some (2, 1, 3), offered complete, no-window)
exact is (Some (1, 1, 3), offered complete, no-window)
""")


SLOT = """
codes is vfs descriptor-arguments descriptor-results ()
profile is vfs descriptor-arguments descriptor-inheritance ()
limit is codes limit
vacant is vfs descriptors slots-empty limit
pairs : List (Int, Int) is Empty
streams is pairs append (1, 1) append (2, 1) append (3, 1)
receipts is vfs descriptor-arguments descriptor-inherited-owners (streams, Some (4, 1))
inherited is vfs descriptors slots-handoff ((vacant, limit), (profile statuses, receipts))
original is vfs descriptors slots-after-handoff inherited
origins is vfs descriptors slots-inherited-descriptions (inherited, limit)
proposal is vfs descriptors slots-open-path ((original, Some 32768), (true, false))
proposed is vfs descriptors slots-opening proposal
description is fn (id : Optional Int) -> Int
  id
    None then 0
    Some number then number
""" + opening_request("description proposed")

INSTALLED = """
confirmation is vfs descriptors slots-report (vfs immutable-file range-acquired opened)
installed is vfs descriptors slots-open-return ((original, proposal, confirmation), (lookup-result, codes))
committed is vfs descriptors slots-return-state installed
confirmed is vfs descriptors slots-open-reference (proposal, installed)
empty-files is vfs immutable-file empty-ranges ()
added is vfs immutable-file ranges-install (empty-files, (opened, confirmed))
files is vfs immutable-file ranges-result added
absent : Optional Int is None
arguments is vfs descriptor-arguments decode-read (4, 0, 3, absent)
fd is vfs descriptor-arguments read-descriptor arguments
reference is vfs descriptors slots-base-reference (committed, fd)
owner is vfs immutable-file ranges-file (files, reference)
observed is vfs immutable-file range-io-reference (owner, reference)
source is vfs descriptors slots-io-source ((committed, limit), (fd, observed))
operation is vfs descriptor-arguments descriptor-read (arguments, (origins, source))
command is vfs descriptor-arguments descriptor-read-request operation
invoke is vfs immutable-file ranges-call
provider is vfs immutable-file range-provider-request
planned is invoke (files, (command, Some 3))
call is provider planned
"""

CALL = """
picked is selected-open selected
errors is vfs descriptor-arguments link-read-errors ()
lookup-result is filesystems ext4 open-outcome (picked, (errors exhausted, errors not-directory))
limits is vfs descriptor-arguments descriptor-read-open proposed
opened is vfs immutable-file range-open-member (limits, backing picked)""" + INSTALLED

PUBLISH = """
agreed is vfs immutable-file range-provider-advance (piece, ack)
transfer is vfs immutable-file range-call-transfer agreed
confirm is vfs immutable-file range-confirm
result is vfs immutable-file range-outcome
decide is vfs descriptor-arguments descriptor-read-return
publish is vfs immutable-file ranges-publish-read
value is vfs immutable-file ranges-read-value
updated is vfs immutable-file ranges-after-read
"""


EXCHANGE = """
piece is vfs immutable-file range-provider-collect (planned, offered complete)
feedback is vfs immutable-file range-provider-report piece
stored is take-piece (complete, feedback)
ack is filesystems ext4 file-collection-reply stored""" + PUBLISH


class Ext4SlotRead(FirstReadFixture):
    with_slots = True

    def test_delivery(self):
        self.compare_read([
            ("proposed", "Some 5"),
            ("vfs descriptors slots-return-value installed", "Some 4"),
            ("reference", "Some (5, 1)"),
            ("vfs immutable-file ranges-changed? added", "true"),
            ("call", display(Some((5, MEMBER, 0, 3)))),
            ("ask-file ready", request(21, 44032, 1024)),
            ("ask-file located", request(22, 153600, 1024)),
            ("state (after stored)", "FileLoadComplete"),
            ("transfer", display(Some(b"abc"))),
            ("value accepted", "Some 3"),
            ("provider (invoke (updated accepted, (command, Some 3)))", display(Some((5, MEMBER, 3, 2)))),
            ("value rejected", "None"),
            ("provider (invoke (updated rejected, (command, Some 3)))", display(Some((5, MEMBER, 0, 3)))),
        ], self.opened(23, opening=SLOT, request_source=CALL) + self.data_block() + EXCHANGE
           + self.bind("copied", b"abc") + self.bind("wrong", b"abd") + """
exact is confirm (agreed, Some copied)
other is confirm (agreed, Some wrong)
accepted is publish ((files, exact), decide (operation, result exact))
rejected is publish ((files, other), decide (operation, result other))
""")

    def test_second_read(self):
        # The mount retained [23, 25). Only the driver's supply at 25
        # can replace the grant exhausted by this file's first read.
        self.compare_read([
            ("value accepted", "Some 3"),
            ("budget (successor opening-issue, live)", "Some (23, 25, 1024)"),
            ("later-call", display(Some((5, MEMBER, 3, 2)))),
            ("proposed-tickets", "Some (7, 3, 25, 27, 30)"),
            ("assigned-more remaining", "(7, 3, 27, 30)"),
            ("ask-file resumed", request(25, 44032, 1024)),
            ("ask-file checked", request(26, 153600, 1024)),
            ("state (after saved)", "FileLoadComplete"),
            ("last-transfer", display(Some(b"de"))),
            ("value second-read", "Some 2"),
            ("provider at-end", "None"),
            ("value end-read", "Some 0"),
        ], self.opened(23, opening=SLOT, request_source=CALL) + self.data_block() + EXCHANGE
           + self.bind("copied", b"abc") + self.bind("tail-copy", b"de") + """
exact is confirm (agreed, Some copied)
accepted is publish ((files, exact), decide (operation, result exact))
moved is updated accepted
next-owner is vfs immutable-file ranges-file (moved, reference)
seen is vfs immutable-file range-io-reference (next-owner, reference)
next-source is vfs descriptors slots-io-source ((committed, limit), (fd, seen))
read-more is vfs descriptor-arguments descriptor-read (arguments, (origins, next-source))
more is vfs descriptor-arguments descriptor-read-request read-more
later is invoke (moved, (more, Some 3))
later-call is provider later
retained-map is filesystems ext4 file-collection-map stored
later-plan is filesystems ext4 mapped-file-plan ((retained-map, volume), (later-call, 25, 30))
proposed-tickets is filesystems ext4 file-plan-reservation later-plan
assigned-more is drivers block-tickets reserve-on-device ((7, 3, 25, 30), proposed-tickets)
resumed is filesystems ext4 file-plan-load (later-plan, (volume, assigned-more receipt))
checked is deliver (resumed, (waiting is false, delivered is Some (facts, 25, 44032, 1024, file-map)))
offering is deliver (checked, (waiting is false, delivered is Some (facts, 26, 153600, 1024, payload)))
suffix is vfs immutable-file range-provider-collect (later, offered offering)
saved is take-piece (offering, vfs immutable-file range-provider-report suffix)
last-ack is filesystems ext4 file-collection-reply saved
assembled is vfs immutable-file range-provider-advance (suffix, last-ack)
last-transfer is vfs immutable-file range-call-transfer assembled
tail-receipt is confirm (assembled, Some tail-copy)
second-read is publish ((moved, tail-receipt), decide (read-more, result tail-receipt))
finished is updated second-read
at-end is invoke (finished, (more, absent))
no-copy : Optional List Int is None
end-receipt is confirm (at-end, no-copy)
end-read is publish ((finished, end-receipt), decide (read-more, result end-receipt))
""", tickets=True)


if __name__ == "__main__":
    unittest.main()
