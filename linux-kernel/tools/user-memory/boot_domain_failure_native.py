"""Replay actual kernel-fault entry records; delivery never substitutes for entry.

This reader grants no live owner, public initialization or protected-context
authority. An observed terminal route does not by itself establish hardware HLT.
"""
import hashlib
import re
import struct

from boot_image_binding import symbols
from boot_domain_healthy import exception_bytes


def constructor_functions(kernel, requested):
    """Resolve local functions within this producer's actual linked markers.

    Other objects may legally have local functions with the same names. Keep
    the global-symbol reader strict and bind these locals to their own input.
    """
    assert kernel[:6] == b'\x7fELF\x02\x01'
    offset = struct.unpack_from('<Q',kernel,40)[0]
    stride,count = struct.unpack_from('<HH',kernel,58)
    assert stride == 64 and offset+stride*count <= len(kernel)
    sections = [struct.unpack_from('<IIQQQQIIQQ',kernel,offset+i*stride) for i in range(count)]
    markers, functions = {}, {name:[] for name in requested}
    prefix = 'topal.tail-inputs.boot-domain-constructor.'
    for section in sections:
        if section[1] != 2:
            continue
        assert section[9] == 24 and section[5] % 24 == 0 and section[4]+section[5] <= len(kernel)
        assert section[6] < count
        strings = sections[section[6]]
        assert strings[4]+strings[5] <= len(kernel)
        names = kernel[strings[4]:strings[4]+strings[5]]
        for at in range(section[4],section[4]+section[5],24):
            name,info,_,index,address,length = struct.unpack_from('<IBBHQQ',kernel,at)
            if not index:
                continue
            end = names.find(b'\0',name)
            assert 0 <= name <= end < len(names)
            label = names[name:end].decode()
            if label.startswith(prefix) and label.endswith(('.begin','.end')):
                assert label not in markers
                markers[label] = address
            if label in functions and info & 15 == 2 and length > 0:
                assert index < count and sections[index][2] & 6 == 6
                functions[label].append(dict(address=address,size=length,type=2))
    ranges = []
    for label,start in markers.items():
        if label.endswith('.begin'):
            end = markers[label[:-6]+'.end']
            assert start < end
            ranges.append((start,end))
    result = {}
    for name, candidates in functions.items():
        own = [r for r in candidates if any(lo <= r['address'] < r['address']+r['size'] <= hi for lo,hi in ranges)]
        assert len(own) == 1, 'missing or ambiguous constructor-local function'
        result[name] = own[0]
    return result


def inspect_halt(record):
    """Cross-check the complete read-only QMP exchange, not its passed flag."""
    assert record['passed'] is True and record['debugger_detached'] is True
    assert record['expected_cpu_count'] == 2 and record['samples']
    sent = [row['sent'] for row in record['transcript'] if 'sent' in row]
    received = [row['received'] for row in record['transcript'] if 'received' in row]
    assert all('event' not in row for row in received), 'asynchronous VM state change during halt proof'
    assert received[0]['QMP']['version']['qemu'] == dict(major=10,minor=2,micro=2)
    commands, responses = [dict(execute='qmp_capabilities')], [{}]
    for sample in record['samples']:
        for state in [sample['before'],sample['after']]:
            assert state['running'] is True and state['status'] == 'running'
        assert sorted(c['cpu-index'] for c in sample['cpus']) == [0,1]
        assert all(c['target'] == 'x86_64' and c['thread-id'] > 0 for c in sample['cpus'])
        assert len({c['thread-id'] for c in sample['cpus']}) == 2
        assert [r['cpu'] for r in sample['registers']] == [0,1]
        commands += [dict(execute='query-status'),dict(execute='query-cpus-fast')]
        responses += [sample['before'],sample['cpus']]
        for index,row in enumerate(sample['registers']):
            text = row['monitor']
            cpu = re.search(r'\bCPU#([0-9]+)\b',text)
            halted = re.search(r'\bHLT=([01])\b',text)
            assert cpu and int(cpu.group(1)) == index and halted
            assert row['halted'] == int(halted.group(1))
            commands.append(dict(execute='human-monitor-command',arguments={'command-line':f'info registers {index}'}))
            responses.append(text)
        commands.append(dict(execute='query-status'))
        responses.append(sample['after'])
    for index, command in enumerate(commands,1):
        command['id'] = index
    assert sent == commands
    returns = [row for row in received[1:] if 'event' not in row]
    assert returns == [dict(id=index,**{'return':response}) for index,response in enumerate(responses,1)]
    assert all(row['halted'] == 1 for row in record['samples'][-1]['registers'])
    return dict(passed=True,actual_halted_cpus=2,vm_running_before_and_after=True,
        guest_state_mutation=False,public_source_initialization=False)


