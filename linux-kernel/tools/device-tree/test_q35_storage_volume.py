"""TK-DEC-758/759/768/773/778. One synthetic Q35 queue through GPT and ext4 inode 2."""

from struct import pack
import unittest
from zlib import crc32

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_block_tickets import TICKETS
from test_crc32 import CHECKSUMS, CRC32
from test_crc32c import CRC
from test_device_tree import Some, display
from test_ext4 import DIRECTORY, EXT4, EXTENTS, FILESYSTEMS, header_bytes
from test_ext4_allocation import BITS, BITMAP_CRC
from test_ext4_blocks import SMALL
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, descriptor, inode
from test_ext4_integrity import sealed
from test_ext4_root_prepare import CLEAN
from test_gpt import GPT, PAD, GptComparison, header, mbr
from test_gpt_read import table
from test_q35_storage import DISK, IDENTITY_RETURN, NOTIFIED_POST, READY, STORAGE
from test_q35_storage_scan import BEGIN, CHANGED, VOLUME, frame
from test_virtio_config import CONFIG
from test_virtio_message import expected as frame_bytes
from test_virtio_pci import LAYOUT, PCI, SETUP
from test_virtio_port import available, binding, descriptor as ring_descriptor, stores


MODULES = [BOARD, STORAGE, CRC32, BLOCK, TICKETS, GPT, VIRTIO, CONFIG, PCI]
RESERVE = """
fund is board q35-storage reserve-startup
assigned is fund (storage, ((7, 3, 55, 100), 128, 4, 1024))
following is drivers block-tickets reserve-on-device (remaining assigned, Some (7, 3, 94, 100, 100))
"""
IDENTITY_FIELDS = NOTIFIED_POST + f"""
id-index : List Int is {display(pack("<H", 1))}
id-cell : List Int is {display(pack("<II", 0, 21))}
seen is transport virtio-block port-used-fields (posted, ((tag, 2, id-index), Some (4, id-cell)))
""" + IDENTITY_RETURN
# All 39 synthetic submissions fit below the first slot wrap. The
# fixture supplies the ring bytes independently of the driver's plan.
PAGES = """
submit is transport virtio-block reader-ring-transfer
writes is transport virtio-block reader-publication
sector-reply is fn (
  ordinal : Int, bytes : List Int
) -> (((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int)), (((Int, Int, Int, Int), Int, List Int), Optional (Int, List Int)), ((Int, Int, Int, Int), List Int))
  key is (7, 3, 42, ordinal)
  slot is ordinal - 1
  posted is (key, (slot, ordinal, 0), (0, 512, 512))
  blank : List Int is Empty
  index is blank append ordinal append 0
  cell is blank append 0 append 0 append 0 append 0 append 1 append 2 append 0 append 0
  seen is ((key, 2, index), Some (4 + (slot * 8), cell))
  (posted, seen, (key, bytes append 0))

take-page : Function is { attempt, collected } (drivers gpt discovery-return (attempt, transport virtio-block handoff-report collected), transport virtio-block handoff-port collected)
perform : Function is { open, request, replies } transport virtio-block reader-handoff (transport virtio-block reader-ring-transfer (transport virtio-block selected-reader (open, request), replies), request)
table-of : Function is { (attempt, open) } attempt
port-of : Function is { (attempt, open) } open
request-on : Function is { attempt, owner, present } drivers gpt selected-discovery-request (attempt, board q35-storage current-table (owner, present))
none : List (Int, List Int) is Empty
prefix is none append (2, protective) append (3, primary) append (4, initial-page)
after-first is prefix fold (scan1, port1) { (attempt, open), (i, data) } take-page (attempt, perform (open, request-on (attempt, plan, storage), sector-reply (i, data)))
middle is collect (5 iterate ({ i } i + 1) take-while ({ i } i < 35))
before-last is middle fold after-first { (attempt, open), i } take-page (attempt, perform (open, request-on (attempt, plan, storage), sector-reply (i, z9)))
last-key is request-on (table-of before-last, plan, storage)
read35 is reader (port-of before-last, last-key)
collect-read is transport virtio-block reader-handoff
needs-read is transport virtio-block reader-buffers
provide is transport virtio-block buffer-supply
build is transport virtio-block reader-begin
operation is transport virtio-block reader-work
accept-step is transport virtio-block reader-confirm
check is transport virtio-block reader-notice
respond is transport virtio-block reader-resolve
event is transport virtio-block reader-event
fields is transport virtio-block reader-used-fields
reclaim is transport virtio-block reader-reclaimed
read-phase is transport virtio-block reader-phase
extended is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 28))
"""


