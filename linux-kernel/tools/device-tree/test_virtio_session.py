"""TK-DEC-525. Use a configured session for identity and block messages."""

import json
import unittest

from published_directory import PublishedComparison
from test_block_read import (
    BLOCK, BOARD, DRIVERS, MANIFEST, PROFILE, SECTORS, SELECTED, TRANSPORT, VIRTIO,
)
from test_device_tree import Some, display
from test_virtio_config import CONFIG
from test_virtio_message import expected, field


SETUP = field("name", b"topal-root".ljust(20, b"\0")) + """
select is transport virtio-config block-choice
confirm is transport virtio-config confirm-features
inspect is transport virtio-config block-limits
plan is transport virtio-config plan-queue
enable is transport virtio-config queue-enabled
start is transport virtio-config queue-ready
active is transport virtio-config active-session
pieces is transport virtio-config payload-shape
identify is transport virtio-block session-identity
answer is transport virtio-block returned-identity
serial is transport virtio-block identity-observation
bind is board q35-root session-binding
disk is board q35-root bound-disk
choose is board q35-root bound-root
read is drivers block-read block-read
ask is drivers block-read block-request
submit is transport virtio-block session-read
frame is transport virtio-block command-frame
received is transport virtio-block returned-read
finish is drivers block-read block-complete
result is drivers block-read block-result
empty : List (Int, Int) is Empty
capacity is empty append (0, 25165824) append (4, 0)
"""
READY_SESSION = """
limits is inspect ((accepted, 24), (7, 3, 11, 42, 42, values))
queue is plan (limits, (7, 3, 0, 256, 0, mapping, room))
key is (7, 3, 42, 0, 256, 1)
enabled is enable (queue, (key, 11))
ready is start (enabled, (key, 15))
session is active ready
candidate is (7, 3, 55, 0, 3, 0)
"""
ACTIVATE = READY_SESSION + """
command is identify (session, (55, 21))
token is Some (7, 3, 55, 0, 0)
observation is serial (answer ((command, token), (21, name append 0)))
binding is bind ((candidate, session), observation)
whole is disk binding
"""
SECTOR_DISK = """
offered is select ((7, 3, 2, 3), (4164, 5, false))
accepted is confirm (offered, (7, 3, 68, 1, 11))
values is capacity append (12, 254) append (20, 512)
mapping is 512
room is 1025
""" + ACTIVATE


class VirtioSession(PublishedComparison):
    show_stages = True

    def compare_session(self, setup, cases):
        calls, answers = zip(*cases, strict=True)
        body = SETUP + setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        libraries = PROFILE + DRIVERS + TRANSPORT
        modules = [BOARD, BLOCK, VIRTIO, CONFIG]
        self.compare_text(body, libraries, modules, "(" + ", ".join(answers) + ")", check_file=True)

    def test_root_read(self):
        # Compare static board facts only. Feature words, revision,
        # mapping, limits, table and device replies are invented.
        root = json.loads(MANIFEST.read_bytes())["devices"]["root_disk"]
        self.assertEqual(root["model"], "virtio-blk-pci-non-transitional")
        self.assertEqual((root["queues"], root["queue_size"]), (1, 256))
        self.assertEqual((root["serial"], root["virtual_size_gib"]), ("topal-root", 12))
        self.compare_session(SECTOR_DISK + SECTORS + """
source is (7, 3, 0, 12884901888, 512, 1024)
volume is choose (binding, Some (source, 1, (7, 3, 4096, 4096)))
pending is read (volume, (11, 1022, 5, 5))
issued is submit ((session, room), ask pending)
observed is Some (7, 3, 11, 4097, 2)
data is (left concat right) append 0
complete is finish (pending, received ((issued, observed), (1025, data)))
""", [
            ("session", display(Some((7, 3, 25165824, 512, 1024)))),
            ("whole", display(Some((7, 3, 0, 12 * 1024**3, 512, 1024)))),
            ("volume", display(Some((7, 3, 4096 * 512, 4096 * 512, 512, 1024)))),
            ("frame issued", expected(4097, 2)),
            ("pieces (ready, 1024)", "Some (1, 512, 512)"),
            ("result (complete, (7, 3, 11))", SELECTED),
            ("result (complete, (7, 4, 11))", "NoReadResult"),
        ])

    def test_lost_readiness(self):
        self.compare_session(SECTOR_DISK + """
changed is start (enabled, ((7, 3, 43, 0, 256, 1), 15))
missing is active changed
pending is read (whole, (11, 0, 512, 512))
stale is bind ((candidate, missing), observation)
""", [
            ("session", display(Some((7, 3, 25165824, 512, 1024)))),
            ("frame (submit ((session, room), ask pending))", expected(0)),
            ("frame (identify (missing, (55, 21)))", "None"),
            ("frame (submit ((missing, room), ask pending))", "None"),
            ("pieces (changed, 512)", "None"),
            ("disk stale", "None"),
        ])

    def test_large_block(self):
        self.compare_session("""
offered is select ((7, 3, 2, 3), (70, 3, true))
accepted is confirm (offered, (7, 3, 70, 3, 11))
values is capacity append (8, 1024) append (12, 4) append (20, 4096)
mapping is 4096
room is 8193
""" + ACTIVATE + """
pending is read (whole, (11, 1024, 1024, 1024))
issued is submit ((session, room), ask pending)
too-long is Some (7, 3, 11, 0, 8192)
""", [
            ("session", display(Some((7, 3, 25165824, 4096, 4096)))),
            ("frame issued", expected(0, 8)),
            ("pieces (ready, 4096)", "Some (3, 1024, 1024)"),
            ("frame (submit ((session, room), too-long))", "None"),
            ("pieces (ready, 8192)", "None"),
        ])


if __name__ == "__main__":
    unittest.main()