def check_terminal_progress(events):
    """Ordering evidence only; full native frame/owner validation remains below.

    A post-ack debugger stop can be absent while another CPU's later complete
    snapshot contains the release-published bit. Actual pre-ack native entries
    for both CPUs, matching immutable records and closed handler code remain
    mandatory; a bit alone never supplies entry.
    """
    assert events and events[-1]['kind']==4 and events[-1]['slot']==1
    entered=acknowledged=post_ack=0
    for ordinal,row in enumerate(events):
        kind,cpu=row['kind'],row['slot']
        assert type(cpu) is int and cpu in [0,1]
        bit=1<<cpu
        mask=row['state']['journal'][7]
        assert type(mask) is int and 0<=mask<=3 and mask&acknowledged==acknowledged
        if kind==2:
            assert entered&bit==0 and mask&bit==0
            # In this AP-fault/BSP-NMI profile, the AP acknowledges itself
            # before dispatching the BSP's notification. Its post-ack stop
            # need not have been recorded, but that causal bit remains required.
            if cpu==0: assert mask==2
            entered|=bit
        elif kind==3:
            assert entered&bit and mask&bit and post_ack&bit==0
            post_ack|=bit
        else:
            assert kind==4 and ordinal==len(events)-1 and entered==mask==3
        assert mask&~entered==0
        acknowledged=mask
    assert entered==acknowledged==3


