"""Independent inactive storage reader; no native or ownership authority.

TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-PHASE-001. Only our generated artifacts
are inspected. Structural controls alter in-memory copies, never VM files.
"""
from copy import deepcopy
import hashlib
import json
import struct

SYMBOL = 'topal_x86_returned_phase_storage_v1'
RESERVATION = 'topal_x86_kernel_reservation_end_v1'
ROLE = 'image-tables-domain'
BYTES, WORDS, ALIGN = 256, 32, 64
FLAGS = ['native_execution', 'live_ownership_certified', 'phase_initialized',
         'writers_qualified', 'current_mapping_qualified', 'runtime_qualified']


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bounded(data, start, count):
    assert type(start) is int and type(count) is int and 0 <= start <= len(data)
    assert 0 <= count <= len(data) - start
    return data[start:start + count]


def string(data, offset):
    assert 0 <= offset < len(data)
    end = data.find(b'\0', offset)
    assert end >= offset
    return data[offset:end].decode('utf-8')


def elf(data, kind):
    assert bounded(data, 0, 7) == b'\x7fELF\x02\x01\x01'
    assert struct.unpack_from('<HHI', data, 16) == (kind, 62, 1)
    assert struct.unpack_from('<H', data, 52)[0] == 64
    shoff = struct.unpack_from('<Q', data, 40)[0]
    stride, count, names = struct.unpack_from('<HHH', data, 58)
    assert stride == 64 and 0 < count < 65536 and 0 < names < count
    bounded(data, shoff, stride * count)
    sections = []
    for index in range(count):
        at = shoff + index * stride
        raw = struct.unpack_from('<IIQQQQIIQQ', data, at)
        sections.append(dict(zip(['name_offset', 'kind', 'flags', 'address', 'offset',
            'bytes', 'link', 'info', 'alignment', 'entry_bytes'], raw), index=index, header=at))
    table = sections[names]
    assert table['kind'] == 3
    section_names = bounded(data, table['offset'], table['bytes'])
    for section in sections:
        section['name'] = string(section_names, section['name_offset'])
        if section['kind'] != 8:
            bounded(data, section['offset'], section['bytes'])
    symbols = []
    for section in sections:
        if section['kind'] != 2:
            continue
        assert section['entry_bytes'] == 24 and section['bytes'] % 24 == 0
        assert 0 <= section['link'] < count
        strings = sections[section['link']]
        assert strings['kind'] == 3
        symbol_names = bounded(data, strings['offset'], strings['bytes'])
        for at in range(section['offset'], section['offset'] + section['bytes'], 24):
            name, info, other, index, value, size = struct.unpack_from('<IBBHQQ', data, at)
            if index == 0:
                continue
            symbols.append(dict(name=string(symbol_names, name), kind=info & 15,
                section=index, address=value, bytes=size, entry=at))
    loads = []
    phoff = struct.unpack_from('<Q', data, 32)[0]
    stride, count = struct.unpack_from('<HH', data, 54)
    if count:
        assert stride == 56
        bounded(data, phoff, count * stride)
        for index in range(count):
            at = phoff + index * stride
            raw = struct.unpack_from('<II6Q', data, at)
            if raw[0] == 1:
                load = dict(zip(['kind', 'flags', 'offset', 'address', 'physical',
                    'file_bytes', 'bytes', 'alignment'], raw), header=at)
                bounded(data, load['offset'], load['file_bytes'])
                assert load['file_bytes'] <= load['bytes']
                loads.append(load)
    return dict(sections=sections, symbols=symbols, loads=loads)


def one(rows):
    assert len(rows) == 1
    return rows[0]


def symbol(parsed, name):
    return one([s for s in parsed['symbols'] if s['name'] == name])


def source_object(parsed):
    value = symbol(parsed, SYMBOL)
    assert value['kind'] == 1 and value['bytes'] == BYTES
    assert 0 < value['section'] < len(parsed['sections'])
    section = parsed['sections'][value['section']]
    assert section['kind'] == 8 and section['flags'] == 3
    assert section['alignment'] >= ALIGN and section['alignment'] & (section['alignment'] - 1) == 0
    offset = value['address'] - section['address']
    assert 0 <= offset and offset + BYTES <= section['bytes'] and offset % ALIGN == 0
    return value, section, offset


