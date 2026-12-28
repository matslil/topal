"""TK-DEC-749. Advance the same synthetic port from identity through GPT."""

from struct import pack
import unittest
from zlib import crc32

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_block_tickets import TICKETS
from test_crc32 import CHECKSUMS, CRC32
from test_device_tree import Some, display
from test_gpt import GPT, PAD, GptComparison, header, mbr
from test_gpt_read import table
from test_q35_storage import BUDGET, DISK, FOLLOWING, IDENTITY, READY, SESSION, STORAGE
from test_virtio_config import CONFIG
from test_virtio_pci import LAYOUT, PCI, SETUP, variant


VOLUME = (7, 3, 6144 * 512, 4096 * 512, 512, 1024)
SELECTED = f"""
retain is board q35-storage scan-volume
volume-of is board q35-storage current-volume
access is board q35-storage volume-access
volume is retain ((plan, storage), handed)
current-volume is (volume, storage)
primary-read is Some ({VOLUME}, (59, 1024, 1024, 1024))
"""
ORDERS = """
begin-orders is board q35-storage storage-orders
consume-prefix is board q35-storage order-device
submit is board q35-storage order-volume
outcome is board q35-storage order-result
allocation-of is board q35-storage order-reservation
replacement is board q35-storage reserved-volume
"""
RENEWAL = SELECTED + """
extend is board q35-storage reserve-volume
report-of is board q35-storage volume-reservation
replacement is board q35-storage reserved-volume
proposal is Some (7, 3, 82, 86, 90)
reservation is extend (current-volume, (next remaining, proposal))
renewal is report-of reservation
renewed is (replacement reservation, storage)
"""
FUNDED = """
fund is board q35-storage reserve-startup
assigned is fund (storage, (supply, 4, 15, 1024))
"""
BEGIN = """
admit is board q35-storage begin-scan
plan is admit (active-assignment, answer)
live is board q35-storage storage-current
current is live (assigned, storage)
discover is board q35-storage scan-request
origin is board q35-storage scan-source
publish is board q35-storage scan-partition
start-table is drivers gpt selected-discovery
table-request is board q35-storage scan-table
ask-table is drivers gpt discovery-request
advance is drivers gpt discovery-return
finish is drivers gpt discovery-handoff
reader is transport virtio-block selected-reader
transfer is transport virtio-block reader-transfer
read-frame is transport virtio-block reader-frame
delivery is transport virtio-block reader-report
release is transport virtio-block reader-acknowledged
port1 is successor result
start is discover plan
scan1 is start-table (table-request plan)
"""
CHANGED = """
different is (source, candidate, offer, acceptance, sample, (1024, 1025, 9))
changed is configure (different, receipts)
lost is configure (inputs, (table, available, returned, enabled, enabled))
crossed is live (assigned, changed)
missing is live (assigned, lost)
"""
ATTEMPTS = """
shorter is admit ((reserve (storage, (supply, 8, 1024)), storage), answer)
refused is admit ((assigned, changed), answer)
absent is admit (active-assignment, observe-id (consume (seen, (selected, tag))))
later is admit ((reserve (storage, (remaining assigned, 8, 1024)), storage), answer)
"""
REPLACED = """
different-table is ((identity, 1, 4096, 16), 91)
different-available is ((identity, 2, 518, 2), 92)
different-used is ((identity, 3, 2054, 4), 93)
new-table is configure (inputs, (different-table, available, returned, enabled, ready))
new-available is configure (inputs, (table, different-available, returned, enabled, ready))
new-used is configure (inputs, (table, available, different-used, enabled, ready))
swap-a is ((identity, 1, 4096, 16), 32)
swap-b is ((identity, 2, 518, 2), 31)
swapped is configure (inputs, (swap-a, swap-b, returned, enabled, ready))
other-domain is (source, candidate, offer, acceptance, sample, (512, 1025, 10))
other-key is (7, 3, 42, 0, 256, 10)
other-table is ((other-key, 1, 4096, 16), 31)
other-available is ((other-key, 2, 518, 2), 32)
other-used is ((other-key, 3, 2054, 4), 33)
switched is configure (other-domain, (other-table, other-available, other-used, enabled, ready))
"""
FEATURES = """
protected is (source, candidate, (7, 3, 3, 4196, 5, false), (7, 3, 100, 1, 11), sample, resources)
translated is (source, candidate, (7, 3, 3, 4164, 7, true), (7, 3, 68, 3, 11), sample, resources)
reduced is (source, candidate, (7, 3, 3, 68, 1, false), acceptance, sample, resources)
read-only is configure (protected, receipts)
platform is configure (translated, receipts)
same is configure (reduced, receipts)
"""
CLIPPED = """
capacity is empty append (0, 25165824) append (4, 0)
counts : Function is { n } (7, 3, 11, 42, 42, capacity append (12, n) append (20, 512))
more-segments is configure ((source, candidate, offer, acceptance, counts 255, resources), receipts)
"""
MOVED = """
shift is report (layout, (owner, 1, 0, 1022, 256, 0))
moved is configure ((source, shift, offer, acceptance, sample, resources), receipts)
"""
REGIONS = variant("narrow", {124: 4094}) + variant("shared", {124: 2, 128: 0}) + """
smaller is report (narrow-layout, (owner, 1, 0, 1023, 256, 0))
resized is configure ((source, smaller, offer, acceptance, sample, resources), receipts)
low is report (shared-layout, (owner, 1, 0, 0, 256, 0))
high is report (shared-layout, (owner, 1, 0, 65535, 256, 0))
left is configure ((source, low, offer, acceptance, sample, resources), receipts)
right is configure ((source, high, offer, acceptance, sample, resources), receipts)
shared-assignment is reserve (left, (supply, 19, 1024))
"""


