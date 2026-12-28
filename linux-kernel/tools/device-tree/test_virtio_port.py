"""TK-VIRTIO-PORT-001. A serialized block queue over invented observations."""

from struct import pack
import unittest

from published_directory import PublishedComparison
from test_block_read import BLOCK, DRIVERS, SECTORS, SELECTED, TRANSPORT, VIRTIO
from test_device_tree import Some, display
from test_virtio_config import CONFIG, FEATURES, READY
from test_virtio_message import expected, field


OPEN = FEATURES + READY + """
layout is transport virtio-config active-layout
open is transport virtio-block open-port
phase is transport virtio-block port-phase
identify is transport virtio-block reserve-identity
send is transport virtio-block reserve-read
frame is transport virtio-block port-frame
storage is transport virtio-block port-identity-buffer
position is transport virtio-block ring-position
read is drivers block-read block-read
ask is drivers block-read block-request
port is open (layout ready, (0, 0))
region is Some (7, 3, 1048576, 2097152, 512, 65536)
pending is read (region, (11, 0, 8193, 8193))
first is send (port, ask pending)
inquiry is identify (port, 55)
"""
INQUIRY = display(Some(((7, 3, 55, 0, 0), pack("<IIQ", 8, 0, 0), 21)))
POST = """
proposal is transport virtio-block port-plan
publish is transport virtio-block port-posted
observe is transport virtio-block port-used
tag is (7, 3, 0, 1)
slot is (0, 1, 0)
split is (2, 4096, 512)
posted is publish (first, (tag, slot, split))
missing : Optional (Int, Int, Int) is None
entry is Some (0, 0, 8705)
used is observe (posted, (tag, 1, entry))
serial is publish (inquiry, (tag, slot, (0, 4096, 20)))
"""
RECLAIM = POST + field("name", b"topal-root".ljust(20, b"\0")) + """
copy is transport virtio-block port-reclaimed
answer is transport virtio-block port-identity
delivered is transport virtio-block port-read
release is transport virtio-block port-consumed
serial-data is name append 0
seen is observe (serial, (tag, 1, Some (0, 0, 21)))
replied is copy (seen, (tag, serial-data))
free is release (replied, tag)
later is (7, 3, 0, 2)
"""
READ = RECLAIM + SECTORS + """
finish is drivers block-read block-complete
result is drivers block-read block-result
owner is (7, 3, 11)
disk is Some (7, 3, 1048576, 2097152, 512, 512)
window is read (disk, (11, 510, 5, 5))
small is (0, 4096, 512)
short is send (free, ask window)
submitted is publish (short, (later, (1, 2, 0), small))
done is observe (submitted, (later, 2, Some (1, 0, 513)))
one is copy (done, (later, left append 0))
half is finish (window, delivered one)
second is send (release (one, later), ask half)
final is (7, 3, 0, 3)
sent is publish (second, (final, (2, 3, 0), small))
returned is observe (sent, (final, 3, Some (2, 0, 513)))
two is copy (returned, (final, right append 0))
complete is finish (half, delivered two)
"""
CLOSE = """
close is transport virtio-block close-port
drain is transport virtio-block port-drain
notice is transport virtio-block port-abort
stop is transport virtio-block port-stopped
abort is drivers block-read block-abort
"""


def octets(values):
    return "(no-bytes" + "".join(f" append ({value})" for value in values) + ")"


CONTROL = f"""
inspect-index is transport virtio-block port-used-index
used-fields is transport virtio-block port-used-fields
no-bytes : List Int is Empty
old-index is (tag, 2, {octets(pack("<H", 0))})
next-index is (tag, 2, {octets(pack("<H", 1))})
unrelated-index is (later, 2, {octets(pack("<H", 1))})
no-entry : Optional (Int, List Int) is None
serial-entry is Some (4, {octets(pack("<II", 0, 21))})
read-entry is Some (4, {octets(pack("<II", 0, 8705))})
"""

SUPPLY = """
needs is transport virtio-block port-buffers
supply is transport virtio-block buffer-supply
stores is transport virtio-block port-stores
session is (7, 3, 25165824, 512, 65536)
geometry is (0, 256, 4096, 254, 65537)
controls is (9, 31, 32, 33)
installed is Some (session, geometry, controls)
report is (needs (first, 9), 34, 35)
live is supply (installed, report)
inquiry-buffers is supply (installed, (needs (inquiry, 9), 34, 35))
"""

CLEANUP = SUPPLY + CLOSE + """
retire is transport virtio-block port-retire
todo is transport virtio-block port-cleanup
failure is transport virtio-block port-cleanup-failure
done is transport virtio-block port-cleaned
reset is transport virtio-block port-reset
select-reset is transport virtio-block reset-request
tracked is transport virtio-block port-begin-ordered
action is transport virtio-block port-work
building is tracked (inquiry, inquiry-buffers)
failed is transport virtio-block port-confirm (building, (installed, action (building, installed), false))
closing is close building
"""
CLEANUP_STEPS = ["MaskSignals", "RequestReset", "CheckReset", "CheckReset", "DrainAccess",
                 "SettleRequest", "ReleaseUsed", "ReleaseAvailable", "ReleaseTable",
                 "ReleaseReply", "ReleaseHeader"]


def reset_key(i, broken=False):
    return ((7, 3, 0, 1), (7, 3, 55, 0, 0), (9, 31, 32, 33), (0, 34, 35, i - 1),
            broken, 1 if i == 3 else 2)


def cleanup_path(initial="closing"):
    steps = [f"p0 is retire ({initial}, 2)"]
    for i, stage in enumerate(CLEANUP_STEPS):
        steps.append(f"w{i} is todo p{i}")
        if stage in ("RequestReset", "CheckReset"):
            steps.append(f"r{i} is {display(reset_key(i, initial == 'failed'))}")
            steps.append(f"p{i+1} is reset (p{i}, (w{i}, Some (r{i}, {15 if i == 2 else 0})))")
        else:
            steps.append(f"p{i+1} is done (p{i}, (w{i}, true))")
    return CLEANUP + "\n".join(steps) + "\n"


def cleanup_step(i, broken=False):
    remaining, index = [(2, 0), (2, 0), (2, 1), (1, 2)][i] if i < 4 else (0, 2)
    key = ((7, 3, 0, 1), (7, 3, 55, 0, 0), (9, 31, 32, 33), 34, 35, broken, remaining, index)
    return f"Clean {display(key)[:-1]}, {CLEANUP_STEPS[i]})"


BUILD = SUPPLY + """
begin is transport virtio-block port-begin
work is transport virtio-block port-work
ack is transport virtio-block port-confirm
building is begin (first, live)
checking is work (building, installed)
started is ack (building, (installed, checking, true))
"""

NOTICE = """
notice is transport virtio-block port-notice
resolve is transport virtio-block port-resolve
no-value : List Int is Empty
enabled-flags is no-value append 0 append 0
skip-flags is no-value append 1 append 0
"""

def inquiry_chain(begin):
    return BUILD + NOTICE + "in-progress is " + begin + " (inquiry, inquiry-buffers)\n" + """
operations is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 24))
ready-chain is operations fold in-progress { state, i } ack (state, (installed, work (state, installed), true))
flags is notice (ready-chain, installed)
sending is resolve (ready-chain, (installed, flags, enabled-flags, true))
command is notice (sending, installed)
"""