def read_artifacts(build):
    raw = {key: (build / path).read_bytes() for key, path in dict(
        kernel='kernel.elf', component='linked-inputs/image-tables-domain.o',
        original='image-tables-domain.o', boot='bzImage', llvm='image-tables-domain.ll').items()}
    metadata = {key: json.loads((build / path).read_text()) for key, path in dict(
        contract='boot-domain-contract.json', plan='image-tables-plan-binding.json',
        linked='linked-inputs.json', private='private-image-binding.json',
        boot_binding='kernel-image-boot-binding.json').items()}
    return raw, metadata


def inspect(raw, metadata):
    contract, plan = metadata['contract'], metadata['plan']
    assert contract['schema'] == 'topal.boot-domain.returned-storage-fixture.x86_64/1'
    resource = contract['returned_resource']
    assert resource['schema'] == 'topal.boot-domain.returned-storage.x86_64/1'
    assert resource['descriptive_only'] is True and all(resource[key] is False for key in FLAGS)
    assert resource['initial_words'] == [0] * WORDS
    assert plan['returned_resource'] is True and plan['matched_final_partition_and_template'] is True
    assert plan['production_qualified'] is plan['protected_context'] is False
    sha = digest(raw['kernel'])
    assert resource['kernel_sha256'] == contract['kernel_sha256'] == plan['kernel_sha256'] == sha
    assert resource['component_sha256'] == digest(raw['component'])
    layout = plan['layout']
    assert layout['schema'] == 'topal.kernel-image-layout.x86_64/1' and layout['kernel_sha256'] == sha
    assert layout == metadata['private']['layout']
    binding = metadata['boot_binding']
    assert binding['kernel_sha256'] == sha and binding['boot_image_sha256'] == digest(raw['boot'])
    assert binding['production_qualified'] is binding['protected_context'] is False
    original = elf(raw['original'], 1)
    component = elf(raw['component'], 1)
    kernel = elf(raw['kernel'], 2)
    old_symbol, old_section, old_offset = source_object(original)
    src, section, offset = source_object(component)
    assert old_symbol['address'] == src['address'] and old_offset == offset
    assert all(old_section[k] == section[k] for k in ['kind', 'flags', 'bytes', 'alignment'])
    original_row = one([r for r in metadata['private']['original_inputs'] if r['file'] == ROLE + '.o'])
    assert original_row['sha256'] == digest(raw['original'])
    owner = one([r for r in metadata['linked'] if r['role'] == ROLE])
    assert owner['sha256'] == digest(raw['component'])
    allocation = one([r for r in owner['sections'] if r['name'] == old_section['name']])
    assert allocation['bytes'] == section['bytes'] and allocation['alignment'] == section['alignment']
    assert allocation['flags'] == 3 and allocation['zero'] is True
    marker = allocation['marker']
    assert marker.startswith('topal.tail-inputs.' + ROLE + '.')
    assert section['name'] == '.bss.' + marker
    assert resource['allocation'] == dict(role=ROLE, marker=marker,
        source_section=old_section['name'], source_offset=offset)
    begin, end = symbol(kernel, marker + '.begin'), symbol(kernel, marker + '.end')
    value = symbol(kernel, SYMBOL)
    assert value['kind'] == 1 and value['bytes'] == BYTES
    assert 0 < value['section'] < len(kernel['sections'])
    final = kernel['sections'][value['section']]
    assert final['kind'] == 8 and final['flags'] == 3 and final['alignment'] >= section['alignment']
    assert begin['kind'] == end['kind'] == 0 and begin['bytes'] == end['bytes'] == 0
    assert begin['section'] == end['section'] == value['section']
    assert end['address'] == begin['address'] + section['bytes']
    address, limit = value['address'], value['address'] + BYTES
    assert address == begin['address'] + offset and address % ALIGN == 0
    assert 0x200000 <= address < limit <= 1 << 30
    assert final['address'] <= address and limit <= final['address'] + final['bytes']
    assert resource['region'] == dict(symbol=SYMBOL, start=address, bytes=BYTES, words=WORDS, alignment=ALIGN)
    reservation = symbol(kernel, RESERVATION)
    assert reservation['kind'] == 0 and reservation['section'] == 0xfff1
    assert limit <= reservation['address']
    assert resource['provenance'] == dict(kind='linked-static-boot-domain', issuer_tag=int.from_bytes(b'SUPPORT1', 'little'),
        generation=1, pins=1, lifetime='kernel', reservation_end=reservation['address'])
    spans = [r for r in layout['spans'] if r['start'] < limit and address < r['end']]
    assert len(spans) == 1 and spans[0]['role'] == 'mutable'
    assert spans[0]['start'] <= address and limit <= spans[0]['end']
    load = one([p for p in kernel['loads'] if p['address'] < limit and address < p['address'] + p['bytes']])
    assert load['flags'] == 6 and load['address'] <= address and limit <= load['address'] + load['bytes']
    assert load['address'] + load['file_bytes'] <= address
    assert all(s['address'] + s['bytes'] <= address or limit <= s['address']
        for s in kernel['symbols'] if s['kind'] == 1 and s['bytes'] > 0 and s['name'] != SYMBOL)
    placement = one([r for r in metadata['private']['placements'] if r['marker'] == marker])
    assert placement == dict(marker=marker, address=begin['address'], bytes=section['bytes'],
        alignment=section['alignment'], flags=3, sha256=digest(b''))
    assert binding['boot_startup_storage']['setup_bytes'] == 8192
    # The private adapter materializes ELF load VMAs at protected base 1 MiB.
    # This checks initial packaging, not the hardware's current translation.
    at = 8192 + address - 0x100000
    assert bounded(raw['boot'], at, BYTES) == bytes(BYTES)
    text = raw['llvm'].decode()
    assert text.count('@' + SYMBOL) == 3
    assert text.count(f'@{SYMBOL} = global [{WORDS} x i64] zeroinitializer,align {ALIGN}') == 1
    assert text.count(f'call void @e.range(i64 ptrtoint (ptr @{SYMBOL} to i64),i64 {BYTES})') == 1
    assert text.count(f'call void @k.image.verify_zero(i64 ptrtoint (ptr @{SYMBOL} to i64),i64 {WORDS})') == 1
    assert 'call void @k.image.verify_zero(i64 %tail,i64 496)' in text
    return dict(passed=True, region=resource['region'], reservation_end=reservation['address'],
        native_execution=False, new_vm_runs=0, live_authority=False, runtime_qualified=False,
        scope='Independent inactive source/allocation/image/boot-byte binding; no adoption or current mapping')


