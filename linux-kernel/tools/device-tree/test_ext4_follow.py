"""TK-DEC-502. Follow an inode-resident final link on invented media."""

import unittest

from published_directory import VFS_LIBRARY
from test_descriptor_handoff import MODULES
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import USED, marked
from test_ext4_descent import CHILD, directory
from test_ext4_directory import record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, inode
from test_ext4_iteration import WALK, plan
from test_ext4_link import link_inode
from test_ext4_lookup import MEMBERS, ONE, LookupComparison, request
from test_ext4_open import EXCHANGE, INSTALL, MOUNT, OPEN
from test_ext4_walk import OPEN as DESCEND
from test_namespace import TREE
from test_open_flags import FLAGS


NAMES = sealed_leaf(record(2, b".", 2) + record(2, b"..", 2)
                    + record(13, b"sh", 7) + record(11, b"busybox", 1, 976))
DESTINATION = (*REGION[:4], 11, GENERATION, 5, 0o755, 1)
FOLLOW = OPEN + """
inspect-target is filesystems ext4 member-target
link is inspect-target ((lookup (complete, key), 17, 256), Some (facts, 17, 11264, 256, link-data))
restart is filesystems ext4 open-search
next-request is filesystems ext4 open-redirect
"""
PAIR = """
transfers : List Int is Empty
steps is transfers append 0 append 1
transfer is fn (
  (ticket : Int, offset : Int, step : Int), (bits : List Int, data : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  step = 0
    true then Some ((7, 3, 1048576, 2097152, 512, 512), ticket, 3072, 1024, bits)
    false then Some ((7, 3, 1048576, 2097152, 512, 512), ticket + 1, offset, 1024, data)
"""


def page(result, start, ticket, offset, data):
    # Keep one receiver for each pair when no intermediate observation
    # is needed. The bitmap and directory still get separate tickets.
    return (f"{result} is steps fold {start} {{ state, n }} "
            f"receive ((state, {ticket} + n, 1024), transfer (({ticket}, {offset}, n), "
            f"(bitmap, {data})))\n")


def checked_page(result, start, ticket, offset, data):
    # Gate each delivery on the exact expected request, including the
    # region and capacity. The final inode cannot be reached if either
    # the bitmap or the data request is missing or disagrees.
    return f"""
matches? is fn (
  (region : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int)),
  step : Int
) -> Boolean
  right-region is region = {display(REGION)}
  step = 0
    true then right-region and (request = ({ticket}, 3072, 1024, 1024))
    false then right-region and (request = ({ticket + 1}, {offset}, 1024, 1024))

checked-reply is fn (
  pending : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
  (step : Int, bits : List Int, data : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
  pending
    None then missing
    Some fields then proposed ((step, bits, data), matches? (fields, step))

proposed is fn (
  (step : Int, bits : List Int, data : List Int), correct : Boolean
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
  correct
    false then missing
    true then transfer (({ticket}, {offset}, step), (bits, data))

{result} is steps fold {start} {{ state, n }} receive ((state, {ticket} + n, 1024), checked-reply (ask (state, ({ticket} + n, 1024)), (n, bitmap, {data})))
"""


class FollowComparison(LookupComparison):
    def first_page(self):
        return PAIR + page("read-one", "start", 15, 25600, "first")

    def link(self, text):
        version = (*REGION[:4], 13, GENERATION, len(text), 0o777, 1)
        return (self.bind("key", b"sh") + self.bind("link-data", link_inode(text))
                + FOLLOW + f"version is {display(version)}\n")


