"""TK-X64-Q35-ROOT-001. Board startup from invented provider observations."""

import unittest

from published_directory import PublishedComparison
from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_block_tickets import TICKETS
from test_crc32 import CHECKSUMS, CRC32
from test_device_tree import Some, display
from test_gpt import GPT
from test_virtio_activation import BUFFERS, KEY
from test_virtio_config import CONFIG
from test_virtio_message import field
from test_virtio_pci import (
    CONTROLLER, DISCOVERY, ENABLING, EXCHANGE, FEATURES, LAYOUT, PCI, PUBLICATIONS, QUEUE_REPORTS, SETUP, variant,
)
from test_virtio_pci_root import SEED


STORAGE = BOARD.with_name("q35-storage.t")
SESSION = (7, 3, 25165824, 512, 1024)
BUDGET = (42, 256, 512, 254, 1025)
FEATURE_CALLS = FEATURES + """
negotiate is board q35-storage storage-negotiation
operation is board q35-storage storage-operation
resources-of is board q35-storage storage-layout
"""
FEATURE_SETUP = FEATURE_CALLS + """
observed is collect-features (layout, (owner, f15))
confirmed is negotiate (false, observed)
"""
PUBLICATION = BUFFERS + """
key is (7, 3, 42, 0, 256, 1)
receipts is (table, available, returned, (key, 11), (key, 15))
"""
RESERVATION = """
reserve is board q35-storage reserve-storage
remaining is board q35-storage storage-remaining
inquiry is board q35-storage storage-inquiry
reserved is board q35-storage assigned-layout
supply is (7, 3, 55, 90)
assigned is reserve (storage, (supply, 19, 1024))
location is transport virtio-pci block-controller (layout, owner)
ready-port is transport virtio-block open-port (reserved assigned, (0, 0))
identity-order is transport virtio-block selected-identity (ready-port, inquiry assigned)
"""
NEGOTIATION = FEATURE_SETUP + PUBLICATION + """
activate is board q35-storage negotiated-storage
controller is (7, 3, 0, 0, 3, 0, 4096)
queue is (controller, 1, 0, 1023, 256, 0)
words is empty append (0, 25165824) append (4, 0) append (12, 254) append (20, 512)
sample is (7, 3, 11, 42, 42, words)
details is (queue, sample, resources, receipts)
storage is activate (confirmed, details)
""" + RESERVATION
SURVEYED = FEATURE_SETUP + QUEUE_REPORTS + PUBLICATION + """
inspect is board q35-storage storage-survey
requested is board q35-storage storage-field
changed? is board q35-storage storage-changed?
activate is board q35-storage surveyed-storage
complete-survey is inspect (confirmed, q14)
publication is (resources, receipts)
storage is activate (complete-survey, publication)
""" + RESERVATION
PARTS = """
parts is board q35-storage survey-buffers
none-yet : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int) is Empty
one-part is none-yet append table
two-parts is one-part append available
all-parts is two-parts append returned
"""
BINDING = (42, 512, 1025, (9, 31, 32, 33))
SURVEY_START = FEATURE_CALLS + QUEUE_REPORTS + BUFFERS + """
accepted-features is negotiate (false, collect-features (layout, (owner, f15)))
inspect is board q35-storage storage-survey
complete-survey is inspect (accepted-features, q14)
activation-request is board q35-storage activation-field
result-of is board q35-storage activated-storage
activation-step is board q35-storage activation-received
"""
ACTIVATION_REPLIES = "".join(
    f"step{i+1} is activation-step (step{i}, {display((BINDING, row))})\n"
    for i, row in enumerate(ENABLING)
) + "storage is result-of step18\n"
ACTIVATE_QUEUE = ACTIVATION_REPLIES + RESERVATION
ACTIVATED = SURVEY_START + PARTS + """
enable is board q35-storage storage-activation
step0 is enable (complete-survey, (resources, all-parts))
""" + ACTIVATE_QUEUE
PUBLISH_QUEUE = """
start is board q35-storage storage-publication
required is board q35-storage publication-buffer
prepare is board q35-storage publication-prepared
reference is board q35-storage publication-reference
publish is board q35-storage publication-received
proceed is board q35-storage published-activation
part0 is start (complete-survey, resources)
""" + "".join(
    f"pending{i} is prepare (part{i}, ({name}, true, true))\n"
    f"part{i+1} is publish (pending{i}, (Some {PUBLICATIONS[i]}, true))\n"
    for i, name in enumerate(("table", "available", "returned"))
) + "step0 is proceed part3\n"
PUBLISHED = SURVEY_START + PUBLISH_QUEUE + ACTIVATE_QUEUE
HOLD = """
stop is board q35-storage stop-publication
held is board q35-storage publication-hold
"""
PREPARED_PARTS = [((KEY, 1, 4096, 16), 31), ((KEY, 2, 518, 2), 32), ((KEY, 3, 2054, 4), 33)]
READY = """
observe is transport virtio-pci block-controller
report is transport virtio-pci block-queue-source
configure is board q35-storage root-storage
resources-of is board q35-storage storage-layout
source is observe (layout, owner)
candidate is report (layout, (owner, 1, 0, 1023, 256, 0))
offer is (7, 3, 3, 4164, 5, false)
selection is transport virtio-config pci-setup (board q35-root root-controller source, offer)
choice is transport virtio-config pci-choice selection
acceptance is (7, 3, 68, 1, 11)
words is empty append (0, 25165824) append (4, 0) append (12, 254) append (20, 512)
sample is (7, 3, 11, 42, 42, words)
resources is (512, 1025, 9)
inputs is (source, candidate, offer, acceptance, sample, resources)
identity is (7, 3, 42, 0, 256, 9)
table is ((identity, 1, 4096, 16), 31)
available is ((identity, 2, 518, 2), 32)
returned is ((identity, 3, 2054, 4), 33)
key is (7, 3, 42, 0, 256, 1)
enabled is (key, 11)
ready is (key, 15)
receipts is (table, available, returned, enabled, ready)
storage is configure (inputs, receipts)
active is resources-of storage
port is transport virtio-block open-port (active, (0, 0))
prior is drivers block-read block-read (Some (7, 2, 0, 512, 512, 512), (55, 0, 512, 512))
stale-read is transport virtio-block reserve-read (port, drivers block-read block-request prior)
frame is transport virtio-block port-frame
reserve is board q35-storage reserve-storage
remaining is board q35-storage storage-remaining
inquiry is board q35-storage storage-inquiry
reserved is board q35-storage assigned-layout
supply is (7, 3, 55, 90)
"""
FOLLOWING = """
next is drivers block-tickets reserve-on-device (remaining assigned, Some (7, 3, 74, 82, 90))
"""
OBSERVATIONS = READY + "assigned is reserve (storage, (supply, 19, 1024))\n" + FOLLOWING
DISK = (7, 3, 0, 12 * 1024**3, 512, 1024)
IDENTITY_CALLS = field("name", b"topal-root" + bytes(10)) + """
issue is transport virtio-block selected-identity
post is transport virtio-block port-posted
used is transport virtio-block port-used
copy is transport virtio-block port-reclaimed
consume is transport virtio-block inquiry-return
observe-id is transport virtio-block inquiry-observation
successor is transport virtio-block inquiry-port
scan is board q35-storage storage-discovery
"""
IDENTITY_ORDER = """
selected is inquiry assigned
order is issue (fresh, selected)
tag is (7, 3, 42, 1)
"""
IDENTITY_START = IDENTITY_CALLS + """
fresh is transport virtio-block open-port (reserved assigned, (0, 0))
""" + IDENTITY_ORDER
IDENTITY_POST = IDENTITY_START + """
posted is post (order, (tag, (0, 1, 0), (0, 512, 20)))
"""
IDENTITY_RETURN = """
reclaimed is copy (seen, (tag, name append 0))
result is consume (reclaimed, (selected, tag))
answer is observe-id result
active-assignment is (assigned, storage)
first is scan (active-assignment, answer)
"""
IDENTITY = IDENTITY_POST + "seen is used (posted, (tag, 1, Some (0, 0, 21)))" + IDENTITY_RETURN

