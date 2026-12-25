"""TK-DEC-319 pool readback for the private two-member fixture.

Inputs are captured bytes and independently bound layout facts. This checks
neither the capture time nor live authority, CPU entry or terminal completion.
"""
import struct

from boot_domain_healthy import exception_bytes
from boot_processors import processors
from kernel_image_plan import integer, require
from participant_backing import CAPACITY, STRIDE


VIEW = 2 * STRIDE
TABLE_BYTES = 4096
VIEW_BYTES = 8192
POOL_BYTES = CAPACITY * STRIDE


def inspect_transition(before, prepared, *, madt, bsp, pool, root, low, vectors, gdt, idt):
    """Compare the last ordinary snapshot and the diagnostic preparation.

    Both snapshots precede exception delivery. The two ordinary participant
    stacks may change. Mailboxes, original exception metadata and unused
    exception stacks must still match. No earlier profile calls this reader.
    """
    require(all(type(data) is bytes and len(data) == POOL_BYTES
                for data in (before, prepared)), 'complete immutable slot snapshots')
    require(all(integer(value) for value in (bsp, pool, root, low, vectors)),
            'integer layout facts')
    require(type(madt) is bytes and type(gdt) is bytes and len(gdt) == 48
            and type(idt) is bytes and len(idt) == TABLE_BYTES,
            'complete firmware and bootstrap descriptors')
    members, enabled = processors(madt, bsp)
    require(len(members) == enabled == 2 and members[0][2] == bsp,
            'exact enabled bootstrap and secondary members')
    require(pool % 4096 == 0 and 0x200000 <= pool <= (1 << 30) - POOL_BYTES
            and root % 4096 == 0 and 0x200000 <= root <= (1 << 30) - 16384
            and low % 4096 == 0 and 4096 <= low < 0xa0000
            and vectors % 32 == 0 and 0x200000 <= vectors <= (1 << 30) - 256 * 32,
            'bounded pool, startup page and vectors')
    spans = sorted(((pool, POOL_BYTES), (root, 16384), (vectors, 256 * 32)))
    for (start, size), (following, _) in zip(spans, spans[1:]):
        require(start + size <= following, 'overlapping root, pool or vectors')

    for member in range(2):
        start = member * STRIDE
        mailbox = slice(start + 8192, start + 12288)
        require(before[mailbox] == prepared[mailbox], 'participant mailbox changed')
        # Check the immutable identity against the original inventory. Two
        # matching captures alone cannot establish that the same member ran.
        kind, uid, apic, flags = members[member]
        base = pool + start
        identity = (4, 1, uid, apic, kind, flags, member, root, base, 8192,
                    base + 8192, 4096, base + 12288, 24576, 1, 1)
        packet = struct.unpack_from('<512Q', before, mailbox.start)
        require(packet[:16] == identity, 'unexpected mailbox identity or epoch')
        # Both members have already arrived. Only the secondary was requested
        # and dispatched, and each member acknowledged the original epoch.
        require(packet[16:20] == (member, member, 1, 0),
                'unexpected request, dispatch or acknowledgment')
        require(packet[47] == 0 and not any(packet[59:64]) and not any(packet[96:]),
                'nonzero mailbox padding')
        expected = exception_bytes(pool + start, low, vectors, gdt, idt, member == 0)
        owned = slice(start + 12288, start + STRIDE)
        require(before[owned] == expected == prepared[owned],
                'original exception storage changed')

    require(before[VIEW:] == bytes(POOL_BYTES - VIEW), 'nonzero original spare capacity')
    require(prepared[VIEW + VIEW_BYTES:] == bytes(POOL_BYTES - VIEW - VIEW_BYTES),
            'nonzero unused capacity after preparation')

    # Derive the expected view only after independently checking the source.
    source = STRIDE + 12288 + 8192
    table = bytearray(before[source:source + TABLE_BYTES])
    table[13 * 16 + 5] &= 0x7f
    operand = struct.pack('<HQ', TABLE_BYTES - 1, pool + VIEW)
    expected_view = bytes(table) + operand + bytes(VIEW_BYTES - TABLE_BYTES - len(operand))
    require(prepared[VIEW:VIEW + VIEW_BYTES] == expected_view,
            'diagnostic table, operand or padding differs')
    return dict(view_offset=VIEW, checked_bytes=VIEW_BYTES, members=len(members),
                native_qualified=False, owner_authority=False)
