"""TK-VIRTIO-PCI-001. Select the Q35 root among synthetic modern block functions."""

import json
import unittest

from published_directory import PublishedComparison
from test_block_read import BLOCK, BOARD, DRIVERS, MANIFEST, PROFILE, TRANSPORT, VIRTIO
from test_block_tickets import TICKETS
from test_device_tree import Some, display
from test_virtio_config import CONFIG
from test_virtio_message import field
from test_virtio_pci import CHAIN, HEADER, LAYOUT, PCI, SETUP, variant, walk


ROOT = """
observe is transport virtio-pci block-controller
select is board q35-root root-controller
setup is transport virtio-config pci-setup
choice is transport virtio-config pci-choice
confirm is transport virtio-config pci-confirm
fields is transport virtio-config pci-config-offsets
inspect is transport virtio-config pci-limits
stable is transport virtio-config stable-config
source is observe (layout, owner)
controller is select source
offer is (7, 3, 3, 4164, 5, false)
chosen is setup (controller, offer)
receipt is (7, 3, 68, 1, 11)
accepted is confirm (chosen, receipt)
capacity is empty append (0, 25165824) append (4, 0)
words is capacity append (12, 254) append (20, 512)
sample is (7, 3, 11, 42, 42, words)
limits is inspect (accepted, sample)
unnamed : List Int is Empty
unidentified is board q35-root root-disk ((7, 3, 0, 3, 0, unnamed), (7, 3, 25165824, 512, 1024))
pending is drivers block-read block-read (unidentified, (11, 0, 512, 512))
premature is transport virtio-block session-read ((Some (7, 3, 25165824, 512, 1024), 513), drivers block-read block-request pending)
frame is transport virtio-block command-frame
"""
SEED = """
seed is (8, 3, 0, 0, 6, 0)
seed-begin is begin seed
""" + walk("seed-read", HEADER + CHAIN, "seed-begin", "seed") + """
seed-layout is bind (seed-read, (seed, bars))
seed-source is observe (seed-layout, seed)
"""
LIMITS = Some(((7, 3, 68, 1), 42, (25165824, 512, 2**32 - 1, 254)))
SESSION = (7, 3, 25165824, 512, 1024)
QUEUE = """
report is transport virtio-pci block-queue-source
check is board q35-root root-queue
plan is transport virtio-config plan-pci-queue
budget is transport virtio-config pci-queue-budget
needed is transport virtio-config queue-needed
install is transport virtio-config queue-installed
enable is transport virtio-config pci-queue-enabled
start is transport virtio-config queue-ready
active is transport virtio-config active-session
path is report (layout, (owner, 1, 0, 1023, 256, 0))
selected is check (controller, path)
resources is (512, 1025, 9)
planned is plan ((limits, selected), resources)
identity is (7, 3, 42, 0, 256, 9)
table is (identity, 1, 4096, 16)
available is (identity, 2, 518, 2)
returned is (identity, 3, 2054, 4)
one is install (planned, (table, 31))
two is install (one, (available, 32))
queue is install (two, (returned, 33))
key is (7, 3, 42, 0, 256, 1)
enabled is enable (queue, (key, 11))
ready is start (enabled, (key, 15))
session is active ready
"""
INQUIRY = QUEUE + """
reserve is drivers block-tickets reserve-on-device
probe is board q35-root pci-root-probe
choose is board q35-root root-inquiry
proposal is (7, 3, 55, 74, 90)
assignment is reserve ((7, 3, 55, 90), Some proposal)
grant is (proposal, assignment receipt, 1024)
selected-root is probe ((source, controller, session), grant)
selection is choose selected-root
"""
REPLY = INQUIRY + field("name", b"topal-root" + bytes(10)) + """
open is transport virtio-block open-port
resources-of is transport virtio-config active-layout
identify is transport virtio-block selected-identity
submit is transport virtio-block port-posted
used is transport virtio-block port-used
copy is transport virtio-block port-reclaimed
observe-reply is transport virtio-block selected-identity-reply
resolve is board q35-root root-plan
scan is board q35-root root-discovery
port is open (resources-of ready, (0, 0))
order is identify (port, selection)
tag is (7, 3, 42, 1)
posted is submit (order, (tag, (0, 1, 0), (0, 512, 20)))
seen is used (posted, (tag, 1, Some (0, 0, 21)))
reclaimed is copy (seen, (tag, name append 0))
answer is observe-reply (reclaimed, selection)
bound is resolve (selected-root, answer)
"""