NOTICE_SITE = """
transaction is board q35-storage storage-notification
confirmed is board q35-storage storage-notified?
board-state is (assigned, storage)
"""
NOTIFY = NOTICE_SITE + """
shift is report (layout, (owner, 1, 0, 1022, 256, 0))
moved is configure ((source, shift, offer, acceptance, sample, resources), receipts)
"""
INQUIRY_BUFFERS = """
installation is board q35-storage storage-installation (assigned, storage)
needs is transport virtio-block port-buffers (order, 9)
buffers is transport virtio-block buffer-supply (installation, (needs, 34, 35))
"""
NOTIFY_BUFFERS = IDENTITY_START + NOTIFY + INQUIRY_BUFFERS
NOTIFY_STEPS = """
work is transport virtio-block port-work
ack is transport virtio-block port-confirm
steps is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 24))
published is steps fold started { state, i } ack (state, (installation, work (state, installation), true))
notice is transport virtio-block port-notice
resolve is transport virtio-block port-resolve
request is transport virtio-block notice-request
no-value : List Int is Empty
flags is notice (published, installation)
sending is resolve (published, (installation, flags, no-value append 0 append 0, true))
send is notice (sending, installation)
wanted is request send
write is transaction (board-state, wanted)
receipt is Some (tag, 9, (7, 3, 0, 0, 3, 0, 4096), (132, 4, 12288, 4096, 4092, 2), 0)
success is confirmed (board-state, (wanted, receipt))
posted is resolve (sending, (installation, send, no-value, success))
"""
NOTIFIED_POST = NOTIFY_BUFFERS + "started is transport virtio-block port-begin (order, buffers)" + NOTIFY_STEPS
NOTIFIED_IDENTITY = NOTIFIED_POST + """
seen is used (posted, (tag, 1, Some (0, 0, 21)))
""" + IDENTITY_RETURN

INTERRUPT = """
select-line is transport virtio-pci block-interrupt
interrupt is board q35-storage storage-interrupt
indications is board q35-storage storage-indications
line is select-line (layout, Some (owner, false, 1023))
controls is (9, 31, 32, 33)
observed is (tag, controls, (0, 34, 35, 0), (7, 3, 0, 0, 3, 0, 4096), (132, 4, 4096, 4096, 0, 1))
clear : List Int is Empty
queue-byte is clear append 1
"""
STATUS = ((7, 3, 42, 1), (9, 31, 32, 33), (0, 34, 35, 0),
          (7, 3, 0, 0, 3, 0, 4096), (132, 4, 4096, 4096, 0, 1))
FIXED_STATUS = NOTIFY + "tag is (7, 3, 42, 1)\n" + INTERRUPT + """
pending is Some (tag, controls, (0, 34, 35, 0))
"""
ORDERED_STEPS = ("started is transport virtio-block port-begin-ordered (order, buffers)"
                 + NOTIFY_STEPS + INTERRUPT + """
collecting is transport virtio-block port-collection
accept is transport virtio-block port-collected
signal is transport virtio-block signal-request
call is collecting (posted, installation)
pending is signal call
bits is indications (board-state, (pending, line, observed, queue-byte))
queue-only is board q35-storage queue-signal?
signalled is accept (posted, (installation, call, no-value, queue-only bits))
""")
ORDERED_POST = NOTIFY_BUFFERS + ORDERED_STEPS
RUNNING = """
site-for is transport virtio-pci running-site
site is site-for (layout, owner)
plan is board q35-storage storage-reads
match is board q35-storage storage-rechecked
controller is (7, 3, 0, 0, 3, 0, 4096)
joint-key is (tag, controls, (0, 34, 35, 1), true)
only-key is (tag, controls, (0, 34, 35, 1), false)
blank : List (Int, Int, Int, Int, Int, Int, Int) is Empty
common : Function is { offset, width, value } (132, 4, 0, 4096, offset, width, value)
word : Function is { offset, value } (132, 4, 8192, 4096, offset, 4, value)
generation is common (21, 1, 42)
running is common (20, 1, 15)
opening is blank append running append generation
queue is opening append (common (18, 2, 1)) append (common (22, 2, 0))
live is queue append (common (24, 2, 256)) append (common (28, 2, 1))
enabled-now is live append (common (30, 2, 1023))
capacity is enabled-now append (word (0, 25165824)) append (word (4, 0))
disk is capacity append (word (12, 254)) append (word (20, 512))
snapshot is disk append generation append running
"""
CHECK_CONFIGURATION = RUNNING + """
status is transport virtio-block port-signalled
phase is transport virtio-block port-phase
drain is transport virtio-block port-drain
both is indications (board-state, (pending, line, observed, clear append 3))
changed is indications (board-state, (pending, line, observed, clear append 2))
quiet is indications (board-state, (pending, line, observed, clear append 0))
missing is indications (board-state, (pending, line, observed, clear))
joint is status (posted, (installation, call, both))
only is status (posted, (installation, call, changed))
restart is status (posted, (installation, call, quiet))
refreshed is board q35-storage storage-installation board-state
check-joint is collecting (joint, refreshed)
check-only is collecting (only, refreshed)
review is transport virtio-block recheck-request
recheck is transport virtio-block port-rechecked
joint-receipt is match (board-state, (review check-joint, site, (joint-key, controller, snapshot)))
only-receipt is match (board-state, (review check-only, site, (only-key, controller, snapshot)))
confirmed-joint is recheck (joint, (refreshed, check-joint, joint-receipt))
confirmed-only is recheck (only, (refreshed, check-only, only-receipt))
"""
RECHECK = ORDERED_POST + CHECK_CONFIGURATION
COPY_IDENTITY = """
advance : Function is { state, current, data } transport virtio-block port-collected (state, (current, transport virtio-block port-collection (state, current), data, true))
visible is advance (confirmed-joint, refreshed, no-value)
indexed is advance (visible, refreshed, queue-byte append 0)
zero is no-value append 0 append 0 append 0 append 0
head is advance (indexed, refreshed, zero)
count is advance (head, refreshed, no-value append 21 append 0 append 0 append 0)
returns is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 5))
before-copy is returns fold count { state, i } advance (state, refreshed, no-value)
copied is advance (before-copy, refreshed, name append 0)
"""
COLLECT_IDENTITY = COPY_IDENTITY + """
result is consume (copied, (selected, tag))
answer is observe-id result
"""


RESET_SOURCE = (7, 3, 0, 0, 3, 0, 4096)
RESET_FIELD = (132, 4, 0, 4096, 20, 1)


def reset_request(index):
    return (STATUS[0], (7, 3, 55, 0, 0), STATUS[1], (0, 34, 35, index), True, 2 if index < 2 else 1)


RESET = """
select-reset is board q35-storage storage-reset
record-reset is board q35-storage storage-reset-result
reset-location is transport virtio-pci running-site
reset-site is reset-location (layout, owner)
function is (7, 3, 0, 0, 3, 0, 4096)
register is (132, 4, 0, 4096, 20, 1)
request0 is (tag, (7, 3, 55, 0, 0), controls, (0, 34, 35, 0), true, 2)
request1 is (tag, (7, 3, 55, 0, 0), controls, (0, 34, 35, 1), true, 2)
request2 is (tag, (7, 3, 55, 0, 0), controls, (0, 34, 35, 2), true, 1)
write-report is (request0, function, register)
read-report is (request1, function, register)
last-report is (request2, function, register)
cleared is clear append 0
busy is clear append 15
"""


CHANGED_LIMIT = """
different is capacity append (word (12, 255)) append (word (20, 512)) append generation append running
denied is match (board-state, (review check-joint, site, (joint-key, controller, different)))
altered is recheck (joint, (refreshed, check-joint, denied))
"""


