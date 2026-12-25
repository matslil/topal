"""Independent saved-record checks for healthy retained-domain continuation.

These checks describe the recorded execution; they grant no live ownership,
source initialization, terminal-participation or image-protection authority.
"""
import hashlib

from boot_image_binding import symbols


def exception_bytes(slot, low, vectors, original_gdt, original_idt, bsp):
    assert type(slot) is int and slot % 4096 == 0 and 0x200000 <= slot < (1 << 30) - 36864
    assert len(original_gdt) == 48 and len(original_idt) == 4096
    result = bytearray(24576)
    def word(offset, value, size=8):
        result[offset:offset+size] = value.to_bytes(size, 'little')
    ex = slot + 12288
    if bsp:
        result[:48] = original_gdt
        result[8192:12288] = original_idt
        task = 48
    else:
        for offset, value in [(8,0x00cf9b000000ffff),(16,0x00af9b000000ffff),(24,0x00cf93000000ffff)]:
            word(offset,value)
        task = 32
    tss = ex + 128
    word(task, ((tss & 0xffffff) << 16) | ((tss & 0xff000000) << 32) | 0x8b0000000067)
    word(task+8, tss >> 32)
    word(132, slot+8192)
    for offset, top in [(164,36864),(172,32768),(180,28672)]:
        word(offset,slot+top)
    word(230,104,2)
    for vector in range(256):
        word(1024+vector*4, ((low >> 4) << 16) | 0x1e0,4)
        target32 = low + 0x3e0
        word(4096+vector*8, (target32 & 0xffff) | ((target32 & 0xffff0000) << 32) | (8 << 16) | (0x8e << 40))
        if not bsp or vector in (2,8):
            target = vectors + vector * 32
            ist = 1 if vector == 2 else 3 if vector == 8 else 2
            word(8192+vector*16, (target & 0xffff) | ((target & 0xffff0000) << 32) | (16 << 16) | (ist << 32) | (0x8e << 40))
            word(8200+vector*16, target >> 32)
    for offset, limit, base, size in [(256,4095,ex+8192,8),(272,2047,ex+4096,4),
            (288,1023,ex+1024,4),(304,63,ex,4),(312,63,ex,8)]:
        word(offset,limit,2)
        word(offset+2,base,size)
    return bytes(result)


def inspect(observed, contract, kernel, read):
    assert contract['schema'] == 'topal.boot-domain.x86_64/1'
    assert contract['kernel_sha256'] == hashlib.sha256(kernel).hexdigest()
    assert contract['public_source_initialization'] is contract['production_qualified'] is False
    names = ['topal_x86_boot_domain_vectors_v1','topal_x86_boot_processors_v1',
        'topal_x86_entry_experiment_v1','topal_x86_participant_slots_v1',
        'topal_x86_image_boot_observation_v1']
    addresses = {name: row['address'] for name, row in symbols(kernel,names).items()}
    calls = observed['domain_calls']
    assert observed['passed'] is True and 'domain_failure' not in observed
    source=bool(contract.get('source_lowering'))
    assert [c['operation'] for c in calls] == ([0,1,1] if source else [0,1])
    original_gdt = bytes.fromhex(observed['original_gdt'])
    original_idt = bytes.fromhex(observed['original_idt'])
    initial = calls[0]['state_before']['backing']['journal']
    # The support journal binds the same complete static owner throughout.
    slot_region = contract['continuation']['backing']['regions']['slots']
    assert slot_region['start'] == addresses['topal_x86_participant_slots_v1']
    checked = 0
    for ordinal, call in enumerate(calls):
        operation=call['operation']
        assert call['before']['registers'] == call['after']['registers']
        state = call['state_after']
        assert state['backing']['journal'] == initial
        assert state['entry'][0:4] == [8590131204,0,2,1]
        assert state['bridge'] == [0,0,operation,ordinal+1,1]+[0]*11
        expected = [0]*256
        expected[:9] = [1,0,1,2,3,0,0,0,100000000]
        expected[12:20] = [1,addresses[names[1]],addresses[names[2]],addresses[names[3]],
            addresses[names[4]],state['entry'][6],4275044352,addresses[names[0]]]
        assert state['journal'] == expected
        region = state['backing']['regions']['slots']
        data = read(region['file'])
        assert region['start'] == slot_region['start'] and region['bytes'] == slot_region['bytes'] == len(data)
        assert region['sha256'] == hashlib.sha256(data).hexdigest()
        for cpu in range(2):
            slot = slot_region['start'] + cpu*36864
            wanted = exception_bytes(slot,state['entry'][4],addresses[names[0]],original_gdt,original_idt,cpu==0)
            assert data[cpu*36864+12288:(cpu+1)*36864] == wanted, 'owned exception contents changed'
            checked += 1
        assert len(state['cpus']) == 2
        assert len({tuple(c['ptid']) for c in state['cpus']}) == 2
    return dict(passed=True,checked_exception_owners=checked,checked_complete_journals=len(calls),
        source_initialization_certified=False,failure_qualified=False,protected_context=False)
