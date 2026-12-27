"""TK-VIRTIO-READER-001. One synthetic byte request across queue transfers."""

from struct import pack
import unittest

from published_directory import PublishedComparison
from test_block_read import BLOCK, DRIVERS, SECTORS, TRANSPORT, VIRTIO
from test_device_tree import Some, display
from test_virtio_message import expected


OPEN = """
open is transport virtio-block open-port
phase is transport virtio-block port-phase
begin is transport virtio-block selected-reader
refused is transport virtio-block refused-port
step is transport virtio-block reader-phase
frame is transport virtio-block reader-frame
plan is transport virtio-block reader-plan
result is transport virtio-block reader-result
release is transport virtio-block reader-consumed
ask is drivers block-read block-request
piece is drivers block-read block-piece
session is (7, 3, 25165824, 512, 512)
layout is Some (session, (42, 256, 4096, 254, 513))
port is open (layout, (0, 0))
region is (7, 3, 1048576, 2097152, 512, 512)
owner is (7, 3, 11)
selection is Some (region, (11, 510, 5, 5))
reading is begin (port, selection)
"""
KEYS = SECTORS + """
advance is transport virtio-block reader-event
post is transport virtio-block reader-posted
used is transport virtio-block reader-used
copy is transport virtio-block reader-reclaimed
deliver is transport virtio-block reader-delivery
first is (7, 3, 42, 1)
second is (7, 3, 42, 2)
shape is (0, 4096, 512)
"""
EVENTS = KEYS + """
sent is advance (reading, post (first, (0, 1, 0), shape))
seen is advance (sent, used (first, 1, Some (0, 0, 513)))
half is advance (seen, copy (first, left append 0))
"""
COMPLETE = EVENTS + """
posted is advance (half, post (second, (1, 2, 0), shape))
returned is advance (posted, used (second, 2, Some (1, 0, 513)))
"""
DONE = COMPLETE + """
done is advance (returned, copy (second, right append 0))
"""
CLOSE = """
cancel is transport virtio-block reader-cancel
drain is transport virtio-block port-drain
stop is transport virtio-block port-stopped
"""
DRAIN = "Some ((7, 3, 42, 2), (7, 3, 11, 2049, 1))"
REPORT = """
report is transport virtio-block reader-report
ack is transport virtio-block reader-acknowledged
missing : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
other is Some (region, (12, 510, 5, 5))
"""
TRANSFER = """
transfer is transport virtio-block reader-transfer
offer is (first, (0, 1, 0), shape)
control is (first, 1, Some (0, 0, 513))
buffer is (first, left append 0)
receipts is (offer, control, buffer)
"""
RING_FIELDS = KEYS + f"""
inspect-index is transport virtio-block reader-used-index
observe is transport virtio-block reader-used-fields
one : List Int is {display(pack("<H", 1))}
two : List Int is {display(pack("<H", 2))}
cell : List Int is {display(pack("<II", 0, 513))}
sample is (first, 2, one)
following is (second, 2, two)
"""
RING = RING_FIELDS + """
sent is advance (reading, post (first, (0, 1, 0), shape))
seen is advance (sent, observe (sample, Some (4, cell)))
half is advance (seen, copy (first, left append 0))
posted is advance (half, post (second, (1, 2, 0), shape))
accepted is observe (following, Some (12, cell))
returned is advance (posted, accepted)
reply is copy (second, right append 0)
"""

BUILD = RING_FIELDS + """
needs is transport virtio-block reader-buffers
provide is transport virtio-block buffer-supply
build is transport virtio-block reader-begin
work is transport virtio-block reader-work
confirm is transport virtio-block reader-confirm
notice is transport virtio-block reader-notice
resolve is transport virtio-block reader-resolve
no-value : List Int is Empty
enabled-flags is no-value append 0 append 0
skip-flags is no-value append 1 append 0
installed is Some (session, (42, 256, 4096, 254, 513), (9, 31, 32, 33))
operations is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 24))
"""
CONSTRUCTION = BUILD + """
initial is provide (installed, (needs (reading, 9), 34, 35))
started is build (reading, initial)
published is operations fold started { state, i } confirm (state, (installed, work (state, installed), true))
first-flags is notice (published, installed)
sent is resolve (published, (installed, first-flags, skip-flags, true))
seen is advance (sent, observe (sample, Some (4, cell)))
half is advance (seen, copy (first, left append 0))
replacement is provide (installed, (needs (half, 9), 36, 37))
resumed is build (half, replacement)
prefix is operations select-index (0 .. 23)
last is prefix fold resumed { state, i } confirm (state, (installed, work (state, installed), true))
final-work is work (last, installed)
"""

ORDERED_SETUP = BUILD + """
ordered is transport virtio-block ordered-reader
"""
FIRST_TRANSFER = f"""
collection is transport virtio-block reader-collection
returned is transport virtio-block reader-collected
head : List Int is {display(pack("<I", 0))}
length : List Int is {display(pack("<I", 513))}
initial is provide (installed, (needs (tracking, 9), 34, 35))
started is build (tracking, initial)
published is operations fold started {{ state, i }} confirm (state, (installed, work (state, installed), true))
left0 is resolve (published, (installed, notice (published, installed), skip-flags, true))
"""
ORDERED = ORDERED_SETUP + "tracking is ordered (port, selection)\n" + FIRST_TRANSFER


def collect_piece(prefix, index):
    states = []
    for i in range(10):
        state = f"{prefix}{i}"
        data = {2: index, 3: "head", 4: "length"}.get(i, "no-value")
        states.append(f"{prefix}{i + 1} is returned ({state}, (installed, collection ({state}, installed), {data}, true))")
    return "\n".join(states) + "\n"


NEXT_TRANSFER = collect_piece("left", "one") + """
first-copy is collection (left10, installed)
half is returned (left10, (installed, first-copy, left append 0, true))
replacement is provide (installed, (needs (half, 9), 36, 37))
resumed is build (half, replacement)
visible is operations fold resumed { state, i } confirm (state, (installed, work (state, installed), true))
sending is resolve (visible, (installed, notice (visible, installed), enabled-flags, true))
right0 is resolve (sending, (installed, notice (sending, installed), no-value, true))
""" + collect_piece("right", "two") + """
second-copy is collection (right10, installed)
"""
SECOND = ORDERED + NEXT_TRANSFER
INSTALLED = ORDERED_SETUP + REPORT + TRANSFER + """
bind is transport virtio-block open-installed-port
bound is bind (installed, (0, 0))
idle is refused (begin (bound, missing))
empty is begin (idle, Some (region, (10, 510, 0, 0)))
tracking is begin (ack (empty, Some (region, (10, 510, 0, 0))), selection)
""" + FIRST_TRANSFER + NEXT_TRANSFER + """
done is returned (right10, (installed, second-copy, right append 0, true))
error is returned (right10, (installed, second-copy, right append 1, true))
"""


