"""TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001: independent replay.

Private constructor/header evidence only, never returned-phase authority.
"""
from copy import deepcopy
import hashlib
import re
import struct

from boot_domain_returned_resource import (elf, symbol, source_object, one, digest,
                                         SYMBOL, RESERVATION, read_artifacts)
from boot_image_binding import symbols, check_pages
from boot_participant_source_lowering import loaded, check_inputs
from boot_domain_process_producer import decode, bind_boot_resource
from boot_domain_provider_native import (owned_functions, inspect_source_calls,
    inspect_initial_boot, inspect_support)
from boot_domain_healthy import exception_bytes

ROLE = 'boot-domain-returned-constructor'
SCHEMA = 'topal.boot-domain.returned-adoption-fixture.x86_64/1'
RULE = 'TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001'
MAGIC = int.from_bytes(b'RETPHDR1', 'little')
ISSUER = int.from_bytes(b'SUPPORT1', 'little')


def source_sites(kernel, contract):
    assert contract['schema'] == SCHEMA and contract['mode'] == 2
    assert contract['provider_failure']['selection'] == 0
    assert contract['provider_failure']['constructor'] == ROLE
    assert contract['returned_adoption']['schema'] == 'topal.boot-domain.returned-adoption.x86_64/1'
    assert contract['returned_adoption']['rule'] == RULE
    producer = decode(kernel)
    assert contract['kernel_sha256'] == producer['kernel_sha256']
    facts = symbols(kernel, ['topal_x86_participant_continuation_call_v1','topal_x86_systems_fatal'])
    root = facts['_topal_kernel_entry']
    body = loaded(kernel, root['address'], root['size'])
    bridge = facts['topal_x86_participant_continuation_call_v1']['address']
    calls = []
    for at in range(5, len(body)-4):
        if body[at-5] != 0xbf or body[at] != 0xe8:
            continue
        target = root['address']+at+5+struct.unpack_from('<i',body,at+1)[0]
        if target != bridge:
            continue
        returned = root['address']+at+5
        check = loaded(kernel, returned, 10)
        assert check[:6] == bytes.fromhex('4883f8010f85')
        assert returned+10+struct.unpack_from('<i',check,6)[0] == facts['topal_x86_systems_fatal']['address']
        calls.append(dict(operation=struct.unpack_from('<I',body,at-4)[0],return_pc=returned))
    assert [c['operation'] for c in calls] == [0,1]
    return dict(schema='topal.kernel.returned-adoption-sites.x86_64/1',selection=0,
        kernel_sha256=digest(kernel),producer=producer,source_calls=calls,
        native_execution=False,returned_phase_runtime_qualified=False)