PUBLISHED = inquiry_chain("begin")
ORDERED = RECLAIM + inquiry_chain("transport virtio-block port-begin-ordered") + """
select-return is transport virtio-block port-collection
confirm-return is transport virtio-block port-collected
closed-key is transport virtio-block port-drain
stage0 is resolve (sending, (installed, command, no-value, true))
suppressed is resolve (ready-chain, (installed, flags, skip-flags, true))
"""


def collection_steps():
    steps = []
    fields = {2: pack("<H", 1), 3: pack("<I", 0), 4: pack("<I", 21)}
    for i in range(11):
        data = "serial-data" if i == 10 else "no-value"
        if i in fields:
            data = f"field{i}"
            steps.append(f"{data} : List Int is {display(fields[i])}")
        steps.append(f"action{i} is select-return (stage{i}, installed)")
        steps.append(f"stage{i + 1} is confirm-return (stage{i}, (installed, action{i}, {data}, true))")
    return "\n".join(steps) + "\n"


def operation(index, action, key=(7, 3, 11, 2048, 17), token=(7, 3, 0, 1)):
    fields = display((token, key, (9, 31, 32, 33), 34, 35, index))
    return f"Perform {fields[:-1]}, {action})"


def build_steps(initial, count, prefix="step"):
    lines = [f"{prefix}0 is {initial}"]
    for i in range(count):
        state = f"{prefix}{i}"
        lines.append(f"{prefix}{i + 1} is ack ({state}, (installed, work ({state}, installed), true))")
    return "\n".join(lines) + "\n"


def read_actions():
    yield "ConfirmOwnership"
    for field in [(34, 0, 4, 0), (34, 4, 4, 0), (34, 8, 8, 2048), (35, 8704, 1, 255)]:
        yield "StoreInteger " + display(field)
    for base, target, offset, length, flags, link in [
            (0, 34, 0, 16, 1, 1), (16, 35, 0, 4096, 3, 2), (32, 35, 4096, 4096, 3, 3),
            (48, 35, 8192, 512, 3, 4), (64, 35, 8704, 1, 2, 0)]:
        yield "BindSpan " + display((31, base, target, offset, 8, length))
        for field in [(base + 8, 4, length), (base + 12, 2, flags), (base + 14, 2, link)]:
            yield "StoreInteger " + display((31, *field))
    yield from ["PrepareHeader 34", "PrepareReply 35", "PrepareTable 31",
                "StoreInteger (32, 4, 2, 0)", "OrderHead 32",
                "StoreInteger (32, 2, 2, 1)", "PrepareAvailable 32"]


def descriptor(role, slot, offset, length, flags, following):
    fields = pack("<IHH", length, flags, following)
    return role + "Descriptor " + display((slot * 16, offset, length, fields))


def available(completed, depth=256):
    return (4 + 2 * (completed % depth), pack("<H", 0), 2, pack("<H", (completed + 1) & 0xFFFF))


def buffers(ordinal, ticket, sector, count, domain=9):
    token = (7, 3, 0, ordinal)
    key = (7, 3, ticket, sector, count)
    payload = 512 * count if count else 20
    return "RequestBuffers " + display((token, domain, key, (16, 8), (payload + 1, 1)))


def stores(sector, count, message=34, reply=35):
    kind, length = (0, count * 512) if count else (8, 20)
    return display([(message, 0, 4, kind), (message, 4, 4, 0),
                    (message, 8, 8, sector), (reply, length, 1, 255)])


def binding(slot, target, offset, length, flags, following, table=31):
    base = 16 * slot
    reference = (table, base, target, offset, 8, length)
    fields = [(table, base + 8, 4, length), (table, base + 12, 2, flags),
              (table, base + 14, 2, following)]
    return "StoreDescriptor " + display((reference, fields))