def published_read(i, payload, *, length=512, suppress=False):
    """Supply fixed successful operations and independently packed ring fields."""
    header_label = 32 + 2 * i
    actions = "extended" if length == 1024 else "steps"
    setup = f"""
token{i} is (7, 3, 42, {i})
receipt{i} is (needs-read (read{i}, 9), {header_label}, {header_label + 1})
buffers{i} is provide (installation, receipt{i})
building{i} is build (read{i}, buffers{i})
visible{i} is {actions} fold building{i} {{ state, n }} accept-step (state, (installation, operation (state, installation), true))
flags{i} is check (visible{i}, installation)
"""
    if suppress:
        setup += f"""
posted{i} is respond (visible{i}, (installation, flags{i}, no-value append 1 append 0, true))
"""
    else:
        setup += f"""
sending{i} is respond (visible{i}, (installation, flags{i}, no-value append 0 append 0, true))
notice{i} is check (sending{i}, installation)
wanted{i} is request notice{i}
report{i} is Some (token{i}, 9, (7, 3, 0, 0, 3, 0, 4096), (132, 4, 12288, 4096, 4092, 2), 0)
match{i} is confirmed (board-state, (wanted{i}, report{i}))
posted{i} is respond (sending{i}, (installation, notice{i}, no-value, match{i}))
"""
    return setup + f"""
index{i} : List Int is {display(pack("<H", i))}
cell{i} : List Int is {display(pack("<II", 0, length + 1))}
used{i} is fields ((token{i}, 2, index{i}), Some ({4 + 8 * (i - 1)}, cell{i}))
seen{i} is event (posted{i}, used{i})
completed{i} is event (seen{i}, reclaim (token{i}, {payload} append 0))
"""


FINISH = published_read(35, "last-page") + """
last-return is collect-read (completed35, last-key)
finished is take-page (table-of before-last, last-return)
handed is finish (table-of finished, origin (plan, storage))
partition is publish ((plan, storage), handed)
"""
ROOT = """
prepare is filesystems ext4 prepare-selected-root
ask-root is filesystems ext4 selected-root-request
receive-root is filesystems ext4 root-preparation-return
release-groups is filesystems ext4 selected-root-groups
root-view is filesystems ext4 grouped-root-view
phase-root is filesystems ext4 root-preparation-phase
port-state is transport virtio-block port-phase
note is transport virtio-block handoff-report
channel is transport virtio-block handoff-port
state35 is prepare partition
port35 is port-of finished
"""


