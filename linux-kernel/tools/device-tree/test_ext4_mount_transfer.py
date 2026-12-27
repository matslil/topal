"""TK-DEC-845. A positional VFS read across a hole and a stored block."""

import unittest

from published_directory import VFS_LIBRARY
from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4 import EXT4, REGION
from test_ext4_blocks import marked
from test_ext4_descriptor import SEED
from test_ext4_integrity import sealed
from test_ext4_root_prepare import MEMBER, THREE, PreparedFixture
from test_ext4_root_session import SESSION, deliveries
from test_ext4_tree import TREE
from test_immutable_file import FILE, MAX


BRIDGE = EXT4.with_name("ext4-vfs.t")
VERSION = (*MEMBER[:6], 1029, *MEMBER[7:])


class Ext4MountTransfer(PreparedFixture):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        # Both modules use the nominal types of the same imported libraries.
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, TREE, BRIDGE, FILE],
                             answer, check_file=check_file, separate_libraries=True)

    def test_crossing(self):
        # Tickets 17..20 are directory reads, 21 and 22 belong to the
        # stored block. The leading hole needs no storage.
        used = marked({150, *range(186, 193)}, first=129)
        setup = (self.member_records(25, file_crc=crc32c(used, SEED), leading_holes=1)
                 + SESSION + self.bind("used", used) + self.bind("content", b"abcdeMORE")
                 + "lookup0 is issue ((session, assigned, 17, 23), authorization)\n"
                 + deliveries("lookup", 17) + f"""
empty-map : List (Int, Int) is Empty
empty-tree is filesystems ext4-tree tree-begin ((3, 58, 1024, 0), (zero, empty-map))
file is filesystems ext4 root-issue-file ((lookup4, 7, assigned), file-grant)
observed is filesystems ext4 root-file-backing (file, live)
attached is vfs immutable-file range-open-member ((Some 1, {MAX}, 256), observed)
state is vfs immutable-file range-state attached
invoke is vfs immutable-file range-call
window is vfs immutable-file range-provider-request
need is vfs immutable-file range-call-request
transfer is vfs immutable-file range-call-transfer
request is (reference is Some (1, 1), offset is Some 1022, count is 5)
call is invoke (state, (request, Some 5))
start is filesystems ext4 root-file-read ((file, live), window call)
stage is filesystems ext4 root-read-offer
reply is filesystems ext4 root-collection-reply
resume is filesystems ext4 root-collection-read
query-read is filesystems ext4 root-read-request
report-read is filesystems ext4 root-read-return
exchange is filesystems ext4-vfs collect-piece
caller : Function is {{ (updated, receipt) }} updated
provider : Function is {{ (updated, receipt) }} receipt
first-offer is stage (start, live)
partial is exchange ((call, first-offer), live)
bitmap-read is resume (provider partial, live)
file-mask is used concat (ones9 select-index (8 .. 1024))
data-read is report-read ((bitmap-read, live), (waiting is false, delivered is Some (facts, 21, 44032, 1024, file-mask)))
block is content concat (pad9 select-index (9 .. 1024))
offering is report-read ((data-read, live), (waiting is false, delivered is Some (facts, 22, 153600, 1024, block)))
last-offer is stage (offering, live)
both is (caller partial, last-offer)
complete is exchange (both, live)
suffix is invoke (state, ((reference is Some (1, 1), offset is Some 1024, count is 3), Some 3))
wrong is exchange ((suffix, last-offer), live)
changed is exchange (both, (7, Some (facts, 12, 25, 1024)))
rejected is exchange ((caller partial, stage (offering, (8, assigned))), live)
""")
        tail = Some((VERSION, 1024, 3))
        origin = Some((1, 1022, 5))
        self.compare_headers([
            ("filesystems ext4-tree tree-request empty-tree", "None"),
            ("window call", display(Some((1, VERSION, 1022, 5)))),
            ("reply (first-offer, live)", "(None, None, None)"),
            ("reply (provider partial, live)", display((origin, Some((VERSION, 1022, bytes(2))), tail))),
            ("need (caller partial)", display(tail)),
            ("transfer (caller partial)", "None"),
            ("query-read (bitmap-read, live)", display(Some((REGION, (21, 44032, 1024, 1024))))),
            ("query-read (data-read, live)", display(Some((REGION, (22, 153600, 1024, 1024))))),
            ("reply (provider complete, live)", display((origin, Some((VERSION, 1024, b"abc")), None))),
            ("need (caller complete)", "None"),
            ("transfer (caller complete)", display(Some(bytes(2) + b"abc"))),
            ("need suffix", display(tail)),
            ("transfer (caller wrong)", "None"),
            ("reply (provider wrong, live)", "(None, None, None)"),
            ("transfer (caller changed)", "None"),
            ("reply (provider changed, live)", "(None, None, None)"),
            ("transfer (caller rejected)", "None"),
            ("budget (successor lookup4, live)", "Some (23, 25, 1024)"),
        ], setup, fields={"header": sealed(THREE)})


if __name__ == "__main__":
    unittest.main()
