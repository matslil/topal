"""TK-DEC-517. Use the discovered extent as the input to ext4."""

import unittest
from zlib import crc32

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_crc32 import CHECKSUMS, CRC32
from test_crc32c import CRC
from test_device_tree import Some, display
from test_ext4 import ABSENT, DIRECTORY, EXT4, EXTENTS, FILESYSTEMS, geometry, header_bytes
from test_gpt import GPT, PAD, GptComparison, header, mbr
from test_gpt_read import table
from test_gpt_root import OWNER, REPLIES


class GptExt4(GptComparison):
    def test_primary(self):
        # Use a different start from the original standalone ext4 fixture.
        # Only the GPT supplies the byte reader's base and size.
        data = table(4, (1, 41, 4096, 8191), (2, 42, 256, 4095))
        region = (7, 3, 4096 * 512, 4096 * 512, 512, 512)
        setup = (PAD + "unit is 512\nscale is 1\nblank is z9\n" + OWNER
                 + self.bind("protective", mbr())
                 + self.bind("primary", header(count=4, checksum=crc32(data)))
                 + self.bind("records", data) + self.bind("superblock", header_bytes({})))
        setup += """
empty : List (Int, List Int) is Empty
pages is empty append (0, protective) append (1, primary) append (2, records)
indices is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 3))
""" + REPLIES + """
decode is filesystems ext4 primary-geometry
request is filesystems ext4 primary-read (11, 1024)
window is read (volume, request)
finish is drivers block-read block-complete
delivery is drivers block-read block-delivery
answer is transport virtio-block virtio-return
low is superblock select-index (0 .. 512)
high is superblock select-index (512 .. 1024)
first is finish (window, answer ((ask window, Some (7, 3, 11, 4098, 1)), (Some 0, low)))
second is finish (first, answer ((ask first, Some (7, 3, 11, 4099, 1)), (Some 0, high)))
current is (volume, 11)
owner is (7, 3, 11)
"""
        cases = [
            ("checksums crc32 crc32 (0, z0)", display(Some(crc32(bytes(1))))),
            ("checksums crc32c crc32c (0, z0)", "Some 0"),
            ("filesystems ext4-extents initialized ((2, 8, 0), z0)", "None"),
            ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), z0)", "InvalidBlock"),
            ("volume", display(Some(region))),
            ("project (ask window)", "Some (7, 3, 11, 4098, 1)"),
            ("decode (current, delivery (first, owner))", ABSENT),
            ("project (ask first)", "Some (7, 3, 11, 4099, 1)"),
            ("decode (current, delivery (second, owner))", geometry(region)),
            ("decode ((whole, 11), delivery (second, owner))", ABSENT),
        ]
        calls, expected = zip(*cases, strict=True)
        body = setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [BOARD, CRC32, CRC, BLOCK, GPT, EXT4, DIRECTORY, EXTENTS, VIRTIO]
        libraries = PROFILE + CHECKSUMS + DRIVERS + FILESYSTEMS + TRANSPORT
        self.compare_text(body, libraries, modules, "(" + ", ".join(expected) + ")",
                          check_file=True)


if __name__ == "__main__":
    unittest.main()
