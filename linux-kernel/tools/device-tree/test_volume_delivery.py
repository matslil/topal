"""TK-DEC-858/860/861. Check the standalone Topal caller against independent results."""

import unittest
from zlib import crc32

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_descriptor_handoff import MODULES
from test_device_tree import Some, display
from test_dirent64 import PREAMBLE
from test_mounted_delivery import BINDING, BRIDGE, MOUNTED, provider_double
from test_range_files import provider


SOURCE = KERNEL / "tools/block/x86_64/q35-delivery.t"
BOARD = MOUNTED.parents[1] / "board"
DRIVERS = KERNEL / "kernel/drivers"
TRANSPORT = KERNEL / "kernel/transport"


def expected():
    # Keep disk, partition, copy and alias expectations outside the application.
    session = (7, 3, 12 * 1024**3 // 512, 512, 512)
    budget = (42, 256, 4096, 254, 513)
    region = (7, 3, 2048 * 512, 4096 * 512, 512, 512)
    installed = Some((session, budget, (9, 31, 32, 33)))
    layout = display(Some((session, budget)))
    denied = "(None, None)"

    def admitted(ticket):
        return display((installed, Some((region, (ticket, 2048, 1, 4096)))))

    grants = [
        "Some (7, 3, 4096)", "512", "Some 3", "None", display((7, 3, 10, 16)),
        layout, "None", layout, display((7, 3, 10, 16)),
        display(Some((region, 5, 10, 4096))), "None", "None",
        denied, denied, denied, admitted(5), admitted(9),
    ]
    sector = display(Some((7, 3, 7, region[2] + 2048, 512)))
    handoff = [
        sector, denied, admitted(7), denied, "Receiving", "Receiving", "CancelledRead",
        admitted(7), "Unavailable", denied, "true", "Unavailable", "(false, false)",
        "None", "Draining", "false", "Unavailable", denied,
    ]
    delivery = [
        sector, denied, "Draining", "true", "Idle", "false", denied,
        display(Some((4096, b"ab"))), "None", "None", "None", provider(5, 0),
        "None", "Some 2", provider(5, 2), "None", "None", provider(5, 0), provider(6, 0),
        "Some (true, true)", display(Some(crc32(b"ab"))),
    ]
    groups = (grants, handoff, delivery)
    return "(" + ", ".join("(" + ", ".join(group) + ")" for group in groups) + ")"


class VolumeDelivery(PublishedComparison):
    show_stages = True

    def test_handoff_and_delivery(self):
        modules = [
            BOARD / "q35-root.t", BOARD / "q35-storage.t", KERNEL / "kernel/checksums/crc32.t",
            DRIVERS / "block-read.t", DRIVERS / "block-tickets.t", DRIVERS / "gpt.t",
            provider_double(self), BRIDGE, MOUNTED, MOUNTED.with_name("volume-read.t"),
            TRANSPORT / "virtio-block.t", TRANSPORT / "virtio-config.t", TRANSPORT / "virtio-pci.t",
            *MODULES, BINDING,
        ]
        source = SOURCE.read_text(encoding="utf-8")
        self.assertTrue(source.startswith(PREAMBLE))
        self.compare_text(source.removeprefix(PREAMBLE), "", modules, expected(),
                          check_file=True, separate_libraries=True)


if __name__ == "__main__":
    unittest.main()
