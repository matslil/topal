"""TK-EXT4-RANGE-001. Reach the VFS from an invented root and inode."""

import re
import unittest

from published_directory import VFS_LIBRARY
from test_descriptor_handoff import MODULES
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_extents import leaf
from test_ext4_file import ALLOCATION, CONTENT, READ
from test_ext4_inode import GENERATION, inode
from test_ext4_lookup import LookupComparison
from test_immutable_file import FILE, MAX, data
from test_range_descriptor import PUBLISH


def version(length):
    return (*REGION[:4], 13, GENERATION, length, 0o644, 2)


VFS = """
view is filesystems ext4 member-view
load is filesystems ext4 range-read
piece is filesystems ext4 range-piece
open-file is vfs immutable-file range-open
prepare is vfs immutable-file range-prepare
window is vfs immutable-file range-request
accept is vfs immutable-file range-receive
offer is vfs immutable-file range-transfer
finish is vfs immutable-file range-finish
state is vfs immutable-file range-state
answer is vfs immutable-file range-reply
sequential : Optional Int is None
observed-view is view member
"""


class Ext4Vfs(LookupComparison):
    owners = [FILE]

    def bind_bytes(self, index, data, bindings):
        # HeaderComparison supplies pad9, a 1024-byte list of zeros.
        # Share long runs in both inode records and the fixed blocks.
        # Keep all offsets, checksummed bytes and original lengths.
        self.assertIs(type(data), bytes)
        parts = []
        cursor = 0
        for run in re.finditer(rb"\x00{8,}", data):
            if cursor < run.start():
                parts.append(super().bind_bytes(f"{index}r{cursor}", data[cursor:run.start()], bindings))
            count = run.end() - run.start()
            self.assertLessEqual(count, 1024)
            parts.append(f"(pad9 select-index (0 .. {count}))")
            cursor = run.end()
        if not parts:
            return super().bind_bytes(index, data, bindings)
        if cursor < len(data):
            parts.append(super().bind_bytes(f"{index}r{cursor}", data[cursor:], bindings))
        name = f"sample{index}"
        bindings.append(f"{name} : List Int is " + " concat ".join(parts))
        return name

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, *self.owners],
                             answer, check_file=check_file)

    def backing(self, length, mapping, **changes):
        item = inode(13, mode=0o100644, size=length, mapping=mapping, **changes)
        return self.bind("object", item) + READ + VFS + f"""
granted is Some {display(version(length))}
"""

    def source(self, length, mapping, **changes):
        return self.backing(length, mapping, **changes) + f"""
opened is open-file ((42, {MAX}, 256), (observed-view, granted))
"""

    def test_descriptor(self):
        # TK-DEC-491. Follow one inherited table, actual slot proposal
        # and call through initialized file data and target approval.
        self.owners = MODULES
        setup = self.backing(5, leaf((0, 1, 30))) + self.bind_block(
            "payload", b"abcdeAFTER" + bytes(1014))
        self.selected([
            ("reference", "Some (5, 1)"),
            ("offered", display(Some(b"ab"))),
            ("value published", "Some 2"),
            ("needed again", display(Some((version(5), 2, 2)))),
        ], setup + PUBLISH + """
profile is vfs descriptor-arguments descriptor-inheritance ()
codes is vfs descriptor-arguments descriptor-results ()
limit is codes limit
original is vfs descriptors slots-empty limit
pairs : List (Int, Int) is Empty
streams is pairs append (1, 1) append (2, 1) append (3, 1)
receipts is vfs descriptor-arguments descriptor-inherited-owners (streams, Some (4, 1))
inherited is vfs descriptors slots-handoff ((original, limit), (profile statuses, receipts))
live is vfs descriptors slots-after-handoff inherited
origins is vfs descriptors slots-inherited-descriptions (inherited, limit)
proposal is vfs descriptors slots-open (live, (false, 32768))
limits is vfs descriptor-arguments descriptor-read-open (vfs descriptors slots-opening proposal)
opened is vfs immutable-file range-open-slot (limits, (observed-view, granted))
report is vfs descriptors slots-report (vfs immutable-file range-acquired opened)
installed is vfs descriptors slots-state (vfs descriptors slots-finish (live, (proposal, report)))
arguments is vfs descriptor-arguments decode-read (4, 0, 2, sequential)
fd is vfs descriptor-arguments read-descriptor arguments
reference is vfs descriptors slots-base-reference (installed, fd)
owner is state opened
seen is vfs immutable-file range-io-reference (owner, reference)
source is vfs descriptors slots-io-source ((installed, limit), (fd, seen))
operation is vfs descriptor-arguments descriptor-read (arguments, (origins, source))
command is vfs descriptor-arguments descriptor-read-request operation
invoke is vfs immutable-file range-call
needed is vfs immutable-file range-call-request
planned is invoke (owner, (command, Some 2))
reading is load (member, needed planned)
""" + ALLOCATION + CONTENT + f"""
ready is vfs immutable-file range-call-receive (planned, piece received)
offered is vfs immutable-file range-call-transfer ready
copied : List Int is {display(b"ab")}
checked is vfs immutable-file range-confirm (ready, Some copied)
delivered is vfs immutable-file range-outcome checked
published is publish (checked, decide (operation, delivered))
again is invoke (current-file published, (command, Some 2))
""", blocks=(30,))

    def test_delivery(self):
        setup = self.source(5, leaf((0, 1, 30))) + self.bind_block(
            "payload", b"abcdeAFTER" + bytes(1014))
        self.selected([
            ("observed-view", display(Some(version(5)))),
            ("window planned", display(Some((version(5), 0, 5)))),
            ("piece reading", "None"),
            ("piece allocated", "None"),
            ("offer ready", display(Some(b"abcde"))),
            ("answer done", data(0, b"abcde", 5)),
        ], setup + """
planned is prepare (state opened, ((42, 1), sequential, 10, Some 5))
reading is load (member, window planned)
""" + ALLOCATION + CONTENT + f"""
ready is accept (planned, piece received)
copied : List Int is {display(b"abcde")}
done is finish (ready, Some copied)
""", blocks=(30,))

    def test_sparse(self):
        # A hole ends at 1024. The adjacent unwritten extent supplies
        # the remaining three zeros without a data transfer.
        setup = self.source(1027, leaf((1, 0x8001, 30)))
        self.selected([
            ("offer partial", "None"),
            ("window partial", display(Some((version(1027), 1024, 3)))),
            ("answer done", data(1022, bytes(5), 0)),
        ], setup + f"""
planned is prepare (state opened, ((42, 1), Some 1022, 10, Some 5))
reading is load (member, window planned)
partial is accept (planned, piece reading)
two : List Int is {display(bytes(2))}
advance is filesystems ext4 file-accept
next-piece is advance (reading, (1022, two))
ready is accept (partial, piece next-piece)
copied : List Int is {display(bytes(5))}
done is finish (ready, Some copied)
""", blocks=(30,))

    def test_stale(self):
        # The request carries the old generation even though the
        # inode number, mode, size and link count have not changed.
        old = version(5)
        current = (*old[:5], GENERATION + 1, *old[6:])
        setup = self.source(5, leaf(), generation=GENERATION + 1)
        self.selected([
            ("observed-view", display(Some(current))),
            ("answer opened", "NoFileReference"),
            ("unavailable? reading", "true"),
            ("piece reading", "None"),
            ("answer refused", "InvalidBacking"),
            ("window again", display(Some((old, 0, 5)))),
        ], setup + f"""
prior is open-file ((41, {MAX}, 256), (granted, granted))
planned is prepare (state prior, ((41, 1), sequential, 5, Some 5))
reading is load (member, window planned)
missing : Optional List Int is None
refused is finish (accept (planned, piece reading), missing)
again is prepare (state refused, ((41, 1), sequential, 5, Some 5))
""")


if __name__ == "__main__":
    unittest.main()
