"""Independent replay of terminal entry evidence; never grants source authority."""
import hashlib
import re
import struct

from boot_image_binding import symbols
from boot_processors import processors
from boot_startup_storage import page as startup_page
from kernel_image_plan import require
from participant_backing import ISSUER, NAMES, STRIDE, loaded_bytes, root_bytes, slot_bytes

DRIVER = 'topal_x86_boot_participant_experiment_v1'
TARGET = 'topal_x86_boot_participant_target_v1'
FAULT = 'topal_x86_entry_experiment_fault_v1'
OBSERVE = 'topal_x86_entry_experiment_observe_v1'
TEMPLATE = 'topal_x86_participant_trampoline_template_v1'
JOURNAL = 'topal_x86_entry_experiment_v1'
MODE = 'topal_x86_entry_experiment_mode_v1'
ACKS = (1 << 16) | (1 << 17)
DISPATCH = 1 << 33


def u64s(values, count):
    require(type(values) is list and len(values)==count and
            all(type(v) is int and 0<=v<1<<64 for v in values), 'complete typed native words')


def captured(fact, read, length, start=None):
    require(type(fact) is dict and fact['bytes'] == length, 'complete captured extent')
    if start is not None:
        require(fact['start'] == start, 'actual captured address')
    raw = read(fact['file'])
    require(len(raw) == length and hashlib.sha256(raw).hexdigest() == fact['sha256'], 'captured bytes and digest')
    return raw


def check_monitor(cpu):
    """Bind a monitor read to the corresponding stopped GDB CPU, not CPU 0."""
    ptid=cpu['ptid']
    require(type(ptid) is list and len(ptid)==3 and ptid[1] in [1,2], 'explicit two-CPU debugger identity')
    monitor=cpu['monitor']
    require(re.findall(r'CPU#(\d+)',monitor)==[str(ptid[1]-1)], 'explicit matching monitor CPU')
    for name in ['rip','rsp','cr0','cr3','cr4']:
        spelling={'rip':'(?:RIP|EIP)','rsp':'(?:RSP|ESP)'}.get(name,name.upper())
        found=re.search(r'\b'+spelling+r'=([0-9a-fA-F]+)',monitor)
        require(found is not None and int(found.group(1),16)==cpu['registers'][name],
                'same stopped CPU monitor and debugger registers')
    efer=re.search(r'\bEFER=([0-9a-fA-F]+)',monitor)
    require(efer is not None, 'actual monitor EFER')
    return int(efer.group(1),16)


def normalized_root(raw, base):
    expected = struct.unpack('<2048Q', root_bytes(base))
    actual = struct.unpack('<2048Q', raw)
    require(all((a & ~0x60) == (b & ~0x60) if b & 1 else a == b for a, b in zip(actual, expected)),
            'complete rebased root; only present-entry accessed/dirty changes')


def descriptors(base, low, fault, busy):
    ex = base + 12288
    raw = bytearray(24576)
    for index, value in [(1, 0x00cf9b000000ffff), (2, 0x00af9b000000ffff), (3, 0x00cf93000000ffff)]:
        struct.pack_into('<Q', raw, index * 8, value)
    tss = ex + 128
    tss_descriptor = ((tss & 0xffffff) << 16) | ((tss & 0xff000000) << 32) | 0x890000000067
    if busy:
        tss_descriptor |= 1 << 41
    struct.pack_into('<QQ', raw, 32, tss_descriptor, tss >> 32)
    struct.pack_into('<Q', raw, 128 + 4, base + 8192)
    struct.pack_into('<Q', raw, 128 + 36, ex + 24576)
    struct.pack_into('<H', raw, 128 + 102, 104)
    real = ((low >> 4) << 16) | 0x1e0
    protected = ((low + 0x3e0) & 0xffff) | (((low + 0x3e0) & 0xffff0000) << 32) | (8 << 16) | (0x8e << 40)
    long = (fault & 0xffff) | ((fault & 0xffff0000) << 32) | (16 << 16) | (1 << 32) | (0x8e << 40)
    for vector in range(256):
        struct.pack_into('<I', raw, 1024 + vector * 4, real)
        struct.pack_into('<Q', raw, 4096 + vector * 8, protected)
        struct.pack_into('<QQ', raw, 8192 + vector * 16, long, fault >> 32)
    for offset, limit, address, size in [(256, 4095, ex + 8192, 'Q'), (272, 2047, ex + 4096, 'I'),
                                      (288, 1023, ex + 1024, 'I'), (304, 63, ex, 'I'), (312, 63, ex, 'Q')]:
        struct.pack_into('<H' + size, raw, offset, limit, address)
    return bytes(raw)