class VirtioPort(PublishedComparison):
    show_stages = True

    def compare_port(self, cases, setup=""):
        calls, answers = zip(*cases, strict=True)
        body = OPEN + setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, DRIVERS + TRANSPORT, [BLOCK, VIRTIO, CONFIG],
                          "(" + ", ".join(answers) + ")", check_file=True)

    def test_open(self):
        self.compare_port([
            ("phase port", "Idle"),
            ("phase (open (layout enabled, (0, 0)))", "Unavailable"),
            ("phase (open (layout ready, (1, 0)))", "Unavailable"),
            ("phase (open (layout ready, (0, 1)))", "Unavailable"),
            ("phase (open (layout ready, (1, 1)))", "Unavailable"),
            ("frame port", "None"),
            ("phase (identify (port, 0))", "Idle"),
            ("phase (send (port, Some (7, 4, 11, 512, 512)))", "Idle"),
            ("phase (send (port, Some (7, 3, 11, 0, 66048)))", "Idle"),
        ])

    def test_installed(self):
        controls = [(0, 31, 32, 33), (9, -1, 32, 33), (9, 31, 0, 33), (9, 31, 32, 0),
                    (9, 31, 31, 33), (9, 31, 32, 31), (9, 31, 32, 32)]
        self.compare_port([
            ("phase fixed", "Idle"),
            ("phase (bind (missing-installation, (0, 0)))", "Unavailable"),
            ("phase (bind (installed, (1, 0)))", "Unavailable"),
            ("phase (bind (installed, (0, 1)))", "Unavailable"),
            ("phase (bind (small, (0, 0)))", "Unavailable"),
            *((f"phase (bind (Some (session, geometry, {display(row)}), (0, 0)))", "Unavailable")
              for row in controls),
            ("frame held", INQUIRY),
            ("needs (held, 10)", "NoBuffers"),
            ("phase (publish (held, (tag, slot, (0, 4096, 20))))", "Prepared"),
            ("phase (begin (held, inquiry-buffers))", "Prepared"),
            ("phase (ordered (held, inquiry-buffers))", "Building"),
            ("phase (ordered (held, foreign))", "Prepared"),
            ("stores (held, foreign)", "Empty"),
            ("phase (ordered (inquiry, foreign))", "Building"),
        ], POST + BUILD + """
bind is transport virtio-block open-installed-port
missing-installation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
small is Some (session, (0, 256, 4096, 254, 65536), controls)
fixed is bind (installed, (0, 0))
held is identify (identify (fixed, 0), 55)
ordered is transport virtio-block port-begin-ordered
other-domain is Some (session, geometry, (10, 31, 32, 33))
foreign is supply (other-domain, (needs (inquiry, 10), 34, 35))
""")

    def test_budget(self):
        session = (7, 3, 25165824, 512, 65536)
        cases = [("phase port", "Idle")]
        for i, bad in [(0, 256), (1, 255), (1, 65536), (2, 0), (2, 256), (3, 255), (4, 65536)]:
            budget = [0, 256, 4096, 254, 65537]
            budget[i] = bad
            data = display(Some((session, tuple(budget))))
            cases.append((f"phase (open ({data}, (0, 0)))", "Unavailable"))
        self.compare_port(cases)

    def test_geometry(self):
        # All three sizes divide the capacity. Only powers of two can
        # have come from the configuration reader.
        cases = []
        for unit, phase in [(512, "Idle"), (4096, "Idle"), (1536, "Unavailable")]:
            session = (7, 3, 25165824, unit, unit)
            layout = display(Some((session, (0, 256, 4096, 254, unit + 1))))
            cases.append((f"phase (open ({layout}, (0, 0)))", phase))
        self.compare_port(cases)

    def test_reservation(self):
        self.compare_port([
            ("phase first", "Prepared"),
            ("frame first", expected(2048, 17)),
            ("frame inquiry", INQUIRY),
            ("storage inquiry", display(Some(bytes(20) + b"\xff"))),
            ("storage first", "None"),
            ("frame (send (inquiry, ask pending))", INQUIRY),
            ("frame (identify (first, 55))", expected(2048, 17)),
            ("frame (send (first, Some (7, 3, 12, 0, 512)))", expected(2048, 17)),
        ])

    def test_wrap(self):
        cases = []
        for count, depth in [(0, 4), (255, 256), (256, 256), (65534, 32768),
                             (65535, 32768), (65536, 32768), (2**64 - 1, 256), (2**64, 256)]:
            value = (count % depth, count & 0xFFFF, (count + 1) & 0xFFFF)
            cases.append((f"position ({count}, {depth})", display(Some(value))))
        self.compare_port(cases + [
            ("position (-1, 256)", "None"),
            ("position (1, 0)", "None"),
            ("position (1, 7)", "None"),
            ("position (1, 65536)", "None"),
        ])

    def test_publication(self):
        self.compare_port([
            ("proposal port", "NoPublication"),
            ("proposal inquiry", "PublishChain ((7, 3, 0, 1), (0, 1, 0), (0, 4096, 20))"),
            ("proposal first", "PublishChain ((7, 3, 0, 1), (0, 1, 0), (2, 4096, 512))"),
            ("pieces (ready, 8704)", "Some (2, 4096, 512)"),
            ("phase posted", "Posted"),
            ("phase serial", "Posted"),
            ("proposal posted", "NoPublication"),
            ("frame posted", "None"),
            ("storage serial", "None"),
            ("phase (publish (posted, (tag, slot, split)))", "Posted"),
            ("phase (identify (posted, 23))", "Posted"),
            ("phase (observe (first, (tag, 1, entry)))", "Prepared"),
        ], POST)

    def test_buffers(self):
        self.compare_port([
            ("needs (inquiry, 9)", buffers(1, 55, 0, 0)),
            ("needs (first, 9)", buffers(1, 11, 2048, 17)),
            ("needs (first, 10)", buffers(1, 11, 2048, 17, 10)),
            ("needs (first, 0)", "NoBuffers"),
            ("needs (inquiry, -1)", "NoBuffers"),
            ("needs (port, 9)", "NoBuffers"),
            ("needs (posted, 9)", "NoBuffers"),
            ("needs (used, 9)", "NoBuffers"),
            ("needs (close first, 9)", "NoBuffers"),
            ("phase first", "Prepared"),
        ], POST + CLOSE + "needs is transport virtio-block port-buffers\n")

    def test_buffer_stores(self):
        self.compare_port([
            ("stores (first, live)", stores(2048, 17)),
            ("stores (inquiry, inquiry-buffers)", stores(0, 0)),
            ("stores (inquiry, live)", "Empty"),
            ("stores (first, inquiry-buffers)", "Empty"),
            ("stores (posted, live)", "Empty"),
            ("stores (close first, live)", "Empty"),
            ("stores (port, live)", "Empty"),
            ("stores (first, supply (installed, (needs (port, 9), 34, 35)))", "Empty"),
            ("phase first", "Prepared"),
        ], POST + CLOSE + SUPPLY)

    def test_buffer_supply(self):
        cases = []
        for header, reply in [(0, 35), (34, -1), (35, 35), (31, 35), (32, 35), (33, 35),
                              (34, 31), (34, 32), (34, 33)]:
            labels = f"(needs (first, 9), {header}, {reply})"
            cases.append((f"stores (first, supply (installed, {labels}))", "Empty"))
        for controls in [(8, 31, 32, 33), (9, 0, 32, 33), (9, 31, 31, 33),
                         (9, 31, 32, 31), (9, 31, 32, 32)]:
            installed = f"Some (session, geometry, {display(controls)})"
            cases.append((f"stores (first, supply ({installed}, report))", "Empty"))
        self.compare_port(cases + [
            ("stores (first, supply (absent, report))", "Empty"),
            ("stores (first, supply (changed, report))", "Empty"),
            ("stores (first, supply (smaller, report))", "Empty"),
            ("stores (first, supply (installed, (needs (other, 9), 34, 35)))", "Empty"),
            ("stores (first, supply (installed, (needs (shifted, 9), 34, 35)))", "Empty"),
            ("stores (first, supply (installed, (needs (first, 9), 9, 36)))", stores(2048, 17, 9, 36)),
        ], SUPPLY + """
absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
changed is Some ((7, 3, 25165825, 512, 65536), geometry, controls)
smaller is Some (session, (0, 256, 4096, 253, 65537), controls)
other is send (port, Some (7, 3, 12, 1048576, 8704))
shifted is send (port, Some (7, 3, 11, 1049088, 8704))
""")

    def test_buffer_sector(self):
        sector = 2**32 + 17
        self.compare_port([
            ("stores (high, supplied)", stores(sector, 1)),
            ("frame high", display(Some(((7, 3, 11, sector, 1), pack("<IIQ", 0, 0, sector), 513)))),
        ], SUPPLY + f"""
large is (7, 3, {sector + 1}, 512, 65536)
opened is open (Some (large, geometry), (0, 0))
high is send (opened, Some (7, 3, 11, {sector * 512}, 512))
supplied is supply (Some (large, geometry, controls), (needs (high, 9), 34, 35))
""")

    def test_begin(self):
        self.compare_port([
            ("phase (begin (inquiry, live))", "Prepared"),
            ("phase (begin (posted, live))", "Posted"),
            ("phase building", "Building"),
            ("work (first, installed)", "NoWork"),
            ("checking", operation(0, "ConfirmOwnership")),
            ("work (started, installed)", operation(1, "StoreInteger (34, 0, 4, 0)")),
            ("work (begin (started, live), installed)", operation(1, "StoreInteger (34, 0, 4, 0)")),
            ("phase (publish (building, (tag, slot, split)))", "Building"),
            ("proposal building", "NoPublication"),
            ("frame building", "None"),
            ("phase (observe (building, (tag, 1, entry)))", "Building"),
        ], POST + BUILD)

    def test_build(self):
        actions = list(read_actions())
        self.assertEqual(len(actions), 32)
        cases = [(f"work (step{i}, installed)", operation(i, action))
                 for i, action in enumerate(actions)]
        self.compare_port(cases + [
            ("phase step31", "Building"),
            ("phase step32", "Published"),
            ("work (step32, installed)", "NoWork"),
            ("phase (ack (step32, (installed, checking, false)))", "Published"),
            ("phase (observe (step32, (tag, 1, entry)))", "Published"),
            ("phase (observe (skipped, (tag, 1, entry)))", "Used"),
        ], POST + BUILD + NOTICE + build_steps("building", 32) + """
skipped is resolve (step32, (installed, notice (step32, installed), skip-flags, true))
""")

    def test_build_failure(self):
        drain = display(Some(((7, 3, 0, 1), (7, 3, 11, 2048, 17))))
        self.compare_port([
            ("phase denied", "Broken"),
            ("drain denied", drain),
            ("work (denied, installed)", "NoWork"),
            ("phase replay", "Broken"),
            ("phase skipped", "Broken"),
            ("phase wrong-command", "Broken"),
            ("phase wrong-label", "Broken"),
            ("work (started, moved)", "NoWork"),
            ("phase replaced", "Broken"),
            ("phase (ack (started, (missing-layout, checking, true)))", "Broken"),
            ("drain replaced", drain),
            ("phase (ack (started, (installed, work (port, installed), true)))", "Broken"),
            ("phase stopped-early", "Draining"),
            ("drain stopped-early", drain),
            ("work (stopped-early, installed)", "NoWork"),
            ("phase (ack (stopped-early, (installed, checking, true)))", "Draining"),
        ], POST + CLOSE + BUILD + """
denied is ack (building, (installed, checking, false))
replay is ack (started, (installed, checking, true))
skipped is ack (building, (installed, work (started, installed), true))
other is begin (inquiry, inquiry-buffers)
wrong-command is ack (building, (installed, work (other, installed), true))
other-supply is supply (installed, (needs (first, 9), 34, 36))
wrong-label is ack (building, (installed, work (begin (first, other-supply), installed), true))
moved is Some (session, geometry, (9, 31, 32, 37))
missing-layout : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
replaced is ack (started, (moved, work (started, installed), true))
stopped-early is close started
""")

    def test_build_identity(self):
        serial = "DeviceIdentity " + display((7, 3, 55, b"topal-root"))
        drain = display(Some(((7, 3, 0, 1), (7, 3, 55, 0, 0))))
        self.compare_port([
            ("phase part23", "Building"),
            ("phase part24", "Published"),
            ("work (part22, installed)", operation(22, "StoreInteger (32, 2, 2, 1)", (7, 3, 55, 0, 0))),
            ("phase failed", "Broken"),
            ("drain failed", drain),
            ("phase (ack (failed, (installed, work (part23, installed), true)))", "Broken"),
            ("phase (stop (failed, (tag, true, true, false)))", "Broken"),
            ("phase (stop (failed, (tag, true, true, true)))", "Stopped"),
            ("answer completed", serial),
            ("phase released", "Idle"),
            ("work (following, installed)", operation(0, "ConfirmOwnership", token=(7, 3, 0, 2))),
            ("work (late, installed)", operation(0, "ConfirmOwnership", token=(7, 3, 0, 2))),
            ("phase (ack (late, (installed, checking, false)))", "Building"),
        ], RECLAIM + CLOSE + BUILD + build_steps("begin (inquiry, inquiry-buffers)", 24, "part") + """
failed is ack (part23, (installed, work (part23, installed), false))
flags is transport virtio-block port-notice (part24, installed)
skip-flags : List Int is Entry ( 1, Entry ( 0, Empty ) )
skipped is transport virtio-block port-resolve (part24, (installed, flags, skip-flags, true))
returned is observe (skipped, (tag, 1, Some (0, 0, 21)))
completed is copy (returned, (tag, serial-data))
released is release (completed, tag)
another is send (released, ask pending)
following is begin (another, supply (installed, (needs (another, 9), 34, 35)))
late is ack (following, (installed, checking, true))
""")

    def test_notice(self):
        self.compare_port([
            ("notice (in-progress, installed)", "NoNotice"),
            ("flags", "ReadSuppression ((7, 3, 0, 1), 9, 33, 0, 2)"),
            ("phase sending", "Notifying"),
            ("command", "NotifyQueue ((7, 3, 0, 1), 9, 0)"),
            ("phase (observe (sending, (tag, 1, Some (0, 0, 21))))", "Notifying"),
            ("phase sent", "Posted"),
            ("phase skipped", "Posted"),
            ("notice (sent, installed)", "NoNotice"),
            ("notice (skipped, installed)", "NoNotice"),
            ("phase (observe (sent, (tag, 1, Some (0, 0, 21))))", "Used"),
            ("phase (observe (skipped, (tag, 1, Some (0, 0, 21))))", "Used"),
        ], POST + PUBLISHED + """
sent is resolve (sending, (installed, command, no-value, true))
skipped is resolve (ready-chain, (installed, flags, skip-flags, true))
""")

    def test_notice_failure(self):
        drain = display(Some(((7, 3, 0, 1), (7, 3, 55, 0, 0))))
        cases = []
        for values in [[], [0], [1, 0, 0], [2, 0], [0, 1], [256, -1], [-255, 1]]:
            data = "(no-value" + "".join(f" append ({v})" for v in values) + ")"
            cases.append((f"phase (resolve (ready-chain, (installed, flags, {data}, true)))", "Broken"))
        self.compare_port(cases + [
            ("phase (resolve (ready-chain, (installed, flags, skip-flags, false)))", "Broken"),
            ("phase (resolve (ready-chain, (installed, command, no-value, true)))", "Broken"),
            ("phase (resolve (sending, (installed, flags, enabled-flags, true)))", "Broken"),
            ("phase (resolve (sending, (installed, command, skip-flags, true)))", "Broken"),
            ("notice (sending, changed)", "NoNotice"),
            ("phase failed", "Broken"),
            ("phase lost", "Broken"),
            ("transport virtio-block port-drain failed", drain),
            ("transport virtio-block port-drain lost", drain),
        ], PUBLISHED + """
changed is Some (session, geometry, (9, 31, 32, 38))
failed is resolve (sending, (installed, command, no-value, false))
lost is resolve (sending, (changed, command, no-value, true))
""")

    def test_collection(self):
        actions = ["ConfirmSignal", "ReturnUsed 33", "ReadUsedIndex (33, 2, 2)",
                   "ReadUsedHead (33, 4, 4)", "ReadUsedLength (33, 8, 4)",
                   "ReturnTable 31", "ReturnAvailable 32", "ReturnHeader 34",
                   "ReturnReply 35", "PrepareUsed 33", "CopyReply (35, 21)"]
        keys = (7, 3, 55, 0, 0)
        serial = "DeviceIdentity " + display((7, 3, 55, b"topal-root"))
        self.compare_port([
            ("select-return (sending, installed)", "NoWork"),
            ("select-return (suppressed, installed)", operation(0, actions[0], keys)),
            ("select-return (serial, installed)", "NoWork"),
            *[(f"action{i}", operation(i, action, keys)) for i, action in enumerate(actions)],
            ("phase stage10", "Completing"),
            ("phase stage11", "Replied"),
            ("answer stage11", serial),
            ("select-return (stage11, installed)", "NoWork"),
            ("phase (release (stage11, tag))", "Idle"),
            ("phase (release (stage11, later))", "Replied"),
            ("phase (observe (stage0, (tag, 1, Some (0, 0, 21))))", "Completing"),
            ("phase (copy (stage10, (tag, serial-data)))", "Completing"),
            ("phase (release (stage10, tag))", "Completing"),
        ], ORDERED + collection_steps())

    def test_collection_wait(self):
        keys = (7, 3, 55, 0, 0)
        self.compare_port([
            ("select-return (unchanged, installed)", operation(3, "PrepareUsed 33", keys)),
            ("select-return (resumed, installed)", operation(4, "ConfirmSignal", keys)),
            ("select-return (moved, installed)", operation(7, "ReadUsedHead (33, 4, 4)", keys)),
            ("phase replay", "Broken"),
            ("closed-key replay", display(Some(((7, 3, 0, 1), keys)))),
            ("phase cancelled", "Draining"),
            ("select-return (cancelled, installed)", "NoWork"),
            ("closed-key cancelled", display(Some(((7, 3, 0, 1), keys)))),
        ], ORDERED + collection_steps() + """
unchanged is confirm-return (stage2, (installed, action2, enabled-flags, true))
resumed is confirm-return (unchanged, (installed, select-return (unchanged, installed), no-value, true))
replay is confirm-return (resumed, (installed, action0, no-value, true))
again is confirm-return (resumed, (installed, select-return (resumed, installed), no-value, true))
visible is confirm-return (again, (installed, select-return (again, installed), no-value, true))
moved is confirm-return (visible, (installed, select-return (visible, installed), skip-flags, true))
cancelled is transport virtio-block close-port moved
""")

    def test_ordered_stop(self):
        drain = display(Some(((7, 3, 0, 1), (7, 3, 55, 0, 0))))
        self.compare_port([
            ("phase closing", "Draining"),
            ("phase failed", "Broken"),
            ("phase (stop (closing, claimed))", "Draining"),
            ("phase (stop (failed, claimed))", "Broken"),
            ("closed-key (stop (failed, claimed))", drain),
        ], ORDERED + """
stop is transport virtio-block port-stopped
closing is transport virtio-block close-port stage0
failed is confirm-return (stage0, (installed, select-return (stage0, installed), no-value, false))
claimed is (tag, true, true, true)
""")

    def test_cleanup(self):
        self.compare_port([
            ("todo (retire (building, 2))", "NoCleanup"),
            ("todo (retire (closing, 0))", "NoCleanup"),
            ("todo (retire (closing, -1))", "NoCleanup"),
            *((f"w{i}", cleanup_step(i)) for i in range(len(CLEANUP_STEPS))),
            ("todo (close p3)", cleanup_step(3)),
            ("todo (retire (p3, 5))", cleanup_step(3)),
            ("todo (done (p7, (w6, true)))", cleanup_step(7)),
            ("todo (done (p2, (w4, true)))", cleanup_step(2)),
            ("todo (reset (p3, (w2, Some (r2, 0))))", cleanup_step(3)),
            ("phase p10", "Draining"),
            ("phase p11", "Stopped"),
            ("phase (identify (p11, 55))", "Stopped"),
            ("drain p11", "None"),
            ("todo p11", "NoCleanup"),
            ("failure p11", "NoCleanup"),
        ], cleanup_path())

    def test_cleanup_failure(self):
        drain = display(Some(((7, 3, 0, 1), (7, 3, 55, 0, 0))))
        cases = []
        for i in range(len(CLEANUP_STEPS)):
            cases.append((f"failure (done (p{i}, (w{i}, false)))", cleanup_step(i, True)))
        self.compare_port(cases + [
            ("failure (reset (p0, (w0, Some (r1, 0))))", cleanup_step(0, True)),
            ("failure (done (p1, (w1, true)))", cleanup_step(1, True)),
            ("failure (reset (p1, (w1, Some (r1, 1))))", cleanup_step(1, True)),
            ("failure (done (p2, (w2, true)))", cleanup_step(2, True)),
            ("failure (reset (p2, (w2, absent)))", cleanup_step(2, True)),
            ("failure (reset (p2, (w2, Some (r2, 256))))", cleanup_step(2, True)),
            ("failure (reset (p2, (w2, Some (r2, -1))))", cleanup_step(2, True)),
            ("failure stalled", cleanup_step(3, True)),
            ("todo stalled", "NoCleanup"),
            ("drain stalled", drain),
            ("failure retried", cleanup_step(3, True)),
            ("failure (reset (retried, (w3, Some (r3, 0))))", cleanup_step(3, True)),
            ("failure (stop (retried, ((7, 3, 0, 1), true, true, true)))", cleanup_step(3, True)),
            ("phase retried", "Broken"),
            ("phase p10", "Broken"),
            ("phase p11", "Stopped"),
        ], cleanup_path("failed") + """
absent : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), Int) is None
stalled is reset (p3, (w3, Some (r3, 15)))
retried is retire (close stalled, 5)
""")

    def test_reset_request(self):
        cases = [(f"select-reset w{i}", display(Some(reset_key(i))) if i in (1, 2, 3) else "None")
                 for i in range(len(CLEANUP_STEPS))]
        self.compare_port(cases + [
            ("select-reset (todo port)", "None"),
            ("failure (reset (p2, (w2, Some (r1, 0))))", cleanup_step(2)),
            ("failure (reset (p3, (w3, Some (r2, 0))))", cleanup_step(3)),
            ("failure (reset (p1, (w1, Some (r2, 0))))", cleanup_step(1)),
            ("failure (reset (p2, (w2, Some (foreign, 0))))", cleanup_step(2)),
            ("failure (reset (p2, (w2, Some (replaced, 0))))", cleanup_step(2)),
            ("failure (reset (p2, (w2, Some (extended, 0))))", cleanup_step(2)),
            ("failure (reset (p2, (w2, Some (broken, 0))))", cleanup_step(2)),
            ("todo (reset (p2, (w2, Some (r2, 255))))", cleanup_step(3)),
            ("phase p11", "Stopped"),
        ], cleanup_path() + """
foreign is ((7, 3, 0, 1), (7, 3, 56, 0, 0), controls, (0, 34, 35, 1), false, 2)
replaced is ((7, 3, 0, 1), (7, 3, 55, 0, 0), controls, (0, 34, 36, 1), false, 2)
extended is ((7, 3, 0, 1), (7, 3, 55, 0, 0), controls, (0, 34, 35, 1), false, 3)
broken is ((7, 3, 0, 1), (7, 3, 55, 0, 0), controls, (0, 34, 35, 1), true, 2)
""")

    def test_cleanup_identity(self):
        drain = display(Some(((7, 3, 0, 1), (7, 3, 55, 0, 0))))
        self.compare_port([
            ("todo (retire (close grouped, 2))", "NoCleanup"),
            ("todo (done (p0, (todo alternate, true)))", cleanup_step(0)),
            ("todo (done (p0, (todo changed, true)))", cleanup_step(0)),
            ("todo (done (p0, (todo broken, true)))", cleanup_step(0)),
            ("todo (done (p0, (todo larger, true)))", cleanup_step(0)),
            ("todo (done (p0, (todo port, true)))", cleanup_step(0)),
            ("todo (done (p0, (todo other-read, false)))", cleanup_step(0)),
            ("todo (done (p0, (w0, true)))", cleanup_step(1)),
            ("todo (close partial)", "NoCleanup"),
            ("drain partial", drain),
            ("failure (retire (close partial, 3))", cleanup_step(9)),
            ("failure (done (partial, (w9, true)))", cleanup_step(9)),
        ], cleanup_path() + """
grouped is transport virtio-block port-begin (inquiry, inquiry-buffers)
replacement is supply (installed, (needs (inquiry, 9), 34, 36))
changed is retire (close (tracked (inquiry, replacement)), 2)
other is identify (port, 56)
alternative is supply (installed, (needs (other, 9), 34, 35))
alternate is retire (close (tracked (other, alternative)), 2)
broken is retire (failed, 2)
larger is retire (closing, 3)
other-read is retire (close (tracked (first, live)), 2)
partial is done (p9, (w9, false))
""")

    def test_collection_failure(self):
        drain = display(Some(((7, 3, 0, 1), (7, 3, 55, 0, 0))))
        self.compare_port([
            *[(f"phase (confirm-return (stage{i}, (installed, action{i}, no-value, false)))", "Broken")
              for i in range(11)],
            ("phase (confirm-return (stage0, (installed, action0, enabled-flags, true)))", "Broken"),
            ("phase (confirm-return (stage1, (installed, action0, no-value, true)))", "Broken"),
            ("phase (confirm-return (stage2, (installed, action2, no-value append 2 append 0, true)))", "Broken"),
            ("phase (confirm-return (stage3, (installed, action3, wrong, true)))", "Broken"),
            ("phase (confirm-return (stage4, (installed, action4, wrong, true)))", "Broken"),
            ("phase (confirm-return (stage4, (installed, action4, skip-flags, true)))", "Broken"),
            ("phase (confirm-return (stage10, (installed, action10, name, true)))", "Broken"),
            ("phase (confirm-return (stage10, (installed, action10, serial-data append 0, true)))", "Broken"),
            ("select-return (stage8, lost)", "NoWork"),
            ("phase expired", "Broken"),
            ("closed-key expired", drain),
            ("phase (confirm-return (expired, (installed, action8, no-value, true)))", "Broken"),
        ], ORDERED + collection_steps() + """
wrong is skip-flags concat enabled-flags
lost is Some (session, (1, 256, 4096, 254, 65537), controls)
expired is confirm-return (stage8, (lost, action8, no-value, true))
""")

    def test_collection_binding(self):
        self.compare_port([
            ("phase (confirm-return (stage0, (installed, other-action, no-value, true)))", "Broken"),
            ("phase (confirm-return (stage0, (installed, stale, no-value, true)))", "Completing"),
            ("phase (confirm-return (stage0, (installed, stale, no-value, false)))", "Completing"),
            ("phase (confirm-return (stage0, (changed, stale, no-value, true)))", "Broken"),
            ("phase (confirm-return (stage0, (installed, checking, no-value, true)))", "Broken"),
            ("phase (confirm-return (stage0, (installed, absent, no-value, true)))", "Broken"),
            ("phase (confirm-return (stage0, (installed, action0, no-value, true)))", "Completing"),
        ], ORDERED + """
tracked is transport virtio-block port-begin-ordered
action0 is select-return (stage0, installed)
changed is Some (session, geometry, (9, 31, 32, 39))
absent is select-return (stage0, changed)
other is supply (installed, (needs (inquiry, 9), 34, 36))
pending-other is tracked (inquiry, other)
other-work is operations fold pending-other { state, i } ack (state, (installed, work (state, installed), true))
other-ready is resolve (other-work, (installed, notice (other-work, installed), skip-flags, true))
other-action is select-return (other-ready, installed)
later-order is identify (free, 55)
pending-later is tracked (later-order, supply (installed, (needs (later-order, 9), 34, 35)))
later-work is operations fold pending-later { state, i } ack (state, (installed, work (state, installed), true))
later-ready is resolve (later-work, (installed, notice (later-work, installed), skip-flags, true))
stale is select-return (later-ready, installed)
""")

    def test_bindings(self):
        self.compare_port([
            ("bind (inquiry, (inquiry-buffers, 0))", binding(0, 34, 0, 16, 1, 1)),
            ("bind (inquiry, (inquiry-buffers, 1))", binding(1, 35, 0, 20, 3, 2)),
            ("bind (inquiry, (inquiry-buffers, 2))", binding(2, 35, 20, 1, 2, 0)),
            ("bind (first, (live, 0))", binding(0, 34, 0, 16, 1, 1)),
            ("bind (first, (live, 1))", binding(1, 35, 0, 4096, 3, 2)),
            ("bind (first, (live, 2))", binding(2, 35, 4096, 4096, 3, 3)),
            ("bind (first, (live, 3))", binding(3, 35, 8192, 512, 3, 4)),
            ("bind (first, (live, 4))", binding(4, 35, 8704, 1, 2, 0)),
            ("bind (first, (live, 5))", "NoStores"),
            ("bind (first, (live, -1))", "NoStores"),
            ("bind (first, (inquiry-buffers, 0))", "NoStores"),
            ("bind (posted, (live, 1))", "NoStores"),
            ("bind (first, (alias, 1))", "NoStores"),
            ("offer-head (first, live)", display([(32, 4, 2, 0), (32, 2, 2, 1)])),
            ("offer-head (posted, live)", "Empty"),
            ("offer-head (first, alias)", "Empty"),
            ("phase first", "Prepared"),
        ], POST + SUPPLY + """
bind is transport virtio-block port-binding
offer-head is transport virtio-block port-available-stores
alias is supply (installed, (needs (first, 9), 34, 33))
""")

    def test_descriptors(self):
        header = descriptor("Header", 0, 0, 16, 1, 1)
        self.compare_port([
            ("part (inquiry, (tag, 0))", header),
            ("part (inquiry, (tag, 1))", descriptor("Reply", 1, 0, 20, 3, 2)),
            ("part (inquiry, (tag, 2))", descriptor("Reply", 2, 20, 1, 2, 0)),
            ("part (inquiry, (tag, 3))", "NoDescriptor"),
            ("part (first, (tag, 0))", header),
            ("part (first, (tag, 1))", descriptor("Reply", 1, 0, 4096, 3, 2)),
            ("part (first, (tag, 2))", descriptor("Reply", 2, 4096, 4096, 3, 3)),
            ("part (first, (tag, 3))", descriptor("Reply", 3, 8192, 512, 3, 4)),
            ("part (first, (tag, 4))", descriptor("Reply", 4, 8704, 1, 2, 0)),
            ("part (first, (tag, 5))", "NoDescriptor"),
            ("part (first, (tag, -1))", "NoDescriptor"),
            ("part (first, ((7, 3, 0, 2), 0))", "NoDescriptor"),
            ("part (port, (tag, 0))", "NoDescriptor"),
            ("part (posted, (tag, 1))", "NoDescriptor"),
            ("part (close first, (tag, 1))", "NoDescriptor"),
        ], POST + CLOSE + "part is transport virtio-block port-descriptor\n")

    def test_descriptor_bounds(self):
        # Inspect the ends without allocating the advertised payload.
        maximum = 2**32 - 512
        last = 32766 * 512
        self.compare_port([
            ("transport virtio-block port-buffers (wide, 9)", buffers(1, 12, 0, maximum // 512)),
            ("part (wide, (tag, 1))", descriptor("Reply", 1, 0, maximum, 3, 2)),
            ("part (wide, (tag, 2))", descriptor("Reply", 2, maximum, 1, 2, 0)),
            ("part (deep, (tag, 32766))", descriptor("Reply", 32766, last - 512, 512, 3, 32767)),
            ("part (deep, (tag, 32767))", descriptor("Reply", 32767, last, 1, 2, 0)),
            ("part (deep, (tag, 32768))", "NoDescriptor"),
            ("bind (deep, (storage-deep, 32767))", binding(32767, 35, last, 1, 2, 0)),
            ("bind (deep, (storage-deep, 32768))", "NoStores"),
        ], POST + f"""
part is transport virtio-block port-descriptor
wide-layout is Some ((7, 3, 25165824, 512, {maximum}), (0, 4, {maximum}, 1, {maximum + 1}))
wide is send (open (wide-layout, (0, 0)), Some (7, 3, 12, 0, {maximum}))
deep-layout is Some ((7, 3, 25165824, 512, {last}), (0, 32768, 512, 32766, {last + 1}))
deep is send (open (deep-layout, (0, 0)), Some (7, 3, 12, 0, {last}))
bind is transport virtio-block port-binding
deep-controls is Some ((7, 3, 25165824, 512, {last}), (0, 32768, 512, 32766, {last + 1}), (9, 31, 32, 33))
storage-deep is transport virtio-block buffer-supply (deep-controls, (transport virtio-block port-buffers (deep, 9), 34, 35))
""")

    def test_reader_descriptors(self):
        data = descriptor("Reply", 1, 0, 512, 3, 2)
        self.compare_port([
            ("needs (mismatch, 9)", "NoBuffers"),
            ("needs (reading, 9)", buffers(1, 11, 2048, 1)),
            ("needs (halfway, 9)", buffers(2, 11, 2049, 1)),
            ("needs (finished, 9)", "NoBuffers"),
            ("stores (reading, original)", stores(2048, 1)),
            ("stores (halfway, original)", "Empty"),
            ("stores (halfway, replacement)", stores(2049, 1, 36, 37)),
            ("stores (finished, replacement)", "Empty"),
            ("bind (halfway, (original, 0))", "NoStores"),
            ("bind (halfway, (replacement, 1))", binding(1, 37, 0, 512, 3, 2)),
            ("bind (halfway, (replacement, 2))", binding(2, 37, 512, 1, 2, 0)),
            ("offer-head (halfway, original)", "Empty"),
            ("offer-head (halfway, replacement)", display([(32, 6, 2, 0), (32, 2, 2, 2)])),
            ("offer-head (finished, replacement)", "Empty"),
            ("writes (reading, tag)", display(Some((3, available(0))))),
            ("writes (halfway, tag)", "None"),
            ("writes (halfway, later)", display(Some((3, available(1))))),
            ("writes (finished, later)", "None"),
            ("part (mismatch, (tag, 1))", "NoDescriptor"),
            ("part (reading, (tag, 1))", data),
            ("part (reading, (later, 1))", "NoDescriptor"),
            ("part (halfway, (tag, 1))", "NoDescriptor"),
            ("part (halfway, (later, 1))", data),
            ("part (halfway, (later, 2))", descriptor("Reply", 2, 512, 1, 2, 0)),
            ("part (finished, (later, 0))", "NoDescriptor"),
            ("transport virtio-block reader-result (finished, (7, 3, 11))",
             "Received " + display(bytes(range(11, 16)))),
        ], POST + SECTORS + """
part is transport virtio-block reader-descriptor
needs is transport virtio-block reader-buffers
stores is transport virtio-block reader-stores
bind is transport virtio-block reader-binding
offer-head is transport virtio-block reader-available-stores
supply is transport virtio-block buffer-supply
writes is transport virtio-block reader-publication
begin is transport virtio-block selected-reader
transfer is transport virtio-block reader-transfer
small is (7, 3, 1048576, 2097152, 512, 512)
choice is Some (small, (11, 510, 5, 5))
mismatch is begin (port, choice)
narrow is Some ((7, 3, 25165824, 512, 512), (0, 256, 4096, 254, 513))
reading is begin (open (narrow, (0, 0)), choice)
shape is (0, 4096, 512)
later is (7, 3, 0, 2)
halfway is transfer (reading, ((tag, slot, shape), (tag, 1, Some (0, 0, 513)), (tag, left append 0)))
finished is transfer (halfway, ((later, (1, 2, 0), shape), (later, 2, Some (1, 0, 513)), (later, right append 0)))
installed is Some ((7, 3, 25165824, 512, 512), (0, 256, 4096, 254, 513), (9, 31, 32, 33))
original is supply (installed, (needs (reading, 9), 34, 35))
replacement is supply (installed, (needs (halfway, 9), 36, 37))
""")

    def test_ring_update(self):
        cases = []
        for depth in (4, 256, 32768):
            for count in (0, depth - 1, depth, 65534, 65535, 65536, 2**64 + 258):
                cases.append((f"update ({count}, {depth})", display(Some(available(count, depth)))))
        self.compare_port(cases + [
            ("update (-1, 256)", "None"),
            ("update (1, 7)", "None"),
            ("update (1, 65536)", "None"),
        ], "update is transport virtio-block ring-update\n")

    def test_available(self):
        self.compare_port([
            ("writes (port, tag)", "None"),
            ("writes (inquiry, tag)", display(Some((3, available(0))))),
            ("writes (first, tag)", display(Some((5, available(0))))),
            ("writes (first, later)", "None"),
            ("writes (posted, tag)", "None"),
            ("writes (close first, tag)", "None"),
            ("writes (send (free, ask pending), later)", display(Some((5, available(1))))),
        ], RECLAIM + CLOSE + "writes is transport virtio-block port-publication\n")

    def test_receipt(self):
        expected_fields = [(7, 3, 0, 1), (0, 1, 0), (2, 4096, 512)]
        cases = []
        for i, group in enumerate(expected_fields):
            for j in range(len(group)):
                changed = list(group)
                changed[j] += 1
                observed = expected_fields.copy()
                observed[i] = tuple(changed)
                call = f"phase (publish (first, {display(tuple(observed))}))"
                cases.append((call, "Prepared" if i == 0 else "Broken"))
        self.compare_port(cases + [("phase posted", "Posted")], POST)

    def test_observation(self):
        cases = []
        for i in range(4):
            stale = [7, 3, 0, 1]
            stale[i] += 1
            cases.append((f"phase (observe (posted, ({display(tuple(stale))}, 1, entry)))", "Posted"))
        self.compare_port(cases + [
            ("phase (observe (posted, (tag, 0, missing)))", "Posted"),
            ("phase (observe (posted, (tag, 0, Some (8, 1, 9))))", "Posted"),
            ("phase used", "Used"),
            ("phase (observe (used, (tag, 2, missing)))", "Used"),
            ("phase (observe (serial, (tag, 1, Some (0, 0, 21))))", "Used"),
            ("phase (send (used, ask pending))", "Used"),
        ], POST)

    def test_invalid_completion(self):
        self.compare_port([
            (f"phase (observe (posted, (tag, {report})))", "Broken") for report in [
                "-1, entry", "2, entry", "65537, entry", "1, missing",
                "1, Some (1, 0, 8705)", "1, Some (0, 1, 8705)",
                "1, Some (0, 0, 8704)", "1, Some (0, 0, 8706)",
            ]
        ] + [
            ("phase (observe (fault, (tag, 1, entry)))", "Broken"),
            ("phase (identify (fault, 3))", "Broken"),
            ("phase used", "Used"),
        ], POST + "fault is observe (posted, (tag, 1, missing))\n")

    def test_used_index(self):
        cases = [
            ("inspect-index (first, next-index)", "NoUsedStep"),
            ("inspect-index (posted, unrelated-index)", "NoUsedStep"),
            ("inspect-index (posted, old-index)", "WaitForUsed"),
            ("inspect-index (posted, next-index)", "ReadUsedEntry (4, 8)"),
            ("inspect-index (used, next-index)", "NoUsedStep"),
            ("phase (used-fields (posted, (unrelated-index, no-entry)))", "Posted"),
            ("phase (used-fields (posted, (old-index, serial-entry)))", "Posted"),
            ("phase (used-fields (posted, (next-index, no-entry)))", "Broken"),
            ("phase (used-fields (posted, (next-index, read-entry)))", "Used"),
        ]
        for offset, raw in [(0, [1, 0]), (2, [1]), (2, [1, 0, 0]), (2, [0, 1]),
                            (2, [2, 0]), (2, [-255, 1]), (2, [257, -1])]:
            sample = f"(tag, {offset}, {octets(raw)})"
            cases.append((f"inspect-index (posted, {sample})", "InvalidUsedIndex"))
            cases.append((f"phase (used-fields (posted, ({sample}, read-entry)))", "Broken"))
        self.compare_port(cases, RECLAIM + CONTROL)

    def test_used_entry(self):
        good = pack("<II", 0, 21)
        serial = "DeviceIdentity " + display((7, 3, 55, b"topal-root"))
        self.compare_port([
            ("phase checked", "Used"),
            ("answer checked", "NoIdentityReply"),
            ("answer (copy (checked, (tag, serial-data)))", serial),
            ("phase (used-fields (checked, (next-index, no-entry)))", "Used"),
            ("phase broken", "Broken"),
            ("phase (copy (broken, (tag, serial-data)))", "Broken"),
            ("drain broken", display(Some(((7, 3, 0, 1), (7, 3, 55, 0, 0))))),
        ] + [(f"phase (used-fields (serial, (next-index, Some ({offset}, {octets(raw)}))))",
              "Broken") for offset, raw in [
                  (12, good), (5, good), (4, good[:-1]), (4, good + bytes(1)),
                  (4, pack("<II", 65536, 21)), (4, pack(">II", 0, 21)),
                  (4, pack("<II", 0, 20)), (4, pack("<II", 0, 22)),
                  (4, [256, -1, 0, 0, 21, 0, 0, 0]),
              ]], RECLAIM + CLOSE + CONTROL + """
checked is used-fields (serial, (next-index, serial-entry))
broken is used-fields (serial, (next-index, read-entry))
""")

    def test_reclamation(self):
        serial = "DeviceIdentity " + display((7, 3, 55, b"topal-root"))
        self.compare_port([
            ("phase (copy (serial, (tag, serial-data)))", "Posted"),
            ("phase seen", "Used"),
            ("answer seen", "NoIdentityReply"),
            ("phase (copy (seen, (later, serial-data)))", "Used"),
            ("phase (copy (seen, (tag, name)))", "Broken"),
            ("phase (copy (seen, (tag, serial-data append 0)))", "Broken"),
            ("phase replied", "Replied"),
            ("answer replied", serial),
            ("answer (copy (replied, (tag, name append 1)))", serial),
            ("answer (copy (seen, (tag, name append 1)))", "IdentityIoError"),
            ("answer (copy (seen, (tag, name append 2)))", "UnsupportedIdentity"),
            ("answer (copy (seen, (tag, name append 255)))", "InvalidIdentity"),
            ("unrelated checked", "None"),
        ], RECLAIM + "unrelated is delivered replied\n")

    def test_consumption(self):
        self.compare_port([
            ("phase (release (serial, tag))", "Posted"),
            ("phase (release (seen, tag))", "Used"),
            ("phase (release (replied, later))", "Replied"),
            ("phase (send (replied, ask pending))", "Replied"),
            ("phase free", "Idle"),
            ("answer free", "NoIdentityReply"),
            ("proposal (send (free, ask pending))",
             "PublishChain ((7, 3, 0, 2), (1, 2, 0), (2, 4096, 512))"),
            ("proposal (send (release (free, tag), ask pending))",
             "PublishChain ((7, 3, 0, 2), (1, 2, 0), (2, 4096, 512))"),
        ], RECLAIM)

    def test_split_read(self):
        self.compare_port([
            ("frame short", expected(2048)),
            ("frame second", expected(2049)),
            ("phase done", "Used"),
            ("phase one", "Replied"),
            ("answer one", "NoIdentityReply"),
            ("result (finish (window, delivered done), owner)", "ReadPending"),
            ("result (half, owner)", "ReadPending"),
            ("result (finish (half, delivered one), owner)", "ReadPending"),
            ("phase (copy (returned, (later, left append 0)))", "Used"),
            ("result (complete, owner)", SELECTED),
            ("phase (release (two, final))", "Idle"),
        ], READ)

    def test_read_status(self):
        self.compare_port([
            ("result (failure, owner)", "ReadIoError"),
            ("result (finish (half, delivered unsupported), owner)", "UnsupportedRead"),
            ("result (finish (half, delivered invalid), owner)", "InvalidReadReply"),
            ("result (finish (failure, delivered two), owner)", "ReadIoError"),
            ("phase (release (error, final))", "Idle"),
            ("result (complete, owner)", SELECTED),
        ], READ + """
error is copy (returned, (final, right append 1))
failure is finish (half, delivered error)
unsupported is copy (returned, (final, right append 2))
invalid is copy (returned, (final, right append 255))
""")

    def test_close(self):
        self.compare_port([
            ("phase (close (open (layout enabled, (0, 0))))", "Unavailable"),
            ("phase (close free)", "Stopped"),
            ("phase (close inquiry)", "Draining"),
            ("phase (close serial)", "Draining"),
            ("phase (close seen)", "Draining"),
            ("phase (close closed)", "Draining"),
            ("drain serial", "None"),
            ("drain closed", "Some ((7, 3, 0, 1), (7, 3, 55, 0, 0))"),
            ("notice closed", "None"),
            ("frame (close inquiry)", "None"),
            ("storage (close inquiry)", "None"),
            ("proposal (close first)", "NoPublication"),
            ("phase (publish (close first, (tag, slot, split)))", "Draining"),
            ("phase (observe (close posted, (tag, 1, entry)))", "Draining"),
            ("phase (copy (close seen, (tag, serial-data)))", "Draining"),
            ("answer closed", "NoIdentityReply"),
            ("phase (release (closed, tag))", "Draining"),
            ("phase (identify (closed, 56))", "Draining"),
        ], RECLAIM + CLOSE + "closed is close replied\n")

    def test_drain(self):
        self.compare_port([
            ("phase (stop (posted, all-done))", "Posted"),
            ("phase (stop (closing, (tag, false, true, true)))", "Draining"),
            ("phase (stop (closing, (tag, true, false, true)))", "Draining"),
            ("phase (stop (closing, (tag, true, true, false)))", "Draining"),
            ("phase (stop (closing, stale))", "Draining"),
            ("phase stopped", "Stopped"),
            ("drain stopped", "None"),
            ("notice stopped", "None"),
            ("phase (send (stopped, ask pending))", "Stopped"),
            ("phase (stop (stopped, all-done))", "Stopped"),
            ("phase (close broken)", "Broken"),
            ("phase (stop (broken, stale))", "Broken"),
            ("phase (stop (broken, (tag, true, false, true)))", "Broken"),
            ("phase (stop (broken, all-done))", "Stopped"),
        ], RECLAIM + CLOSE + """
closing is close posted
all-done is (tag, true, true, true)
stale is (later, true, true, true)
stopped is stop (closing, all-done)
broken is observe (posted, (tag, 1, missing))
""")

    def test_abort(self):
        self.compare_port([
            ("notice sent", "None"),
            ("drain closed", "Some ((7, 3, 0, 3), (7, 3, 11, 2049, 1))"),
            ("notice closed", "Some ((7, 3, 11, 1049088, 512), false)"),
            ("notice (close broken)", "Some ((7, 3, 11, 1049088, 512), true)"),
            ("result (abort (half, notice (close serial)), owner)", "ReadPending"),
            ("result (abort (half, notice (close submitted)), owner)", "ReadPending"),
            ("result (cancelled, owner)", "ReadCancelled"),
            ("result (finish (cancelled, delivered two), owner)", "ReadCancelled"),
            ("ask cancelled", "None"),
            ("deliver (cancelled, owner)", "None"),
            ("hidden checked", "None"),
            ("result (invalid, owner)", "InvalidReadReply"),
            ("result (abort (invalid, notice closed), owner)", "InvalidReadReply"),
            ("deliver (invalid, owner)", "None"),
            ("result (abort (complete, notice closed), owner)", SELECTED),
        ], READ + CLOSE + """
deliver is drivers block-read block-delivery
closed is close sent
cancelled is abort (half, notice closed)
hidden is delivered (close two)
broken is observe (sent, (final, 3, Some (2, 0, 512)))
invalid is abort (half, notice broken)
""")


if __name__ == "__main__":
    unittest.main()