def inspect(observed, contract, kernel, read, *, source=None, owners=None, user_image=None):
    assert contract['schema'] == 'topal.boot-domain.x86_64/1' and contract['mode'] in [1,2]
    userspace = contract['mode'] == 2
    source_lowering=bool(contract.get('source_lowering'))
    assert contract['kernel_sha256'] == hashlib.sha256(kernel).hexdigest()
    assert contract['public_source_initialization'] is contract['production_qualified'] is False
    assert observed['passed'] is True and len(observed['phases']) == 4
    assert len(observed['domain_calls']) == (2 if source_lowering and userspace else 1)
    assert ('after' in observed['domain_calls'][0]) is userspace
    if source_lowering and userspace:
        assert observed['domain_calls'][1]['operation']==1 and 'after' in observed['domain_calls'][1]
    if userspace:
        assert source['mode'] == 'boot-domain' and owners and user_image
        assert source['image_sha256'] == hashlib.sha256(user_image).hexdigest()
        assert observed['user_entry']['registers']['cs'] == 43
    events = observed['terminal_events']
    check_terminal_progress(events)
    names = ['topal_x86_participant_root_v1','topal_x86_participant_slots_v1',
        'topal_x86_boot_domain_vectors_v1','topal_x86_boot_domain_kernel_probe_v1',
        'p.domain.probe','p.counter','p.read','p.require','p.domain.put']
    definitions = symbols(kernel,names[:4])
    if not userspace:
        definitions.update(constructor_functions(kernel,names[4:]))
    addresses = {name:row['address'] for name,row in definitions.items()}
    bound_names = ['topal_x86_boot_processors_v1','topal_x86_entry_experiment_v1','topal_x86_image_boot_observation_v1']
    bound = {name:row['address'] for name,row in symbols(kernel,bound_names).items()}
    membership = {tuple(c['ptid']) for c in observed['domain_calls'][0]['state_before']['cpus']}
    assert len(membership) == 2
    start = addresses[names[1]]
    first = (2 << 32) | (4096+6)
    complete = events[-1]['state']['journal']
    assert len(complete) == 256 and complete[:9] == [259,first,1,2,3,1,1,3,100000000]
    assert complete[9] > 0 and complete[10:13] == [0,2,1]
    assert complete[20:22] == ([2,0] if userspace else [1,1])
    assert events[-1]['state']['entry'][1] == 4102
    clock = events[-1]['state']['clock']
    assert clock['config'] == 1 and 0 <= clock['counter']-complete[9] < complete[8]
    original_gdt = bytes.fromhex(observed['original_gdt'])
    original_idt = bytes.fromhex(observed['original_idt'])
    checked_frames = checked_owners = 0
    checked_contexts = []
    immutable_records = {}
    for row in events:
        cpu = row['slot']
        state = row['state']
        journal = state['journal']
        assert journal[1] == first and journal[4] == 3 and journal[10] == 0
        assert journal[2:4] == [1,2] and journal[20] == contract['mode']
        assert state['entry'][2:4] == [2,1]
        assert len(state['cpus']) == 2 and {tuple(c['ptid']) for c in state['cpus']} == membership
        assert journal[13:20] == [bound[bound_names[0]],bound[bound_names[1]],start,
            bound[bound_names[2]],state['entry'][6],4275044352,addresses[names[2]]]
        for member, previous in immutable_records.items():
            start_at = 64 if member == 0 else 192
            assert journal[start_at:start_at+32] == previous
        caller = observed['domain_calls'][0]['before']['registers']['rsp']
        returned=[0,0,1,2,1] if source_lowering else [0,0,0,1,1]
        assert state['bridge'] == (returned+[0]*11 if userspace else [caller-48,1,0,0,1]+[0]*11)
        expected_context = observed['user_entry']['context'] if userspace else observed['phases'][3]['context']
        assert state['frame_context'] == expected_context
        assert state['backing']['journal'] == observed['domain_calls'][0]['state_before']['backing']['journal']
        slot = start + cpu*36864
        ex = slot+12288
        current = row['registers']
        bsp_root = observed['user_entry']['active_owners'][1]['start'] if userspace else 1052672
        assert current['cr3'] == (bsp_root if cpu == 0 else addresses[names[0]])
        # The existing process provider enables OSFXSR/OSXMMEXCPT before USER
        # entry; the AP remains in its qualified scalar-only boot context.
        wanted_cr4 = 1568 if userspace and cpu == 0 else 32
        assert current['cr4'] == wanted_cr4 and current['cs'] == 16
        initial_cr0 = observed['domain_calls'][0]['before']['registers']['cr0']
        wanted_cr0 = initial_cr0 | 65536 if userspace and cpu == 0 else initial_cr0 if cpu == 0 else 2147549201
        assert current['cr0'] == wanted_cr0
        low,top = (slot+32768,slot+36864) if cpu == 0 else (slot+28672,slot+32768)
        assert low < current['rsp'] < top
        selected = [c for c in state['cpus'] if c['ptid'] == row['ptid']]
        assert len(selected) == 1
        monitor = selected[0]['monitor'].replace('\r','')
        for label,base,limit in [('GDT',ex,63),('IDT',ex+8192,4095)]:
            match = re.search(r'^'+label+r'=\s*([0-9a-f]+)\s+([0-9a-f]+)',monitor,re.M|re.I)
            assert match and tuple(int(v,16) for v in match.groups()) == (base,limit)
        task = re.search(r'^TR\s*=\s*([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)',monitor,re.M|re.I)
        assert task and tuple(int(v,16) for v in task.groups()) == (48 if cpu==0 else 32,ex+128,103)
        region = state['backing']['regions']['slots']
        data = read(region['file'])
        assert region['start'] == start and len(data) == region['bytes'] == 16*36864
        assert hashlib.sha256(data).hexdigest() == region['sha256']
        for member in range(2):
            expected = exception_bytes(start+member*36864,state['entry'][4],addresses[names[2]],original_gdt,original_idt,member==0)
            assert data[member*36864+12288:member*36864+24576] == expected[:12288]
            checked_owners += 1
        if row['kind'] == 2:
            index = 64 if cpu == 0 else 192
            record = journal[index:index+32]
            vector = 2 if cpu == 0 else 6
            assert record[0:2] == [2,vector] and record[2] == 0
            assert record[3] == top-56
            user_frame = userspace and cpu == 0
            assert record[5] == (43 if user_frame else 16) and record[8] == (35 if user_frame else 24)
            assert record[15:17] == [cpu,first]
            offset = record[3]-start
            frame = struct.unpack('<7Q',data[offset:offset+56])
            assert list(frame) == [record[1],record[2],*record[4:9]]
            if user_frame:
                probe = source['boot_domain']
                assert probe['entry'] <= record[4] < probe['entry']+probe['bytes']
                assert 0x7fe000 <= record[7] < 0x800000
            else:
                assert slot < record[7] < slot+8192
                candidates = names[3:4] if cpu == 1 else names[4:]
                assert any(definitions[name]['address'] <= record[4] < definitions[name]['address']+definitions[name]['size'] for name in candidates)
            checked_frames += 1
            from boot_domain_context import inspect as inspect_context
            checked_contexts.append(inspect_context(record,current,monitor,
                slot=cpu,slot_base=slot,userspace=userspace))
            immutable_records[cpu] = list(record)
        for index,bank in enumerate(row['ordinary_banks']):
            previous = observed['phases'][3]['banks'][index]
            assert all(bank[key] == previous[key] for key in ['token','record','cells'])
            payload = read(bank['file'])
            assert len(payload) == bank['bytes'] == previous['bytes']
            assert hashlib.sha256(payload).hexdigest() == bank['sha256'] == previous['data_sha256']
        if userspace:
            inspect_user_owners(row,observed['user_entry'],owners,source,user_image,read)
    assert checked_frames == 2
    return dict(passed=True,kernel_sha256=contract['kernel_sha256'],native_execution=True,
        actual_kernel_fault=True,actual_terminal_participants=2,checked_frames=checked_frames,
        checked_exception_metadata=checked_owners,source_continuation_executed=userspace,
        current_contexts=checked_contexts,native_current_context_checked=True,
        hardware_halt_verified=False,userspace_interruption_verified=userspace,
        public_source_initialization=False,protected_context=False,production_qualified=False)


