"""Selected terminal-record replay. No snapshot creates live kernel authority.

This module is not a VM runner. Healthy continuation and rejected-context replay
have separate obligations; neither can be substituted for the terminal cases.
"""
import hashlib
import re
import struct

from boot_domain_healthy import exception_bytes
from boot_domain_process_producer import check_bsp_first_progress
from boot_domain_provider_context import inspect_frame_context, inspect_owners, inspect_syscall, stack_window, syscall_stack_window
from boot_image_binding import symbols
from boot_participant_source_lowering import loaded


def owned_functions(kernel, role, requested):
    """Resolve local functions only inside the actual linked component markers."""
    assert kernel[:6] == b'\x7fELF\x02\x01'
    offset = struct.unpack_from('<Q', kernel, 40)[0]
    stride, count = struct.unpack_from('<HH', kernel, 58)
    assert stride == 64 and offset + stride * count <= len(kernel)
    sections = [struct.unpack_from('<IIQQQQIIQQ', kernel, offset + i * stride)
                for i in range(count)]
    prefix = 'topal.tail-inputs.' + role + '.'
    markers, candidates = {}, {name: [] for name in requested}
    for section in sections:
        if section[1] != 2:
            continue
        assert section[9] == 24 and section[5] % 24 == 0 and section[6] < count
        assert section[4] + section[5] <= len(kernel)
        strings = sections[section[6]]
        assert strings[4] + strings[5] <= len(kernel)
        names = kernel[strings[4]:strings[4] + strings[5]]
        for at in range(section[4], section[4] + section[5], 24):
            name, info, _, index, address, size = struct.unpack_from('<IBBHQQ', kernel, at)
            if index == 0:
                continue
            end = names.find(b'\0', name)
            assert 0 <= name <= end < len(names)
            label = names[name:end].decode()
            if label.startswith(prefix) and label.endswith(('.begin', '.end')):
                assert label not in markers
                markers[label] = address
            if label in candidates and info & 15 == 2 and size > 0:
                assert index < count and sections[index][2] & 6 == 6
                candidates[label].append(dict(address=address, size=size))
    ranges = []
    for label, start in markers.items():
        if label.endswith('.begin'):
            end = markers[label[:-6] + '.end']
            assert start < end
            ranges.append((start, end))
    assert ranges
    result = {}
    for name, choices in candidates.items():
        own = [item for item in choices if any(
            low <= item['address'] < item['address'] + item['size'] <= high
            for low, high in ranges)]
        assert len(own) == 1, ('missing or ambiguous selected component function', role, name)
        result[name] = own[0]
    return result


def inspect_source_calls(observed, site, kernel):
    """Actual call/return observations, independent of console markers."""
    selected = site['selection']
    expected = [0, 1, 1] if selected == 0 else [0] if selected == 3 else [0, 1]
    calls = observed['domain_calls']
    assert [row['operation'] for row in calls] == expected
    facts = symbols(kernel, ['topal_x86_participant_continuation_call_v1',
                             'topal_x86_participant_continuation_return_v1'])
    bridge = facts['topal_x86_participant_continuation_call_v1']['address']
    returned = facts['topal_x86_participant_continuation_return_v1']['address']
    membership = {tuple(cpu['ptid']) for cpu in calls[0]['state_before']['cpus']}
    assert len(membership) == 2 and tuple(calls[0]['ptid']) in membership
    for ordinal, row in enumerate(calls):
        assert row['ordinal'] == ordinal and row['ptid'] == calls[0]['ptid']
        if ordinal < 2:
            assert row['return_pc'] == site['source_calls'][ordinal]['return_pc']
        else:
            body = loaded(kernel, row['return_pc'] - 5, 5)
            assert body[0] == 0xe8
            assert row['return_pc'] + struct.unpack_from('<i', body, 1)[0] == bridge
        assert row['before']['registers']['cs'] == 16
        has_return = selected != 3
        assert all((key in row) == has_return for key in
                   ['result', 'return_site', 'after', 'state_after'])
        if has_return:
            assert row['result'] == 1 and row['return_site'] == returned
            assert row['before']['registers'] == row['after']['registers']
            state = row['state_after']
            assert state['bridge'] == [0, 0, row['operation'], ordinal + 1, 1] + [0] * 11
            assert state['journal'][:9] == [1, 0, 1, 2, 3, 0, 0, 0, 100000000]
            assert state['journal'][12] == 1 and state['journal'][20] == 2
            assert state['entry'][:4] == [8590131204, 0, 2, 1]
            assert state['backing']['journal'] == calls[0]['state_before']['backing']['journal']
    return dict(source_calls_checked=True, observed_operations=expected,
                native_execution=False, live_authority=False)


