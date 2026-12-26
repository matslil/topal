"""TK-VIRTIO-PCI-001. Select the Q35 root among synthetic modern block functions."""

import json
import unittest

from published_directory import PublishedComparison
from test_block_read import BLOCK, BOARD, DRIVERS, MANIFEST, PROFILE, TRANSPORT, VIRTIO
from test_device_tree import Some, display
from test_virtio_config import CONFIG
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
budget is transport virtio-config queue-budget
enable is transport virtio-config queue-enabled
start is transport virtio-config queue-ready
active is transport virtio-config active-session
path is report (layout, (owner, 1, 0, 1023, 256, 0))
selected is check (controller, path)
resources is (512, 1025)
queue is plan ((limits, selected), resources)
key is (7, 3, 42, 0, 256, 1)
enabled is enable (queue, (key, 11))
ready is start (enabled, (key, 15))
session is active ready
"""


class VirtioPCIRoot(PublishedComparison):
    show_stages = True

    def compare_root(self, cases, extra=""):
        calls, expected = zip(("unidentified", None), ("frame premature", None), *cases, strict=True)
        body = SETUP + LAYOUT + ROOT + extra + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, PROFILE + DRIVERS + TRANSPORT, [BOARD, BLOCK, VIRTIO, CONFIG, PCI],
                          display(expected), check_file=True)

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

    def test_queue(self):
        root = json.loads(MANIFEST.read_bytes())["devices"]["root_disk"]
        self.assertEqual((root["queues"], root["queue_size"]), (1, 256))
        self.compare_root([
            ("path", Some(((7, 3, 0, 0, 3, 0, 4096), (1, 0, 256, 0)))),
            ("selected", Some((7, 3, 0, 256, 0))),
            ("budget queue", Some((256, 254, 512, 1024))),
            ("active enabled", None),
            ("session", Some(SESSION)),
            ("active (start (enabled, (key, 11)))", None),
            ("active (start (enabled, ((7, 3, 43, 0, 256, 1), 15)))", None),
            ("active (start (enable (queue, (key, 15)), (key, 15)))", None),
        ], QUEUE)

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
            ("budget (plan ((limits, selected), (512, 512)))", None),
            ("budget (plan ((limits, selected), (512, 513)))", Some((256, 254, 512, 512))),
        ], QUEUE + """
missing is check (controller, report (layout, (owner, 1, 0, 1024, 256, 0)))
changed is inspect (accepted, (7, 3, 11, 42, 43, words))
""")


if __name__ == "__main__":
    unittest.main()
