"""TK-DEC-858. Select and retire a pending read using fixed board observations."""

import unittest

from published_directory import PublishedComparison
from test_descriptor_handoff import MODULES
from test_device_tree import Some, display
from test_dirent64 import PREAMBLE
from test_mounted_delivery import (
    BINDING, BRIDGE, CALLER, KERNEL, LIBRARIES, MOUNTED, checked_double, provider_double,
)


BOARD = MOUNTED.parents[1] / "board/q35-storage.t"
BLOCK = KERNEL / "kernel/drivers/block-read.t"
TRANSPORT = KERNEL / "kernel/transport/virtio-block.t"
VOLUME = MOUNTED.with_name("volume-read.t")
IMPORTS = ("use library board (version is v0.1)\n"
           "use library drivers (version is v0.1)\n"
           "use library transport (version is v0.1)\n" + LIBRARIES)

# Only the installation and the presence of the fixed assignment
# come from the board double. The transport owns its reader and port.
OBSERVATIONS = PREAMBLE + """
pub StorageVolume is Union
  Assigned : ((Int, Int, Int, Int, Int, Int), Int, Int, Int)

pub RootStorage is Enum (Present, Missing)

pub sample is fn (region : (Int, Int, Int, Int, Int, Int)) -> StorageVolume
  Assigned (region, 1, 8, 4096)

pub observe is fn (live : Boolean) -> RootStorage
  live
    true then Present
    false then Missing

selection is fn (volume : StorageVolume) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  volume
    Assigned fields then Some fields

pub current-volume is fn (volume : StorageVolume, storage : RootStorage) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  storage
    Present then selection volume
    Missing then absent

pub volume-access is fn (
  (volume : StorageVolume, storage : RootStorage),
  request : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  none : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  installed is Some ((7, 3, 25165824, 512, 512), (42, 256, 4096, 254, 513), (9, 31, 32, 33))
  current-volume (volume, storage)
    None then (absent, none)
    Some fields then admission (request, (installed, absent))

admission is fn (
  request : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
  (installed : (Installation : Type), absent : Installation)
) -> (Installation, Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
  request
    None then (absent, request)
    Some fields then (installed, request)
"""

TRANSFER = """
inspect-access is startup volume-read access
review-reader is startup volume-read recheck
consume is startup volume-read complete
part is filesystems ext4 stage ((view, 0, head select-index (0 .. 1)), true)
initial-call is (issuing, pending-read, part)
pending-call is filesystems ext4-vfs drive-delivery (initial-call, mount)
volume is board q35-storage sample region
present is board q35-storage observe true
gone is board q35-storage observe false
now is (volume, present, 3)
lost is (volume, gone, 3)
access is inspect-access (pending-call, now)
unrelated is inspect-access (pending-call, (volume, present, 4))
installation : Function is { (hardware, selection) } hardware
read-range : Function is { (hardware, selection) } selection
block is drivers block-read selected-read (read-range access)
port is transport virtio-block open-installed-port (installation access, (0, 0))
reader is transport virtio-block installed-reader (port, access)
check is (pending-call, volume, gone, 3)
other-reader is review-reader ((reader, unrelated), check)
cancelled is review-reader ((reader, access), check)
label is (7, 3, 7)
outcome is transport virtio-block reader-result
take is transport virtio-block installed-handoff
pending-result is take (reader, access)
withheld is consume ((pending-call, pending-result), now)
lost-answer is consume ((pending-call, pending-result), lost)
terminal is take (transport virtio-block reader-cancel (reader, label), access)
wrong-mount is consume ((pending-call, terminal), (volume, present, 4))
accepted is consume ((pending-call, terminal), now)
call-of : Function is { (call, handoff) } call
held-of : Function is { (call, handoff) } handoff
held-state : Function is { (source, state, root) } state
after-failure is vfs immutable-file ranges-progress (held-state (call-of accepted))
channel is transport virtio-block handoff-port
phase is transport virtio-block port-phase
released is transport virtio-block handoff-terminal?
replayed is consume ((pending-call, held-of accepted), now)
"""


class VolumeDelivery(PublishedComparison):
    show_stages = True

    def test_handoff(self):
        board = checked_double(self, BOARD, OBSERVATIONS, ("current-volume", "volume-access"))
        modules = [board, BLOCK, provider_double(self), BRIDGE, MOUNTED, VOLUME, TRANSPORT,
                   *MODULES, BINDING]
        installation = ((7, 3, 25165824, 512, 512), (42, 256, 4096, 254, 513), (9, 31, 32, 33))
        request = ((7, 3, 1048576, 2097152, 512, 512), (7, 2048, 1, 1))
        pair = display((Some(installation), Some(request)))
        cases = [
            ("drivers block-read block-request block", "Some (7, 3, 7, 1050624, 512)"),
            ("inspect-access (initial-call, now)", "(None, None)"),
            ("access", pair),
            ("unrelated", "(None, None)"),
            ("outcome (reader, label)", "Receiving"),
            ("outcome (other-reader, label)", "Receiving"),
            ("outcome (cancelled, label)", "CancelledRead"),
            ("inspect-access (call-of withheld, now)", pair),
            ("phase (channel (held-of withheld))", "Unavailable"),
            ("inspect-access (call-of lost-answer, now)", "(None, None)"),
            ("released terminal", "true"),
            ("phase (channel (held-of wrong-mount))", "Unavailable"),
            ("(after-failure waiting, after-failure ready)", "(false, false)"),
            ("read-value (mounted-finish (checked, call-of accepted))", "None"),
            ("phase (channel (held-of accepted))", "Draining"),
            ("released (held-of accepted)", "false"),
            ("phase (channel (held-of replayed))", "Unavailable"),
        ]
        calls, expected = zip(*cases, strict=True)
        body = CALLER + TRANSFER + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, IMPORTS, modules, "(" + ", ".join(expected) + ")",
                          check_file=True, separate_libraries=True)


if __name__ == "__main__":
    unittest.main()