def inspect_support(state, observed, contract, addresses, read):
    """Same retained support identity and complete owned exception metadata."""
    initial = observed['domain_calls'][0]['state_before']
    assert state['backing']['journal'] == initial['backing']['journal']
    assert state['entry'][2:4] == [2, 1]
    membership = {tuple(cpu['ptid']) for cpu in initial['cpus']}
    assert len(state['cpus']) == 2
    assert {tuple(cpu['ptid']) for cpu in state['cpus']} == membership and len(membership) == 2
    region = state['backing']['regions']['slots']
    expected_region = contract['continuation']['backing']['regions']['slots']
    base = addresses['topal_x86_participant_slots_v1']
    assert region['start'] == expected_region['start'] == base
    data = read(region['file'])
    assert len(data) == region['bytes'] == expected_region['bytes'] == 16 * 36864
    assert hashlib.sha256(data).hexdigest() == region['sha256']
    gdt, idt = (bytes.fromhex(observed[key]) for key in ['original_gdt', 'original_idt'])
    for member in range(2):
        expected = exception_bytes(base + member * 36864, state['entry'][4],
                                   addresses['topal_x86_boot_domain_vectors_v1'], gdt, idt, member == 0)
        offset = member * 36864 + 12288
        assert data[offset:offset + 12288] == expected[:12288]
    return data


def inspect_retained_state(state, observed, contract, addresses, read):
    """Support plus every ordinary bank retained during selected failure."""
    data = inspect_support(state, observed, contract, addresses, read)
    previous = observed['phases'][3]['banks']
    assert len(state['ordinary_banks']) == len(previous)
    for bank, original in zip(state['ordinary_banks'], previous):
        assert all(bank[key] == original[key] for key in ['token', 'record', 'cells'])
        assert bank['start'] == original['base']
        payload = read(bank['file'])
        assert len(payload) == bank['bytes'] == original['bytes']
        assert hashlib.sha256(payload).hexdigest() == bank['sha256'] == original['data_sha256']
    return data