def check_packet(packet, index, base, root, member, boot, *, continuation=False):
    u64s(packet,512)
    state = packet[0]
    kind, uid, apic, flags = member
    require(state in [2, 3, 4] and packet[1:16] ==
            [1, uid, apic, kind, flags, index, root, base, 8192, base + 8192, 4096, base + 12288, 24576, 1, 1],
            'exact retained mailbox identity and fresh epoch')
    require(packet[16] == int(index != 0) and packet[17] in [0, 1] and packet[18] in [0, 1] and packet[19] == 0,
            'separate request, dispatch and acknowledgment fields')
    require(packet[47] == 0 and packet[59:64] == [0] * 5 and packet[96:] == [0] * (512 - 96), 'complete mailbox padding')
    if state < 3:
        return
    require(packet[20] == (0xfee00900 if index == 0 else 0xfee00800), 'local controller mode')
    require(packet[21:24] == [0x68747541, 0x69746e65, 0x444d4163], 'target-local vendor')
    require(packet[25] >> 24 == apic and packet[27] & 0x11268 == 0x11268,
            'target-local identity and required capabilities')
    require(packet[28] >= 0x80000001 and packet[29] & 0x20100000 == 0x20100000, 'target-local long mode and NX')
    initial = continuation and index == 0
    require(packet[30:37] == [boot[1] if initial else 0x80010011, 0x101000 if index == 0 else root,
            0x20, boot[4] if initial else 0xd00, boot[6], boot[7], boot[8]],
            'actual effective mode, root and memory-type controls')
    require(base < packet[37] < base + 8192 and packet[38] == 16 and packet[39] & 0x700 == 0,
            'owned actual stack, code selector and masked interrupts')
    ex = base + 12288
    descriptor_state = [boot[9], boot[10], boot[11], boot[12], 0, 24, 24] if initial else [ex, 63, ex + 8192, 4095, 32, 24, 24]
    require(packet[40:47] == descriptor_state, 'actual GDTR/IDTR/TR/data/stack selectors')
    fixed = boot[40:51] if boot[7] & 0x100 else [0] * 11
    require(packet[48:59] == fixed, 'all locally supported fixed MTRRs')
    count = boot[7] & 255
    require(count <= 16 and packet[64:96] == boot[64:64 + count * 2] + [0] * (32 - count * 2),
            'all locally supported variable MTRRs')


