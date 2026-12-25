"""TK-EXT4-LINK-001. Inode bytes and simulated link replies, without path I/O."""

import unittest

from test_crc32c import crc32c
from test_device_tree import Some, display
from test_ext4_inode import GENERATION, READ, TableComparison, changed, delivered, inode, inode_seed


def link_inode(text, *, number=13, attributes=0, mode=0o120777,
               links=1, size=None, flags=0, sectors=0):
    # A nonzero suffix after the first terminator must stay private.
    field = (text + b"\0")[:60].ljust(60, b"z")
    raw = inode(number, mode=mode, links=links, size=len(text) if size is None else size,
                flags=flags, sectors=sectors, mapping=field)
    if not attributes:
        return raw
    data = bytearray(raw)
    data[104:108] = (attributes % 2**32).to_bytes(4, "little")
    data[118:120] = (attributes >> 32).to_bytes(2, "little")
    data[124:126] = data[130:132] = b"\0\0"
    checksum = crc32c(data, inode_seed(number, GENERATION)).to_bytes(4, "little")
    data[124:126], data[130:132] = checksum[:2], checksum[2:]
    return bytes(data)


class Ext4Link(TableComparison):
    show_stages = True

    def links(self, rows, *, summary=None):
        setup = READ + "text is filesystems ext4 inode-link\n"
        cases = []
        for i, (data, expected) in enumerate(rows):
            name = f"link{i}"
            setup += self.bind(name, data)
            slot = delivered(name, number=13, offset=35840)
            setup += f"verified{i} is {slot}\n"
            if summary is not None:
                cases.append((f"filesystems ext4 inode-summary verified{i}", display(Some(summary))))
            cases.append((f"text verified{i}", "None" if expected is None else display(Some(expected))))
        self.with_table(cases, setup)

    def test_limits(self):
        last = b"../" + b"x" * 56
        self.links([
            (link_inode(b""), None),
            (link_inode(b"/"), b"/"),
            (link_inode(last), last),
            (link_inode(last + b"x"), None),
        ])

    def test_text(self):
        raw = b"../lib/\xff"
        self.links([
            (link_inode(raw, flags=0xC0), raw),
            (link_inode(raw, size=len(raw) - 1), None),
            (link_inode(raw, size=len(raw) + 1), None),
            (link_inode(b"ab\0c"), None),
        ])

    def test_kind(self):
        self.links([
            (link_inode(b"bin", mode=0o100777), None),
            (link_inode(b"bin", links=0), None),
            (link_inode(b"bin", size=2**32 + 3), None),
            (changed(link_inode(b"bin"), 40), None),
            (link_inode(b"bin", links=2), b"bin"),
        ])

    def test_storage(self):
        # Check that every modified record reaches the storage check
        # with a valid checksum and the same link metadata.
        self.links([
            (link_inode(b"a", sectors=1), None),
            (link_inode(b"a", sectors=2**32), None),
            (link_inode(b"a", attributes=5), None),
            (link_inode(b"a", attributes=2**32), None),
            (link_inode(b"a"), b"a"),
        ], summary=(10, 0o120777, 1, 1, 0, GENERATION))

    def test_flags(self):
        self.links([
            (link_inode(b"lib", flags=flag), None)
            for flag in (0x10, 0x20, 0x800, 0x80000, 0x10000000)
        ] + [(link_inode(b"lib", flags=0x40), b"lib")])


if __name__ == "__main__":
    unittest.main()