def inspect_support_origin(observed, contract, kernel, layout, read):
    """Whole static backing provenance in the four pre-entry preparation phases."""
    from participant_backing import CAPACITY, ISSUER, NAMES, STRIDE, check_storage, loaded_bytes
    from boot_processors import processors
    from retained_image_tables import owner
    from inactive_image_tables import encode, page_count
    backing = contract['continuation']['backing']
    expected = dict(schema='topal.boot-participant-backing.x86_64/1',
        kernel_sha256=hashlib.sha256(kernel).hexdigest(), issuer='linked-static-boot-domain',
        issuer_tag=ISSUER, generation=1, pins=1, lifetime='kernel', capacity=CAPACITY,
        slot_bytes=STRIDE, stack_bytes=8192, mailbox_offset=8192, mailbox_bytes=4096,
        exception_offset=12288, exception_bytes=24576,
        bootstrap_root_backing=[[0x101000, 12288], [0x107000, 4096]],
        processor_startup=False, participant_arrival=False, root_activation=False,
        protected_context=False, production_qualified=False)
    assert set(backing) == set(expected) | {'regions'}
    assert all(backing[key] == value and type(backing[key]) is type(value)
               for key, value in expected.items())
    assert layout['kernel_sha256'] == expected['kernel_sha256']
    first = observed['phases'][0]
    boot = first['boot_registers']
    assert [0, boot[19]] in first['reservations']
    regions = backing['regions']
    assert set(regions) == set(NAMES)
    facts = symbols(kernel, [item[0] for item in NAMES.values()])
    extents = []
    for role, (name, length, alignment) in NAMES.items():
        start, end = facts[name]['address'], facts[name]['address'] + length
        assert facts[name]['size'] == length and facts[name]['type'] == 1
        assert regions[role] == dict(symbol=name, start=start, bytes=length, alignment=alignment)
        assert all(type(regions[role][key]) is int for key in ['start', 'bytes', 'alignment'])
        assert start % alignment == 0 and 0x200000 <= start < end <= boot[19] <= boot[17] < boot[18]
        assert any(span['role'] == 'mutable' and span['start'] <= start and end <= span['end']
                   for span in layout['spans'])
        assert loaded_bytes(kernel, start, length) == bytes(length)
        assert any(kind == 1 and low <= start and end <= high for low, high, kind in first['firmware_claims'])
        assert all(kind == 1 or low == high or end <= low or high <= start
                   for low, high, kind in first['firmware_claims'])
        assert all(end <= low or high <= start for low, high in extents)
        extents.append((start, end))
    fact = first['processor_snapshot']['madt']
    madt = read(fact['file'])
    assert len(madt) == fact['bytes'] and hashlib.sha256(madt).hexdigest() == fact['sha256']
    inventory = first['processor_registers']
    rows, enabled = processors(madt, inventory[11])
    assert len(rows) == enabled == inventory[12] == inventory[13] == 2
    assert [inventory[32 + i * 4:36 + i * 4] for i in range(2)] == rows
    root, slots = regions['root']['start'], regions['slots']['start']
    identity = [1, ISSUER, 1, 1, 1, root, 16384, slots, CAPACITY * STRIDE,
        STRIDE, CAPACITY, 2, inventory[11], boot[16], boot[19], boot[17], boot[18],
        0x101000, 12288, 0x107000, 4096] + [0] * 11
    pages = page_count(layout)
    for number, phase in enumerate(observed['phases'][:4]):
        assert phase['context'] == first['context'] and phase['controls'] == first['controls']
        capture = phase['participant_backing']
        assert capture['journal_start'] == regions['journal']['start']
        assert capture['journal'] == (identity if number == 3 else [0] * 32)
        assert set(capture['regions']) == {'root', 'slots'}
        data = {}
        for role in ['root', 'slots']:
            region = capture['regions'][role]
            assert region['start'] == regions[role]['start'] and region['bytes'] == regions[role]['bytes']
            assert region['file'] == f'participant-table-{number}-{role}.bin'
            data[role] = read(region['file'])
            assert len(data[role]) == region['bytes'] and hashlib.sha256(data[role]).hexdigest() == region['sha256']
        check_storage(data['root'], data['slots'], root, slots, rows, number == 3)
        assert len(phase['banks']) == len(first['banks']) == 3
        for index, bank in enumerate(phase['banks']):
            assert bank['bytes'] == (pages if index < 2 else 1) * 4096
            owner(bank, first['banks'][index], phase['context'], True)
            assert all(bank['base'] + bank['bytes'] <= low or high <= bank['base'] for low, high in extents)
            assert not bank['base'] <= phase['controls']['cr3'] < bank['base'] + bank['bytes']
            payload = read(bank['data'])
            assert bank['data'] == f'bank-{number}-{index}.bin'
            assert len(payload) == bank['bytes'] and hashlib.sha256(payload).hexdigest() == bank['data_sha256']
            if number == 0:
                expected_data = b''.join((6510615555426900570 ^ bank['base'] ^ at).to_bytes(8, 'little')
                    for at in range(bank['bytes'] // 8))
            elif number in [2, 3] and index < 2:
                expected_data = encode(layout, bank['base'], first['journal'][10] if index == 1 else None)
            else:
                expected_data = bytes(bank['bytes'])
            assert payload == expected_data
    return dict(initial_support_origin_checked=True, captured_phases=4, participants=2,
                live_authority=False, native_execution=False)


def inspect_initial_boot(observed, boot_contract, domain_contract, layout, kernel, boot_image, read):
    """Replay the explicitly bounded initial window; no later-lifetime claim."""
    from boot_image_binding import inspect as inspect_boot
    from boot_processors import inspect as inspect_processors
    assert len(observed['phases']) in [4, 7]
    assert [phase['phase'] for phase in observed['phases'][:4]] == list(range(4))
    initial = dict(observed, phases=observed['phases'][:4])
    return dict(boot=inspect_boot(initial, boot_contract, kernel, boot_image, read),
                processors=inspect_processors(initial, read), captured_phases=[0, 1, 2, 3],
                support=inspect_support_origin(initial, domain_contract, kernel, layout, read),
                scope='Initial boot/firmware window only; later domain and lifetime checks are separate',
                native_execution=False, live_authority=False)


def inspect_healthy(observed, contract, kernel, site, read, *, layout, boot_contract, owners):
    """Complete ordinary retirement plus unchanged retained domain support."""
    from retained_image_tables import inspect as inspect_retirement
    assert site['selection'] == contract['provider_failure']['selection'] == 0
    assert contract['schema'] == 'topal.boot-domain.provider-fatal.x86_64/1' and contract['mode'] == 2
    assert contract['kernel_sha256'] == site['kernel_sha256'] == hashlib.sha256(kernel).hexdigest()
    assert contract['public_source_initialization'] is contract['production_qualified'] is False
    assert observed['passed'] is True and observed['target_state_injected'] is False
    assert all(not observed.get(name) for name in ['provider_abort', 'terminal_events',
        'context_rejection', 'early_ap', 'process_entry', 'application_syscall', 'kernel_failure_site'])
    inspect_source_calls(observed, site, kernel)
    ordinary = inspect_retirement(observed, layout, boot_contract, owners, read)
    names = ['topal_x86_participant_slots_v1', 'topal_x86_boot_domain_vectors_v1',
             'topal_x86_boot_processors_v1', 'topal_x86_entry_experiment_v1',
             'topal_x86_image_boot_observation_v1']
    addresses = {name: item['address'] for name, item in symbols(kernel, names).items()}
    for ordinal, row in enumerate(observed['domain_calls']):
        state = row['state_after']
        journal = [0] * 256
        journal[:9] = [1, 0, 1, 2, 3, 0, 0, 0, 100000000]
        journal[12:21] = [1, addresses[names[2]], addresses[names[3]], addresses[names[0]],
                          addresses[names[4]], state['entry'][6], 4275044352, addresses[names[1]], 2]
        if ordinal == 2:
            last = observed['retention_events'][-1]['ordinary_owners']
            journal[22:25] = [last[1]['base'], last[4]['base'] + 4096, 1]
        assert state['journal'] == journal
        data = inspect_support(state, observed, contract, addresses, read)
        for member in range(2):
            offset = member * 36864 + 12288
            expected = exception_bytes(addresses[names[0]] + member * 36864,
                state['entry'][4], addresses[names[1]], bytes.fromhex(observed['original_gdt']),
                bytes.fromhex(observed['original_idt']), member == 0)
            assert data[offset:offset + 24576] == expected
    return dict(healthy_retention_checked=True, ordinary_retirement=ordinary,
                bridge_returns=3, complete_protocol=False, native_execution=False,
                live_authority=False, production_qualified=False)


def inspect_terminal(observed, contract, kernel, site, resource, read, *,
                     owners=None, image=None, application=None):
    """Replay selected BSP-first terminal cases; VM/session/halt proof is separate."""
    selected = site['selection']
    assert selected in [1, 2, 3]
    assert contract['schema'] == 'topal.boot-domain.provider-fatal.x86_64/1'
    assert contract['provider_failure']['selection'] == selected and contract['mode'] == 2
    assert contract['public_source_initialization'] is contract['production_qualified'] is False
    assert contract['kernel_sha256'] == site['kernel_sha256'] == hashlib.sha256(kernel).hexdigest()
    assert observed['passed'] is True and len(observed['phases']) == 4
    assert [row['phase'] for row in observed['phases']] == list(range(4))
    assert observed['target_state_injected'] is False
    inspect_source_calls(observed, site, kernel)
    events = observed['terminal_events']
    check_bsp_first_progress(events, unready_peer=selected == 3)
    names = ['topal_x86_participant_root_v1', 'topal_x86_participant_slots_v1',
             'topal_x86_boot_domain_vectors_v1', 'topal_x86_boot_processors_v1',
             'topal_x86_entry_experiment_v1', 'topal_x86_image_boot_observation_v1']
    addresses = {name: item['address'] for name, item in symbols(kernel, names).items()}
    base = addresses[names[1]]
    runtime = owned_functions(kernel, 'boot-domain-syscall-runtime',
        ['d.send', 'd.park', 'd.counter', 'd.read', 'd.time_ok', 'topal_x86_boot_domain_abort_v1'])
    constructor = owned_functions(kernel, 'boot-domain-syscall-constructor', ['p.park'])
    reason = 1001 if selected == 3 else 30201 if selected == 1 else 30202
    first = (1 << 32) | reason
    abort = observed['provider_abort']
    assert abort['reason'] == abort['context']['registers']['rdi'] == reason
    assert abort['ptid'] == observed['domain_calls'][0]['ptid']
    abort_regs = abort['context']['registers']
    assert abort_regs['rip'] == runtime['topal_x86_boot_domain_abort_v1']['address']
    boot_controls = observed['phases'][0]['controls']
    boot_efer = observed['phases'][0]['boot_registers'][4]
    if selected in [1, 3]:
        assert abort_regs['cr3'] == 0x101000
        assert abort_regs['cr0'] == boot_controls['cr0'] and abort_regs['cr4'] == boot_controls['cr4']
    if selected == 1:
        assert abort['return_pc'] == site['retained_bootstrap_boundary'] + 10
        assert any(row['return_pc'] == abort['return_pc'] for row in site['bootstrap_failures'])
        assert resource['start'] <= abort_regs['rsp'] < resource['end'] and abort_regs['rsp'] % 8 == 0
    elif selected == 3:
        early = observed['early_ap']
        assert early['ptid'] != abort['ptid']
        assert tuple(early['ptid']) in {tuple(cpu['ptid']) for cpu in events[0]['state']['cpus']}
        target = symbols(kernel, ['topal_x86_boot_participant_target_v1'])['topal_x86_boot_participant_target_v1']
        regs = early['context']['registers']
        assert regs['rip'] == target['address'] and regs['rsi'] == 1 and regs['cs'] == 16
        # The retained trampoline explicitly clears NW before protected entry,
        # keeps CD set and later enables PG/WP. This is before p.target can
        # normalize cache controls or publish readiness; bind that exact state.
        assert regs['cr3'] == addresses[names[0]] and regs['cr0'] == 0xc0010011
        assert regs['cr4'] == 32 and regs['ss'] == 24 and regs['eflags'] & 0x700 == 0
        assert regs['rdi'] == base + 36864 and regs['rsp'] == regs['rdi'] + 8192 - 8
        efer = re.search(r'\bEFER=([0-9a-f]+)', early['context']['monitor'], re.I)
        assert efer and int(efer.group(1), 16) == 0x500
        assert early['state']['journal'][4] == 1 and early['state']['journal'][7] == 0
        assert base <= abort_regs['rsp'] < base + 8192
    else:
        assert owners and image and application
        inspect_syscall(observed, site, owners, image, application, resource, read)
    final = events[-1]['state']['journal']
    assert len(final) == 256
    assert final[:9] == [257 if selected == 3 else 259, first, 1, 2,
                         1 if selected == 3 else 3, 0 if selected == 3 else 2,
                         0 if selected == 3 else 2, 1 if selected == 3 else 3, 100000000]
    assert final[9] > 0 and final[10:13] == [4 if selected == 3 else 0, 1, 1]
    clock = events[-1]['state']['clock']
    assert clock['config'] == 1 and clock['counter'] >= final[9]
    if selected != 3:
        assert clock['counter'] - final[9] < final[8]
    immutable, contexts = {}, []
    for row in events:
        cpu, state, current = row['slot'], row['state'], row['registers']
        journal = state['journal']
        assert len(journal) == 256 and journal[1:5] == [first, 1, 2, 1 if selected == 3 else 3]
        assert journal[0] == (259 if row['kind'] == 4 else 257)
        assert journal[5] in [0, 2] and journal[6] in [0, 2] and journal[6] & ~journal[5] == 0
        assert journal[10] == (4 if row['kind'] == 5 else 0) and journal[11] in [0, 1]
        assert journal[8] == 100000000 and journal[12] == 1 and journal[20] == 2
        assert journal[13:20] == [addresses[names[3]], addresses[names[4]], base,
                                  addresses[names[5]], state['entry'][6], 4275044352, addresses[names[2]]]
        assert state['entry'][0] & 256 and state['entry'][1] == reason
        assert journal[21] == 0
        assert journal[25:64] == [0] * 39
        assert journal[96:160] == journal[192:256] == [0] * 64
        for member, record in immutable.items():
            start = 64 + member * 96
            assert journal[start:start + 32] == record
        if selected == 3:
            assert journal[160:256] == [0] * 96
            # Initialization never reached p.c.snapshot(true) or returned: the
            # loan stays live and the completed-call/snapshot fields stay zero.
            assert state['bridge'] == [observed['domain_calls'][0]['before']['registers']['rsp'] - 48,
                                       1, 0, 0, 0] + [0] * 11
        else:
            assert state['bridge'] == [0, 0, 1, 2, 1] + [0] * 11
        data = inspect_retained_state(state, observed, contract, addresses, read)
        slot = base + cpu * 36864
        assert current['cs'] == 16 and slot + 32768 < current['rsp'] < slot + 36864
        assert current['eflags'] & 0x700 == 0
        actor = [item for item in state['cpus'] if item['ptid'] == row['ptid']]
        assert len(actor) == 1
        assert (row['ptid'] == abort['ptid']) == (cpu == 0)
        if cpu == 0:
            assert current['cr0'] == abort_regs['cr0'] and current['cr3'] == abort_regs['cr3']
            assert current['cr4'] == abort_regs['cr4']
        else:
            assert current['cr0'] == 0x80010011 and current['cr3'] == addresses[names[0]]
            assert current['cr4'] == 32
        if row['kind'] == 2:
            index = 64 + cpu * 96
            record = journal[index:index + 32]
            assert record[:4] == [2, 2, 0, slot + 36864 - 56]
            assert record[5] == 16 and record[8] == 24 and record[15:17] == [cpu, first]
            assert record[6] & 0x700 == 0
            offset = record[3] - base
            assert list(struct.unpack_from('<7Q', data, offset)) == [record[1], record[2], *record[4:9]]
            functions = runtime.values() if cpu == 0 else constructor.values()
            assert any(fun['address'] <= record[4] < fun['address'] + fun['size'] for fun in functions)
            if cpu == 1 or selected == 3:
                assert slot <= record[7] < slot + 8192
            elif selected == 1:
                assert resource['start'] <= record[7] < resource['end'] and record[7] % 8 == 0
            else:
                syscall_stack_window(resource, state['controller'][1], record[7])
            contexts.append(inspect_frame_context(record, current, actor[0]['monitor'], slot=cpu,
                slot_base=slot, purpose=4 if cpu == 0 and selected == 2 else 1 if cpu == 0 else 2))
            assert record[12] == (0xd00 if cpu == 1 else boot_efer | 2049 if selected == 2 else boot_efer)
            immutable[cpu] = list(record)
        if selected == 2:
            reference = observed['application_syscall']['state']
            assert state['controller'] == observed['provider_abort']['state']['controller']
            assert state['frame_context'] == reference['frame_context']
            inspect_owners(state, reference, owners, image, application, read)
            assert journal[22:25] == [state['active_owners'][1]['start'],
                                      state['active_owners'][4]['start'] + 4096, 1]
        else:
            assert journal[22:25] == [0, 0, 0]
            assert state['frame_context'] == observed['phases'][3]['context']
    assert set(immutable) == ({0} if selected == 3 else {0, 1})
    return dict(terminal_records_checked=True, context_records=contexts,
                actual_entry_records=len(immutable), pending_mask=2 if selected == 3 else 0,
                complete_protocol=selected != 3, hardware_halt_verified=False,
                native_execution=False, live_authority=False, production_qualified=False)


def inspect_rejected(observed, contract, kernel, site, resource, read, *, owners, image, application):
    """A foreign root cannot produce a local record, acknowledgment or coordinator."""
    assert site['selection'] == contract['provider_failure']['selection'] == 4
    assert contract['schema'] == 'topal.boot-domain.provider-fatal.x86_64/1' and contract['mode'] == 2
    assert contract['public_source_initialization'] is contract['production_qualified'] is False
    assert contract['kernel_sha256'] == site['kernel_sha256'] == hashlib.sha256(kernel).hexdigest()
    assert observed['passed'] is True and observed['target_state_injected'] is False
    assert [phase['phase'] for phase in observed['phases']] == list(range(4))
    assert not observed.get('terminal_events')
    inspect_source_calls(observed, site, kernel)
    inspect_syscall(observed, site, owners, image, application, resource, read)
    rejection = observed['context_rejection']
    assert rejection['slot'] == 0 and rejection['vector'] == 2
    assert rejection['ptid'] == observed['provider_abort']['ptid']
    names = ['topal_x86_participant_slots_v1', 'topal_x86_boot_domain_vectors_v1',
             'topal_x86_boot_processors_v1', 'topal_x86_entry_experiment_v1',
             'topal_x86_image_boot_observation_v1']
    addresses = {name: item['address'] for name, item in symbols(kernel, names).items()}
    base = addresses[names[0]]
    state = rejection['state']
    journal = state['journal']
    first = (1 << 32) | 30202
    assert len(journal) == 256 and journal[:13] == [257, first, 1, 2, 3, 0, 0, 0, 100000000, 0, 0, 0, 1]
    assert journal[13:20] == [addresses[names[2]], addresses[names[3]], base,
                              addresses[names[4]], state['entry'][6], 4275044352, addresses[names[1]]]
    assert journal[20:22] == [2, 0] and journal[25:] == [0] * 231
    assert state['entry'][0] & 256 and state['entry'][1:4] == [30202, 2, 1]
    assert state['bridge'] == [0, 0, 1, 2, 1] + [0] * 11
    current = rejection['context']['registers']
    assert current['cr3'] == 0x101000 != state['active_owners'][1]['start']
    controls = observed['phases'][0]['controls']
    assert current['cr0'] == controls['cr0'] | 65536 and current['cr4'] == controls['cr4'] | 1536
    assert current['cs'] == 16 and current['ss'] == 0 and current['eflags'] & 0x700 == 0
    assert base + 32768 < current['rsp'] < base + 36864
    selected = [cpu for cpu in state['cpus'] if cpu['ptid'] == rejection['ptid']]
    assert len(selected) == 1
    monitor = rejection['context']['monitor'].replace('\r', '')
    assert monitor == selected[0]['monitor'].replace('\r', '')
    for label, wanted in [('GDT', (base + 12288, 63)), ('IDT', (base + 20480, 4095))]:
        match = re.search(r'^' + label + r'=\s*([0-9a-f]+)\s+([0-9a-f]+)', monitor, re.M | re.I)
        assert match and tuple(int(value, 16) for value in match.groups()) == wanted
    task = re.search(r'^TR\s*=\s*([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)', monitor, re.M | re.I)
    assert task and tuple(int(value, 16) for value in task.groups()) == (48, base + 12416, 103)
    efer = re.search(r'\bEFER=([0-9a-f]+)', monitor, re.I)
    assert efer and int(efer.group(1), 16) == observed['phases'][0]['boot_registers'][4] | 2049
    frame = rejection['frame_words']
    assert len(frame) == 7 and frame[:2] == [2, 0] and frame[3] == 16 and frame[6] == 24
    assert frame[4] & 0x700 == 0 and rejection['frame'] == base + 36864 - 56
    data = inspect_retained_state(state, observed, contract, addresses, read)
    assert list(struct.unpack_from('<7Q', data, rejection['frame'] - base)) == frame
    runtime = owned_functions(kernel, 'boot-domain-syscall-runtime',
        ['d.send', 'd.park', 'd.counter', 'd.read', 'd.time_ok', 'topal_x86_boot_domain_abort_v1'])
    assert any(fun['address'] <= frame[2] < fun['address'] + fun['size'] for fun in runtime.values())
    assert runtime['topal_x86_boot_domain_abort_v1']['address'] == observed['provider_abort']['context']['registers']['rip']
    syscall_stack_window(resource, state['controller'][1], frame[5])
    reference = observed['application_syscall']['state']
    assert state['frame_context'] == reference['frame_context']
    assert state['controller'] == observed['provider_abort']['state']['controller']
    inspect_owners(state, reference, owners, image, application, read)
    assert journal[22:25] == [state['active_owners'][1]['start'], state['active_owners'][4]['start'] + 4096, 1]
    return dict(rejected_context_checked=True, actual_entry_records=0, pending_mask=3,
                complete_protocol=False, admitted_coordinator=False, hardware_halt_verified=False,
                native_execution=False, live_authority=False, production_qualified=False)