def inspect_storage(raw, metadata):
    """New fixture guard; earlier fixture guards are intentionally unchanged."""
    c, plan = metadata['contract'], metadata['plan']
    assert c['schema'] == SCHEMA and plan['returned_adoption'] is True
    assert c['public_source_initialization'] is c['production_qualified'] is False
    r = c['returned_resource']
    assert r['schema'] == 'topal.boot-domain.returned-storage.x86_64/1'
    assert all(r[k] is False for k in ['native_execution','live_ownership_certified',
        'phase_initialized','writers_qualified','current_mapping_qualified','runtime_qualified'])
    assert r['descriptive_only'] is True and r['initial_words'] == [0]*32
    sha = digest(raw['kernel'])
    assert c['kernel_sha256'] == plan['kernel_sha256'] == r['kernel_sha256'] == sha
    assert plan['layout']['kernel_sha256'] == sha and plan['layout'] == metadata['private']['layout']
    assert metadata['boot_binding']['kernel_sha256'] == sha
    assert metadata['boot_binding']['boot_image_sha256'] == digest(raw['boot'])
    kernel = elf(raw['kernel'],2)
    src, src_section, offset = source_object(elf(raw['component'],1))
    old, old_section, old_offset = source_object(elf(raw['original'],1))
    assert src['address'] == old['address'] and offset == old_offset
    assert all(src_section[k] == old_section[k] for k in ['kind','flags','bytes','alignment'])
    owner = one([x for x in metadata['linked'] if x['role'] == 'image-tables-domain'])
    assert owner['sha256'] == r['component_sha256'] == digest(raw['component'])
    original = one([x for x in metadata['private']['original_inputs'] if x['file'] == 'image-tables-domain.o'])
    assert original['sha256'] == digest(raw['original'])
    allocation = one([x for x in owner['sections'] if x['name'] == old_section['name']])
    marker = allocation['marker']
    assert marker.startswith('topal.tail-inputs.image-tables-domain.')
    assert src_section['name'] == '.bss.'+marker
    assert allocation['zero'] is True and allocation['flags'] == 3
    assert allocation['bytes'] == src_section['bytes'] and allocation['alignment'] == src_section['alignment']
    begin,end = symbol(kernel,marker+'.begin'),symbol(kernel,marker+'.end')
    target = symbol(kernel,SYMBOL)
    assert target['kind'] == 1 and target['bytes'] == 256
    start,limit = target['address'],target['address']+256
    assert target['section'] == begin['section'] == end['section']
    assert begin['kind'] == end['kind'] == 0 and begin['bytes'] == end['bytes'] == 0
    assert start == begin['address']+offset and end['address'] == begin['address']+src_section['bytes']
    section = kernel['sections'][target['section']]
    assert section['kind'] == 8 and section['flags'] == 3 and section['alignment'] >= src_section['alignment']
    assert section['address'] <= start < limit <= section['address']+section['bytes']
    assert 0x200000 <= start < limit <= 1<<30 and start%64 == 0
    assert r['region'] == dict(symbol=SYMBOL,start=start,bytes=256,words=32,alignment=64)
    assert r['allocation'] == dict(role='image-tables-domain',marker=marker,
        source_section=old_section['name'],source_offset=offset)
    reservation = symbol(kernel,RESERVATION)['address']
    assert limit <= reservation and r['provenance'] == dict(kind='linked-static-boot-domain',
        issuer_tag=ISSUER,generation=1,pins=1,lifetime='kernel',reservation_end=reservation)
    spans = [x for x in plan['layout']['spans'] if x['start']<limit and start<x['end']]
    assert len(spans)==1 and spans[0]['role']=='mutable' and spans[0]['start']<=start<limit<=spans[0]['end']
    load = one([p for p in kernel['loads'] if p['address']<limit and start<p['address']+p['bytes']])
    assert load['flags']==6 and load['address']+load['file_bytes']<=start<limit<=load['address']+load['bytes']
    assert all(x['address']+x['bytes']<=start or limit<=x['address']
        for x in kernel['symbols'] if x['kind']==1 and x['bytes']>0 and x['name']!=SYMBOL)
    at = 8192+start-0x100000
    assert raw['boot'][at:at+256] == bytes(256)
    assert raw['llvm'].decode().count('@'+SYMBOL)==3
    # Preserve the existing full input/source and producer binding separately.
    site = source_sites(raw['kernel'],c)
    return dict(passed=True,region=r['region'],site=site,native_execution=False,
        returned_phase_runtime_qualified=False)


def expected_header(kernel, boot, journal):
    names = [SYMBOL,RESERVATION,'topal_x86_image_boot_observation_v1',
        'topal_x86_boot_domain_failure_v1','topal_x86_participant_root_v1',
        'topal_x86_participant_slots_v1','topal_x86_entry_experiment_v1',
        'topal_x86_boot_domain_vectors_v1']
    s = symbols(kernel,names)
    a = lambda name:s[name]['address']
    assert len(boot)==128 and boot[19]==a(RESERVATION)
    assert len(journal)==256 and journal[0:5]==[1,0,1,2,0]
    return [2,MAGIC,1,256,ISSUER,1,1,1,a(SYMBOL),a(RESERVATION),
        a(names[2]),a(names[3]),journal[2],a(names[4]),a(names[5]),a(names[6]),
        boot[16],boot[17],boot[18],a(names[7])]+[0]*12