def inspect(native, contract, layout, kernel, read, *, continuation=False):
    digest = hashlib.sha256(kernel).hexdigest()
    schema = 'topal.boot-participant-continuation.x86_64/1' if continuation else 'topal.boot-participant-entry-experiment.x86_64/1'
    require(contract['schema'] == schema and
            contract['kernel_sha256'] == layout['kernel_sha256'] == digest, 'actual final experiment image')
    require(contract['public_source_initialization'] is contract['production_qualified'] is False,
            'private scope preserves public refusal')
    mode = contract['mode']
    require(type(mode) is int and mode in [0,1,2], 'explicit fixture mode')
    expected = dict(schema='topal.boot-participant-entry-experiment.x86_64/1',kernel_sha256=digest,
        scope='Explicit terminal native experiment',startup_code_bytes=2048,early_stack_offset=2048,early_stack_bytes=128,
        low_lookup=dict(offset=256,bytes=128,record_bytes=8),low_gdt=dict(offset=384,bytes=32),
        low_gdtr=dict(offset=432,bytes=6),low_idtr=dict(offset=448,bytes=6),low_real_idt=dict(offset=1024,bytes=1024),
        capacity=16,required_members=2,epoch=1,terminal=True,mode=mode,source_continuation_executed=False,
        public_source_initialization=False,production_qualified=False)
    extra = {'regions','backing','trampoline_fixups'}
    if continuation:
        expected.update(schema=schema,scope='Explicit private context-preserving continuation fixture',
            terminal=False,source_continuation_expected=mode==0,source_initialization_certified=False,
            snapshot_words=77248,bridge_caller_stack_bytes=64)
        del expected['source_continuation_executed']
        extra |= {'continuation_regions','bridge_return'}
    require(set(contract)==set(expected)|extra and
            all(contract[k]==v and type(contract[k]) is type(v) for k,v in expected.items()), 'closed terminal experiment contract')
    names = [DRIVER, TARGET, FAULT, OBSERVE, TEMPLATE, JOURNAL, MODE] + [v[0] for v in NAMES.values()]
    actual = symbols(kernel, names)
    for name, region in contract['regions'].items():
        found = actual[name]
        require(region['start'] == found['address'] and region['bytes'] == found['size'] and region['bytes'] > 0,
                'actual complete symbol binding')
        is_code = name in [DRIVER,TARGET,FAULT,OBSERVE]
        require(found['type']==(2 if is_code else 1) and region['role']==('code' if is_code else 'mutable' if name==JOURNAL else 'immutable'),
                'exact role and ELF symbol kind')
        require(any(s['role'] == region['role'] and s['start'] <= region['start'] and
                    region['start'] + region['bytes'] <= s['end'] for s in layout['spans']), 'whole image role')
    require(set(contract['regions']) == {DRIVER, TARGET, FAULT, OBSERVE, TEMPLATE, JOURNAL, MODE}, 'closed code/data entries')
    require(loaded_bytes(kernel,actual[MODE]['address'],8)==mode.to_bytes(8,'little'), 'actual compiled fixture mode')
    regions = contract['backing']['regions']
    for role, (name, length, alignment) in NAMES.items():
        require(regions[role] == dict(symbol=name,start=actual[name]['address'],bytes=length,alignment=alignment), 'actual static backing')
        require(loaded_bytes(kernel,regions[role]['start'],length) == bytes(length), 'loaded zero backing provenance')
    root, slots = regions['root']['start'], regions['slots']['start']
    require(native['passed'] is True and native['target_state_injected'] is False, 'native read-only result')
    if not continuation:
        require(native['terminal_entry_experiment'] is True and native['source_continuation_executed'] is False,
                'native terminal result')
    phases = native['phases']
    require([r['phase'] for r in phases] == (list(range(7)) if continuation and mode==0 else [0,1,2,3]),
            'complete preparation and explicitly selected continuation scope')
    first = phases[0]
    boot = first['boot_registers']
    inventory = first['processor_registers']
    u64s(boot,128)
    u64s(inventory,128)
    madt = captured(first['processor_snapshot']['madt'],read,first['processor_snapshot']['madt']['bytes'])
    members, enabled = processors(madt,inventory[11])
    require(len(members) == enabled == inventory[12] == inventory[13] == 2 and inventory[11] == members[0][2] == 0,
            'complete supported firmware membership, including actual BSP')
    require([inventory[32+i*4:36+i*4] for i in range(2)] == members, 'retained actual member records')
    parameters = captured(phases[3]['startup_storage']['regions']['parameters'],read,4096,native['boot_params'])
    low = native['boot_params'] + 4096
    require(boot[16]==native['boot_params'] and 4096<=native['boot_params']<=647168 and native['boot_params']%4096==0,
            'actual whole low boot instance')
    require(parameters[497]==15 and parameters[514:518]==b'HdrS' and struct.unpack_from('<H',parameters,518)[0]==527,
            'actual supported setup header')
    count=parameters[488]
    require(1<=count<=128 and 720+count*20<=4096, 'bounded complete firmware table')
    claims=[]
    for i in range(count):
        start,length,kind=struct.unpack_from('<QQI',parameters,720+i*20)
        require(start+length<1<<64, 'firmware extent overflow')
        claims.append([start,start+length,kind])
    require(claims==first['firmware_claims'], 'same complete raw firmware claims')
    for start,length in [(native['boot_params'],8192)]+[(r['start'],r['bytes']) for r in regions.values()]:
        end=start+length
        require(any(kind==1 and lo<=start and end<=hi for lo,hi,kind in claims) and
                all(kind==1 or lo==hi or hi<=start or end<=lo for lo,hi,kind in claims), 'complete nonconflicting available RAM')
    for role,(name,length,alignment) in NAMES.items():
        start=regions[role]['start'];end=start+length
        require(start%alignment==0 and 0x200000<=start<end<=boot[19]<=boot[17]<boot[18] and
                any(s['role']=='mutable' and s['start']<=start and end<=s['end'] for s in layout['spans']), 'static role and allocator/resource exclusion')
    bounds=sorted((r['start'],r['start']+r['bytes']) for r in regions.values())
    require(all(a[1]<=b[0] for a,b in zip(bounds,bounds[1:])), 'disjoint static role extents')
    template = loaded_bytes(kernel,actual[TEMPLATE]['address'],2048)
    require(len(template) == 2048 and template[:2] == b'\xfa\xfc' and
            template[0x1e0:0x1e4] == template[0x3e0:0x3e4] == b'\xfa\xf4\xeb\xfd', 'owned entry template')
    code = bytearray(template + bytes(2048))
    fixups = contract['trampoline_fixups']
    require(len(fixups) == 6 and [(r['target'],r['bytes'],r['addend']) for r in fixups] ==
            [('startup',4,512),('startup',4,384),('startup',4,1024),('root',4,0),('startup',4,768),('target',8,0)], 'complete typed relocation intent')
    end = 0
    values = dict(slots=slots,root=root,startup=low,target=actual[TARGET]['address'])
    for fix in fixups:
        at, width = fix['offset'], fix['bytes']
        require(type(at) is int and end <= at and at + width <= 2048 and template[at:at+width] == bytes(width), 'bounded disjoint fixups')
        code[at:at+width] = (values[fix['target']] + fix['addend']).to_bytes(width,'little')
        end = at + width
    for index in range(16):
        struct.pack_into('<II',code,256+index*8,
            members[index][2] if index<2 else 0xffffffff,slots+index*STRIDE if index<2 else 0)
    for vector in range(256):
        struct.pack_into('<I',code,1024+vector*4,((low>>4)<<16)|0x1e0)
    events = native['entry_events']
    expected_kinds = ([[0,1,2,3,5],[0,1,2,3,4,5]] if mode==0 else
                      [[0,1,2,3,6]] if mode==1 else [[0,1,2,3,6,6]])
    require(events[0]['kind']==0 and sorted(r['kind'] for r in events) in expected_kinds,
            'actual complete positive or negative event cohort')
    bsp = events[0]['thread']
    target = next(r for r in events if r['kind'] == 3)
    require(target['thread'] != bsp and target['ptid'] != events[0]['ptid'], 'actual distinct target CPU execution')
    if mode:
        require([r['thread'] for r in events if r['kind']==6]==[bsp] if mode==1 else
                {r['thread'] for r in events if r['kind']==6}=={bsp,target['thread']},
                'actual timeout and late-target failure observations')
    for number, event in enumerate(events):
        kind, slot = event['kind'], event['slot']
        if kind==6:
            require(slot==(1<<64)-1 and event['thread'] in [bsp,target['thread']], 'actual coordinator or late-target failure')
            slot=int(event['thread']!=bsp)
        else:
            require(slot == int(kind in [3,4]) and event['thread'] == (target['thread'] if slot else bsp), 'actual checkpoint participant')
        require(event['processor_registers'] == inventory and len(event['cpus']) == 2, 'unchanged complete inventory and VM CPU count')
        require({c['ptid'][1] for c in event['cpus']}=={1,2} and
                len({c['thread'] for c in event['cpus']})==2, 'both actual debugger CPUs')
        for cpu in event['cpus']:
            check_monitor(cpu)
        registers = event['registers']
        base = slots + slot * STRIDE
        require(base < registers['rsp'] < base + 8192 and registers['rip'] == actual[OBSERVE]['address'] and
                registers['cs'] == 16 and registers['eflags'] & 0x700 == 0, 'native code, stack and mode')
        require(registers['cr3'] == (root if slot else 0x101000) and registers['cr4'] == 32, 'native active participant root')
        if kind:
            initial = continuation and slot==0
            require(registers['cr0'] == (boot[1] if initial else 0x80010011), 'actual required processor protection state')
            current = next(c for c in event['cpus'] if c['thread'] == event['thread'])
            efer = re.search(r'\bEFER=([0-9a-fA-F]+)',current['monitor'])
            require(efer is not None and int(efer.group(1),16) == (boot[4] if initial else 0xd00),
                    'original BSP mode or actual target long mode and NX')
        journal = event['entry_journal']
        u64s(journal,128)
        require(len(journal) == 128 and journal[1:5] == [1001 if kind==6 else 0,2,1,low] and journal[10:12] == [0,0] and
                journal[14:]==[mode]+[0]*113, 'whole fresh experimental journal')
        ctrl = journal[0]
        require(bool(ctrl&256)==(kind==6) and ctrl & ~(DISPATCH | ACKS | 511) == 0, 'exact poison and publication state')
        if kind == 0:
            require(ctrl == 1 and journal[5:14]==[0]*9 and journal[15:]==[0]*113, 'adopted before arm')
        else:
            require(journal[5] == 10000000 and journal[6] in [0,1] and journal[8:10] == [1000000,100000000] and
                    journal[12:14] == [boot[1],boot[4]], 'checked HPET and original control bindings')
            # AP observation follows publication. The coordinator may already
            # have consumed that acknowledgment before the AP hits kind 4.
            phases_allowed = [4] if kind==5 else [2,4] if kind==4 and mode==0 else [2]
            require(ctrl & 255 in phases_allowed and ctrl & (1<<16), 'armed before acknowledgment')
            if kind==4 and ctrl & 255==4:
                require(ctrl==DISPATCH|ACKS|4, 'only complete publication may race target observation')
        if kind in [2,5]: require(ctrl & DISPATCH, 'dispatch completion separate from entry')
        if kind in [4,5]: require(ctrl & (1<<17), 'ordered target acknowledgment')
        if kind == 5: require(ctrl == DISPATCH | ACKS | 4, 'complete terminal publication')
        if kind == 6:
            require(ctrl==DISPATCH|(1<<16)|256|2, 'failure retained without target acknowledgment or completion')
        backing = event['backing']
        u64s(backing['journal'],32)
        expected_support = [3,ISSUER,1,1,1,root,16384,slots,16*STRIDE,STRIDE,16,2,0,
                            boot[16],boot[19],boot[17],boot[18],0x101000,12288,0x107000,4096]+[0]*11
        require(backing['journal'] == expected_support, 'whole retained consumed support owner')
        normalized_root(captured(backing['regions']['root'],read,16384,root),root)
        storage = captured(backing['regions']['slots'],read,16*STRIDE,slots)
        require(event['frame_context']==phases[3]['context'] and len(event['ordinary_banks'])==3, 'same complete ordinary owner context')
        for bank,previous in zip(event['ordinary_banks'],phases[3]['banks']):
            require(all(bank[k]==previous[k] for k in ['token','record','cells']) and bank['start']==previous['base'], 'same pinned inactive owners')
            require(captured(bank,read,previous['bytes'],previous['base'])==read(previous['data']), 'complete inactive bank retention')
        startup = event['startup']
        u64s(startup['journal'],32)
        require(startup['journal'] == [5]+phases[3]['startup_storage']['journal'][1:], 'whole consumed startup owner')
        require(captured(startup['regions']['parameters'],read,4096,native['boot_params']) == parameters, 'complete boot parameters retained')
        require(captured(startup['regions']['page'],read,4096,low) == (startup_page() if kind == 0 else bytes(code)), 'complete entry code, fixups and private early stacks')
        require(storage[2*STRIDE:] == bytes(14*STRIDE), 'unused capacity remains retained and zero')
        for index, member in enumerate(members):
            part = storage[index*STRIDE:(index+1)*STRIDE]
            packet = list(struct.unpack_from('<512Q',part,8192))
            if kind == 0:
                reference = slot_bytes(members,slots,root)[index*STRIDE:(index+1)*STRIDE]
                require(part[8192:8192+128] == reference[8192:8192+128] and packet[16:20] == [0]*4 and
                        packet[30:] == [0]*(512-30) and part[12288:] == bytes(24576), 'ready mailbox and exception provenance')
                if index == 1:
                    require(part == reference, 'complete unentered target storage')
                else:
                    require(packet[20] == 0xfee00900 and packet[21:24] == [0x68747541,0x69746e65,0x444d4163] and
                            packet[25]>>24 == member[2] and packet[27]&0x11268 == 0x11268 and
                            packet[28]>=0x80000001 and packet[29]&0x20100000 == 0x20100000, 'actual BSP-local pre-entry capabilities')
                continue
            check_packet(packet,index,slots+index*STRIDE,root,member,boot,continuation=continuation)
            if ctrl & (1<<(index+16)): require(packet[0] == 4 and packet[18] == 1, 'acknowledgment follows complete data')
            if kind == 5: require(packet[0] == 4 and packet[17] == index, 'all participant dispatch and entry complete')
            if kind==6 and index==1:
                is_late_attempt=mode==2 and event['thread']==target['thread']
                allowed_states=([4] if is_late_attempt else [3,4] if mode==2 else [3])
                expected_epochs=([1] if is_late_attempt or packet[0]==4 else [0,1] if mode==2 else [0])
                require(packet[0] in allowed_states and packet[18] in expected_epochs and packet[17]==1,
                        'withheld or tentative late data never grants acknowledgment')
            ex = part[12288:]
            busy = (not continuation) if index==0 else packet[0]>=3
            expected = descriptors(slots+index*STRIDE,low,actual[FAULT]['address'],busy)
            if index == 1 and packet[0] == 2:
                # A read-only stop may catch the AP between LTR and its final
                # state publication. Only that architectural busy bit may vary.
                other = descriptors(slots+index*STRIDE,low,actual[FAULT]['address'],True)
                require(ex in [expected,other], 'complete initialized target descriptors')
            else: require(ex == expected, 'complete initialized descriptors and untouched exception stack')
    return dict(actual_secondary_entry=True,participants=2,entry_events=len(events),
                ordered_acknowledgments=2 if mode==0 else 1,expected_failure=mode!=0,
                late_acknowledgment_rejected=mode==2,dispatch_completed=True,final_owner_retained=True,
                reclamation=False,source_continuation_executed=False,production_qualified=False)