def controls(raw, metadata):
    """Reject rehashed structural alterations separately from digest failures."""
    inspect(raw, metadata)
    kernel, component, original = [elf(raw[k], t) for k, t in
        [('kernel', 2), ('component', 1), ('original', 1)]]
    target = symbol(kernel, SYMBOL)
    _, source, _ = source_object(component)
    selected = metadata['contract']['returned_resource']
    marker = selected['allocation']['marker']
    address = target['address']
    load = one([p for p in kernel['loads'] if p['address'] <= address < p['address'] + p['bytes']])
    other_load = one([p for p in kernel['loads'] if p['file_bytes'] == 0 and p['header'] != load['header']])
    other_data = next(s for s in kernel['symbols'] if s['kind'] == 1 and s['bytes'] == 256 and s['name'] != SYMBOL)
    cases = ['symbol-kind', 'symbol-size', 'source-alignment', 'source-offset',
        'marker-kind', 'marker-end', 'executable-load', 'overlapping-load',
        'overlapping-data', 'reservation-end', 'nonzero-packaged-byte', 'layout-role',
        'overlapping-layout-role', 'foreign-issuer', 'foreign-generation',
        'invented-runtime-qualification', 'wrong-region', 'nonzero-initial-word',
        'foreign-component-digest', 'foreign-kernel-digest']
    rejected = []
    for case in cases:
        altered, meta = dict(raw), deepcopy(metadata)
        resource = meta['contract']['returned_resource']

        def patch(which, at, fmt, value):
            data = bytearray(altered[which])
            struct.pack_into(fmt, data, at, value)
            altered[which] = bytes(data)

        if case == 'symbol-kind':
            patch('kernel', target['entry'] + 4, '<B', 0x12)
        elif case == 'symbol-size':
            patch('kernel', target['entry'] + 16, '<Q', BYTES - 8)
        elif case == 'source-alignment':
            patch('component', source['header'] + 48, '<Q', ALIGN // 2)
        elif case == 'source-offset':
            for key, parsed in [('component', component), ('original', original)]:
                value = symbol(parsed, SYMBOL)
                patch(key, value['entry'] + 8, '<Q', value['address'] + ALIGN)
            resource['allocation']['source_offset'] += ALIGN
        elif case == 'marker-kind':
            patch('kernel', symbol(kernel, marker + '.begin')['entry'] + 4, '<B', 1)
        elif case == 'marker-end':
            value = symbol(kernel, marker + '.end')
            patch('kernel', value['entry'] + 8, '<Q', value['address'] - 1)
        elif case == 'executable-load':
            patch('kernel', load['header'] + 4, '<I', 7)
        elif case == 'overlapping-load':
            patch('kernel', other_load['header'] + 16, '<Q', address)
        elif case == 'overlapping-data':
            patch('kernel', other_data['entry'] + 8, '<Q', address)
        elif case == 'reservation-end':
            patch('kernel', symbol(kernel, RESERVATION)['entry'] + 8, '<Q', address)
            resource['provenance']['reservation_end'] = address
        elif case == 'nonzero-packaged-byte':
            patch('boot', 8192 + address - 0x100000, '<B', 1)
        elif case == 'layout-role':
            one([r for r in meta['plan']['layout']['spans'] if r['start'] <= address < r['end']])['role'] = 'code'
        elif case == 'overlapping-layout-role':
            meta['plan']['layout']['spans'].append(dict(start=address, end=address + BYTES, role='immutable'))
        elif case == 'foreign-issuer':
            resource['provenance']['issuer_tag'] += 1
        elif case == 'foreign-generation':
            resource['provenance']['generation'] += 1
        elif case == 'invented-runtime-qualification':
            resource['runtime_qualified'] = True
        elif case == 'wrong-region':
            resource['region']['start'] += ALIGN
        elif case == 'nonzero-initial-word':
            resource['initial_words'][-1] = 1

        # Keep every advertised artifact digest coherent for structural cases.
        sha = digest(altered['kernel'])
        resource['kernel_sha256'] = meta['contract']['kernel_sha256'] = meta['plan']['kernel_sha256'] = sha
        meta['plan']['layout']['kernel_sha256'] = sha
        meta['private']['layout'] = deepcopy(meta['plan']['layout'])
        meta['boot_binding']['kernel_sha256'] = sha
        meta['boot_binding']['boot_image_sha256'] = digest(altered['boot'])
        resource['component_sha256'] = digest(altered['component'])
        one([r for r in meta['linked'] if r['role'] == ROLE])['sha256'] = digest(altered['component'])
        one([r for r in meta['private']['original_inputs'] if r['file'] == ROLE + '.o'])['sha256'] = digest(altered['original'])
        if case == 'foreign-component-digest':
            resource['component_sha256'] = '0' * 64
        elif case == 'foreign-kernel-digest':
            resource['kernel_sha256'] = '0' * 64
        try:
            inspect(altered, meta)
        except (AssertionError, ValueError, IndexError, KeyError, struct.error):
            rejected.append(case)
        else:
            raise AssertionError('inactive storage alteration accepted: ' + case)
    return dict(rejected=len(rejected), cases=rejected, digest_controls=2,
        structural_or_descriptor_controls=len(rejected) - 2,
        guest_state_mutation=False, native_execution=False, new_vm_runs=0)
