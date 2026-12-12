"""TK-DEC-319 saved record inputs, publication and coordinator snapshots.

The caller binds the USER handoff, CPU identities and image layout separately.
This reader cannot establish hardware delivery, live ownership or halt.
"""
import hashlib
import struct

from boot_domain_double_view import POOL_BYTES, STRIDE, VIEW, inspect_transition
from kernel_image_plan import integer, require


FIRST = (2 << 32) | 4104
SPAN = 100000000


def words(values, size):
    return (type(values) is list and len(values) == size
            and all(integer(v) and 0 <= v < 1 << 64 for v in values))


def retained_pool(state, prepared, pool, read):
    region = state['backing']['regions']['slots']
    require(integer(region['start']) and region['start'] == pool
            and integer(region['bytes']) and region['bytes'] == POOL_BYTES,
            'wrong terminal pool geometry')
    data = read(region['file'])
    require(type(data) is bytes and len(data) == POOL_BYTES
            and hashlib.sha256(data).hexdigest() == region['sha256'], 'terminal pool capture')
    for start in (0, STRIDE):
        fixed = slice(start + 8192, start + 24576)
        require(data[fixed] == prepared[fixed], 'original mailbox or exception metadata changed')
    require(data[VIEW:] == prepared[VIEW:], 'diagnostic view or spare capacity changed')
    return data


def record_input(row, data, layout, user_controls):
    slot = row['slot']
    pool = layout['pool']
    base = pool + slot * STRIDE
    vector, top = (8, base + 28672) if slot else (2, base + 36864)
    frame = top - 184
    at = row['context_address']
    require(integer(at) and at % 8 == 0 and top - 4096 <= at and at + 104 <= frame,
            'context outside retained stack or overlapping frame')
    require(words([row['vector'], row['first'], row['frame_address']], 3)
            and (row['vector'], row['first'], row['frame_address']) == (vector, FIRST, frame),
            'wrong vector, reason or retained frame')
    saved, context = row['frame_words'], row['context_words']
    require(words(saved, 7) and saved[:2] == [vector, 0]
            and struct.unpack_from('<7Q', data, frame - pool) == tuple(saved),
            'inconsistent normalized frame')
    require(words(context, 13) and struct.unpack_from('<13Q', data, at - pool) == tuple(context),
            'inconsistent local context')
    if slot:
        # Preserve the observed #DF IP verbatim. It supplies no fault-site proof.
        require(saved[3] == 16 and saved[6] == 24 and base < saved[5] < base + 8192,
                'secondary saved kernel context')
        controls = [0x80010011, layout['root'], 32, 0xd00]
        idt, task, purpose = pool + VIEW, 32, 2
    else:
        require(saved[3] == 43 and saved[6] == 35 and 0x7fe000 <= saved[5] < 0x800000,
                'bootstrap saved USER context')
        controls = user_controls
        idt, task, purpose = base + 20480, 48, 3
    require(context[:11] == controls + [base + 12288, idt, task, 63, 4095, 16, 0]
            and context[11] & 0x700 == 0 and context[12] == purpose,
            'wrong controls, descriptor, selectors, flags or purpose')
    return [2, vector, 0, frame, *saved[2:], *context[:6], slot, FIRST, *context[6:]] + [0] * 8


def inspect_publication(before, prepared, points, read, *, layout, prior, ptids, user_controls):
    """Check ordered snapshots from record input through coordinator completion.

    Record inputs have no kind. Observation 2 precedes the local acknowledgment,
    3 follows it and 4 reports completion. A post-ack stop can be absent.
    """
    inspect_transition(before, prepared, **layout)
    pool = layout['pool']
    require(words(prior, 256) and prior[:13] == [1, 0, 1, 2, 3, 0, 0, 0, SPAN, 0, 0, 0, 1]
            and prior[15] == pool and prior[18:22] == [0xfed00000, layout['vectors'], 2, 0]
            and prior[24] == 1 and not any(prior[25:]), 'wrong pre-fault journal')
    require(words(user_controls, 4) and user_controls[1] == prior[22] != 0,
            'USER handoff root mismatch')
    require(len(ptids) == 2 and all(words(p, 3) for p in ptids) and ptids[0] != ptids[1],
            'two independent original CPU identities')
    require(5 <= len(points) <= 7, 'missing or excessive observations')
    order = [(row.get('kind'), row['slot']) for row in points]
    allowed = [[(None, 1), (2, 1), *ap, (None, 0), (2, 0), *bsp, (4, 1)]
               for ap in ([], [(3, 1)]) for bsp in ([], [(3, 0)])]
    require(order in allowed, 'record inputs and pre-ack stops must precede completion')

    # A nested AP record starts at word 224. Word 192 belongs to an ordinary
    # AP fault. The bootstrap notification uses the first bank at word 64.
    banks = [0] * 192
    records = {}
    counter = start = delivered = complete = 0
    for row in points:
        slot = row['slot']
        kind = row.get('kind')
        require(integer(slot) and ('kind' not in row or integer(kind))
                and words(row['ptid'], 3) and row['ptid'] == ptids[slot], 'wrong event identity')
        state = row['state']
        data = retained_pool(state, prepared, pool, read)
        j = state['journal']
        require(words(j, 256) and j[0] in (257, 259) and j[0] >= complete
                and j[1:5] == [FIRST, 1, 2, 3] and j[8] == SPAN and j[10] == 0
                and j[12:64] == prior[12:64], 'domain identity or first reason changed')
        require(words(state['entry'][:4], 4) and state['entry'][:4] == [8590131460, 4104, 2, 1],
                'entry reason or membership changed')
        complete = j[0]
        if kind is None:
            records[slot] = record_input(row, data, layout, user_controls)
        elif kind == 2:
            offset = 160 if slot else 0
            banks[offset:offset + 32] = records[slot]
        require(j[64:] == banks, 'incomplete, moved, premature or overwritten record')
        for record in records.values():
            saved = struct.unpack_from('<7Q', data, record[3] - pool)
            require(saved == (*record[1:3], *record[4:9]), 'retained frame changed')

        clock = state['clock']
        require(words([clock['config'], clock['counter']], 2) and clock['config'] == 1
                and clock['counter'] >= counter, 'invalid or regressing coordinator clock')
        if slot and kind != 4:
            require(j[0] == 257 and j[5:8] == [0, 0, 2 if kind == 3 else 0]
                    and j[9:12] == [0, 0, 0], 'premature AP acknowledgment or coordination')
        else:
            if not start:
                require(j[9] >= counter, 'coordinator started before the last AP observation')
                start = j[9]
            require(j[5] == 1 and delivered <= j[6] <= 1 and j[11] == 2
                    and 0 < start == j[9] <= clock['counter'] < start + SPAN,
                    'peer request, delivery, coordinator or deadline mismatch')
            delivered = j[6]
            require(j[7] == (3 if kind in (3, 4) else 2), 'peer acknowledgment out of order')
            if complete == 259:
                require(j[6:8] == [1, 3], 'completion without delivery and both acknowledgments')
        counter = clock['counter']
    require(complete == 259, 'coordinator did not complete')
    return dict(records=2, first_reason=4104, ack_mask=3, native_qualified=False,
                owner_authority=False, halt_observed=False)