def inspect_user_owners(row, entry, owners, source, image, read):
    expected = [owners['bootstrap'],*owners['roles']]
    assert len(row['active_owners']) == len(entry['active_owners']) == len(expected) == 5
    for index,(bank,original,owner) in enumerate(zip(row['active_owners'],entry['active_owners'],expected)):
        assert bank['owner'] == original['owner'] == owner
        assert all(bank[key] == original[key] for key in ['token','record','cells','start','bytes'])
        record,token,cells = bank['record'],bank['token'],bank['cells']
        assert record[:2] == token[:2] and record[3:5] == [owner['count'],owner['alignment']]
        assert record[6:] == [owner['pins'],1] and record[5] > 0
        assert cells[0::3] == [token[1]]*record[3] and cells[1::3] == [record[5]]*record[3]
        assert cells[2::3] == list(range(cells[2],cells[2]+record[3]))
        payload = read(bank['file'])
        assert bank['start'] == cells[2]*4096 and len(payload) == bank['bytes'] == record[3]*4096
        assert hashlib.sha256(payload).hexdigest() == bank['sha256']
        baseline = read(original['file'])
        assert hashlib.sha256(baseline).hexdigest() == original['sha256']
        if index in [0,1,2]:
            def normal(data):
                words = struct.unpack('<'+'Q'*(len(data)//8),data)
                return tuple(word & ~0x60 if word & 1 else word for word in words)
            assert normal(payload) == normal(baseline)
        elif index == 3:
            assert payload == baseline
        else:
            signal = source['boot_domain']['signal']
            assert int.from_bytes(baseline[:8],'little') != signal
            assert int.from_bytes(payload[:8],'little') == signal
    root,stack = row['active_owners'][1],row['active_owners'][4]
    journal = row['state']['journal']
    assert journal[22:25] == [root['start'],stack['start']+4096,1]
    assert entry['registers']['cr3'] == root['start']
    probe = source['boot_domain']
    assert entry['registers']['rip'] == probe['entry']
    assert probe['signal_virtual'] == 0x7fe000
    phoff = struct.unpack_from('<Q',image,32)[0]
    stride,count = struct.unpack_from('<HH',image,54)
    assert stride == 56 and phoff+stride*count <= len(image)
    matches=[]
    for index in range(count):
        kind,flags,offset,virtual,_,filesz,_,_ = struct.unpack_from('<IIQQQQQQ',image,phoff+stride*index)
        if kind == 1 and virtual <= probe['entry'] and probe['entry']+probe['bytes'] <= virtual+filesz:
            assert flags & 1 and offset+filesz <= len(image)
            begin=offset+probe['entry']-virtual
            matches.append(image[begin:begin+probe['bytes']])
    assert len(matches) == 1
    live_image = read(row['active_owners'][3]['file'])
    offset = probe['entry']-0x400000
    assert live_image[offset:offset+probe['bytes']] == matches[0]