class Q35StorageVolume(GptComparison):
    def records(self):
        data = table(128, (1, 21, 6144, 10239), (2, 22, 256, 6143), (128, 23, 10240, 10240))
        primary = header(count=128, checksum=crc32(data))
        return (PAD + SETUP + LAYOUT + READY + RESERVE + IDENTITY_FIELDS + BEGIN + CHANGED
                + self.bind("protective", mbr()) + self.bind("primary", primary)
                + self.bind("initial-page", data[:512]) + self.bind("last-page", data[-512:])
                + PAGES + FINISH)

    def test_table(self):
        cases = [
            ("checksums crc32 crc32 (0, z0)", Some(crc32(bytes(1)))),
            ("choice", Some((7, 3, 68, 1))), ("frame stale-read", None),
            ("remaining assigned", (7, 3, 94, 100)),
            ("following remaining", (7, 3, 100, 100)),
            ("transport virtio-block port-publication (order, tag)", Some((3, available(0)))),
            ("table-request plan", (Some((DISK, 1, 56, 94, 1024)), 128)),
            ("ask-table (table-of after-first)", Some((DISK, (59, 1536, 512, 1024)))),
            ("request-on (table-of after-first, plan, changed)", None),
            ("request-on (table-of before-last, plan, lost)", None),
            ("read-frame (reader (port-of before-last, request-on (table-of before-last, plan, lost)))", None),
            ("finish (table-of before-last, origin (plan, storage))", None),
            ("read-frame read35", frame(89, 33)),
            ("writes (read35, token35)", Some((3, available(34)))),
            ("success", True), ("match35", True),
            ("confirmed (board-state, (wanted35, receipt))", False),
            ("handed", Some(((DISK, 1, (7, 3, 6144, 4096)), (56, 90, 94, 1024)))),
            ("partition", Some((VOLUME, 90, 94, 1024))),
            ("ask-table (table-of damaged)", None),
            ("finish (table-of damaged, origin (plan, storage))", None),
            ("publish ((plan, storage), rejected)", None),
        ]
        calls, expected = zip(*cases, strict=True)
        # A second immutable case with an empty last page. The root
        # entry is unchanged, but slot 128 no longer matches the CRC.
        bad = """
zero-return is collect-read (event (seen35, reclaim (token35, z9 append 0)), last-key)
damaged is take-page (table-of before-last, zero-return)
rejected is finish (table-of damaged, origin (plan, storage))
"""
        body = self.records() + bad + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, PROFILE + CHECKSUMS + DRIVERS + TRANSPORT, MODULES,
                          display(expected), check_file=True)

    def test_root(self):
        # A single group fits exactly in the reserved four tickets. Inode
        # two occupies the second half of the first inode table sector.
        primary = header_bytes(sealed(SMALL | CLEAN))
        row = descriptor(bitmap=3, allocation=4, bitmap_crc=BITMAP_CRC, width=32)
        item = inode(mapping=leaf((0, 1, 25)), size=1024, sectors=2)
        setup = (self.records() + self.bind("superblock", primary)
                 + self.bind("row-block", row.ljust(512, b"\0"))
                 + self.bind("bitmap-block", BITS.ljust(512, b"\0"))
                 + self.bind("inode-block", bytes(256) + item) + ROOT)
        payloads = ("superblock", "row-block", "bitmap-block", "inode-block")
        for i, payload in enumerate(payloads, 36):
            setup += f"""
query{i} is ask-root (state{i-1}, publish ((plan, storage), handed))
read{i} is reader (port{i-1}, query{i})
"""
            setup += published_read(i, payload, length=1024 if i == 36 else 512, suppress=i in (37, 38))
            setup += f"""
return{i} is collect-read (completed{i}, query{i})
state{i} is receive-root (state{i-1}, note return{i})
port{i} is channel return{i}
"""
        # Correct inode and index, but the entry comes from slot 37.
        setup += """
stale-used is fields ((token39, 2, index39), Some (300, cell39))
stale-inode is event (event (posted39, stale-used), reclaim (token39, inode-block append 0))
bad-return is collect-read (stale-inode, query39)
bad-state is receive-root (state38, note bad-return)
stale-report is confirmed (board-state, (wanted39, report36))
rejected39 is respond (sending39, (installation, notice39, no-value, stale-report))
denied-return is collect-read (rejected39, query39)
denied-state is receive-root (state38, note denied-return)
message-stores is transport virtio-block reader-stores
bind-part is transport virtio-block reader-binding
offer-head is transport virtio-block reader-available-stores
initial-buffers is buffers36
inode-buffers is buffers39
changed-buffers is provide (board q35-storage storage-installation (assigned, changed), receipt39)
"""
        root = (*VOLUME[:4], 2, GENERATION, 1024, 0o755, 2)
        cases = [
            ("checksums crc32 crc32 (0, z0)", display(Some(crc32(bytes(1))))),
            ("checksums crc32c crc32c (0, z0)", "Some 0"),
            ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), z0)", "InvalidBlock"),
            ("filesystems ext4-extents initialized ((2, 8, 0), z0)", "None"),
            ("choice", display(Some((7, 3, 68, 1)))), ("frame stale-read", "None"),
            ("following remaining", display((7, 3, 100, 100))),
            ("query36", display(Some((VOLUME, (90, 1024, 1024, 1024))))),
            ("read-phase visible36", "Published"), ("read-phase sending36", "Notifying"),
            ("match36", "true"), ("read-phase posted36", "Posted"),
            ("read-phase posted37", "Posted"), ("read-phase posted38", "Posted"),
            ("match39", "true"), ("stale-report", "false"),
            ("phase-root denied-state", "PreparationFailed"),
            ("root-view (release-groups (denied-state, partition))", "None"),
            ("transport virtio-block port-drain (channel denied-return)",
             display(Some(((7, 3, 42, 39), (7, 3, 93, 6160, 1))))),
            ("message-stores (read36, initial-buffers)", stores(6146, 2, 104, 105)),
            ("bind-part (read36, (initial-buffers, 0))", binding(0, 104, 0, 16, 1, 1)),
            ("bind-part (read36, (initial-buffers, 1))", binding(1, 105, 0, 512, 3, 2)),
            ("bind-part (read36, (initial-buffers, 2))", binding(2, 105, 512, 512, 3, 3)),
            ("bind-part (read36, (initial-buffers, 3))", binding(3, 105, 1024, 1, 2, 0)),
            ("offer-head (read36, initial-buffers)", display([(32, 74, 2, 0), (32, 2, 2, 36)])),
            ("writes (read36, token36)", display(Some((4, available(35))))),
            ("transport virtio-block reader-descriptor (read36, (token36, 2))",
             ring_descriptor("Reply", 2, 512, 512, 3, 3)),
            ("transport virtio-block reader-descriptor (read36, (token36, 3))",
             ring_descriptor("Reply", 3, 1024, 1, 2, 0)),
            ("read-frame read36", frame_bytes(6146, 2, ticket=90)),
            ("read-frame read37", frame_bytes(6148, ticket=91)),
            ("read-frame read38", frame_bytes(6152, ticket=92)),
            ("read-frame read39", frame_bytes(6160, ticket=93)),
            ("message-stores (read39, inode-buffers)", stores(6160, 1, 110, 111)),
            ("bind-part (read39, (inode-buffers, 2))", binding(2, 111, 512, 1, 2, 0)),
            ("offer-head (read39, inode-buffers)", display([(32, 80, 2, 0), (32, 2, 2, 39)])),
            ("bind-part (read39, (initial-buffers, 1))", "NoStores"),
            ("message-stores (read39, changed-buffers)", "Empty"),
            ("bind-part (read39, (changed-buffers, 1))", "NoStores"),
            ("offer-head (read39, changed-buffers)", "Empty"),
            ("writes (read39, (7, 3, 42, 39))", display(Some((3, available(38))))),
            ("ask-root (state36, publish ((plan, lost), handed))", "None"),
            ("ask-root (state38, publish ((plan, changed), handed))", "None"),
            ("phase-root state39", "DirectoryPrepared"), ("ask-root (state39, partition)", "None"),
            ("port-state port39", "Idle"),
            ("port-state (channel bad-return)", "Broken"),
            ("phase-root bad-state", "PreparationFailed"),
            ("root-view (release-groups (bad-state, partition))", "None"),
            ("transport virtio-block port-drain (channel bad-return)",
             display(Some(((7, 3, 42, 39), (7, 3, 93, 6160, 1))))),
            ("root-view (release-groups (state39, partition))", display(Some(root))),
            ("root-view (release-groups (state39, publish ((plan, lost), handed)))", "None"),
            (f"root-view (release-groups (state39, Some ({display(VOLUME)}, 90, 95, 1024)))", "None"),
        ]
        calls, expected = zip(*cases, strict=True)
        body = setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        libraries = PROFILE + CHECKSUMS + DRIVERS + FILESYSTEMS + TRANSPORT
        modules = [BOARD, STORAGE, CRC32, CRC, BLOCK, TICKETS, GPT,
                   EXT4, DIRECTORY, EXTENTS, VIRTIO, CONFIG, PCI]
        self.compare_text(body, libraries, modules, "(" + ", ".join(expected) + ")",
                          check_file=True)


if __name__ == "__main__":
    unittest.main()