class VirtioReader(PublishedComparison):
    show_stages = True

    def compare_reader(self, cases, setup=""):
        calls, answers = zip(*cases, strict=True)
        body = OPEN + setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, DRIVERS + TRANSPORT, [BLOCK, VIRTIO],
                          "(" + ", ".join(answers) + ")", check_file=True)

    def test_start(self):
        self.compare_reader([
            ("step reading", "Prepared"),
            ("frame reading", expected(2048)),
            ("ask (piece (selection, 0))", "Some (7, 3, 11, 1048576, 512)"),
            ("plan reading", "PublishChain ((7, 3, 42, 1), (0, 1, 0), (0, 4096, 512))"),
            ("phase (refused reading)", "Unavailable"),
            ("result (reading, owner)", "Receiving"),
            ("result (reading, (7, 4, 11))", "UnrelatedRead"),
            ("phase (release (reading, owner))", "Unavailable"),
            ("phase (refused conflict)", "Prepared"),
            ("transport virtio-block port-frame (refused conflict)", expected(2048)),
            ("phase (refused absent)", "Idle"),
        ], """
busy is transport virtio-block reserve-read (port, ask (piece (selection, 0)))
conflict is begin (busy, selection)
missing : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
absent is begin (port, missing)
""")

    def test_admission(self):
        region = (7, 3, 1048576, 2097152, 512, 512)
        request = (11, 510, 5, 5)
        cases = []
        for i, bad in [(0, 8), (1, 4), (2, -512), (2, 1), (3, 513), (3, 0),
                       (3, 12 * 1024**3), (4, 256), (5, 1024)]:
            changed = list(region)
            changed[i] = bad
            cases.append((tuple(changed), request))
        for bad in [(0, 1, 1, 1), (11, -1, 1, 1), (11, 510, -1, 1),
                    (11, 510, 5, 4), (11, 2097151, 2, 2), (11, 2097153, 0, 0)]:
            cases.append((region, bad))
        setup = "rows0 : List ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is Empty\n"
        for i, row in enumerate(cases + [(region, request)]):
            setup += f"rows{i+1} is rows{i} append {display(row)}\n"
        setup += f"""
idle? is fn (
  source : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int)),
  item : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> Boolean
  initial is open (source, (0, 0))
  phase (refused (begin (initial, Some item)))
    Idle then true
    otherwise false
empty : List Boolean is Empty
checks is rows{len(cases)+1} fold empty {{ results, row }} results append (idle? (layout, row))
"""
        self.compare_reader([
            ("checks", display([True] * len(cases) + [False])),
            ("frame reading", expected(2048)),
        ], setup)

    def test_empty(self):
        self.compare_reader([
            ("frame empty", "None"),
            ("plan empty", "NoPublication"),
            ("result (empty, owner)", "Received Empty"),
            ("result (empty, (7, 3, 12))", "UnrelatedRead"),
            ("phase (refused empty)", "Unavailable"),
            ("phase (release (empty, (7, 4, 11)))", "Unavailable"),
            ("phase free", "Idle"),
            ("plan following", "PublishChain ((7, 3, 42, 1), (0, 1, 0), (0, 4096, 512))"),
        ], """
empty is begin (port, Some (region, (11, 2097152, 0, 0)))
free is release (empty, owner)
following is begin (free, Some (region, (12, 0, 512, 512)))
""")

    def test_progress(self):
        self.compare_reader([
            ("step sent", "Posted"),
            ("step seen", "Used"),
            ("frame seen", "None"),
            ("step half", "Prepared"),
            ("frame half", expected(2049)),
            ("result (half, owner)", "Receiving"),
            ("deliver (half, owner)", "None"),
        ], EVENTS)

    def test_complete(self):
        region = (7, 3, 1048576, 2097152, 512, 512)
        answer = Some((region, 11, 510, 5, bytes(range(11, 16))))
        self.compare_reader([
            ("deliver (done, owner)", display(answer)),
            ("deliver (done, (7, 4, 11))", "None"),
            ("phase (release (done, owner))", "Idle"),
            ("plan following", "PublishChain ((7, 3, 42, 3), (2, 3, 0), (0, 4096, 512))"),
        ], DONE + "following is begin (release (done, owner), Some (region, (12, 7, 1, 1)))\n")

    def test_used_fields(self):
        answer = Some(((7, 3, 1048576, 2097152, 512, 512), 11, 510, 5, bytes(range(11, 16))))
        self.compare_reader([
            ("inspect-index (reading, sample)", "NoUsedStep"),
            ("inspect-index (sent, sample)", "ReadUsedEntry (4, 8)"),
            ("step seen", "Used"),
            ("deliver (half, owner)", "None"),
            ("inspect-index (posted, sample)", "NoUsedStep"),
            ("inspect-index (posted, (second, 2, one))", "WaitForUsed"),
            ("inspect-index (posted, following)", "ReadUsedEntry (12, 8)"),
            ("step stale", "Posted"), ("step waiting", "Posted"),
            ("step returned", "Used"), ("deliver (returned, owner)", "None"),
            ("deliver (done, owner)", display(answer)),
            ("inspect-index (done, following)", "NoUsedStep"),
            ("phase (release (done, owner))", "Idle"),
        ], RING + """
stale is advance (posted, observe (sample, Some (4, cell)))
waiting is advance (stale, observe ((second, 2, one), Some (4, cell)))
done is advance (advance (waiting, accepted), reply)
""")

    def test_used_failure(self):
        self.compare_reader([
            ("result (broken, owner)", "InvalidTransfer"),
            ("result (late, owner)", "InvalidTransfer"),
            ("deliver (late, owner)", "None"),
            ("phase (release (late, owner))", "Broken"),
            ("drain (release (late, owner))", DRAIN),
            ("result (cancelled, owner)", "CancelledRead"),
            ("deliver (cancelled, owner)", "None"),
            ("drain (release (cancelled, owner))", DRAIN),
        ], RING + CLOSE + """
broken is advance (posted, observe (following, Some (4, cell)))
late is advance (advance (broken, accepted), reply)
cancelled is advance (advance (cancel (posted, owner), accepted), reply)
""")

    def test_construction(self):
        answer = Some(((7, 3, 1048576, 2097152, 512, 512), 11, 510, 5, bytes(range(11, 16))))
        self.compare_reader([
            ("step started", "Building"),
            ("step published", "Published"),
            ("step sent", "Posted"),
            ("step seen", "Used"),
            ("frame half", expected(2049)),
            ("step (build (half, initial))", "Prepared"),
            ("step resumed", "Building"),
            ("step last", "Building"),
            ("final-work", "Perform ((7, 3, 42, 2), (7, 3, 11, 2049, 1), "
                           "(9, 31, 32, 33), 36, 37, 23, PrepareAvailable 32)"),
            ("work (late, installed)", "Perform ((7, 3, 42, 2), (7, 3, 11, 2049, 1), "
                                       "(9, 31, 32, 33), 36, 37, 23, PrepareAvailable 32)"),
            ("step delayed", "Published"),
            ("step sending", "Notifying"),
            ("request", "NotifyQueue ((7, 3, 42, 2), 9, 0)"),
            ("step posted", "Posted"),
            ("work (posted, installed)", "NoWork"),
            ("step returned", "Used"),
            ("deliver (returned, owner)", "None"),
            ("deliver (completed, owner)", display(answer)),
            ("deliver (build (completed, initial), owner)", display(answer)),
            ("phase (release (completed, owner))", "Idle"),
        ], CONSTRUCTION + """
late is confirm (last, (installed, work (started, installed), true))
updated is confirm (late, (installed, final-work, true))
delayed is resolve (updated, (installed, first-flags, skip-flags, true))
sending is resolve (delayed, (installed, notice (delayed, installed), enabled-flags, true))
request is notice (sending, installed)
posted is resolve (sending, (installed, request, no-value, true))
returned is advance (posted, observe (following, Some (12, cell)))
completed is advance (returned, copy (second, right append 0))
""")

    def test_construction_failure(self):
        self.compare_reader([
            ("result (last, owner)", "Receiving"),
            ("deliver (last, owner)", "None"),
            ("result (lost, owner)", "InvalidTransfer"),
            ("result (failed, owner)", "InvalidTransfer"),
            ("result (unnotified, owner)", "InvalidTransfer"),
            ("deliver (unnotified, owner)", "None"),
            ("drain (release (unnotified, owner))", DRAIN),
            ("result (late, owner)", "InvalidTransfer"),
            ("deliver (late, owner)", "None"),
            ("phase (release (late, owner))", "Broken"),
            ("drain (release (late, owner))", DRAIN),
            ("drain (release (lost, owner))", DRAIN),
            ("step wrong-owner", "Building"),
            ("result (closed, owner)", "CancelledRead"),
            ("work (closed, installed)", "NoWork"),
            ("deliver (closed, owner)", "None"),
            ("phase (release (closed, owner))", "Draining"),
            ("drain (release (closed, owner))", DRAIN),
        ], CONSTRUCTION + CLOSE + """
moved is Some (session, (42, 256, 4096, 254, 513), (9, 31, 32, 38))
lost is confirm (last, (moved, final-work, true))
failed is confirm (last, (installed, final-work, false))
updated is confirm (last, (installed, final-work, true))
sending is resolve (updated, (installed, notice (updated, installed), enabled-flags, true))
unnotified is resolve (sending, (installed, notice (sending, installed), no-value, false))
late is confirm (failed, (installed, final-work, true))
wrong-owner is cancel (last, (7, 3, 12))
closed is cancel (wrong-owner, owner)
""")

    def test_ordered(self):
        answer = Some(((7, 3, 1048576, 2097152, 512, 512), 11, 510, 5, bytes(range(11, 16))))
        self.compare_reader([
            ("step left0", "Completing"),
            ("first-copy", "Perform ((7, 3, 42, 1), (7, 3, 11, 2048, 1), "
                           "(9, 31, 32, 33), 34, 35, 10, CopyReply (35, 513))"),
            ("deliver (left10, owner)", "None"),
            ("frame half", expected(2049)),
            ("deliver (half, owner)", "None"),
            ("step (build (half, initial))", "Prepared"),
            ("collection (right3, installed)", "Perform ((7, 3, 42, 2), (7, 3, 11, 2049, 1), "
                                               "(9, 31, 32, 33), 36, 37, 3, ReadUsedHead (33, 12, 4))"),
            ("collection (right4, installed)", "Perform ((7, 3, 42, 2), (7, 3, 11, 2049, 1), "
                                               "(9, 31, 32, 33), 36, 37, 4, ReadUsedLength (33, 16, 4))"),
            ("second-copy", "Perform ((7, 3, 42, 2), (7, 3, 11, 2049, 1), "
                            "(9, 31, 32, 33), 36, 37, 10, CopyReply (37, 513))"),
            ("step stale", "Completing"),
            ("deliver (stale, owner)", "None"),
            ("phase (ack (stale, selection))", "Unavailable"),
            ("deliver (done, owner)", display(answer)),
            ("phase (ack (done, other))", "Unavailable"),
            ("phase (ack (done, selection))", "Idle"),
            ("collection (done, installed)", "NoWork"),
        ], SECOND + REPORT + """
stale is returned (right10, (installed, first-copy, left append 0, true))
done is returned (stale, (installed, second-copy, right append 0, true))
""")

    def test_installed(self):
        # Enter through the general reader on a bound port. A rejected
        # request and a zero-byte read must preserve the initial binding.
        setup = INSTALLED + """
following-read is ordered (ack (done, selection), other)
after-error is begin (release (error, owner), other)
"""
        changed = [(9, 41, 32, 33), (9, 31, 42, 33), (9, 31, 32, 43), (9, 31, 33, 32)]
        cases = [
            ("step (transfer (tracking, receipts))", "Prepared"),
            ("step left0", "Completing"),
            ("step right0", "Completing"),
            ("result (done, owner)", "Received " + display(bytes(range(11, 16)))),
            ("result (error, owner)", "FailedRead"),
            ("plan following-read", "PublishChain ((7, 3, 42, 3), (2, 3, 0), (0, 4096, 512))"),
        ]
        for state in ("tracking", "half", "following-read", "after-error"):
            receipt = f"receipt-{state}"
            setup += f"{receipt} is (needs ({state}, 9), 38, 39)\n"
            cases.append((f"step (build ({state}, provide (installed, {receipt})))", "Building"))
            for key in changed:
                other = f"Some (session, (42, 256, 4096, 254, 513), {display(key)})"
                cases.append((f"step (build ({state}, provide ({other}, {receipt})))", "Prepared"))
        self.compare_reader(cases, setup)

    def test_installed_handoff(self):
        setup = INSTALLED + CLOSE + """
start is transport virtio-block installed-reader
take is transport virtio-block installed-handoff
note is transport virtio-block handoff-report
channel is transport virtio-block handoff-port
absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
resized is Some ((7, 3, 25165825, 512, 512), (42, 256, 4096, 254, 513), (9, 31, 32, 33))
different is Some (session, (42, 256, 4096, 254, 514), (9, 31, 32, 33))
moved is Some (session, (42, 256, 4096, 254, 513), (9, 31, 32, 38))
broken is returned (right10, (installed, second-copy, right, true))
cancelled is cancel (right10, owner)
"""
        answer = Some(((7, 3, 1048576, 2097152, 512, 512), 11, 510, 5, bytes(range(11, 16))))
        cases = [
            ("frame (start (bound, (installed, selection)))", expected(2048)),
            ("frame (start (port, (installed, selection)))", "None"),
            ("phase (refused (start (bound, (moved, selection))))", "Idle"),
            ("drain (channel (take (broken, (installed, selection))))", DRAIN),
            ("drain (channel (take (cancelled, (installed, selection))))", DRAIN),
        ]
        for i, (state, queue, request, waiting, data, port) in enumerate([
                ("reading", "installed", "selection", False, None, "Unavailable"),
                ("half", "installed", "selection", True, None, "Unavailable"),
                ("half", "moved", "selection", False, None, "Unavailable"),
                ("done", "absent", "selection", False, None, "Unavailable"),
                ("done", "resized", "selection", False, None, "Unavailable"),
                ("done", "different", "selection", False, None, "Unavailable"),
                ("done", "moved", "selection", False, None, "Unavailable"),
                ("done", "installed", "other", False, None, "Unavailable"),
                ("done", "installed", "selection", False, answer, "Idle"),
                ("error", "installed", "selection", False, None, "Idle"),
                ("broken", "moved", "selection", False, None, "Unavailable"),
                ("broken", "installed", "selection", False, None, "Broken"),
                ("cancelled", "installed", "selection", False, None, "Draining")]):
            setup += f"pair{i} is take ({state}, ({queue}, {request}))\nreport{i} is note pair{i}\n"
            cases.extend([(f"report{i} waiting", display(waiting)), (f"report{i} delivered", display(data)),
                          (f"phase (channel pair{i})", port)])
        self.compare_reader(cases, setup)

    def test_consumed_handoff(self):
        # TK-DEC-843. Only the port survives consumption, including
        # the exact second submission on withdrawal or broken return.
        setup = INSTALLED + CLOSE + """
take is transport virtio-block installed-handoff
check is transport virtio-block installed-release
ready? is transport virtio-block handoff-terminal?
note is transport virtio-block handoff-report
channel is transport virtio-block handoff-port
consume is transport virtio-block handoff-consumed
original is (installed, selection)
bad-copy is returned (right10, (installed, second-copy, right, true))
stopped is cancel (right10, owner)
pending is consume (take (half, original))
pending-note is note pending
refusal is consume (check (take (done, original), (installed, other)))
"""
        cases = [
            ("phase (channel pending)", "Unavailable"),
            ("pending-note waiting", "true"),
            ("phase (channel refusal)", "Unavailable"),
            ("drain (channel spent2)", DRAIN),
            ("drain (channel spent3)", DRAIN),
        ]
        for i, (reader, port) in enumerate([
                ("done", "Idle"), ("error", "Idle"),
                ("bad-copy", "Broken"), ("stopped", "Draining")]):
            setup += f"""
live{i} is check (take ({reader}, original), original)
spent{i} is consume live{i}
report{i} is note spent{i}
"""
            cases.extend([
                (f"ready? live{i}", "true"),
                (f"ready? spent{i}", "false"),
                (f"report{i} waiting", "false"),
                (f"report{i} delivered", "None"),
                (f"phase (channel spent{i})", port),
                (f"phase (channel (consume spent{i}))", port),
                (f"phase (channel (check (spent{i}, original)))", "Unavailable"),
            ])
        self.compare_reader(cases, setup)

    def test_installed_release(self):
        # TK-DEC-840. Even a matching delivery lacks the result allowance.
        # Hold the outcome and its successor until the final observation.
        setup = INSTALLED + CLOSE + """
take is transport virtio-block installed-handoff
check is transport virtio-block installed-release
ready? is transport virtio-block handoff-terminal?
note is transport virtio-block handoff-report
channel is transport virtio-block handoff-port
original is (installed, selection)
held is take (done, original)
failed is take (error, original)
bad-copy is returned (right10, (installed, second-copy, right, true))
broken is take (bad-copy, original)
stopped is take (cancel (right10, owner), original)
more is Some (region, (11, 510, 5, 6))
view is Some ((7, 3, 1048064, 2097664, 512, 512), (11, 1022, 5, 5))
moved is Some (session, (42, 256, 4096, 254, 513), (9, 31, 33, 32))
different is Some (session, (42, 256, 4096, 254, 514), (9, 31, 32, 33))
resized is Some ((7, 3, 25165825, 512, 512), (42, 256, 4096, 254, 513), (9, 31, 32, 33))
lost is check (held, (installed, more))
"""
        answer = Some(((7, 3, 1048576, 2097152, 512, 512), 11, 510, 5, bytes(range(11, 16))))
        cases = [
            ("drain (channel (check (broken, original)))", DRAIN),
            ("drain (channel (check (stopped, original)))", DRAIN),
        ]
        for i, (result, access, port, delivered) in enumerate([
                ("held", "original", "Idle", answer),
                ("failed", "original", "Idle", None),
                ("broken", "original", "Broken", None),
                ("stopped", "original", "Draining", None),
                ("take (half, original)", "original", "Unavailable", None),
                ("take (reading, original)", "original", "Unavailable", None),
                ("held", "(installed, more)", "Unavailable", None),
                ("lost", "original", "Unavailable", None),
                ("held", "(installed, view)", "Unavailable", None),
                ("held", "(installed, other)", "Unavailable", None),
                ("held", "(installed, missing)", "Unavailable", None),
                ("held", "(moved, selection)", "Unavailable", None),
                ("held", "(different, selection)", "Unavailable", None),
                ("held", "(resized, selection)", "Unavailable", None),
                ("failed", "(installed, more)", "Unavailable", None),
                ("broken", "(moved, selection)", "Unavailable", None),
                ("stopped", "(installed, other)", "Unavailable", None)]):
            setup += f"out{i} is check ({result}, {access})\nreport{i} is note out{i}\n"
            cases.extend([(f"ready? out{i}", display(port != "Unavailable")),
                          (f"phase (channel out{i})", port),
                          (f"report{i} waiting", "false"),
                          (f"report{i} delivered", display(delivered))])
        self.compare_reader(cases, setup)

    def test_ordered_signals(self):
        prefix = "Perform ((7, 3, 42, 2), (7, 3, 11, 2049, 1), (9, 31, 32, 33), 36, 37, "
        self.compare_reader([
            ("collection (after-queue, installed)", prefix + "1, ReturnUsed 33)"),
            ("collection (quiet, installed)", prefix + "1, ConfirmSignal)"),
            ("check-only", prefix + "1, ConfirmConfiguration false)"),
            ("check-joint", prefix + "1, ConfirmConfiguration true)"),
            ("review action", "None"),
            ("review check-joint", "Some ((7, 3, 42, 2), (9, 31, 32, 33), (0, 36, 37, 1), true)"),
            ("collection (after-change, installed)", prefix + "2, ConfirmSignal)"),
            ("collection (after-joint, installed)", prefix + "2, ReturnUsed 33)"),
            ("deliver (after-joint, owner)", "None"),
            ("result (wrong, owner)", "InvalidTransfer"),
            ("result (generic, owner)", "InvalidTransfer"),
            ("deliver (generic, owner)", "None"),
            ("drain (release (generic, owner))", DRAIN),
            ("result (invalid, owner)", "InvalidTransfer"),
            ("deliver (invalid, owner)", "None"),
            ("drain (release (invalid, owner))", DRAIN),
            ("result (stopped, owner)", "CancelledRead"),
            ("deliver (stopped, owner)", "None"),
            ("drain (release (stopped, owner))", DRAIN),
        ], SECOND + CLOSE + """
notify is transport virtio-block reader-signalled
action is collection (right0, installed)
after-queue is notify (right0, (installed, action, Some (true, false)))
quiet is notify (right0, (installed, action, Some (false, false)))
changed is notify (right0, (installed, action, Some (false, true)))
joint is notify (right0, (installed, action, Some (true, true)))
check-only is collection (changed, installed)
check-joint is collection (joint, installed)
review is transport virtio-block recheck-request
recheck is transport virtio-block reader-rechecked
after-change is recheck (changed, (installed, check-only, review check-only))
after-joint is recheck (joint, (installed, check-joint, review check-joint))
invalid is recheck (joint, (installed, check-joint, review action))
wrong is recheck (joint, (installed, check-joint, review check-only))
generic is returned (joint, (installed, check-joint, no-value, true))
stopped is cancel (joint, owner)
""")

    def test_ordered_failure(self):
        self.compare_reader([
            ("result (broken, owner)", "InvalidTransfer"),
            ("deliver (broken, owner)", "None"),
            ("drain (release (broken, owner))", DRAIN),
            ("result (late, owner)", "InvalidTransfer"),
            ("deliver (late, owner)", "None"),
            ("result (short, owner)", "InvalidTransfer"),
            ("drain (release (short, owner))", DRAIN),
            ("result (failed, owner)", "FailedRead"),
            ("deliver (failed, owner)", "None"),
            ("phase (release (failed, owner))", "Idle"),
            ("step still-open", "Completing"),
            ("result (cancelled, owner)", "CancelledRead"),
            ("collection (cancelled, installed)", "NoWork"),
            ("deliver (cancelled, owner)", "None"),
            ("drain (release (cancelled, owner))", DRAIN),
        ], SECOND + CLOSE + """
changed is Some (session, (42, 256, 4096, 254, 513), (9, 31, 38, 33))
broken is returned (right10, (changed, second-copy, right append 0, true))
late is returned (broken, (installed, second-copy, right append 0, true))
short is returned (right10, (installed, second-copy, right, true))
failed is returned (right10, (installed, second-copy, right append 1, true))
still-open is cancel (right10, (7, 3, 12))
cancelled is cancel (still-open, owner)
""")

    def test_ordered_withdrawal(self):
        answer = Some(((7, 3, 1048576, 2097152, 512, 512), 11, 510, 5, bytes(range(11, 16))))
        cases = []
        for choice in ["missing", "other", "shifted", "offset", "count", "space"]:
            cases.extend([(f"step (withdraw (right10, {choice}))", "Completing"),
                          (f"phase (retire (cancelled, ({choice}, 2)))", "Unavailable")])
        self.compare_reader(cases + [
            ("deliver (complete, owner)", display(answer)),
            ("deliver (withdraw (complete, selection), owner)", display(answer)),
            ("phase (retire (complete, (selection, 2)))", "Unavailable"),
            ("phase (retire (right10, (selection, 2)))", "Unavailable"),
            ("phase (retire (cancelled, (selection, 0)))", "Unavailable"),
            ("result (cancelled, owner)", "CancelledRead"),
            ("deliver (late, owner)", "None"),
            ("phase active", "Draining"),
            ("drain active", DRAIN),
            ("cleanup active", "Clean ((7, 3, 42, 2), (7, 3, 11, 2049, 1), "
                               "(9, 31, 32, 33), 36, 37, false, 2, 0, MaskSignals)"),
            ("phase (stop (active, (second, true, true, true)))", "Draining"),
        ], SECOND + CLOSE + REPORT + """
withdraw is transport virtio-block reader-withdraw
retire is transport virtio-block reader-retirement
cleanup is transport virtio-block port-cleanup
shifted is Some ((7, 3, 1049088, 2097152, 512, 512), (11, 510, 5, 5))
offset is Some (region, (11, 511, 5, 5))
count is Some (region, (11, 510, 4, 5))
space is Some (region, (11, 510, 5, 6))
unrelated is withdraw (right10, shifted)
complete is returned (unrelated, (installed, second-copy, right append 0, true))
cancelled is withdraw (right10, selection)
late is returned (cancelled, (installed, second-copy, right append 0, true))
active is retire (late, (selection, 2))
""")

    def test_installed_retirement(self):
        # TK-DEC-836. Keep the queue and byte request as one admission
        # record, including after the first sector has been returned.
        setup = ORDERED_SETUP + REPORT + CLOSE + """
bind is transport virtio-block open-installed-port
original is (installed, selection)
tracking is transport virtio-block installed-reader (bind (installed, (0, 0)), original)
""" + FIRST_TRANSFER + NEXT_TRANSFER + """
withdraw is transport virtio-block installed-withdraw
retire is transport virtio-block installed-retirement
cleanup is transport virtio-block port-cleanup
absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
swapped is Some (session, (42, 256, 4096, 254, 513), (9, 32, 31, 33))
unrelated is withdraw (right10, (swapped, selection))
complete is returned (unrelated, (installed, second-copy, right append 0, true))
error is returned (right10, (installed, second-copy, right append 1, true))
broken is returned (right10, (installed, second-copy, right, true))
cancelled is withdraw (unrelated, original)
late is returned (cancelled, (installed, second-copy, right append 0, true))
active is retire ((late, 2), original)
"""
        choices = ["(absent, selection)", "(installed, missing)", "(swapped, selection)"]
        # Change every session, budget, control, region and request field
        # individually. Every other field stays equal to the original.
        fields = [(7, 3, 25165824, 512, 512), (42, 256, 4096, 254, 513), (9, 31, 32, 33),
                  (7, 3, 1048576, 2097152, 512, 512), (11, 510, 5, 5)]
        for i, group in enumerate(fields):
            for j, value in enumerate(group):
                changed = fields.copy()
                changed[i] = (*group[:j], value + 1, *group[j + 1:])
                choices.append(display((Some(tuple(changed[:3])), Some(tuple(changed[3:])))))
        cases = []
        for choice in choices:
            cases.extend([
                (f"step (withdraw (right10, {choice}))", "Completing"),
                (f"phase (retire ((cancelled, 2), {choice}))", "Unavailable"),
            ])
        self.compare_reader(cases + [
            ("step (withdraw (reading, original))", "Prepared"),
            ("result (withdraw (complete, original), owner)", "Received " + display(bytes(range(11, 16)))),
            ("phase (retire ((complete, 2), original))", "Unavailable"),
            ("phase (retire ((error, 2), original))", "Unavailable"),
            ("phase (retire ((right10, 2), original))", "Unavailable"),
            ("phase (retire ((cancelled, 0), original))", "Unavailable"),
            ("result (late, owner)", "CancelledRead"),
            ("deliver (late, owner)", "None"),
            ("phase active", "Draining"),
            ("drain active", DRAIN),
            ("cleanup active", "Clean ((7, 3, 42, 2), (7, 3, 11, 2049, 1), "
                               "(9, 31, 32, 33), 36, 37, false, 2, 0, MaskSignals)"),
            ("cleanup (retire ((broken, 1), original))", "Clean ((7, 3, 42, 2), (7, 3, 11, 2049, 1), "
                                                      "(9, 31, 32, 33), 36, 37, true, 1, 0, MaskSignals)"),
        ], setup)

    def test_installed_recheck(self):
        # TK-DEC-837. The current observation decides whether to
        # withdraw. The retained pair decides who can do so.
        setup = INSTALLED + CLOSE + """
review is transport virtio-block installed-recheck
retire is transport virtio-block installed-retirement
absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
swapped is Some (session, (42, 256, 4096, 254, 513), (9, 32, 31, 33))
shifted is Some (region, (11, 511, 5, 5))
original is (installed, selection)
lost is (absent, missing)
pending is (right10, original)
valid is review (pending, original)
cancelled is review ((valid, original), lost)
still-cancelled is review ((cancelled, original), original)
unrelated is review ((right10, (swapped, selection)), lost)
complete is returned (unrelated, (installed, second-copy, right append 0, true))
broken is returned (right10, (installed, second-copy, right, true))
"""
        self.compare_reader([
            ("step valid", "Completing"),
            ("result (review (pending, (swapped, selection)), owner)", "CancelledRead"),
            ("result (review (pending, (installed, shifted)), owner)", "CancelledRead"),
            ("result (review (pending, (installed, missing)), owner)", "CancelledRead"),
            ("result (review (pending, (absent, selection)), owner)", "CancelledRead"),
            ("step (review ((right10, (installed, shifted)), lost))", "Completing"),
            ("step (review ((right10, lost), lost))", "Completing"),
            ("result (complete, owner)", "Received " + display(bytes(range(11, 16)))),
            ("result (still-cancelled, owner)", "CancelledRead"),
            ("drain (retire ((still-cancelled, 1), original))", DRAIN),
            ("result (review ((done, original), lost), owner)", "Received " + display(bytes(range(11, 16)))),
            ("result (review ((error, original), lost), owner)", "FailedRead"),
            ("result (review ((broken, original), lost), owner)", "InvalidTransfer"),
        ], setup)

    def test_ordered_retirement(self):
        self.compare_reader([
            ("result (failed, owner)", "FailedRead"),
            ("phase (retire (failed, (selection, 1)))", "Unavailable"),
            ("phase (ack (failed, selection))", "Idle"),
            ("phase (retire (before-build, (selection, 1)))", "Unavailable"),
            ("drain (ack (before-build, selection))", DRAIN),
            ("result (after, owner)", "InvalidTransfer"),
            ("deliver (after, owner)", "None"),
            ("phase p0", "Broken"),
            ("drain p0", DRAIN),
            ("request", "Some ((7, 3, 42, 2), (7, 3, 11, 2049, 1), (9, 31, 32, 33), (0, 36, 37, 0), true, 1)"),
            ("drain p3", DRAIN),
            ("phase p9", "Broken"),
            ("drain p9", DRAIN),
            ("phase p10", "Stopped"),
            ("drain p10", "None"),
        ], SECOND + CLOSE + REPORT + """
withdraw is transport virtio-block reader-withdraw
retire is transport virtio-block reader-retirement
cleanup is transport virtio-block port-cleanup
done is transport virtio-block port-cleaned
reset is transport virtio-block port-reset
failed is returned (right10, (installed, second-copy, right append 1, true))
before-build is withdraw (half, selection)
short is returned (right10, (installed, second-copy, right, true))
after is withdraw (short, selection)
p0 is retire (after, (selection, 1))
p1 is done (p0, (cleanup p0, true))
request is transport virtio-block reset-request (cleanup p1)
writer is (second, (7, 3, 11, 2049, 1), (9, 31, 32, 33), (0, 36, 37, 0), true, 1)
check is (second, (7, 3, 11, 2049, 1), (9, 31, 32, 33), (0, 36, 37, 1), true, 1)
p2 is reset (p1, (cleanup p1, Some (writer, 0)))
p3 is reset (p2, (cleanup p2, Some (check, 0)))
""" + "".join(f"p{i+1} is done (p{i}, (cleanup p{i}, true))\n" for i in range(3, 10)))

    def test_ordered_admission(self):
        self.compare_reader([
            ("phase (refused (ordered (port, missing)))", "Idle"),
            ("phase (refused (ordered (port, wrong)))", "Idle"),
            ("phase (release (empty, owner))", "Idle"),
            ("step (advance (tracking, post offer))", "Prepared"),
            ("step (transfer (tracking, receipts))", "Prepared"),
            ("step (advance (half, post next-post))", "Prepared"),
            ("step aggregate", "Prepared"),
            ("step grouped", "Prepared"),
            ("deliver (grouped, owner)", "None"),
            ("step (advance (right10, copy (second, right append 0)))", "Completing"),
        ], SECOND + REPORT + TRANSFER + """
wrong is Some ((7, 4, 1048576, 2097152, 512, 512), (11, 510, 5, 5))
empty is ordered (port, Some (region, (11, 510, 0, 0)))
next-post is (second, (1, 2, 0), shape)
next-copy is (second, right append 0)
aggregate is transfer (half, (next-post, (second, 2, Some (1, 0, 513)), next-copy))
grouped is transport virtio-block reader-ring-transfer (half, (next-post, (following, Some (12, cell)), next-copy))
""")

    def test_ring_transfer(self):
        answer = Some(((7, 3, 1048576, 2097152, 512, 512), 11, 510, 5, bytes(range(11, 16))))
        self.compare_reader([
            ("step (batch (sent, combined))", "Posted"),
            ("step (batch (seen, combined))", "Used"),
            ("frame middle", expected(2049)),
            ("deliver (middle, owner)", "None"),
            ("deliver (complete, owner)", display(answer)),
            ("deliver (batch (complete, combined), owner)", display(answer)),
            ("phase (release (complete, owner))", "Idle"),
            ("result (wrong-slot, owner)", "InvalidTransfer"),
            ("deliver (wrong-slot, owner)", "None"),
            ("drain (release (wrong-slot, owner))", DRAIN),
        ], RING + TRANSFER + CLOSE + """
batch is transport virtio-block reader-ring-transfer
combined is (offer, (sample, Some (4, cell)), buffer)
middle is batch (reading, combined)
second-post is (second, (1, 2, 0), shape)
last is (second, right append 0)
complete is batch (middle, (second-post, (following, Some (12, cell)), last))
wrong-slot is batch (middle, (second-post, (following, Some (4, cell)), last))
""")

    def test_ring_keys(self):
        self.compare_reader([
            ("step stale-post", "Prepared"),
            ("step stale-control", "Posted"),
            ("step stale-buffer", "Used"),
            ("step waiting", "Posted"),
            ("step also-waiting", "Posted"),
            ("deliver (stale-buffer, owner)", "None"),
            ("frame resumed", expected(2049)),
            ("step (advance (waiting, observe fields-seen))", "Used"),
        ], RING + TRANSFER + f"""
batch is transport virtio-block reader-ring-transfer
fields-seen is (sample, Some (4, cell))
stale-post is batch (reading, ((second, (0, 1, 0), shape), fields-seen, buffer))
stale-control is batch (reading, (offer, ((second, 2, one), Some (4, cell)), buffer))
stale-buffer is batch (reading, (offer, fields-seen, (second, left append 0)))
old : List Int is {display(bytes(2))}
waiting is batch (reading, (offer, ((first, 2, old), Some (4, cell)), buffer))
also-waiting is batch (waiting, (offer, fields-seen, buffer))
resumed is advance (stale-buffer, copy buffer)
""")

    def test_transfer(self):
        answer = Some(((7, 3, 1048576, 2097152, 512, 512), 11, 510, 5, bytes(range(11, 16))))
        self.compare_reader([
            ("frame middle", expected(2049)),
            ("deliver (middle, owner)", "None"),
            ("deliver (complete, owner)", display(answer)),
            ("deliver (done, owner)", display(answer)),
            ("phase (release (complete, owner))", "Idle"),
        ], DONE + TRANSFER + """
middle is transfer (reading, receipts)
complete is transfer (middle, ((second, (1, 2, 0), shape), (second, 2, Some (1, 0, 513)), (second, right append 0)))
""")

    def test_transfer_keys(self):
        self.compare_reader([
            ("step stale-post", "Prepared"),
            ("step stale-control", "Posted"),
            ("step stale-buffer", "Used"),
            ("deliver (stale-buffer, owner)", "None"),
            ("frame resumed", expected(2049)),
        ], KEYS + TRANSFER + """
stale-post is transfer (reading, ((second, (0, 1, 0), shape), control, buffer))
stale-control is transfer (reading, (offer, (second, 1, Some (0, 0, 513)), buffer))
stale-buffer is transfer (reading, (offer, control, (second, left append 0)))
resumed is advance (stale-buffer, copy buffer)
""")

    def test_partial_transfer(self):
        self.compare_reader([
            ("step (transfer (sent, receipts))", "Posted"),
            ("step (transfer (seen, receipts))", "Used"),
            ("frame (transfer (half, receipts))", expected(2049)),
        ], EVENTS + TRANSFER)

    def test_transfer_failure(self):
        self.compare_reader([
            ("result (broken, owner)", "InvalidTransfer"),
            ("phase (release (broken, owner))", "Broken"),
            ("deliver (broken, owner)", "None"),
            ("result (failed, owner)", "FailedRead"),
            ("phase (release (failed, owner))", "Idle"),
            ("deliver (failed, owner)", "None"),
        ], KEYS + TRANSFER + """
broken is transfer (reading, (offer, (first, 1, Some (0, 0, 512)), buffer))
failed is transfer (reading, (offer, control, (first, left append 1)))
""")

    def test_transfer_order(self):
        self.compare_reader([
            ("phase (release (bad-post, owner))", "Broken"),
            ("phase (release (bad-buffer, owner))", "Broken"),
            ("step delayed", "Posted"),
            ("deliver (delayed, owner)", "None"),
            ("result (late, owner)", "CancelledRead"),
            ("phase (release (late, owner))", "Draining"),
        ], KEYS + TRANSFER + CLOSE + """
bad-post is transfer (reading, ((first, (0, 1, 1), shape), control, buffer))
bad-buffer is transfer (reading, (offer, control, (first, left)))
delayed is transfer (reading, (offer, (first, 0, Some (0, 0, 513)), buffer))
late is transfer (cancel (delayed, owner), receipts)
""")

    def test_handoff(self):
        region = (7, 3, 1048576, 2097152, 512, 512)
        answer = Some((region, 11, 510, 5, bytes(range(11, 16))))
        cases = []
        setup = DONE + CLOSE + REPORT + """
collect-read is transport virtio-block reader-handoff
note is transport virtio-block handoff-report
successor is transport virtio-block handoff-port
cancelled is cancel (returned, owner)
broken is advance (posted, used (second, 2, Some (1, 0, 512)))
failed is advance (returned, copy (second, right append 1))
view is Some ((7, 3, 1048064, 2097664, 512, 512), (11, 1022, 5, 5))
"""
        for i, (state, request, waiting, data, port) in enumerate([
                ("half", "selection", True, None, "Unavailable"),
                ("done", "other", False, None, "Unavailable"),
                ("done", "view", False, None, "Unavailable"),
                ("done", "selection", False, answer, "Idle"),
                ("broken", "selection", False, None, "Broken"),
                ("failed", "selection", False, None, "Idle"),
                ("cancelled", "other", False, None, "Unavailable"),
                ("cancelled", "selection", False, None, "Draining")]):
            setup += f"pair{i} is collect-read ({state}, {request})\nreport{i} is note pair{i}\n"
            cases.extend([(f"report{i} waiting", display(waiting)), (f"report{i} delivered", display(data)),
                          (f"phase (successor pair{i})", port)])
        self.compare_reader(cases + [("drain (successor pair7)", DRAIN)], setup)

    def test_waiting_report(self):
        self.compare_reader([
            ("pending waiting", "true"),
            ("pending delivered", "None"),
            ("foreign waiting", "false"),
            ("foreign delivered", "None"),
            ("phase (ack (half, selection))", "Unavailable"),
            ("declined waiting", "false"),
            ("declined delivered", "None"),
            ("phase (ack (invalid, selection))", "Unavailable"),
            ("phase (refused invalid)", "Idle"),
        ], EVENTS + REPORT + """
pending is report (half, selection)
foreign is report (half, other)
invalid is begin (port, missing)
declined is report (invalid, selection)
""")

    def test_matched_report(self):
        region = (7, 3, 1048576, 2097152, 512, 512)
        answer = Some((region, 11, 510, 5, bytes(range(11, 16))))
        setup = DONE + REPORT + """
visible is report (done, selection)
budget is Some (region, (11, 510, 5, 6))
shift is Some (region, (11, 511, 5, 5))
length is Some (region, (11, 510, 4, 5))
view is Some ((7, 3, 1048064, 2097664, 512, 512), (11, 1022, 5, 5))
"""
        cases = [
            ("visible waiting", "false"),
            ("visible delivered", display(answer)),
            ("phase (ack (done, selection))", "Idle"),
        ]
        # "view" changes both origin and offset to select the same physical bytes.
        for key in ("missing", "other", "budget", "shift", "length", "view"):
            setup += f"wrong-{key} is report (done, {key})\n"
            cases.extend([(f"wrong-{key} delivered", "None"),
                          (f"phase (ack (done, {key}))", "Unavailable")])
        self.compare_reader(cases, setup)

    def test_failed_report(self):
        self.compare_reader([
            ("closed waiting", "false"),
            ("closed delivered", "None"),
            ("phase (ack (cancelled, selection))", "Draining"),
            ("phase (ack (cancelled, other))", "Unavailable"),
            ("bad waiting", "false"),
            ("bad delivered", "None"),
            ("phase (ack (broken, selection))", "Broken"),
            ("failure waiting", "false"),
            ("failure delivered", "None"),
            ("phase (ack (failed, selection))", "Idle"),
        ], COMPLETE + CLOSE + REPORT + """
cancelled is cancel (returned, owner)
closed is report (cancelled, selection)
broken is advance (posted, used (second, 2, Some (1, 0, 512)))
bad is report (broken, selection)
failed is advance (returned, copy (second, right append 1))
failure is report (failed, selection)
""")

    def test_large_block(self):
        region = (7, 3, 1048576, 2097152, 4096, 4096)
        answer = Some((region, 11, 8190, 2, bytes([11, 12])))
        self.compare_reader([
            ("phase (refused missing)", "Idle"),
            ("frame whole", expected(2056, 8)),
            ("plan whole", "PublishChain ((7, 3, 42, 1), (0, 1, 0), (3, 1024, 1024))"),
            ("deliver (complete, owner)", display(answer)),
            ("phase (release (complete, owner))", "Idle"),
        ], SECTORS + f"""
start is transport virtio-block region-reader
large is (7, 3, 25165824, 4096, 4096)
queue is open (Some (large, (42, 256, 1024, 4, 4097)), (0, 0))
request is (11, 8190, 2, 2)
absent : Optional (Int, Int, Int, Int, Int, Int) is None
missing is start (queue, (absent, request))
whole is start (queue, (Some {display(region)}, request))
ticket is (7, 3, 42, 1)
advance is transport virtio-block reader-event
post is transport virtio-block reader-posted
used is transport virtio-block reader-used
copy is transport virtio-block reader-reclaimed
deliver is transport virtio-block reader-delivery
sent is advance (whole, post (ticket, (0, 1, 0), (3, 1024, 1024)))
seen is advance (sent, used (ticket, 1, Some (0, 0, 4097)))
pad is bytes8 concat bytes8
zeros is pad concat pad concat pad concat bytes8
complete is advance (seen, copy (ticket, (zeros concat left) append 0))
""")

    def test_cancel(self):
        self.compare_reader([
            ("step stale", "Used"),
            ("result (closed, owner)", "CancelledRead"),
            ("deliver (closed, owner)", "None"),
            ("result (late, owner)", "CancelledRead"),
            ("phase (release (closed, (7, 3, 10)))", "Unavailable"),
            ("phase pending", "Draining"),
            ("drain pending", DRAIN),
            ("phase (stop (pending, (first, true, true, true)))", "Draining"),
            ("phase (stop (pending, (second, true, true, true)))", "Stopped"),
        ], COMPLETE + CLOSE + """
stale is cancel (returned, (7, 3, 12))
closed is cancel (stale, owner)
late is advance (closed, copy (second, right append 0))
pending is release (late, owner)
""")

    def test_broken(self):
        self.compare_reader([
            ("step waiting", "Posted"),
            ("result (failure, owner)", "InvalidTransfer"),
            ("deliver (failure, owner)", "None"),
            ("result (closed, owner)", "InvalidTransfer"),
            ("phase pending", "Broken"),
            ("drain pending", DRAIN),
            ("phase (stop (pending, (second, true, false, true)))", "Broken"),
            ("phase (stop (pending, (second, true, true, true)))", "Stopped"),
        ], EVENTS + CLOSE + """
posted is advance (half, post (second, (1, 2, 0), shape))
waiting is advance (posted, used (first, 2, Some (1, 0, 513)))
failure is advance (waiting, used (second, 2, Some (1, 0, 512)))
closed is cancel (failure, owner)
pending is release (closed, owner)
""")

    def test_device_error(self):
        self.compare_reader([
            ("step unrelated", "Used"),
            ("result (failed, owner)", "FailedRead"),
            ("result (late, owner)", "FailedRead"),
            ("deliver (failed, owner)", "None"),
            ("phase (release (failed, owner))", "Idle"),
        ], COMPLETE + """
unrelated is advance (returned, copy (first, left append 0))
failed is advance (unrelated, copy (second, right append 1))
late is advance (failed, copy (second, right append 0))
""")

    def test_status(self):
        for i, (status, outcome) in enumerate([(2, "UnsupportedTransfer"), (255, "InvalidTransfer")]):
            if i:
                self.new_workspace()
            self.compare_reader([
                ("result (failure, owner)", outcome),
                ("deliver (failure, owner)", "None"),
                ("phase (release (failure, owner))", "Idle"),
            ], COMPLETE + f"failure is advance (returned, copy (second, right append {status}))\n")


if __name__ == "__main__":
    unittest.main()