class Ext4Follow(FollowComparison):
    def test_child(self):
        # A non-text byte survives the expansion. Recheck the child's
        # own block and reject the previous inode ticket.
        child = inode(CHILD, size=1024, sectors=2, mapping=leaf((0, 1, 27)))
        version = (*REGION[:4], 13, GENERATION, 3, 0o777, 1)
        self.show_stages = True
        # Keep just this path and its two components. Check all three
        # ticket requests at one call site before the checked transfer.
        source = (self.bind_block("first", ONE) + self.bind("child-record", child)
                  + self.bind_block("child-data", directory()) + self.bind("link-data", link_inode(b"x\xffy"))
                  + self.bind("path", b"bin/shell") + WALK + PAIR + page("complete", "start", 15, 25600, "first"))
        source += """
lookup is filesystems ext4 lookup-root
found? is filesystems ext4 member-found?
bin is path select-index (0 .. 3)
shell is path select-index (4 .. 9)
"""
        self.root_entry([
            ("filesystems ext4 open-redirect picked",
             display(Some((7, Some(b"bin/x\xffy"), 9, False, False, True, 39)))),
            ("filesystems ext4 open-continuation picked",
             display(Some(((7, Some(b"bin/shell"), 9, False, False, True, 40), b"bin/x\xffy", b"")))),
            ("requests", display([True, True, True])),
            ("found? (filesystems ext4 search-result answered)", "Some false"),
        ], bits=MEMBERS, prefix=marked(USED | {27}), compatible=0x1C,
           extra=source + DESCEND + page("listed", "pending", 18, 27648, "child-data") + f"""
file is lookup (listed, shell)
link is inspect-target ((file, 20, 256), Some (facts, 20, 11264, 256, link-data))
initial is (7, Some path, 9, false, false, true, 40)
picked is filesystems ext4 member-open (link, (Some initial, Some (initial, {display(version)})))
continued is filesystems ext4 open-search picked
tickets is transfers append 17 append 20 append 21
expected? is fn (n : Int, observed : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))) -> Boolean
  observed
    None then n < 21
    Some fields then (n = 21) and (fields = ({display(REGION)}, (21, 3072, 1024, 1024)))
answers : List Boolean is Empty
requests is tickets fold answers {{ seen, n }} seen append (expected? (n, ask (continued, (n, 1024))))
""" + checked_page("answered", "continued", 21, 27648, "child-data"))

    def test_errors(self):
        stale = (*REGION[:4], 13, GENERATION + 1, 7, 0o777, 1)
        self.listing([
            ("denied lookup-error", "Some -40"),
            ("directory lookup-error", "Some -20"),
            ("exhausted lookup-error", "Some -40"),
            ("backing stopped", "None"),
            ("next-request limit", "None"),
            ("failed? (restart stopped)", "true"),
            ("failed? (restart limit)", "true"),
            ("next-request expired", "None"),
            ("unavailable lookup-error", "None"),
            ("next-request redirected", display(Some((7, Some(b"busybox"), 1, False, True, True, 2)))),
        ], self.link(b"busybox") + f"""
direct is (7, Some key, 1, false, false, false, 0)
folder is (7, Some key, 1, false, true, false, 3)
spent is (7, Some key, 1, false, true, true, 0)
allowed is (7, Some key, 1, false, true, true, 3)
stopped is select-member (link, (Some direct, Some (direct, version)))
refused is select-member (link, (Some folder, Some (folder, version)))
limit is select-member (link, (Some spent, Some (spent, version)))
expired is select-member (link, (Some allowed, Some (allowed, {display(stale)})))
unavailable is outcome (expired, (-40, -20))
redirected is select-member (link, (Some allowed, Some (allowed, version)))
denied is outcome (stopped, (-40, -20))
directory is outcome (refused, (-40, -20))
exhausted is outcome (limit, (-40, -20))
""", data=NAMES)

    def test_self(self):
        self.listing([
            ("next-request first-open", display(Some((7, Some(b"sh"), 1, False, False, True, 0)))),
            ("slot (second-name, (17, 256))", "None"),
            ("slot (second-name, (20, 256))", request(13, 20)),
            ("failed? (restart last)", "true"),
            ("answer lookup-error", "Some -40"),
        ], self.link(b"sh") + """
initial is (7, Some key, 1, false, false, true, 1)
first-open is select-member (link, (Some initial, Some (initial, version)))
continued is restart first-open
""" + page("next-block", "continued", 18, 25600, "first") + """
second-name is filesystems ext4 search-result next-block
again is inspect-target ((second-name, 20, 256), Some (facts, 20, 11264, 256, link-data))
spent is (7, Some key, 1, false, false, true, 0)
last is select-member (again, (next-request first-open, Some (spent, version)))
answer is outcome (last, (-40, -20))
""", data=NAMES)

    def test_unsupported(self):
        self.listing([
            ("failed? (restart pending)", "true"),
            ("next-request pending", "None"),
            ("backing pending", "None"),
            ("answer lookup-error", "None"),
        ], self.link(b"../busybox") + """
initial is (7, Some key, 1, false, false, true, 40)
pending is select-member (link, (Some initial, Some (initial, version)))
answer is outcome (pending, (-40, -20))
""", data=NAMES)