def running_reply(values):
    return f"match (board-state, (Some joint-key, site, (joint-key, controller, {values})))"


class Q35Storage(PublishedComparison):
    show_stages = True

    def compare_negotiation(self, cases, extra="", *, startup=NEGOTIATION):
        # No aggregate offer, acceptance, session or notification field.
        # Select every participating module in the caller, including the
        # board's dependencies (TOPAL-COMPILER-LIBRARY-MODULE-SELECTION-001).
        calls, expected = zip(("board q35-root root-controller location", Some((7, 3, 4096))),
                              ("transport virtio-config transfer-limit (512, 512, 254, 1025)", 1024),
                              ("transport virtio-block port-frame identity-order",
                               Some(((7, 3, 55, 0, 0), bytes([8]) + bytes(15), 21))),
                              ("drivers block-read block-range? (512, 512, 12884901888)", True),
                              ("checksums crc32 crc32 (0, name-empty)", Some(0)),
                              ("drivers gpt discovery-tickets (512, 128)", Some(34)),
                              ("next remaining", (7, 3, 82, 90)),
                              *cases, strict=True)
        setup = SETUP + LAYOUT + startup + FOLLOWING + "name-empty : List Int is Empty\n"
        body = setup + extra + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [BOARD, STORAGE, CRC32, BLOCK, TICKETS, GPT, VIRTIO, CONFIG, PCI]
        self.compare_text(body, PROFILE + CHECKSUMS + DRIVERS + TRANSPORT, modules,
                          display(expected), check_file=True)

    def test_queue_publication(self):
        cases = []
        for i, (size, alignment) in enumerate([(4096, 16), (518, 2), (2054, 4)]):
            cases.extend([
                (f"required part{i}", Some((KEY, i + 1, size, alignment))),
                (f"reference part{i}", None),
                (f"activation-request (proceed part{i})", None),
                (f"required pending{i}", None),
                (f"reference pending{i}", Some(PUBLICATIONS[i])),
                (f"activation-request (proceed pending{i})", None),
            ])
        self.compare_negotiation(cases + [
            ("required part3", None), ("reference part3", None),
            ("activation-request step0", Some((BINDING, (*ENABLING[0][:3], None)))),
            ("resources-of (result-of step0)", None),
            ("resources-of storage", Some((SESSION, BUDGET))),
            ("board q35-storage storage-installation (assigned, storage)",
             Some((SESSION, BUDGET, BINDING[3]))),
        ], startup=PUBLISHED)

    def refused_publication(self, expressions):
        setup = ""
        cases = []
        for i, expression in enumerate(expressions):
            setup += f"failed{i} is {expression}\n"
            cases.extend([(f"required failed{i}", None), (f"reference failed{i}", None),
                          (f"activation-request (proceed failed{i})", None),
                          (f"resources-of (result-of (proceed failed{i}))", None)])
        self.compare_negotiation(cases, setup, startup=PUBLISHED)

    def test_queue_preparation_loss(self):
        self.refused_publication([
            "start (inspect (accepted-features, q13), resources)",
            "start (complete-survey, (512, 512, 9))",
            "start (complete-survey, (512, 1025, 0))",
            "prepare (part0, (available, true, true))",
            "prepare (part0, (table, false, true))",
            "prepare (part1, (available, true, false))",
            "prepare (pending1, (available, true, true))",
            "prepare (part2, (((identity, 3, 2054, 4), 31), true, true))",
            "prepare (part2, (((identity, 3, 2054, 4), 32), true, true))",
            "prepare (part2, ((((7, 3, 43, 0, 256, 9), 3, 2054, 4), 33), true, true))",
            "prepare (part3, (returned, true, true))",
        ])

    def test_queue_publication_loss(self):
        first, second, last = PUBLICATIONS
        owner, ref, field = last
        changed = (owner, (*ref[:2], 41, 0), field)
        half = (owner, ref, (*field[:-1], 4))
        failed = f"publish (pending2, (Some {last}, false))"
        self.refused_publication([
            f"publish (part0, (Some {first}, true))",
            f"publish (pending0, (Some {second}, true))",
            f"publish (pending1, (Some {first}, true))",
            "publish (pending1, (reference part1, true))",
            f"publish (pending2, (Some {changed}, true))",
            f"publish (pending2, (Some {half}, true))",
            failed, f"publish ({failed}, (Some {last}, true))",
            f"publish (part3, (Some {last}, true))",
        ])

    def test_publication_stop(self):
        setup = HOLD
        cases = []
        for i in range(7):
            slot = i // 2
            current = f"pending{slot}" if i % 2 else f"part{slot}"
            setup += f"stopped{i} is stop {current}\n"
            uncertain = Some(PREPARED_PARTS[slot]) if i % 2 else None
            hold = Some((PREPARED_PARTS[:slot], uncertain))
            cases.extend([
                (f"held {current}", None), (f"held stopped{i}", hold),
                (f"held (stop stopped{i})", hold),
                (f"required stopped{i}", None), (f"reference stopped{i}", None),
                (f"activation-request (proceed stopped{i})", None),
            ])
        self.compare_negotiation(cases, setup, startup=PUBLISHED)

    def test_publication_hold(self):
        pending = Some((PREPARED_PARTS[:2], Some(PREPARED_PARTS[2])))
        self.compare_negotiation([
            ("held lost", pending), ("held late", pending),
            ("held (prepare (lost, (returned, true, true)))", pending),
            ("held (prepare (pending2, (table, true, true)))", pending),
            ("held (publish (pending2, (reference pending1, true)))", pending),
            ("held (publish (pending2, (reference part2, true)))", pending),
            ("held (prepare (part2, (table, true, true)))", Some((PREPARED_PARTS[:2], None))),
            ("held (prepare (part2, (returned, true, false)))", Some((PREPARED_PARTS[:2], None))),
            ("held (publish (part3, (reference pending2, true)))", Some((PREPARED_PARTS, None))),
            ("activation-request (proceed late)", None),
        ], HOLD + """
lost is publish (pending2, (reference pending2, false))
late is publish (lost, (reference pending2, true))
""", startup=PUBLISHED)

    def test_activation(self):
        cases = []
        for i, (owner, step, field, write, value) in enumerate(ENABLING):
            operation = (owner, step, field, Some(value) if write else None)
            cases.extend([(f"activation-request step{i}", Some((BINDING, operation))),
                          (f"resources-of (result-of step{i})", None)])
        self.compare_negotiation(cases + [
            ("activation-request step18", None),
            ("resources-of storage", Some((SESSION, BUDGET))),
            ("board q35-storage storage-installation (assigned, storage)",
             Some((SESSION, BUDGET, BINDING[3]))),
            ("remaining assigned", (7, 3, 74, 90)),
        ], startup=ACTIVATED)

    def test_activation_identity(self):
        self.compare_negotiation([
            ("answer", Some((SESSION, BUDGET, (7, 3, 55, b"topal-root")))),
            ("first", Some((DISK, 1, 56, 74, 1024))),
            ("observe-id (consume (successor result, (selected, tag)))", None),
        ], IDENTITY, startup=ACTIVATED)

    def test_activation_completion(self):
        # Carry one installation all the way through a joint interrupt.
        # Exclude the separate shifted-queue control, which uses root-storage.
        completion = (IDENTITY_START + NOTICE_SITE + INQUIRY_BUFFERS
                      + ORDERED_STEPS + CHECK_CONFIGURATION + COLLECT_IDENTITY)
        self.compare_negotiation([
            ("write", Some((STATUS[0], 9, CONTROLLER, (132, 4, 12288, 4096, 4092, 2), 0))),
            ("success", True),
            ("interrupt (board-state, (pending, line))", Some(STATUS)),
            ("both", Some((True, True))),
            ("refreshed", Some((SESSION, BUDGET, BINDING[3]))),
            ("observe-id (consume (before-copy, (selected, tag)))", None),
            ("answer", Some((SESSION, BUDGET, (7, 3, 55, b"topal-root")))),
            ("scan (board-state, answer)", Some((DISK, 1, 56, 74, 1024))),
            ("observe-id (consume (successor result, (selected, tag)))", None),
        ], completion, startup=ACTIVATED)

    def refused_activation(self, expressions, setup="", controls=()):
        cases = list(controls)
        for i, expression in enumerate(expressions):
            setup += f"failed{i} is {expression}\nrefused{i} is result-of failed{i}\n"
            cases.extend([(f"activation-request failed{i}", None), (f"resources-of refused{i}", None),
                          (f"remaining (reserve (refused{i}, (supply, 19, 1024)))", (7, 3, 55, 90))])
        self.compare_negotiation(cases, setup, startup=ACTIVATED)

    def test_activation_binding(self):
        # A late reply must still identify the same revision, mapping
        # and writable limits, translation domain and three buffers.
        bad = []
        for i in range(3):
            binding = list(BINDING)
            binding[i] += 1
            bad.append(tuple(binding))
        for i in range(4):
            controls = list(BINDING[3])
            controls[i] += 10
            bad.append((*BINDING[:3], tuple(controls)))
        first = (*ENABLING[0][:3], None)
        self.refused_activation([
            f"activation-step (step17, {display((other, ENABLING[-1]))})" for other in bad
        ] + [
            f"activation-step (replacement, {display((BINDING, ENABLING[0]))})",
            f"activation-step (resized, {display((BINDING, ENABLING[0]))})",
        ], """
other-parts is two-parts append ((identity, 3, 2054, 4), 41)
replacement is enable (complete-survey, (resources, other-parts))
resized is enable (complete-survey, ((512, 1026, 9), all-parts))
""", [
            ("activation-request replacement", Some(((42, 512, 1025, (9, 31, 32, 41)), first))),
            ("activation-request resized", Some(((42, 512, 1026, BINDING[3]), first))),
        ])

    def test_activation_refusal(self):
        def reply(state, row):
            return f"activation-step ({state}, {display((BINDING, row))})"

        old = (7, 2, *CONTROLLER[2:])
        reset = reply("step17", (*ENABLING[17][:-1], 79))
        self.refused_activation([
            "enable (inspect (accepted-features, q13), (resources, all-parts))",
            "enable (complete-survey, (resources, two-parts))",
            "enable (complete-survey, (resources, all-parts append returned))",
            reply("step5", (old, *ENABLING[5][1:])),
            reply("step6", (CONTROLLER, 37, (132, 4, 8192, 4096, 28, 2), False, 1)),
            reply("step6", ENABLING[5]), reply("step6", ENABLING[7]),
            reply("step6", (*ENABLING[6][:-1], 0)),
            reply("step12", (*ENABLING[12][:-1], 11)),
            reply("step16", (*ENABLING[16][:-1], 43)),
            reset, reply(reset, ENABLING[-1]), reply("step18", ENABLING[-1]),
        ])

    def test_survey_buffers(self):
        key = (7, 3, 42, 0, 256, 9)
        cases = []
        for prefix, role, count, alignment in [
                ("none-yet", 1, 4096, 16), ("one-part", 2, 518, 2), ("two-parts", 3, 2054, 4)]:
            cases.append((f"parts (complete-survey, (resources, {prefix}))",
                          (Some((key, role, count, alignment)), [])))
        self.compare_negotiation(cases + [
            ("parts (complete-survey, (resources, all-parts))", (None, [9, 31, 32, 33])),
            ("parts (complete-survey, ((512, 513, 9), none-yet))",
             (Some((key, 1, 4096, 16)), [])),
            ("resources-of storage", Some((SESSION, BUDGET))),
        ], PARTS, startup=SURVEYED)

    def test_survey_buffer_failures(self):
        cases = []
        for prefix in [
                "none-yet append available", "one-part append table", "one-part append returned",
                "one-part append ((identity, 2, 518, 2), 31)", "two-parts append ((identity, 3, 2054, 4), 0)",
                "none-yet append (((7, 3, 43, 0, 256, 9), 1, 4096, 16), 31)", "all-parts append table"]:
            cases.append((f"parts (complete-survey, (resources, {prefix}))", (None, [])))
        for resources in [(19, 1025, 9), (512, 512, 9), (512, 1025, 0), (512, 1025, 10)]:
            cases.append((f"parts (complete-survey, ({resources}, one-part))", (None, [])))
        self.compare_negotiation(cases + [
            ("parts (inspect (confirmed, q13), (resources, none-yet))", (None, [])),
            ("parts (inspect (confirmed, changed), (resources, all-parts))", (None, [])),
        ], PARTS + """
changed is q12 append ((7, 3, 0, 0, 3, 0, 4096), 28, (132, 4, 0, 4096, 21, 1), false, 43)
""", startup=SURVEYED)

    def test_survey(self):
        cases = []
        for i, (owner, step, field, write, _) in enumerate(DISCOVERY):
            expected = Some((owner, step, field, Some(0) if write else None))
            cases.append((f"requested (inspect (confirmed, q{i}))", expected))
        self.compare_negotiation(cases + [
            ("requested complete-survey", None),
            ("changed? complete-survey", False),
            ("resources-of storage", Some((SESSION, BUDGET))),
            ("remaining assigned", (7, 3, 74, 90)),
            ("resources-of (activate (complete-survey, (resources, early)))", None),
        ], "early is (table, available, returned, (key, 11), (key, 11))\n", startup=SURVEYED)

    def test_survey_identity(self):
        self.compare_negotiation([
            ("answer", Some((SESSION, BUDGET, (7, 3, 55, b"topal-root")))),
            ("first", Some((DISK, 1, 56, 74, 1024))),
            ("observe-id (consume (successor result, (selected, tag)))", None),
        ], IDENTITY, startup=SURVEYED)

    def test_survey_loss(self):
        cases = []
        for name in ("early", "partial", "changed", "stale-source", "other", "late"):
            cases.extend([(f"changed? {name}", name == "changed"),
                          (f"resources-of (activate ({name}, publication))", None),
                          (f"remaining (reserve (activate ({name}, publication), (supply, 19, 1024)))",
                           (7, 3, 55, 90))])
            if name != "partial":
                cases.append((f"requested {name}", None))
        self.compare_negotiation(cases, """
partial-offer is negotiate (false, collect-features (layout, (owner, f14)))
early is inspect (partial-offer, q0)
partial is inspect (confirmed, q13)
source is (7, 3, 0, 0, 3, 0, 4096)
old is (7, 2, 0, 0, 3, 0, 4096)
changed is inspect (confirmed, q12 append (source, 28, (132, 4, 0, 4096, 21, 1), false, 43))
stale-source is inspect (confirmed, q13 append (old, 29, (132, 4, 0, 4096, 20, 1), false, 11))
other is inspect (confirmed, q13 append (source, 29, (132, 4, 8192, 4096, 20, 1), false, 11))
late is inspect (confirmed, q14 append (source, 30, (132, 4, 0, 4096, 20, 1), false, 11))
""", startup=SURVEYED)

    def test_survey_geometry(self):
        cases = []
        setup = ""
        for step, value in [(21, 128), (23, 1024), (24, 0), (27, 513)]:
            i = step - 16
            changed = [(*DISCOVERY[i][:-1], value), *DISCOVERY[i + 1:]]
            setup += f"bad{step} is q{i}" + "".join(f" append {display(row)}" for row in changed) + "\n"
            cases.append((f"resources-of (activate (inspect (confirmed, bad{step}), publication))", None))
        self.compare_negotiation(cases, setup, startup=SURVEYED)

    def test_negotiation(self):
        cases = []
        for owner, step, field, write, value in EXCHANGE:
            prefix = f"collect-features (layout, (owner, f{step - 1}))"
            cases.append((f"operation (negotiate (false, {prefix}))",
                          Some((owner, step, field, Some(value) if write else None))))
        self.compare_negotiation(cases + [
            ("operation confirmed", None),
            ("resources-of storage", Some((SESSION, BUDGET))),
            ("inquiry assigned", Some((SESSION, 55))),
            ("remaining assigned", (7, 3, 74, 90)),
        ])

    def test_negotiated_identity(self):
        self.compare_negotiation([
            ("answer", Some((SESSION, BUDGET, (7, 3, 55, b"topal-root")))),
            ("first", Some((DISK, 1, 56, 74, 1024))),
            ("observe-id (consume (successor result, (selected, tag)))", None),
        ], IDENTITY)

    def test_incomplete_exchange(self):
        cases = []
        for state in ("partial", "wrong", "rejected", "crossed", "seed-state", "missing"):
            refused = f"(activate ({state}, details))"
            cases.append((f"resources-of {refused}", None))
            cases.append((f"remaining (reserve ({refused}, (supply, 19, 1024)))", (7, 3, 55, 90)))
            if state != "partial":
                cases.append((f"operation {state}", None))
        self.compare_negotiation(cases, "observe is transport virtio-pci block-controller\n" + SEED + """
partial is negotiate (false, collect-features (layout, (owner, f14)))
wrong is negotiate (true, observed)
failure is f14 append (controller, 15, (132, 4, 0, 4096, 20, 1), false, 3)
rejected is negotiate (false, collect-features (layout, (owner, failure)))
other is f14 append (controller, 15, (132, 4, 8192, 4096, 20, 1), false, 11)
crossed is negotiate (false, collect-features (layout, (owner, other)))
seed-state is negotiate (false, collect-features (seed-layout, (seed, f0)))
missing is negotiate (false, collect-features (layout, (stale, f0)))
""")

    def test_negotiated_queue(self):
        cases = []
        for queue in [((*CONTROLLER[:1], 4, *CONTROLLER[2:]), 1, 0, 0, 256, 0),
                      ((*CONTROLLER[:-1], 24), 1, 0, 0, 256, 0),
                      (CONTROLLER, 1, 0, 1024, 256, 0), (CONTROLLER, 1, 1, 0, 256, 0),
                      (CONTROLLER, 1, 0, 0, 128, 0), (CONTROLLER, 1, 0, 0, 256, 1)]:
            cases.append((f"resources-of (activate (confirmed, ({display(queue)}, sample, resources, receipts)))", None))
        self.compare_negotiation(cases + [
            ("resources-of (activate (confirmed, (queue, changed, resources, receipts)))", None),
            ("resources-of (activate (confirmed, (queue, sample, resources, early)))", None),
        ], """
changed is (7, 3, 11, 42, 43, words)
early is (table, available, returned, (key, 11), (key, 11))
""")

    def compare_storage(self, cases, extra=""):
        calls, expected = zip(("choice", Some((7, 3, 68, 1))), ("frame stale-read", None),
                              ("checksums crc32 crc32 (0, name-empty)", Some(0)),
                              ("drivers gpt discovery-tickets (512, 128)", Some(34)),
                              ("next remaining", (7, 3, 82, 90)),
                              *cases, strict=True)
        setup = SETUP + LAYOUT + OBSERVATIONS + "name-empty : List Int is Empty\n" + extra
        body = setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [BOARD, STORAGE, CRC32, BLOCK, TICKETS, GPT, VIRTIO, CONFIG, PCI]
        # A phase is a bare enum alternative. Render data strings with quotes.
        values = [value if call.startswith("phase ") else display(value)
                  for call, value in zip(calls, expected, strict=True)]
        self.compare_text(body, PROFILE + CHECKSUMS + DRIVERS + TRANSPORT, modules,
                          "(" + ", ".join(values) + ")", check_file=True)

    def test_startup(self):
        self.compare_storage([
            ("active", Some((SESSION, BUDGET))),
            ("frame (transport virtio-block reserve-identity (stale-read, 55))",
             Some(((7, 3, 55, 0, 0), bytes([8]) + bytes(15), 21))),
            ("resources-of (configure (smaller, receipts))",
             Some(((7, 3, 25165824, 512, 512), (42, 256, 512, 254, 513)))),
            ("resources-of (configure (changed, receipts))", None),
            ("resources-of (configure (missing, receipts))", None),
            ("resources-of (configure (unconfirmed, receipts))", None),
        ], """
smaller is (source, candidate, offer, acceptance, sample, (512, 513, 9))
changed is (source, candidate, offer, acceptance, (7, 3, 11, 42, 43, words), resources)
missing is (observe (layout, stale), candidate, offer, acceptance, sample, resources)
unconfirmed is (source, candidate, offer, (7, 3, 68, 1, 3), sample, resources)
""")

    def test_supply(self):
        self.compare_storage([
            ("remaining assigned", (7, 3, 74, 90)),
            ("reserved assigned", Some((SESSION, BUDGET))),
            ("inquiry assigned", Some((SESSION, 55))),
            ("remaining minimum", (7, 3, 63, 90)),
            ("inquiry minimum", Some((SESSION, 55))),
            ("remaining entire", (7, 3, 90, 90)),
            ("inquiry entire", Some((SESSION, 55))),
            ("remaining later", (7, 3, 90, 90)),
            ("inquiry later", Some((SESSION, 74))),
            ("remaining exhausted", (7, 3, 90, 90)),
            ("inquiry exhausted", None),
            ("reserved exhausted", None),
        ], """
minimum is reserve (storage, (supply, 8, 1024))
entire is reserve (storage, (supply, 35, 1024))
later is reserve (storage, (remaining assigned, 16, 1024))
exhausted is reserve (storage, (remaining entire, 8, 1024))
""")

    def test_sizing(self):
        self.compare_storage([
            ("remaining full", (7, 3, 94, 94)),
            ("inquiry full", Some((SESSION, 55))),
            ("bound full", Some(128)),
            ("remaining one-more", (7, 3, 95, 100)),
            ("bound one-more", Some(129)),
            ("remaining tiny", (7, 3, 63, 90)),
            ("bound tiny", Some(4)),
            ("remaining large", (7, 3, 66, 90)),
            ("inquiry large", Some(((7, 3, 25165824, 4096, 4096), 55))),
            ("bound large", Some(128)),
            ("bound assigned", None),
        ], """
fund is board q35-storage reserve-startup
bound is board q35-storage storage-limit
full is fund (storage, ((7, 3, 55, 94), 128, 4, 1024))
one-more is fund (storage, ((7, 3, 55, 100), 129, 4, 1024))
tiny is fund (storage, (supply, 4, 4, 1024))
wide is empty append (0, 25165824) append (4, 0) append (12, 254) append (20, 4096)
sample4k is (7, 3, 11, 42, 42, wide)
disk4k is configure ((source, candidate, offer, acceptance, sample4k, (4096, 4097, 9)), receipts)
large is fund (disk4k, (supply, 128, 4, 4096))
""")

    def test_shortage(self):
        cases = []
        for state, end, slots, reads, space in [
                ("storage", 93, 128, 4, 1024), ("storage", 94, 129, 4, 1024),
                ("storage", 94, 128, 3, 1024), ("storage", 94, 128, 4, 1023),
                ("storage", 94, 0, 4, 1024), ("storage", 94, 2**32, 4, 1024),
                ("lost", 94, 128, 4, 1024)]:
            initial = (7, 3, 55, end)
            request = f"fund ({state}, ({display(initial)}, {slots}, {reads}, {space}))"
            cases.extend([(f"remaining ({request})", initial), (f"inquiry ({request})", None),
                          (f"bound ({request})", None)])
        self.compare_storage(cases, """
fund is board q35-storage reserve-startup
bound is board q35-storage storage-limit
lost is configure (inputs, (table, available, returned, enabled, enabled))
""")

    def test_refused(self):
        cases = []
        supply = (7, 3, 55, 90)
        for state, initial, count, space in [
                ("missing", supply, 19, 1024), ("storage", supply, 7, 1024),
                ("storage", supply, 36, 1024), ("storage", supply, 8, 1023),
                ("storage", (7, 4, 55, 90), 19, 1024), ("storage", (8, 3, 55, 90), 19, 1024),
                ("storage", (7, 3, 0, 90), 19, 1024), ("storage", (7, 3, 90, 55), 8, 1024)]:
            result = f"reserve ({state}, ({display(initial)}, {count}, {space}))"
            cases.extend([(f"remaining ({result})", initial), (f"inquiry ({result})", None)])
        self.compare_storage(cases, """
missing is configure (inputs, (table, available, returned, enabled, enabled))
""")

    def test_installation(self):
        setup = Some((SESSION, BUDGET, (9, 31, 32, 33)))
        self.compare_storage([
            ("installed", setup),
            ("current (assigned, lost)", None),
            ("current (refused, storage)", None),
            ("current (assigned, different)", None),
            ("current (assigned, moved)", None),
            ("current (assigned, replaced)", None),
            ("current (reserve (replaced, (supply, 19, 1024)), replaced)",
             Some((SESSION, BUDGET, (9, 31, 32, 38)))),
            ("stores (order, live)", [(34, 0, 4, 8), (34, 4, 4, 0), (34, 8, 8, 0), (35, 20, 1, 255)]),
            ("head-stores (order, live)", [(32, 4, 2, 0), (32, 2, 2, 1)]),
            ("stores (order, stale-supply)", []),
            ("head-stores (order, stale-supply)", []),
            ("stores (posted, live)", []),
            ("head-stores (order, alias)", []),
        ], IDENTITY_POST + """
current is board q35-storage storage-installation
installed is current (assigned, storage)
lost is configure (inputs, (table, available, returned, enabled, enabled))
refused is reserve (storage, (supply, 7, 1024))
different is configure (inputs, (((identity, 1, 4096, 16), 36), available, returned, enabled, ready))
moved is configure (inputs, (table, ((identity, 2, 518, 2), 37), returned, enabled, ready))
replaced is configure (inputs, (table, available, ((identity, 3, 2054, 4), 38), enabled, ready))
needs is transport virtio-block port-buffers (order, 9)
provide is transport virtio-block buffer-supply
stores is transport virtio-block port-stores
head-stores is transport virtio-block port-available-stores
live is provide (installed, (needs, 34, 35))
stale-supply is provide (current (assigned, replaced), (needs, 34, 35))
alias is provide (installed, (needs, 34, 33))
""")

    def test_notification(self):
        serial = (7, 3, 55, b"topal-root")
        key = (7, 3, 42, 1)
        controller = (7, 3, 0, 0, 3, 0, 4096)
        target = (132, 4, 12288, 4096, 4092, 2)
        self.compare_storage([
            ("request flags", None),
            ("wanted", Some((key, 9, 0))),
            ("write", Some((key, 9, controller, target, 0))),
            ("success", True),
            ("request (notice (posted, installation))", None),
            ("answer", Some((SESSION, BUDGET, serial))),
            ("first", Some((DISK, 1, 56, 74, 1024))),
            ("transaction ((assigned, moved), wanted)", None),
            ("confirmed ((assigned, moved), (wanted, receipt))", False),
            ("confirmed (board-state, (request flags, receipt))", False),
            ("transport virtio-block port-drain failed", Some((key, (7, 3, 55, 0, 0)))),
        ], NOTIFIED_IDENTITY + """
changed is confirmed ((assigned, moved), (wanted, receipt))
failed is resolve (sending, (installation, send, no-value, changed))
""")

    def test_notification_receipt(self):
        key = (7, 3, 42, 1)
        controller = (7, 3, 0, 0, 3, 0, 4096)
        field = (132, 4, 12288, 4096, 4092, 2)
        cases = []
        for token in [(8, 3, 42, 1), (7, 4, 42, 1), (7, 3, 41, 1), (7, 3, 42, 0)]:
            cases.append((f"transaction (board-state, Some ({display(token)}, 9, 0))", None))
        for part in range(len(field)):
            altered = list(field)
            altered[part] += 1
            observed = display(Some((key, 9, controller, tuple(altered), 0)))
            cases.append((f"confirmed (board-state, (wanted, {observed}))", False))
        for token, domain, source, value in [
                ((7, 3, 42, 2), 9, controller, 0), (key, 10, controller, 0),
                (key, 9, (7, 3, 0, 0, 6, 0, 4096), 0), (key, 9, controller, 1)]:
            observed = display(Some((token, domain, source, field, value)))
            cases.append((f"confirmed (board-state, (wanted, {observed}))", False))
        self.compare_storage(cases + [
            ("transaction (board-state, Some (tag, 10, 0))", None),
            ("transaction (board-state, Some (tag, 9, 1))", None),
            ("confirmed (board-state, (wanted, missing))", False),
            ("confirmed ((assigned, moved), (wanted, missing))", False),
        ], NOTIFY + """
tag is (7, 3, 42, 1)
wanted is Some (tag, 9, 0)
missing is transaction ((assigned, moved), wanted)
""")

    def test_interrupt(self):
        self.compare_storage([
            ("signal (work (started, installation))", None),
            ("signal (collecting (sending, installation))", None),
            ("pending", Some(STATUS[:3])),
            ("interrupt (board-state, (pending, line))", Some(STATUS)),
            ("bits", Some((True, False))),
            ("signal (collecting (signalled, installation))", None),
            ("signal (collecting (resumed, installation))", Some((*STATUS[:2], (0, 34, 35, 4)))),
            ("indications (board-state, (later, line, observed, queue-byte))", None),
        ], ORDERED_POST + """
control is accept (signalled, (installation, collecting (signalled, installation), no-value, true))
unchanged is accept (control, (installation, collecting (control, installation), no-value append 0 append 0, true))
resumed is accept (unchanged, (installation, collecting (unchanged, installation), no-value, true))
later is signal (collecting (resumed, installation))
""")

    def test_interrupt_assignment(self):
        cases = []
        for request in [
                ((7, 3, 42, 0), STATUS[1], STATUS[2]), ((7, 3, 43, 1), STATUS[1], STATUS[2]),
                (STATUS[0], (10, 31, 32, 33), STATUS[2]), (STATUS[0], (9, 31, 32, 38), STATUS[2]),
                (STATUS[0], STATUS[1], (0, 34, 34, 0)), (STATUS[0], STATUS[1], (0, 33, 35, 0)),
                (STATUS[0], STATUS[1], (0, 34, 35, -1)), (STATUS[0], STATUS[1], (1, 34, 35, 0))]:
            cases.append((f"interrupt (board-state, ({display(Some(request))}, line))", None))
        self.compare_storage(cases + [
            ("interrupt (board-state, (pending, line))", Some(STATUS)),
            ("interrupt ((assigned, moved), (pending, line))", None),
            ("interrupt (board-state, (pending, msix))", None),
            ("interrupt (board-state, (pending, shifted))", None),
            ("interrupt (board-state, (pending, other))", None),
            ("interrupt (board-state, (pending, wrong-width))", None),
            ("interrupt (board-state, (pending, overlap))", None),
        ], FIXED_STATUS + SEED + """
msix is select-line (layout, Some (owner, true, 1023))
shifted is select-line (layout, Some (owner, false, 1022))
other is select-line (seed-layout, Some (seed, false, 1023))
wrong-width is Some ((7, 3, 0, 0, 3, 0, 4096), (132, 4, 12288, 4096, 4092, 2), (132, 4, 4096, 4096, 0, 2))
overlap is Some ((7, 3, 0, 0, 3, 0, 4096), (132, 4, 12288, 4096, 4092, 2), (132, 4, 12288, 4096, 0, 1))
""")

    def test_interrupt_receipt(self):
        cases = []
        for i, row in enumerate(STATUS):
            for j, value in enumerate(row):
                changed = (*row[:j], value + 1, *row[j + 1:])
                actual = (*STATUS[:i], changed, *STATUS[i + 1:])
                cases.append((f"indications (board-state, (pending, line, {display(actual)}, queue-byte))", None))
        self.compare_storage(cases + [
            ("indications (board-state, (pending, line, observed, clear append 0))", Some((False, False))),
            ("indications (board-state, (pending, line, observed, queue-byte))", Some((True, False))),
            ("indications (board-state, (pending, line, observed, clear append 2))", Some((False, True))),
            ("indications (board-state, (pending, line, observed, clear append 3))", Some((True, True))),
            ("indications (board-state, (pending, line, observed, clear append 5))", None),
            ("indications ((assigned, moved), (pending, line, observed, queue-byte))", None),
            *((f"board q35-storage queue-signal? (indications (board-state, (pending, line, observed, clear append {byte})))",
               byte == 1) for byte in range(5)),
        ], FIXED_STATUS)

    def test_reset_field(self):
        cases = [(f"select-reset (board-state, (Some request{i}, reset-site))",
                  Some((reset_request(i), RESET_SOURCE, RESET_FIELD))) for i in range(3)]
        for i, value in [(1, (7, 4, 55, 0, 0)), (1, (7, 3, 0, 0, 0)), (2, (9, 33, 32, 31)),
                         (3, (0, 34, 33, 1)), (3, (1, 34, 35, 1)), (3, (0, 34, 35, -1)), (5, 0)]:
            request = list(reset_request(1))
            request[i] = value
            cases.append((f"select-reset (board-state, (Some {display(tuple(request))}, reset-site))", None))
        self.compare_storage(cases + [
            ("select-reset ((assigned, moved), (Some request0, reset-site))", None),
            ("select-reset (board-state, (Some request0, reset-location (layout, stale)))", None),
            ("select-reset (board-state, (Some request0, reset-location (seed-layout, seed)))", None),
            ("select-reset (board-state, (Some request0, reset-location (small-layout, owner)))", None),
        ], FIXED_STATUS + RESET + SEED + variant("small", {108: 24}))

    def test_reset_result(self):
        cases = []
        for i, row in enumerate((RESET_SOURCE, RESET_FIELD)):
            for j, value in enumerate(row):
                changed = (*row[:j], value + 1, *row[j + 1:])
                actual = [reset_request(1), RESET_SOURCE, RESET_FIELD]
                actual[i + 1] = changed
                cases.append((f"record-reset (board-state, (Some request1, reset-site, {display(tuple(actual))}, cleared))", None))
        for i, report, data, value in [
                (0, "write-report", "cleared", 0), (0, "write-report", "busy", None),
                (0, "read-report", "cleared", None), (1, "write-report", "cleared", None),
                (1, "read-report", "busy", 15), (1, "read-report", "cleared", 0),
                (1, "read-report", "clear", None), (1, "read-report", "cleared append 0", None),
                (1, "read-report", "clear append 256", None), (1, "read-report", "clear append (-1)", None),
                (2, "read-report", "cleared", None), (2, "last-report", "cleared", 0)]:
            expected = None if value is None else Some((reset_request(i), value))
            cases.append((f"record-reset (board-state, (Some request{i}, reset-site, {report}, {data}))", expected))
        self.compare_storage(cases + [
            ("record-reset ((assigned, moved), (Some request1, reset-site, read-report, cleared))", None),
        ], FIXED_STATUS + RESET)

    def test_reset_inquiry(self):
        drain = Some((STATUS[0], (7, 3, 55, 0, 0)))
        self.compare_storage([
            ("phase altered", "Broken"),
            ("reset-key (cleanup p0)", None),
            *((f"select-reset (board-state, (reset-key w{i}, reset-site))",
               Some((reset_request(i), RESET_SOURCE, RESET_FIELD))) for i in range(3)),
            ("phase premature", "Broken"),
            ("drain premature", drain),
            ("reset-key (cleanup-failure premature)", Some(reset_request(2))),
            ("reset-key (cleanup p4)", None),
            ("drain released-rings", drain),
            ("drain before-header", drain),
            ("phase finished", "Stopped"),
            ("drain finished", None),
            ("observe-id (consume (finished, (selected, tag)))", None),
        ], RECHECK + CHANGED_LIMIT + RESET + """
cleanup is transport virtio-block port-cleanup
cleanup-failure is transport virtio-block port-cleanup-failure
retire is transport virtio-block port-retire
done is transport virtio-block port-cleaned
reset-key is transport virtio-block reset-request
confirm-reset is transport virtio-block port-reset
p0 is retire (altered, 2)
p1 is done (p0, (cleanup p0, true))
w0 is cleanup p1
written is record-reset (board-state, (reset-key w0, reset-site, write-report, cleared))
p2 is confirm-reset (p1, (w0, written))
w1 is cleanup p2
waiting is record-reset (board-state, (reset-key w1, reset-site, read-report, busy))
p3 is confirm-reset (p2, (w1, waiting))
w2 is cleanup p3
premature is confirm-reset (p3, (w2, waiting))
ready-now is record-reset (board-state, (reset-key w2, reset-site, last-report, cleared))
p4 is confirm-reset (p3, (w2, ready-now))
drained is done (p4, (cleanup p4, true))
settled is done (drained, (cleanup drained, true))
released-used is done (settled, (cleanup settled, true))
released-rings is done (released-used, (cleanup released-used, true))
released-table is done (released-rings, (cleanup released-rings, true))
before-header is done (released-table, (cleanup released-table, true))
finished is done (before-header, (cleanup before-header, true))
""")

    def test_running_queue(self):
        fields = [(132, 4, 0, 4096, offset, width) for offset, width in
                  [(20, 1), (21, 1), (18, 2), (22, 2), (24, 2), (28, 2), (30, 2)]]
        device = [(132, 4, 8192, 4096, offset, 4) for offset in (0, 4, 12, 20)]
        key = Some((*STATUS[:2], (0, 34, 35, 1), True))
        self.compare_storage([
            ("plan (board-state, target)", fields + device + fields[1::-1]),
            ("plan ((assigned, moved), target)", []),
            ("plan (board-state, (Some joint-key, site-for (layout, stale)))", []),
            ("plan (board-state, (Some wrong, site))", []),
            ("plan (board-state, (Some early, site))", []),
            (running_reply("snapshot"), key),
            (running_reply("disk"), None),
            (running_reply("snapshot append running"), None),
            (running_reply("disk append generation append (common (20, 1, 11))"), None),
            (running_reply("disk append (common (21, 1, 43)) append running"), None),
            ("match (board-state, (Some joint-key, site, (only-key, controller, snapshot)))", None),
            ("match ((assigned, moved), (Some joint-key, site, (joint-key, controller, snapshot)))", None),
            ("match (board-state, (Some joint-key, site, (joint-key, other, snapshot)))", None),
        ], FIXED_STATUS + RUNNING + """
target is (Some joint-key, site)
other is (7, 3, 0, 0, 4, 0, 4096)
wrong is (tag, (9, 31, 32, 99), (0, 34, 35, 1), true)
early is (tag, controls, (0, 34, 35, 0), true)
""")

    def test_running_reports(self):
        cases = []
        for field in [(128, 4, 8192, 4096, 12, 4, 254), (132, 2, 8192, 4096, 12, 4, 254),
                      (132, 4, 0, 4096, 12, 4, 254), (132, 4, 8192, 4095, 12, 4, 254),
                      (132, 4, 8192, 4096, 8, 4, 254), (132, 4, 8192, 4096, 12, 2, 254),
                      (132, 4, 8192, 4096, 12, 4, 255)]:
            sample = f"capacity append {field} append (word (20, 512)) append generation append running"
            cases.append((running_reply(sample), None))
        key = Some((*STATUS[:2], (0, 34, 35, 1), True))
        self.compare_storage(cases + [
            (running_reply("shifted"), None),
            ("match (shared-state, (Some joint-key, shared-site, (joint-key, controller, shifted)))", key),
            ("match (shared-state, (Some joint-key, site, (joint-key, controller, shifted)))", None),
        ], FIXED_STATUS + RUNNING + variant("shared", {128: 0}) + """
shared-site is site-for (shared-layout, owner)
shared-queue is report (shared-layout, (owner, 1, 0, 1023, 256, 0))
shared-storage is configure ((source, shared-queue, offer, acceptance, sample, resources), receipts)
shared-state is (reserve (shared-storage, (supply, 19, 1024)), shared-storage)
shifted-queue is live append (common (30, 2, 1022))
shifted-size is shifted-queue append (word (0, 25165824)) append (word (4, 0))
shifted is shifted-size append (word (12, 254)) append (word (20, 512)) append generation append running
""")

    def test_interrupt_recheck(self):
        drain = Some((STATUS[0], (7, 3, 55, 0, 0)))
        self.compare_storage([
            ("signal (collecting (restart, installation))", Some((*STATUS[:2], (0, 34, 35, 1)))),
            ("signal check-only", None),
            ("signal check-joint", None),
            ("review call", None),
            ("joint-receipt", Some((*STATUS[:2], (0, 34, 35, 1), True))),
            ("only-receipt", Some((*STATUS[:2], (0, 34, 35, 1), False))),
            ("signal (collecting (confirmed-only, installation))", Some((*STATUS[:2], (0, 34, 35, 2)))),
            ("signal (collecting (confirmed-joint, installation))", None),
            ("phase (status (posted, (installation, call, missing)))", "Broken"),
            ("phase (status (restart, (installation, call, bits)))", "Broken"),
            ("phase (status (joint, (installation, check-joint, bits)))", "Broken"),
            ("phase (accept (joint, (refreshed, check-only, no-value, true)))", "Broken"),
            ("phase (accept (joint, (refreshed, check-joint, queue-byte, true)))", "Broken"),
            ("phase (accept (joint, (refreshed, check-joint, no-value, true)))", "Broken"),
            ("phase (recheck (posted, (refreshed, call, joint-receipt)))", "Broken"),
            ("phase (recheck (joint, (refreshed, check-only, only-receipt)))", "Broken"),
            ("phase (recheck (joint, (refreshed, check-joint, only-receipt)))", "Broken"),
            ("phase (recheck (joint, (refreshed, check-joint, old)))", "Broken"),
            ("phase failed", "Broken"),
            ("drain failed", drain),
            ("drain replaced", drain),
            ("phase altered", "Broken"),
            ("drain altered", drain),
            ("phase (transport virtio-block close-port joint)", "Draining"),
        ], RECHECK + CHANGED_LIMIT + """
old is Some (tag, controls, (0, 34, 35, 0), true)
failed is recheck (joint, (refreshed, check-joint, review call))
lost is board q35-storage storage-installation (assigned, moved)
replaced is recheck (joint, (lost, check-joint, joint-receipt))
""")

    def test_interrupt_inquiry(self):
        serial = (7, 3, 55, b"topal-root")
        self.compare_storage([
            ("phase confirmed-joint", "Completing"),
            ("observe-id (consume (before-copy, (selected, tag)))", None),
            ("answer", Some((SESSION, BUDGET, serial))),
            ("phase (successor result)", "Idle"),
            ("scan (board-state, answer)", Some((DISK, 1, 56, 74, 1024))),
        ], RECHECK + COLLECT_IDENTITY)

    def test_identity(self):
        serial = (7, 3, 55, b"topal-root")
        self.compare_storage([
            ("answer", Some((SESSION, BUDGET, serial))),
            ("first", Some((DISK, 1, 56, 74, 1024))),
            ("observe-id (consume (successor result, (selected, tag)))", None),
            ("scan ((reserve (storage, (remaining assigned, 8, 1024)), storage), answer)", None),
            ("scan ((reserve (storage, (supply, 7, 1024)), storage), answer)", None),
            ("scan (active-assignment, observe-id (consume (seen, (selected, tag))))", None),
            ("scan (active-assignment, observe-id rejected)", None),
            ("frame (transport virtio-block reserve-identity (successor rejected, 74))",
             Some(((7, 3, 74, 0, 0), bytes([8]) + bytes(15), 21))),
            ("scan (active-assignment, observe-id (consume (wrong, (selected, tag))))", None),
            ("remaining assigned", (7, 3, 74, 90)),
        ], IDENTITY + field("seed-name", b"topal-seed" + bytes(10)) + """
failed is copy (seen, (tag, name append 1))
rejected is consume (failed, (selected, tag))
wrong is copy (seen, (tag, seed-name append 0))
""")

    def test_acknowledgement(self):
        self.compare_storage([
            ("observe-id crossed", None),
            ("observe-id wrong-ticket", None),
            ("observe-id absent", None),
            *((f"scan (active-assignment, observe-id (consume (successor {state}, (selected, tag))))",
               Some((DISK, 1, 56, 74, 1024))) for state in ("crossed", "wrong-ticket", "absent")),
        ], IDENTITY + """
crossed is consume (reclaimed, (selected, (7, 3, 42, 2)))
wrong-ticket is consume (reclaimed, (Some ((7, 3, 25165824, 512, 1024), 56), tag))
absent is consume (reclaimed, (inquiry (reserve (storage, (supply, 7, 1024))), tag))
""")

    def test_binding(self):
        original = f"Some ({display(SESSION)}, {display(BUDGET)}, (7, 3, 55, serial))"
        cases = [(f"scan (active-assignment, {original})", Some((DISK, 1, 56, 74, 1024)))]
        for values in (SESSION, BUDGET):
            for i in range(len(values)):
                altered = list(values)
                altered[i] += 1
                session, budget = (tuple(altered), BUDGET) if values == SESSION else (SESSION, tuple(altered))
                answer = f"Some ({display(session)}, {display(budget)}, (7, 3, 55, serial))"
                cases.append((f"scan (active-assignment, {answer})", None))
        self.compare_storage(cases, IDENTITY + "serial is name select-index (0 .. 10)\n")

    def test_function(self):
        self.compare_storage([
            ("resources-of (configure (crossed, receipts))", None),
            ("resources-of (configure (other, receipts))", None),
            ("resources-of (configure (shorter, receipts))", None),
            ("resources-of (configure (outside, receipts))", None),
        ], SEED + variant("short", {108: 24}) + """
seed-queue is report (seed-layout, (seed, 1, 0, 0, 256, 0))
crossed is (source, seed-queue, offer, acceptance, sample, resources)
other is (seed-source, candidate, offer, acceptance, sample, resources)
shorter is (observe (short-layout, owner), candidate, offer, acceptance, sample, resources)
outside is (source, report (layout, (owner, 1, 0, 1024, 256, 0)), offer, acceptance, sample, resources)
""")

    def test_publication(self):
        bad = [
            "available, table, returned, enabled, ready",
            "table, table, returned, enabled, ready",
            "table, available, ((identity, 3, 2054, 4), 31), enabled, ready",
            "table, available, (((7, 3, 42, 0, 256, 8), 3, 2054, 4), 33), enabled, ready",
            "table, available, returned, ready, ready",
            "table, available, returned, enabled, enabled",
            "table, available, returned, enabled, ((7, 3, 43, 0, 256, 1), 15)",
        ]
        self.compare_storage([(f"resources-of (configure (inputs, ({row})))", None) for row in bad])


if __name__ == "__main__":
    unittest.main()
