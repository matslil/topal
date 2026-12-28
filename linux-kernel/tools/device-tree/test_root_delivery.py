"""TK-DEC-852. A missing root cannot authorize a descriptor transfer."""

import unittest

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_crc32c import CHECKSUMS, CRC
from test_descriptor_handoff import MODULES
from test_mounted_delivery import LIBRARIES, MOUNTED
from test_range_files import provider
from test_range_read import BINDING, OPENED, START


FILESYSTEMS = KERNEL / "kernel/filesystems"
SOURCES = [
    CRC, FILESYSTEMS / "ext4.t", FILESYSTEMS / "ext4-directory.t",
    FILESYSTEMS / "ext4-extents.t", FILESYSTEMS / "ext4-tree.t", FILESYSTEMS / "ext4-vfs.t",
    MOUNTED, *MODULES, BINDING,
]

# No board, volume, file grant, path, disk image or storage response.
# Use an independent VFS selection to check the absence of confirmation.
ABSENT = OPENED + START + """
zero : List Int is Entry (0, Empty)
no-ranges : List (Int, Int) is Empty
short-index is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, no-ranges))
no-volume : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
no-open : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
no-grant : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
mount is (3, no-volume)
pending-read is vfs immutable-file ranges-await first
issuing is filesystems ext4-vfs delivery-source (pending-read, mount)
preparation is filesystems ext4 prepare-selected-root no-volume
session is filesystems ext4 root-session ((preparation, no-volume), 3)
issue is filesystems ext4 root-session-open ((session, no-volume, 0, 0), (no-open, no-grant))
file is filesystems ext4 root-issue-file ((issue, 3, no-volume), no-grant)
opening-read is filesystems ext4-vfs delivery-start ((file, issuing, pending-read), mount)
reader is filesystems ext4 root-file-read opening-read
staged is filesystems ext4 root-read-offer (reader, mount)
collected is filesystems ext4-vfs collect-delivery ((issuing, pending-read, staged), mount)
held-value : Function is { (source, delivery, collection) } delivery
root-value : Function is { (source, delivery, collection) } collection
check-delivery is vfs immutable-file ranges-progress (held-value collected)
reply is filesystems ext4 root-collection-reply (root-value collected, mount)
receipt is Some (4096, head)
returned-read is startup mounted-read finish ((share-table, share-files, receipt, mount), collected)
"""


class RootDelivery(PublishedComparison):
    show_stages = True

    def test_absent(self):
        cases = [
            ("checksums crc32c crc32c (0, zero)", "Some 0"),
            ("filesystems ext4-extents initialized ((2, 8, 0), zero)", "None"),
            ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), zero)", "InvalidBlock"),
            ("filesystems ext4-tree tree-request short-index", "None"),
            ("start-window first", provider(5, 0)),
            ("filesystems ext4 root-read-request (reader, mount)", "None"),
            ("reply", "(None, None, None)"),
            ("(check-delivery waiting, check-delivery ready)", "(false, false)"),
            ("startup mounted-read offer ((share-table, share-files, mount), collected)", "None"),
            ("read-value returned-read", "None"),
            ("window (begin (after-read returned-read, (alias-command, Some 2)))", provider(5, 0)),
        ]
        calls, expected = zip(*cases, strict=True)
        body = ABSENT + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, CHECKSUMS + LIBRARIES, SOURCES, "(" + ", ".join(expected) + ")",
                          check_file=True, separate_libraries=True)


if __name__ == "__main__":
    unittest.main()
