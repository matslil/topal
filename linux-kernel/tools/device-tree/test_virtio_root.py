"""TK-DEC-521. From identity bytes to ext4 on an invented Q35 disk."""

import unittest
from zlib import crc32

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_crc32 import CHECKSUMS, CRC32
from test_crc32c import CRC
from test_device_tree import Some, display
from test_ext4 import ABSENT, DIRECTORY, EXT4, EXTENTS, FILESYSTEMS, geometry, header_bytes
from test_gpt import GPT, PAD, SIZE, GptComparison, header, mbr
from test_gpt_read import table
from test_virtio_config import CONFIG
from test_virtio_message import expected, field
from test_virtio_session import ACTIVATE, SETUP


DISK = (7, 3, 0, SIZE, 512, 512)
IDENTIFY = field("name", b"topal-root".ljust(20, b"\0")) + """
session is (7, 3, 25165824, 512, 512)
candidate is (7, 3, 55, 0, 3, 0)
identify is transport virtio-block identity-command
reply is transport virtio-block returned-identity
serial is transport virtio-block identity-observation
command is identify (session, (55, 21))
token is Some (7, 3, 55, 0, 0)
observation is serial (reply ((command, token), (21, name append 0)))
bind is board q35-root root-binding
disk is board q35-root bound-disk
choose is board q35-root bound-root
binding is bind ((candidate, session), observation)
whole is disk binding
"""
CONFIGURED = SETUP + """
offered is select ((7, 3, 2, 3), (68, 1, false))
accepted is confirm (offered, (7, 3, 68, 1, 11))
values is capacity append (12, 254) append (20, 512)
mapping is 4096
room is 513
deliver is drivers block-read block-delivery
""" + ACTIVATE


class VirtioRoot(GptComparison):
    def test_binding(self):
        setup = IDENTIFY + field("different", b"topal-root2".ljust(20, b"\0")) + f"""
missing is serial (reply ((command, token), (20, name append 0)))
other is serial (reply ((command, token), (21, different append 0)))
seed is bind (((7, 3, 55, 0, 6, 0), session), observation)
region is {display(DISK)}
partition is Some (region, 1, (7, 3, 4096, 4096))
stale is Some ((7, 3, 0, {SIZE}, 512, 1024), 1, (7, 3, 4096, 4096))
"""
        cases = [
            ("whole", Some(DISK)),
            ("drivers block-read block-request (drivers block-read block-read (whole, (1, 0, 1, 1)))",
             Some((7, 3, 1, 0, 512))),
            ("disk seed", None),
            ("disk (bind ((candidate, session), missing))", None),
            ("disk (bind ((candidate, session), other))", None),
            ("disk (bind ((candidate, (7, 4, 25165824, 512, 512)), observation))", None),
            ("disk (bind ((candidate, (7, 3, 25165823, 512, 512)), observation))", None),
            ("choose (seed, partition)", None),
            ("choose (binding, stale)", None),
            ("choose (binding, partition)", Some((7, 3, 4096 * 512, 4096 * 512, 512, 512))),
        ]
        for i in range(6):
            candidate = [7, 3, 55, 0, 3, 0]
            candidate[i] += 1
            cases.append((f"disk (bind (({display(tuple(candidate))}, session), observation))", None))
        libraries = PROFILE + DRIVERS + TRANSPORT
        calls, answers = zip(*cases, strict=True)
        body = setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, libraries, [BOARD, BLOCK, VIRTIO], display(answers), check_file=True)

    def test_partition_to_ext4(self):
        # Five independently labelled replies. The GPT determines the
        # partition base. The superblock spans two separate commands.
        data = table(4, (1, 21, 6144, 10239), (2, 22, 256, 6143))
        region = (7, 3, 6144 * 512, 4096 * 512, 512, 512)
        setup = (PAD + CONFIGURED + self.bind("protective", mbr())
                 + self.bind("primary", header(count=4, checksum=crc32(data)))
                 + self.bind("records", data) + self.bind("superblock", header_bytes({})))
        setup += """
begin is drivers gpt gpt-start
next-read is drivers gpt gpt-read
accept is drivers gpt gpt-return
partition is drivers gpt gpt-partition
transfer is fn (
  selected : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
  (source : Optional (Int, Int, Int, Int, Int), ticket : Int, sector : Int, bytes : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
  pending is drivers block-read selected-read selected
  issued is submit ((source, 513), ask pending)
  observed is Some (7, 3, ticket, sector, 1)
  reply is received ((issued, observed), (513, bytes append 0))
  deliver (finish (pending, reply), (7, 3, ticket))

initial is begin (whole, (1, 128))
after-mbr is accept ((initial, 1, 512), transfer (next-read (initial, (1, 512)), (session, 1, 0, protective)))
after-header is accept ((after-mbr, 2, 512), transfer (next-read (after-mbr, (2, 512)), (session, 2, 1, primary)))
complete is accept ((after-header, 3, 512), transfer (next-read (after-header, (3, 512)), (session, 3, 2, records)))
volume is choose (binding, partition (complete, (whole, 1)))
decode is filesystems ext4 primary-geometry
request is filesystems ext4 primary-read (11, 1024)
window is drivers block-read block-read (volume, request)
low is (superblock select-index (0 .. 512)) append 0
high is (superblock select-index (512 .. 1024)) append 0
left is submit ((session, 513), ask window)
half is finish (window, received ((left, Some (7, 3, 11, 6146, 1)), (513, low)))
right is submit ((session, 513), ask half)
short is finish (half, received ((right, Some (7, 3, 11, 6147, 1)), (512, high)))
done is finish (half, received ((right, Some (7, 3, 11, 6147, 1)), (513, high)))
owner is (7, 3, 11)
current is (volume, 11)
"""
        cases = [
            ("checksums crc32 crc32 (0, z0)", display(Some(crc32(bytes(1))))),
            ("checksums crc32c crc32c (0, z0)", "Some 0"),
            ("filesystems ext4-extents initialized ((2, 8, 0), z0)", "None"),
            ("filesystems ext4-directory inspect ((1024, 66, 524288, 0), z0)", "InvalidBlock"),
            ("session", display(Some((7, 3, 25165824, 512, 512)))),
            ("pieces (ready, 512)", "Some (0, 4096, 512)"),
            ("whole", display(Some(DISK))),
            ("volume", display(Some(region))),
            ("frame left", expected(6146)),
            ("decode (current, deliver (half, owner))", ABSENT),
            ("frame right", expected(6147)),
            ("decode (current, deliver (short, owner))", ABSENT),
            ("decode (current, deliver (done, owner))", geometry(region)),
        ]
        calls, answers = zip(*cases, strict=True)
        body = setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        modules = [BOARD, CRC32, CRC, BLOCK, GPT, EXT4, DIRECTORY, EXTENTS, VIRTIO, CONFIG]
        libraries = PROFILE + CHECKSUMS + DRIVERS + FILESYSTEMS + TRANSPORT
        self.compare_text(body, libraries, modules, "(" + ", ".join(answers) + ")", check_file=True)


if __name__ == "__main__":
    unittest.main()