def inspect_native(observed, contract, kernel, site, read, *, layout, boot_contract, owners):
    assert contract['schema']==SCHEMA and contract['kernel_sha256']==digest(kernel)
    assert observed['passed'] is True and observed['target_state_injected'] is False
    assert contract['returned_adoption']['phase_initialized'] is False
    assert all(not observed.get(k) for k in ['provider_abort','terminal_events','context_rejection',
        'early_ap','process_entry','application_syscall','kernel_failure_site'])
    source = inspect_source_calls(observed,site,kernel)
    initial = inspect_initial_boot(observed,boot_contract,contract,layout,kernel,
        read('bzImage'),read)
    from retained_image_tables import inspect as retirement
    ordinary = retirement(observed,layout,boot_contract,owners,read)
    names = ['topal_x86_participant_slots_v1','topal_x86_boot_domain_vectors_v1',
        'topal_x86_boot_processors_v1','topal_x86_entry_experiment_v1','topal_x86_image_boot_observation_v1']
    addresses={n:v['address'] for n,v in symbols(kernel,names).items()}
    for ordinal,call in enumerate(observed['domain_calls']):
        state=call['state_after']
        journal=[0]*256
        journal[:9]=[1,0,1,2,3,0,0,0,100000000]
        journal[12:21]=[1,addresses[names[2]],addresses[names[3]],addresses[names[0]],
            addresses[names[4]],state['entry'][6],4275044352,addresses[names[1]],2]
        if ordinal==2:
            last=observed['retention_events'][-1]['ordinary_owners']
            journal[22:25]=[last[1]['base'],last[4]['base']+4096,1]
        assert state['journal']==journal
        data=inspect_support(state,observed,contract,addresses,read)
        for slot in range(2):
            at=slot*36864+12288
            assert data[at:at+24576]==exception_bytes(addresses[names[0]]+slot*36864,
                state['entry'][4],addresses[names[1]],bytes.fromhex(observed['original_gdt']),
                bytes.fromhex(observed['original_idt']),slot==0)
    rows=observed['returned_adoption']
    assert [r['stage'] for r in rows]==[0,1,2]
    first=observed['domain_calls'][0]
    wanted=expected_header(kernel,rows[2]['boot'],rows[2]['state']['journal'])
    for index,row in enumerate(rows):
        assert row['ptid']==first['ptid'] and row['boot']==observed['phases'][0]['boot_registers']
        regs=row['context']['registers']
        assert [regs[k] for k in ['cr0','cr3','cr4','cs','ss']]==[0x80000011,0x101000,32,16,24]
        assert regs['eflags']&0x700==0
        slot_base=addresses[names[0]]
        assert slot_base<regs['rsp']<slot_base+8192
        monitor=re.search(r'\bEFER=([0-9a-fA-F]+)',row['context']['monitor'])
        assert monitor and int(monitor.group(1),16)==0x500
        assert row['record_words']==([0]*32 if index<2 else wanted)
        assert row['state']['journal'][0:5]==[1,0,1,2,0]
        assert row['state']['entry'][0]==1
        fact=row['bootstrap_tables']
        data=read(fact['file'])
        assert len(data)==fact['bytes']==16384 and digest(data)==fact['sha256']
        check_pages(data)
    region=contract['returned_resource']['region']
    base,end=region['start'],region['start']+region['bytes']
    claims=observed['phases'][0]['firmware_claims']
    assert any(k==1 and s<=base and end<=e for s,e,k in claims)
    assert all(k==1 or end<=s or e<=base for s,e,k in claims)
    assert end<=wanted[9] and observed['phases'][0]['reservations'][0]==[0,wanted[9]]
    samples=observed['returned_header_samples']
    assert 10<len(samples)<=256
    adopted=False
    for sample in samples:
        if sample['words']==wanted:
            adopted=True
        else:
            assert not adopted and sample['words']==[0]*32
    assert adopted and samples[-1]['words']==wanted
    return dict(passed=True,source=source,initial=initial,ordinary_retirement=ordinary,
        native_adoption_markers=3,header_words=32,immutable_header_samples=len(samples),
        phase_initialized=False,returned_phase_runtime_qualified=False,
        native_execution=False,scope='Replay of actual initial header adoption and ordinary retained execution; no later-context or phase authority')


def controls(observed, replay):
    cases=['missing-stage','invented-stage','early-publication','lost-header','nonzero-reserved',
        'foreign-issuer','foreign-boot','foreign-epoch','foreign-context','foreign-thread',
        'changed-lifetime','lost-immutability','invented-phase']
    rejected=[]
    for case in cases:
        changed=deepcopy(observed)
        rows=changed['returned_adoption']
        if case=='missing-stage':rows.pop(1)
        elif case=='invented-stage':rows[1]['stage']=2
        elif case=='early-publication':rows[0]['record_words']=rows[2]['record_words'][:]
        elif case=='lost-header':rows[2]['record_words']=[0]*32
        elif case=='nonzero-reserved':rows[2]['record_words'][-1]=1
        elif case=='foreign-issuer':rows[2]['record_words'][4]+=1
        elif case=='foreign-boot':rows[2]['record_words'][16]+=4096
        elif case=='foreign-epoch':rows[2]['record_words'][12]+=1
        elif case=='foreign-context':rows[1]['context']['registers']['cr3']+=4096
        elif case=='foreign-thread':rows[1]['ptid']=[-1,-1,-1]
        elif case=='changed-lifetime':rows[2]['record_words'][7]=0
        elif case=='lost-immutability':changed['returned_header_samples'][-1]['words']=[0]*32
        elif case=='invented-phase':rows[2]['record_words'][20]=1
        try:replay(changed)
        except (AssertionError,ValueError,KeyError,IndexError,struct.error):rejected.append(case)
        else:raise AssertionError('altered adoption record accepted: '+case)
    return dict(rejected=len(rejected),cases=rejected,native_execution=False,
        guest_state_mutation=False,scope='Saved observations only; no native rejection claim')