def frame(ticket, sector):
    return Some(((7, 3, ticket, sector, 1), pack("<IIQ", 0, 0, sector), 513))


class Q35StorageScan(GptComparison):
    def compare_scan(self, cases, extra):
        controls = [("checksums crc32 crc32 (0, z0)", Some(crc32(bytes(1)))),
                    ("choice", Some((7, 3, 68, 1))), ("frame stale-read", None),
                    ("next remaining", (7, 3, 82, 90))]
        calls, expected = zip(*controls, *cases, strict=True)
        setup = PAD + SETUP + LAYOUT + READY + FUNDED + FOLLOWING + IDENTITY + BEGIN + extra
        body = setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [BOARD, STORAGE, CRC32, BLOCK, TICKETS, GPT, VIRTIO, CONFIG, PCI]
        self.compare_text(body, PROFILE + CHECKSUMS + DRIVERS + TRANSPORT, modules,
                          display(expected), check_file=True)

    def test_change(self):
        self.compare_scan([
            ("current", Some(SESSION)),
            ("start", Some((DISK, 1, 56, 74, 1024))),
            ("resources-of changed", Some((SESSION, (42, 256, 1024, 254, 1025)))),
            ("crossed", None), ("missing", None),
            ("scan ((assigned, changed), answer)", None),
            ("scan ((assigned, lost), answer)", None),
            ("discover (admit ((assigned, changed), answer))", None),
            ("discover (admit ((assigned, lost), answer))", None),
            ("origin (plan, changed)", (None, 1)), ("origin (plan, lost)", (None, 1)),
            ("board q35-storage current-table (plan, storage)", (Some((DISK, 1, 56, 74, 1024)), 4)),
            ("board q35-storage current-table (plan, changed)", (None, 0)),
            ("board q35-storage current-table (plan, lost)", (None, 0)),
            ("ask-table scan1", Some((DISK, (56, 0, 512, 1024)))),
            ("read-frame (reader (port1, ask-table scan1))", frame(56, 0)),
        ], CHANGED)

    def replacement_cases(self, states):
        cases = []
        for state in states:
            cases.extend([
                (f"resources-of {state}", Some((SESSION, BUDGET))),
                (f"live (assigned, {state})", None),
                (f"board q35-storage current-table (plan, {state})", (None, 0)),
                (f"scan ((assigned, {state}), answer)", None),
                (f"live (reserve ({state}, (supply, 19, 1024)), {state})", Some(SESSION)),
            ])
        return cases

    def test_buffers(self):
        cases = self.replacement_cases(("new-table", "new-available", "new-used", "swapped", "switched"))
        self.compare_scan(cases + [("current", Some(SESSION))], REPLACED)

    def test_features(self):
        cases = self.replacement_cases(("read-only", "platform"))
        self.compare_scan(cases + [
            ("live (assigned, same)", Some(SESSION)),
            ("scan ((assigned, same), answer)", Some((DISK, 1, 56, 74, 1024))),
        ], FEATURES)

    def test_device_limits(self):
        cases = self.replacement_cases(("more-segments",))
        for state in ("limited", "larger"):
            cases.append((f"resources-of {state}", Some((SESSION, BUDGET))))
        self.compare_scan(cases + [
            ("live (original, limited)", Some(SESSION)),
            ("live (original, larger)", None),
            ("board q35-storage storage-installation (original, larger)", None),
            ("live (reserve (larger, (supply, 19, 1024)), larger)", Some(SESSION)),
            ("resources-of zero", Some(((7, 3, 25165824, 512, 512), (42, 256, 512, 1, 1025)))),
            ("resources-of one", Some(((7, 3, 25165824, 512, 512), (42, 256, 512, 1, 1025)))),
            ("live (single, zero)", Some((7, 3, 25165824, 512, 512))),
            ("live (single, one)", None),
        ], CLIPPED + """
zero is configure ((source, candidate, offer, acceptance, counts 0, resources), receipts)
one is configure ((source, candidate, offer, acceptance, counts 1, resources), receipts)
single is reserve (zero, (supply, 19, 1024))
with-size is (7, 3, 3, 70, 1, false)
chosen is (7, 3, 70, 1, 11)
sizes : Function is { n } (7, 3, 11, 42, 42, capacity append (8, n) append (12, 254) append (20, 512))
limited is configure ((source, candidate, with-size, chosen, sizes 2048, resources), receipts)
larger is configure ((source, candidate, with-size, chosen, sizes 4096, resources), receipts)
original is reserve (limited, (supply, 19, 1024))
""")

    def test_notification(self):
        cases = self.replacement_cases(("moved", "resized", "left"))
        self.compare_scan(cases + [
            ("current", Some(SESSION)),
            ("live (shared-assignment, right)", Some(SESSION)),
            ("scan ((shared-assignment, right), answer)", Some((DISK, 1, 56, 74, 1024))),
        ], MOVED + REGIONS)

    def test_assignment(self):
        self.compare_scan([
            ("origin (plan, storage)", (Some(DISK), 1)),
            ("discover shorter", Some((DISK, 1, 56, 63, 1024))),
            ("discover refused", None), ("origin (refused, storage)", (None, 1)),
            ("discover absent", None), ("origin (absent, storage)", (None, 1)),
            ("discover later", None), ("origin (later, storage)", (None, 1)),
            ("remaining assigned", (7, 3, 74, 90)),
        ], CHANGED + ATTEMPTS)

    def test_limit(self):
        primary = header(count=5)
        self.compare_scan([
            ("table-request plan", (Some((DISK, 1, 56, 74, 1024)), 4)),
            ("table-request shorter", (None, 0)),
            ("table-request refused", (None, 0)),
            ("board q35-storage current-table (shorter, storage)", (None, 0)),
            ("board q35-storage current-table (refused, storage)", (None, 0)),
            ("ask-table (start-table (table-request shorter))", None),
            ("ask-table after-mbr", Some((DISK, (57, 512, 512, 1024)))),
            ("ask-table too-many", None),
            ("finish (too-many, origin (plan, storage))", None),
            ("ask-table fits", Some((DISK, (58, 1024, 512, 1024)))),
        ], CHANGED + ATTEMPTS + self.bind("protective", mbr()) + self.bind("primary", primary) + f"""
region is {display(DISK)}
mbr-result is (waiting is false, delivered is Some (region, 56, 0, 512, protective))
header-result is (waiting is false, delivered is Some (region, 57, 512, 512, primary))
after-mbr is advance (scan1, mbr-result)
too-many is advance (after-mbr, header-result)
wide-plan is admit ((fund (storage, (supply, 5, 14, 1024)), storage), answer)
wide-scan is start-table (table-request wide-plan)
fits is advance (advance (wide-scan, mbr-result), header-result)
""")

    def records(self):
        entries = table(4, (1, 21, 6144, 10239), (2, 22, 256, 6143))
        primary = header(count=4, checksum=crc32(entries))
        text = ""
        for i, data in enumerate((mbr(), primary, entries), 2):
            text += self.bind(f"sector{i}", data) + f"""
request{i} is ask-table scan{i-1}
read{i} is reader (port{i-1}, request{i})
token{i} is (7, 3, 42, {i})
post{i} is (token{i}, ({i-1}, {i}, 0), (0, 512, 512))
used{i} is (token{i}, {i}, Some ({i-1}, 0, 513))
done{i} is transfer (read{i}, (post{i}, used{i}, (token{i}, sector{i} append 0)))
scan{i} is advance (scan{i-1}, delivery (done{i}, request{i}))
port{i} is release (done{i}, request{i})
"""
        return text + """
handed is finish (scan4, origin (plan, storage))
partition is publish ((plan, storage), handed)
"""

    def test_volume(self):
        granted = Some((VOLUME, 59, 74, 1024))
        refused = (None, None)
        cases = [
            ("volume-of current-volume", granted),
            ("volume-of (volume, same)", granted),
            ("volume-of (retain ((plan, storage), incomplete), storage)", None),
            ("volume-of (retain ((refused, storage), handed), storage)", None),
            ("volume-of (retain ((plan, storage), overspent), storage)", None),
        ]
        for state in ("changed", "lost", "swapped", "switched", "read-only", "platform",
                      "moved", "more-segments"):
            cases.extend([
                (f"volume-of (volume, {state})", None),
                (f"volume-of (retain ((plan, {state}), handed), storage)", None),
                (f"access ((volume, {state}), primary-read)", refused),
            ])
        self.compare_scan(cases, self.records() + SELECTED + CHANGED + ATTEMPTS
                          + REPLACED + FEATURES + MOVED + CLIPPED + f"""
incomplete is finish (scan3, origin (plan, storage))
overspent is Some (({DISK}, 1, (7, 3, 6144, 4096)), (56, 60, 74, 1024))
""")

    def test_volume_requests(self):
        installed = Some((SESSION, BUDGET, (9, 31, 32, 33)))
        first = Some((VOLUME, (59, 1024, 1024, 1024)))
        last = Some((VOLUME, (73, VOLUME[3] - 1, 1, 1024)))
        refused = (None, None)
        cases = [
            ("access (current-volume, primary-read)", (installed, first)),
            (f"access (current-volume, {display(last)})", (installed, last)),
            ("access (current-volume, absent)", refused),
        ]
        for request in [(58, 0, 1, 1024), (74, 0, 1, 1024), (59, -1, 1, 1024),
                        (59, 0, 0, 1024), (59, 0, -1, 1024), (59, VOLUME[3], 1, 1024),
                        (59, 0, 1025, 1024), (59, 0, 1, 1023), (59, 0, 1, 1025)]:
            cases.append((f"access (current-volume, Some ({VOLUME}, {request}))", refused))
        for i, delta in enumerate((1, 1, 512, 512, 512, 512)):
            other = list(VOLUME)
            other[i] += delta
            cases.append((f"access (current-volume, Some ({tuple(other)}, (59, 0, 1, 1024)))", refused))
        self.compare_scan(cases, self.records() + SELECTED + """
absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
""")

    def test_volume_renewal(self):
        # Another consumer took [74, 82) after the startup allocation.
        installed = Some((SESSION, BUDGET, (9, 31, 32, 33)))
        first = Some((VOLUME, (82, 25600, 1024, 1024)))
        last = Some((VOLUME, (85, 49152, 256, 1024)))
        self.compare_scan([
            ("renewal receipt", Some((7, 3, 82, 86, 90))),
            ("renewal remaining", (7, 3, 86, 90)),
            ("volume-of renewed", Some((VOLUME, 82, 86, 1024))),
            ("volume-of (replacement reservation, swapped)", None),
            ("access (renewed, primary-read)", (None, None)),
            (f"access (renewed, {display(first)})", (installed, first)),
            (f"access (renewed, {display(last)})", (installed, last)),
            (f"access ((replacement reservation, switched), {display(first)})", (None, None)),
            (f"access (renewed, Some ({VOLUME}, (86, 0, 1, 1024)))", (None, None)),
            ("overlap receipt", None),
            ("overlap remaining", (7, 3, 85, 90)),
            ("volume-of (replacement crossed-interval, storage)", None),
            ("final receipt", Some((7, 3, 86, 90, 90))),
            ("final remaining", (7, 3, 90, 90)),
            ("volume-of (replacement rest, storage)", Some((VOLUME, 86, 90, 1024))),
        ], self.records() + RENEWAL + REPLACED + """
crossed-interval is extend (renewed, ((7, 3, 85, 90), Some (7, 3, 85, 87, 90)))
overlap is report-of crossed-interval
rest is extend (renewed, (renewal remaining, Some (7, 3, 86, 90, 90)))
final is report-of rest
""")

    def test_competing_orders(self):
        # TK-DEC-827, TK-DEC-832. Both consumers planned at 82. The mounted file
        # spends two tickets first. The mount must plan again at 84.
        installed = Some((SESSION, BUDGET, (9, 31, 32, 33)))
        first = Some((VOLUME, (82, 44032, 1024, 1024)))
        second = Some((VOLUME, (84, 25600, 1024, 1024)))
        current = (7, 3, 84, 90)
        cases = [
            ("before remaining", (7, 3, 74, 90)),
            ("before receipt", None),
            ("after-device remaining", (7, 3, 82, 90)),
            ("after-device receipt", Some((7, 3, 74, 82, 90))),
            ("device-only receipt", None),
            ("device-only remaining", (7, 3, 82, 90)),
            ("file-result receipt", Some((7, 3, 82, 84, 90))),
            ("file-result remaining", current),
            ("late receipt", None),
            ("late remaining", current),
            ("volume-of (replacement outdated, storage)", None),
            ("replanned receipt", Some((7, 3, 84, 88, 90))),
            ("replanned remaining", (7, 3, 88, 90)),
            ("lost receipt", None),
            ("lost remaining", current),
            ("withdrawn replacement", None),
            ("withdrawn remaining", current),
            ("wrong-result receipt", None),
            ("wrong-result remaining", (7, 3, 88, 90)),
            ("volume-of (replacement (allocation-of wrong-state), storage)", None),
            ("at-end receipt", Some((7, 3, 88, 90, 90))),
            ("at-end remaining", (7, 3, 90, 90)),
            ("volume-of (replacement last-allocation, storage)", Some((VOLUME, 88, 90, 1024))),
            ("access (file-volume, file-read)", (installed, first)),
            ("access (file-volume, root-read)", (None, None)),
            ("access (root-volume, file-read)", (None, None)),
            ("access (root-volume, root-read)", (installed, second)),
        ]
        setup = self.records() + SELECTED + REPLACED + ORDERS + f"""
report-of is board q35-storage volume-reservation
order-start is begin-orders assigned
before is outcome order-start
first-state is consume-prefix ((order-start, storage), Some (7, 3, 74, 82, 90))
after-device is outcome first-state
device-only is report-of (allocation-of first-state)
original is volume-of current-volume
file-order is (previous is original, request is (after-device remaining, Some (7, 3, 82, 84, 90)))
root-order is (previous is original, request is (after-device remaining, Some (7, 3, 82, 86, 90)))
file-state is submit ((first-state, volume, storage), file-order)
file-allocation is allocation-of file-state
file-result is outcome file-state
latest is (file-state, volume, storage)
late-state is submit (latest, root-order)
outdated is allocation-of late-state
late is report-of outdated
revised is Some (7, 3, 84, 88, 90)
revised-order is (previous is original, request is (late remaining, revised))
lost-state is submit ((late-state, volume, swapped), revised-order)
lost is outcome lost-state
root-state is submit ((lost-state, volume, storage), revised-order)
root-allocation is allocation-of root-state
replanned is outcome root-state
withdrawn is board q35-storage volume-renewal-report (file-allocation, swapped)
file-volume is (replacement file-allocation, storage)
root-volume is (replacement root-allocation, storage)
last-order is (previous is volume-of file-volume, request is (replanned remaining, Some (7, 3, 88, 90, 90)))
wrong-state is submit ((root-state, replacement root-allocation, storage), last-order)
wrong-result is outcome wrong-state
last-state is submit ((wrong-state, replacement file-allocation, storage), last-order)
last-allocation is allocation-of last-state
at-end is outcome last-state
file-read is {display(first)}
root-read is {display(second)}
"""
        # Here the proposal itself is current. Changing only its captured
        # supply must also prevent the reservation.
        for i, stale in enumerate(((8, 3, 84, 90), (7, 4, 84, 90), (7, 3, 82, 90), (7, 3, 84, 91))):
            setup += f"stale{i} is (previous is original, request is ({display(stale)}, revised))\n"
            setup += f"crossed{i} is outcome (submit (latest, stale{i}))\n"
            cases.extend([(f"crossed{i} receipt", None), (f"crossed{i} remaining", current)])
        self.compare_scan(cases, setup)

    def test_order_assignment(self):
        # TK-DEC-832. The same cursor can follow a different startup
        # interval or the same interval reserved without a GPT limit.
        cursor = (7, 3, 74, 90)
        advanced = (7, 3, 78, 90)
        self.compare_scan([
            ("live (manual, storage)", Some(SESSION)),
            ("live (offset, storage)", Some(SESSION)),
            ("remaining manual", cursor),
            ("remaining offset", cursor),
            ("manual-result receipt", None),
            ("manual-result remaining", cursor),
            ("offset-result receipt", None),
            ("offset-result remaining", cursor),
            ("refused-result receipt", None),
            ("refused-result remaining", (7, 3, 55, 90)),
            ("funded-result receipt", Some((7, 3, 74, 78, 90))),
            ("funded-result remaining", advanced),
            ("withdrawn-result receipt", None),
            ("withdrawn-result remaining", advanced),
            ("volume-of (replacement (allocation-of withdrawn-state), storage)", None),
            ("old-result receipt", None),
            ("old-result remaining", advanced),
            ("new-result receipt", Some((7, 3, 78, 79, 90))),
            ("new-result remaining", (7, 3, 79, 90)),
            ("volume-of (replacement (allocation-of new-state), storage)", None),
        ], self.records() + SELECTED + REPLACED + ORDERS + """
manual is reserve (storage, (supply, 19, 1024))
offset is fund (storage, ((7, 3, 56, 90), 4, 14, 1024))
refused is fund (storage, (supply, 4, 3, 1024))
proposal is Some (7, 3, 74, 78, 90)
planned is (previous is volume-of current-volume, request is (remaining assigned, proposal))
manual-result is outcome (submit ((begin-orders manual, volume, storage), planned))
offset-result is outcome (submit ((begin-orders offset, volume, storage), planned))
refused-result is outcome (consume-prefix ((begin-orders refused, storage), Some (7, 3, 55, 56, 90)))
funded-state is submit ((begin-orders assigned, volume, storage), planned)
funded-result is outcome funded-state
later-order is Some (7, 3, 78, 79, 90)
withdrawn-state is consume-prefix ((funded-state, swapped), later-order)
withdrawn-result is outcome withdrawn-state
old-state is consume-prefix ((withdrawn-state, storage), proposal)
old-result is outcome old-state
new-state is consume-prefix ((old-state, storage), later-order)
new-result is outcome new-state
""")

    def test_order_origin(self):
        # TK-DEC-833. Keep the queue, supply and valid split fixed.
        # A caller cannot swap just the old volume before submission.
        cursor = (7, 3, 74, 90)
        setup = self.records() + SELECTED + ORDERS + """
submit-at is (begin-orders assigned, volume, storage)
split is (remaining assigned, Some (7, 3, 74, 78, 90))
planned is (previous is volume-of current-volume, request is split)
matched is outcome (submit (submit-at, planned))
unavailable : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
"""
        cases = [
            ("matched receipt", Some((7, 3, 74, 78, 90))),
            ("matched remaining", (7, 3, 78, 90)),
        ]
        changed = [(VOLUME, 60, 74, 1024), (VOLUME, 59, 73, 1024), (VOLUME, 59, 74, 512)]
        for i, value in enumerate((8, 4, VOLUME[2] + 512, VOLUME[3] - 512, 4096, 512)):
            region = (*VOLUME[:i], value, *VOLUME[i+1:])
            changed.append((region, 59, 74, 1024))
        for i, prior in enumerate(["unavailable", *(display(Some(row)) for row in changed)]):
            setup += f"attempt{i} is submit (submit-at, planned with (previous is {prior}))\n"
            setup += f"result{i} is outcome attempt{i}\n"
            cases.extend([(f"result{i} receipt", None), (f"result{i} remaining", cursor),
                          (f"volume-of (replacement (allocation-of attempt{i}), storage)", None)])
        self.compare_scan(cases, setup)

    def test_renewal_report(self):
        original = Some((VOLUME, 59, 74, 1024))
        successor = Some((VOLUME, 82, 86, 1024))
        advanced = ((7, 3, 86, 90), Some((7, 3, 82, 86, 90)))
        # Compare withdrawal after allocation with refusal before it.
        self.compare_scan([
            ("fields (confirmation (reservation, storage))", (original, successor, *advanced)),
            ("fields (confirmation (reservation, swapped))", (None, None, *advanced)),
            ("fields (confirmation (reservation, switched))", (None, None, *advanced)),
            ("fields (confirmation (reservation, lost))", (None, None, *advanced)),
            ("fields (confirmation (refusal, storage))", (None, None, (7, 3, 82, 90), None)),
            ("fields (confirmation (rest, storage))",
             (successor, Some((VOLUME, 86, 90, 1024)), (7, 3, 90, 90), Some((7, 3, 86, 90, 90)))),
        ], self.records() + RENEWAL + REPLACED + CHANGED + """
confirmation is board q35-storage volume-renewal-report
fields is fn (
  grant : Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
) -> (Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int))
  (grant previous, grant replacement, grant remaining, grant receipt)
refusal is extend ((volume, swapped), (next remaining, proposal))
rest is extend (renewed, (renewal remaining, Some (7, 3, 86, 90, 90)))
""")

    def test_volume_renewal_refusals(self):
        following = (7, 3, 82, 90)
        # Matching proposals and supplies can still belong to another
        # lifetime, another interval or a replacement installation.
        attempts = [
            ("current-volume", following, "no-proposal"),
            ("current-volume", following, "Some (7, 3, 82, 82, 90)"),
            ("current-volume", following, "Some (7, 3, 81, 86, 90)"),
            ("current-volume", following, "Some (7, 3, 82, 91, 90)"),
            ("current-volume", (7, 3, 73, 90), "Some (7, 3, 73, 77, 90)"),
            ("current-volume", (7, 3, 82, 91), "Some (7, 3, 82, 86, 91)"),
            ("current-volume", (8, 3, 82, 90), "Some (8, 3, 82, 86, 90)"),
            ("current-volume", (7, 4, 82, 90), "Some (7, 4, 82, 86, 90)"),
            ("(volume, lost)", following, "proposal"),
            ("(volume, new-used)", following, "proposal"),
            ("(missing-volume, storage)", following, "proposal"),
        ]
        setup = self.records() + RENEWAL + REPLACED + CHANGED + """
no-proposal : Optional (Int, Int, Int, Int, Int) is None
missing-volume is retain ((plan, lost), handed)
"""
        cases = [("volume-of renewed", Some((VOLUME, 82, 86, 1024)))]
        for i, (state, supply, proposal) in enumerate(attempts):
            setup += f"attempt{i} is extend ({state}, ({supply}, {proposal}))\n"
            setup += f"report{i} is report-of attempt{i}\n"
            cases.extend([
                (f"report{i} receipt", None),
                (f"report{i} remaining", supply),
                (f"volume-of (replacement attempt{i}, storage)", None),
            ])
        self.compare_scan(cases, setup)

    def test_partition(self):
        overrun = display(Some(((DISK, 1, (7, 3, 6144, 4096)), (56, 60, 74, 1024))))
        self.compare_scan([
            ("read-frame read2", frame(56, 0)), ("read-frame read3", frame(57, 1)),
            ("read-frame read4", frame(58, 2)),
            ("handed", Some(((DISK, 1, (7, 3, 6144, 4096)), (56, 59, 74, 1024)))),
            ("partition", Some((VOLUME, 59, 74, 1024))),
            (f"publish ((plan, storage), {overrun})", None),
            (f"publish ((larger, storage), {overrun})", Some((VOLUME, 60, 74, 1024))),
            ("publish ((larger, storage), handed)", Some((VOLUME, 59, 74, 1024))),
            ("finish (scan3, origin (plan, storage))", None),
            ("finish (scan4, origin (plan, changed))", None),
            ("publish ((plan, storage), finish (scan3, origin (plan, storage)))", None),
            ("publish ((plan, same), handed)", Some((VOLUME, 59, 74, 1024))),
            *((f"publish ((plan, {state}), handed)", None)
              for state in ("changed", "lost", "new-table", "switched", "read-only", "platform", "moved", "more-segments")),
            *((f"publish (({attempt}, storage), handed)", None)
              for attempt in ("shorter", "refused", "absent", "later")),
        ], self.records() + CHANGED + REPLACED + FEATURES + MOVED + ATTEMPTS + CLIPPED + """
larger is admit ((fund (storage, (supply, 5, 14, 1024)), storage), answer)
""")


if __name__ == "__main__":
    unittest.main()