class Ext4LinkedSlot(FollowComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, *MODULES, TREE, FLAGS],
                             answer, check_file=check_file)

    def linked(self, cases, extra=""):
        # The synthetic mount is /bin. No host paths or programs are read.
        item = inode(11, mode=0o100755, size=5, links=1, mapping=leaf((0, 1, 30)))
        source = self.link(b"busybox") + self.bind("destination", item)
        source += self.bind("path", b"/bin/sh") + self.bind("name", b"busybox")
        self.listing([
            ("delegated", display(Some((7, Some(b"sh"), 1, False, False, True, 1)))),
            ("backing first-open", "None"),
            ("ask (continued, (17, 1024))", "None"),
            ("ask (continued, (18, 1024))", plan(18, 3)),
            ("slot (second-name, (20, 256))", request(11, 20)),
            ("backing repeated", "None"),
            ("number installed", "Some 0"),
            ("reference", "Some (1, 1)"),
            *cases,
        ], source + """
mount is bin
word is 0
budget is 1
""" + MOUNT + """
permit is Some ((7, Some key, 1, false, false, true, 1), version)
first-open is select-member (link, (delegated, permit))
continued is restart first-open
""" + checked_page("next-block", "continued", 18, 25600, "first") + f"""
second-name is filesystems ext4 search-result next-block
member is inspect-target ((second-name, 20, 256), Some (facts, 20, 10752, 256, destination))
forwarded is next-request first-open
repeated is select-member (member, (forwarded, permit))
grant is Some ((7, Some name, 1, false, false, true, 0), {display(DESTINATION)})
picked is select-member (member, (forwarded, grant))
""" + INSTALL + extra, data=NAMES, blocks=(30,))

    def test_open(self):
        self.linked([])

    def test_read(self):
        # The file contains just five invented text bytes. Check that the
        # redirect and the old link grant cannot supply the file's data.
        payload = self.bind_block("payload", b"helloTAIL" + bytes(1015))
        self.linked([
            ("confirmed", "Some (1, 1)"),
            ("window", display(Some((1, DESTINATION, 0, 5)))),
            ("phase (load ((first-open, window), space))", "FileLoadUnavailable"),
            ("phase (load ((repeated, window), space))", "FileLoadUnavailable"),
            ("phase (load ((picked, window), (17, 23, 1024)))", "FileLoadUnavailable"),
            ("phase (load ((picked, window), (20, 23, 1024)))", "FileLoadUnavailable"),
            ("query requested", plan(21, 3)),
            ("query allocated", plan(22, 30)),
            ("piece received", display(Some((DESTINATION, 0, b"hello")))),
            ("phase (after-collect stopped)", "FileLoadCancelled"),
            ("file-reply stopped", "(None, None, None)"),
            ("vfs immutable-file range-call-transfer declined", "None"),
            ("file-reply accepted", display((Some((1, 0, 5)), Some((DESTINATION, 0, b"hello")), None))),
            ("phase finished", "FileLoadComplete"),
            ("vfs immutable-file range-call-transfer ready", display(Some(b"hello"))),
            ("published first-result", "Some 5"),
            ("slot-ref (both, 0)", "Some (1, 1)"),
            ("alias", "Some (1, 2)"),
            ("released closed", "Some false"),
            ("slot-ref (kept, 0)", "None"),
            ("slot-ref (kept, 1)", "Some (1, 2)"),
            ("provider stale", "None"),
            ("phase (next-load (accepted, provider stale))", "FileLoadUnavailable"),
            ("provider from-alias", display(Some((1, DESTINATION, 1, 3)))),
            ("query second-load", plan(23, 3)),
            ("query alias-allocated", plan(24, 30)),
            ("piece alias-data", display(Some((DESTINATION, 1, b"ell")))),
            ("vfs immutable-file range-call-transfer alias-ready", display(Some(b"ell"))),
            ("published alias-result", "Some 3"),
            ("provider at-end", "None"),
            ("end-report bytes", display(Some(b""))),
            ("released last-close", "Some true"),
            ("slot-ref (gone, 1)", "None"),
            ("provider after-close", "None"),
            ("phase (next-load (alias-step, provider after-close))", "FileLoadUnavailable"),
        ], payload + self.bind("whole", b"hello") + self.bind("middle", b"ell") + EXCHANGE + """
confirmed is vfs descriptors slots-open-reference (proposal, installed)
owner is vfs immutable-file range-installed (opened, confirmed)
request is (reference is reference, offset is absent, count is 8)
planned is vfs immutable-file range-call (owner, (request, Some 5))
window is vfs immutable-file range-provider-request planned
load is filesystems ext4 open-file-load
phase is filesystems ext4 file-load-phase
query is filesystems ext4 file-load-request
deliver is filesystems ext4 file-load-return
piece is filesystems ext4 file-load-piece
space is (21, 25, 1024)
requested is load ((picked, window), space)
allocation is transfer ((21, 30720, 0), (bitmap, payload))
allocated is deliver (requested, (waiting is false, delivered is allocation))
content is transfer ((21, 30720, 1), (bitmap, payload))
received is deliver (allocated, (waiting is false, delivered is content))
collection is propose-range (planned, piece received)
feedback is range-feedback collection
stopped is collect-file (filesystems ext4 cancel-file-load received, feedback)
declined is advance-range (collection, file-reply stopped)
accepted is collect-file (received, feedback)
finished is after-collect accepted
ready is advance-range (collection, file-reply accepted)

# TK-DEC-550. Fixed target decisions let this VFS comparison use a
# table with no inherited streams. The queue cases check the adapter.
confirm is vfs immutable-file range-confirm
publish is vfs immutable-file range-publish
published is vfs immutable-file range-published-value
held is vfs immutable-file range-published-state
first-return is (reference is reference, offset is absent, count is 8, bytes is Some whole, invalid is false, refused is false, untouched is false, value is Some 5)
first-result is publish (confirm (ready, Some whole), first-return)
slot-ref is vfs descriptors slots-reference
commit is vfs descriptors slots-finish
slot-table is vfs descriptors slots-state
file-state is vfs immutable-file range-state
share is vfs descriptors slots-duplicate (committed, (0, 0, true))
shared is vfs immutable-file range-copy-slot (held first-result, reference)
share-report is vfs descriptors slots-report (acquired shared)
both is slot-table (commit (committed, (share, share-report)))
close-file is vfs immutable-file range-close-slot
released is vfs immutable-file range-released
closed is close-file (file-state shared, reference)
no-ref : Optional (Int, Int) is None
note is vfs descriptors slots-note (vfs descriptors slots-report no-ref, (0, reference, released closed))
kept is slot-table (commit (both, (vfs descriptors slots-close (both, 0), note)))
alias is slot-ref (kept, 1)
invoke is vfs immutable-file range-call
provider is vfs immutable-file range-provider-request
positioned is (reference is alias, offset is Some 1, count is 3)
stale is invoke (file-state closed, (positioned with (reference is reference), Some 3))
from-alias is invoke (file-state closed, (positioned, Some 3))
second-load is next-load (accepted, provider from-alias)
alias-map is transfer ((23, 30720, 0), (bitmap, payload))
alias-allocated is deliver (second-load, (waiting is false, delivered is alias-map))
alias-block is transfer ((23, 30720, 1), (bitmap, payload))
alias-data is deliver (alias-allocated, (waiting is false, delivered is alias-block))
alias-offer is propose-range (from-alias, piece alias-data)
alias-step is collect-file (alias-data, range-feedback alias-offer)
alias-ready is advance-range (alias-offer, file-reply alias-step)
alias-return is (reference is alias, offset is Some 1, count is 3, bytes is Some middle, invalid is false, refused is false, untouched is false, value is Some 3)
alias-result is publish (confirm (alias-ready, Some middle), alias-return)
at-end is invoke (held alias-result, (request with (reference is alias), Some 5))
no-copy : Optional List Int is None
end-report is vfs immutable-file range-outcome (confirm (at-end, no-copy))
last-close is close-file (held alias-result, alias)
last-note is vfs descriptors slots-note (vfs descriptors slots-report no-ref, (1, alias, released last-close))
gone is slot-table (commit (kept, (vfs descriptors slots-close (kept, 1), last-note)))
after-close is invoke (file-state last-close, (positioned, Some 3))
""")


if __name__ == "__main__":
    unittest.main()