class VirtioPCIRoot(PublishedComparison):
    show_stages = True

    def compare_root(self, cases, extra="", *, tickets=False):
        calls, expected = zip(("unidentified", None), ("frame premature", None), *cases, strict=True)
        body = SETUP + LAYOUT + ROOT + extra + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [BOARD, BLOCK] + ([TICKETS] if tickets else []) + [VIRTIO, CONFIG, PCI]
        self.compare_text(body, PROFILE + DRIVERS + TRANSPORT, modules, display(expected), check_file=True)

    def test_source(self):
        devices = json.loads(MANIFEST.read_bytes())["devices"]
        for key, address in (("root_disk", "00:03.0"), ("cloud_init_seed", "00:06.0")):
            self.assertEqual(devices[key]["model"], "virtio-blk-pci-non-transitional")
            self.assertEqual(devices[key]["pci_address"], address)
        self.compare_root([
            ("source", Some((7, 3, 0, 0, 3, 0, 4096))),
            ("controller", Some((7, 3, 4096))),
            ("select (observe (layout, stale))", None),
            ("seed-source", Some((8, 3, 0, 0, 6, 0, 4096))),
            ("select seed-source", None),
            ("choice (setup (select seed-source, (8, 3, 3, 4164, 5, false)))", None),
            *((f"select (Some (7, 3, {address}, 4096))", None)
              for address in ("1, 0, 3, 0", "0, 1, 3, 0", "0, 0, 3, 1")),
        ], SEED)

    def test_offer(self):
        self.compare_root([
            ("choice chosen", Some((7, 3, 68, 1))),
            ("choice (setup (controller, (8, 3, 3, 4164, 5, false)))", None),
            ("choice (setup (controller, (7, 4, 3, 4164, 5, false)))", None),
            ("choice (setup (controller, (7, 3, 0, 4164, 5, false)))", None),
            ("fields chosen", None),
            ("fields (confirm (chosen, (7, 4, 68, 1, 11)))", None),
            ("fields (confirm (chosen, (7, 3, 68, 1, 3)))", None),
            ("fields (confirm (accepted, receipt))", None),
            ("fields accepted", Some([0, 4, 12, 20])),
        ])

    def test_length(self):
        self.compare_root([
            ("small", Some((7, 3, 8))),
            ("fields plain", Some([0, 4])),
            ("stable (inspect (plain, (7, 3, 11, 42, 42, capacity)))",
             Some(((7, 3, 0, 1), 42, (25165824, 512, 2**32 - 1, 1)))),
            ("fields truncated", None),
            ("stable (inspect (truncated, sample))", None),
            ("fields exact", Some([0, 4, 12, 20])),
            ("stable (inspect (exact, sample))", LIMITS),
        ], variant("short", {108: 8}) + variant("full", {108: 24}) + """
small is select (observe (short-layout, owner))
plain is confirm (setup (small, (7, 3, 3, 0, 1, false)), (7, 3, 0, 1, 11))
truncated is confirm (setup (small, offer), receipt)
exact is confirm (setup (select (observe (full-layout, owner)), offer), receipt)
""")

    def test_sample(self):
        self.compare_root([
            ("stable limits", LIMITS),
            ("stable (inspect (chosen, sample))", None),
            ("stable (inspect (accepted, (7, 4, 11, 42, 42, words)))", None),
            ("stable (inspect (accepted, (7, 3, 15, 42, 42, words)))", None),
            ("stable (inspect (accepted, (7, 3, 11, 42, 42, capacity)))", None),
            ("stable changed", None), ("retry changed", True), ("retry limits", False),
        ], """
retry is transport virtio-config config-changed?
changed is inspect (accepted, (7, 3, 11, 42, 43, words))
""")

    def test_assignment(self):
        self.compare_root([
            ("assignment remaining", (7, 3, 74, 90)),
            ("selection", Some((SESSION, 55))),
            ("choose (probe ((seed-source, controller, session), grant))", None),
            ("choose (probe ((observe (layout, stale), controller, session), grant))", None),
            ("choose (probe ((source, select seed-source, session), grant))", None),
            ("choose (probe ((source, Some (7, 3, 24), session), grant))", None),
            ("choose (probe ((source, controller, active enabled), grant))", None),
            ("choose (probe ((source, controller, other), other-grant))", None),
            ("choose (probe ((source, controller, session), (proposal, assignment receipt, 1023)))", None),
        ], SEED + INQUIRY + """
other is Some (7, 4, 25165824, 512, 1024)
other-request is (7, 4, 55, 74, 90)
other-grant is (other-request, Some other-request, 1024)
""", tickets=True)

    def test_identified(self):
        root = json.loads(MANIFEST.read_bytes())["devices"]["root_disk"]
        self.assertEqual((root["serial"], root["virtual_size_gib"]), ("topal-root", 12))
        disk = (7, 3, 0, 12 * 1024**3, 512, 1024)
        self.compare_root([
            ("selection", Some((SESSION, 55))),
            ("answer", Some((SESSION, (7, 3, 55, b"topal-root")))),
            ("scan bound", Some((disk, 1, 56, 74, 1024))),
            ("scan (resolve (selected-root, observe-reply (seen, selection)))", None),
            ("scan (resolve (selected-root, observe-reply (reclaimed, crossed)))", None),
            ("scan (resolve (selected-root, observe-reply (wrong, selection)))", None),
            ("scan (resolve (selected-root, observe-reply (failed, selection)))", None),
        ], REPLY + field("different", b"topal-seed" + bytes(10)) + """
crossed is Some ((7, 3, 25165824, 512, 1024), 56)
wrong is copy (seen, (tag, different append 0))
failed is copy (seen, (tag, name append 1))
""", tickets=True)

    def test_queue(self):
        root = json.loads(MANIFEST.read_bytes())["devices"]["root_disk"]
        self.assertEqual((root["queues"], root["queue_size"]), (1, 256))
        self.compare_root([
            ("path", Some(((7, 3, 0, 0, 3, 0, 4096), ((1, 0, 256, 0), (132, 4, 12288, 4096, 4092, 2))))),
            ("selected", Some((7, 3, 0, 256, 0))),
            ("budget queue", Some((256, 254, 512, 1024))),
            ("active enabled", None),
            ("session", Some(SESSION)),
            ("active (start (enabled, (key, 11)))", None),
            ("active (start (enabled, ((7, 3, 43, 0, 256, 1), 15)))", None),
            ("active (start (enable (queue, (key, 15)), (key, 15)))", None),
        ], QUEUE)

    def test_population(self):
        key = (7, 3, 42, 0, 256, 9)
        self.compare_root([
            ("needed planned", Some((key, 1, 4096, 16))),
            ("needed one", Some((key, 2, 518, 2))),
            ("needed two", Some((key, 3, 2054, 4))),
            ("needed queue", None),
            ("labels queue", [9, 31, 32, 33]),
            *((f"labels {state}", []) for state in ("planned", "one", "two", "extra", "reused", "skipped")),
            ("session", Some(SESSION)),
            *((f"active (start (enable ({state}, (key, 11)), (key, 15)))", None)
              for state in ("planned", "one", "two", "extra", "reused", "skipped")),
            ("budget (plan ((limits, selected), (512, 1025, 0)))", None),
        ], QUEUE + """
labels is transport virtio-config queue-installation
extra is install (queue, (returned, 34))
reused is install (two, (returned, 31))
skipped is install (install (planned, (available, 32)), (table, 31))
""")

    def test_receipts(self):
        cases = []
        key = (7, 3, 42, 0, 256, 9)
        for i in range(len(key)):
            crossed = list(key)
            crossed[i] += 1
            cases.append((f"budget (install (two, (({display(tuple(crossed))}, 3, 2054, 4), 33)))", None))
        self.compare_root(cases + [
            ("budget (install (planned, (table, 0)))", None),
            ("budget (install (one, (available, 31)))", None),
            ("budget (install (one, (table, 32)))", None),
            ("budget (install (two, (returned, 32)))", None),
            ("budget (install (two, ((identity, 3, 2053, 4), 33)))", None),
            ("budget (install (two, ((identity, 3, 2054, 2), 33)))", None),
            ("budget (install (two, ((identity, 2, 2054, 4), 33)))", None),
            ("budget (install (rejected, (returned, 33)))", None),
            ("budget queue", Some((256, 254, 512, 1024))),
        ], QUEUE + "rejected is install (two, (returned, 31))\n")

    def test_queue_source(self):
        self.compare_root([
            ("check (controller, report (seed-layout, (seed, 1, 0, 0, 256, 0)))", None),
            ("check (select seed-source, path)", None),
            ("check (controller, report (short-layout, (owner, 1, 0, 0, 256, 0)))", None),
            ("check (Some (7, 4, 4096), path)", None),
            ("check (Some (8, 3, 4096), path)", None),
            ("report (layout, (stale, 1, 0, 0, 256, 0))", None),
            ("report (layout, (owner, 1, 0, 1024, 256, 0))", None),
            ("report (layout, (owner, 1, 1, 0, 256, 0))", None),
        ], SEED + variant("short", {108: 24}) + QUEUE)

    def test_queue_limits(self):
        self.compare_root([
            *((f"check (controller, report (layout, (owner, {facts})))", None)
              for facts in ("0, 0, 0, 256, 0", "2, 0, 0, 256, 0", "1, 0, 0, 128, 0",
                            "1, 0, 0, 512, 0", "1, 0, 0, 256, 1")),
            ("budget (plan ((limits, missing), resources))", None),
            ("budget (plan ((limits, Some (7, 4, 0, 256, 0)), resources))", None),
            ("budget (plan ((changed, selected), resources))", None),
            ("budget (plan ((limits, selected), (512, 512, 9)))", None),
            ("budget (plan ((limits, selected), (512, 513, 9)))", Some((256, 254, 512, 512))),
        ], QUEUE + """
missing is check (controller, report (layout, (owner, 1, 0, 1024, 256, 0)))
changed is inspect (accepted, (7, 3, 11, 42, 43, words))
""")


if __name__ == "__main__":
    unittest.main()
