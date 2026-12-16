"""TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001: independent replay.

Private native rejection replay only; no returned-phase authority.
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

ROLE = 'boot-domain-returned-rejection'
SCHEMA = 'topal.boot-domain.returned-rejection-fixture.x86_64/1'
RULE = 'TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-ADOPTION-001'
MAGIC = int.from_bytes(b'RETPHDR1', 'little')
ISSUER = int.from_bytes(b'SUPPORT1', 'little')


def source_sites(kernel, contract):
    assert contract['schema'] == SCHEMA and contract['mode'] == 2
    assert contract['provider_failure']['selection'] == 0
    assert contract['provider_failure']['constructor'] == ROLE
    misuse = contract['returned_rejection']
    assert misuse['schema'] == 'topal.boot-domain.returned-adoption-rejection.x86_64/1'
    assert misuse['constructor'] == ROLE and misuse['selection'] in [1,2]
    assert misuse['native_qualified'] is misuse['phase_initialized'] is misuse['runtime_qualified'] is False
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
    assert plan['returned_rejection'] == c['returned_rejection']['selection']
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


from boot_domain_returned_adoption import expected_header


def payload(fact,read):
    data=read(fact['file'])
    assert len(data)==fact['bytes'] and digest(data)==fact['sha256']
    return data


def source_calls(observed,site,kernel,selection):
    calls=observed['domain_calls']
    expected=[0] if selection==1 else [0,1,1]
    assert [r['operation'] for r in calls]==expected
    facts=symbols(kernel,['topal_x86_participant_continuation_call_v1',
        'topal_x86_participant_continuation_return_v1'])
    for ordinal,row in enumerate(calls):
        assert row['ordinal']==ordinal and row['ptid']==calls[0]['ptid']
        assert row['before']['registers']['cs']==16
        if ordinal<2:
            assert row['return_pc']==site['source_calls'][ordinal]['return_pc']
        else:
            body=loaded(kernel,row['return_pc']-5,5)
            assert body[0]==0xe8 and row['return_pc']+struct.unpack_from('<i',body,1)[0]==facts['topal_x86_participant_continuation_call_v1']['address']
        completed=selection==2 and ordinal<2
        assert all((key in row)==completed for key in ['result','return_site','after','state_after'])
        if completed:
            assert row['result']==1 and row['return_site']==facts['topal_x86_participant_continuation_return_v1']['address']
            assert row['before']['registers']==row['after']['registers']
            assert row['state_after']['bridge']==[0,0,row['operation'],ordinal+1,1]+[0]*11
    return dict(operations=expected,completed_returns=0 if selection==1 else 2,last_returned=False)


def support(state,observed,contract,addresses,read,prepared_only,*,retained_banks=True):
    from participant_backing import root_bytes
    first=observed['domain_calls'][0]['state_before']
    backing=state['backing']
    regions=contract['continuation']['backing']['regions']
    prepared=observed['phases'][3]['participant_backing']['journal']
    assert backing['journal']==first['backing']['journal']==[3]+prepared[1:]
    assert backing['journal_start']==regions['journal']['start']
    membership={tuple(cpu['ptid']) for cpu in first['cpus']}
    assert len(state['cpus'])==2 and len(membership)==2
    assert {tuple(cpu['ptid']) for cpu in state['cpus']}==membership
    assert set(backing['regions'])=={'root','slots'}
    for role in ['root','slots']:
        fact=backing['regions'][role]
        assert fact['start']==regions[role]['start'] and fact['bytes']==regions[role]['bytes']
    root=payload(backing['regions']['root'],read)
    expected=root_bytes(regions['root']['start'])
    assert len(root)==len(expected)==16384
    for index,(actual,wanted) in enumerate(zip(struct.unpack('<2048Q',root),struct.unpack('<2048Q',expected))):
        mask=32 if index<1024 else 96
        assert actual==0 if wanted==0 else actual&~mask==wanted
    slots=payload(backing['regions']['slots'],read)
    initial=payload(observed['phases'][3]['participant_backing']['regions']['slots'],read)
    if prepared_only:
        # Only the BSP's borrowed 8 KiB stack has been used at this point.
        assert slots[8192:]==initial[8192:]
    else:
        assert state['entry'][2:4]==[2,1]
        for member in range(2):
            offset=member*36864+12288
            assert slots[offset:offset+24576]==exception_bytes(regions['slots']['start']+member*36864,
                state['entry'][4],addresses['topal_x86_boot_domain_vectors_v1'],
                bytes.fromhex(observed['original_gdt']),bytes.fromhex(observed['original_idt']),member==0)
        assert slots[2*36864:]==initial[2*36864:]
    if retained_banks:
        previous=observed['phases'][3]['banks']
        assert len(state['ordinary_banks'])==len(previous)==3
        from retained_image_tables import owner
        for bank,original in zip(state['ordinary_banks'],previous):
            owner(dict(bank,base=bank['start']),original,state['frame_context'],True)
            assert payload(bank,read)==read(original['data'])
    return dict(complete_support_root=True,exception_metadata_initialized=not prepared_only,
        retained_banks=3 if retained_banks else 0,participants=2)


def ordinary_prefix(observed,layout,owners,read):
    """Validate actual exec/exit observations; never fabricate retirement phases."""
    from retained_image_tables import owner
    from inactive_image_tables import encode
    first=observed['phases'][0]
    events=observed['retention_events']
    assert len(events)==observed['retention_event_count']==33
    assert [e['ordinal'] for e in events]==list(range(33))
    assert events[-1]['syscall'] in [60,231]
    assert sum(e['syscall']==59 for e in events)>=3
    history=first['context'][2]
    for event in events:
        ctx=event['context']
        assert ctx[:2]==first['context'][:2] and ctx[3]==first['context'][3] and ctx[2]>=history
        assert ctx[2]>first['context'][2]
        history=ctx[2]
        assert event['syscall'] in [59,60,231] and event['registers']['rax']==event['syscall']
        assert event['registers']['cs']&3==0
        assert event['retained_tables']==observed['phases'][3]['retained_tables']
        assert event['controls']['cr0']==first['controls']['cr0']|65536
        assert event['controls']['cr4']==first['controls']['cr4']|1536
        assert len(event['banks'])==3
        for index,bank in enumerate(event['banks']):
            owner(bank,first['banks'][index],ctx,True)
            data=read(bank['data'])
            assert bank['data']==f"retention-{event['ordinal']}-bank-{index}.bin"
            wanted=encode(layout,bank['base'],first['journal'][10] if index==1 else None) if index<2 else bytes(4096)
            assert len(data)==bank['bytes'] and digest(data)==bank['data_sha256'] and data==wanted
        wanted_owners=[owners['bootstrap'],*owners['roles']]
        assert len(event['ordinary_owners'])==len(wanted_owners)==5
        for actual,wanted in zip(event['ordinary_owners'],wanted_owners):
            assert actual['owner']==wanted
            assert wanted['count'] in [1,2,5,503] and wanted['alignment']==1
            token,record,cells=actual['token'],actual['record'],actual['cells']
            assert len(token)==3 and token[0]==ctx[1] and 0<token[1]<ctx[2] and 0<=token[2]<ctx[3]
            assert len(record)==8 and record[:2]==token[:2] and record[3:5]==[wanted['count'],1]
            assert record[5]>0 and record[6:]==[wanted['pins'],1]
            assert 0<=record[2] and record[2]+record[3]<=ctx[3]
            assert len(cells)==record[3]*3 and cells[0::3]==[token[1]]*record[3]
            assert cells[1::3]==[record[5]]*record[3]
            assert cells[2::3]==list(range(actual['base']//4096,actual['base']//4096+record[3]))
            assert all(actual['base']+record[3]*4096<=b['base'] or b['base']+b['bytes']<=actual['base'] for b in first['banks'])
        assert event['controls']['cr3']==event['ordinary_owners'][1]['base']
    return dict(events=len(events),ordinary_owners_per_event=5,retirement_completed=False)


def inspect_native(observed,contract,kernel,site,read,*,layout,boot_contract,owners):
    assert contract['schema']==SCHEMA and contract['kernel_sha256']==digest(kernel)
    selection=contract['returned_rejection']['selection']
    sequence=[0,1,2,0,1,3] if selection==1 else [0,1,2,0,3]
    assert contract['returned_rejection']['expected_stages']==sequence
    assert contract['returned_rejection']['rejected_attempt_word_lookups']==(1 if selection==1 else 0)
    assert observed['passed'] is True and observed['target_state_injected'] is False
    assert all(not observed.get(k) for k in ['provider_abort','terminal_events','context_rejection',
        'early_ap','process_entry','application_syscall','kernel_failure_site','domain_failure','final_bootstrap'])
    assert [p['phase'] for p in observed['phases']]==list(range(4))
    initial=inspect_initial_boot(observed,boot_contract,contract,layout,kernel,read('bzImage'),read)
    source=source_calls(observed,site,kernel,selection)
    names=['topal_x86_participant_slots_v1','topal_x86_boot_domain_vectors_v1',
        'topal_x86_boot_processors_v1','topal_x86_entry_experiment_v1','topal_x86_image_boot_observation_v1']
    addresses={n:v['address'] for n,v in symbols(kernel,names).items()}
    rows=observed['returned_adoption']
    assert [r['stage'] for r in rows]==sequence
    marker=owned_functions(kernel,ROLE,['p.r.observe'])['p.r.observe']['address']
    wanted=expected_header(kernel,rows[2]['boot'],rows[2]['state']['journal'])
    first=observed['domain_calls'][0]
    expected_journal=[0]*256
    expected_journal[:9]=[1,0,1,2,0,0,0,0,100000000]
    expected_journal[13:21]=[addresses[names[2]],addresses[names[3]],addresses[names[0]],
        addresses[names[4]],0,4275044352,addresses[names[1]],2]
    for index,row in enumerate(rows):
        prepared=index<3 or selection==1
        assert row['ptid']==first['ptid'] and row['boot']==observed['phases'][0]['boot_registers']
        assert row['record_words']==([0]*32 if index<2 else wanted)
        regs=row['context']['registers']
        assert regs['rip']==marker
        assert regs['cs']==16 and regs['ss']==24 and regs['eflags']&0x700==0
        monitor=re.search(r'\bEFER=([0-9a-fA-F]+)',row['context']['monitor'])
        assert monitor
        state=row['state']
        cpu=[cpu for cpu in state['cpus'] if cpu['ptid']==row['ptid']]
        assert len(cpu)==1 and cpu[0]['monitor'].replace('\r','')==row['context']['monitor'].replace('\r','')
        if prepared:
            assert [regs[k] for k in ['cr0','cr3','cr4']]==[0x80000011,0x101000,32]
            assert int(monitor.group(1),16)==0x500
            assert addresses[names[0]]<regs['rsp']<addresses[names[0]]+8192
            assert state['journal']==expected_journal
            assert state['entry']==[1]+[0]*127
            # The unchanged bridge saves six SysV registers before lending the
            # BSP stack; its saved reference is 48 bytes below call entry.
            assert state['bridge']==[first['before']['registers']['rsp']-48,1,0,0,0]+[0]*11
        else:
            assert regs['cr0']==0x80010011 and regs['cr4']==32 and regs['cr3']!=0x101000
            # Ordinary syscall setup retains SCE as well as NXE. The
            # initializer requires the original 0x500 state and rejects it.
            assert int(monitor.group(1),16)==row['boot'][4]|2049
            late=expected_journal[:]
            late[4]=3
            late[12]=1
            late[17]=state['entry'][6]
            last=observed['retention_events'][-1]['ordinary_owners']
            late[22:25]=[last[1]['base'],last[4]['base']+4096,1]
            assert state['journal']==late and state['entry'][:4]==[8590131204,0,2,1]
            assert state['bridge']==[observed['domain_calls'][2]['before']['registers']['rsp']-48,1,1,2,1]+[0]*11
            actual=row['bootstrap_owner']
            assert actual['owner']==owners['bootstrap'] and actual['bytes']==5*4096
            assert payload(actual,read) and actual['base']==regs['cr3']
            ctx=state['frame_context']
            token,record,cells=actual['token'],actual['record'],actual['cells']
            assert token[0]==ctx[1] and 0<token[1]<ctx[2] and 0<=token[2]<ctx[3]
            assert record[:2]==token[:2] and record[3:5]==[5,1] and record[5]>0 and record[6:]==[1,1]
            assert 0<=record[2] and record[2]+5<=ctx[3]
            assert len(cells)==15 and cells[0::3]==[token[1]]*5 and cells[1::3]==[record[5]]*5
            assert cells[2::3]==list(range(actual['base']//4096,actual['base']//4096+5))
            assert addresses[names[0]]<regs['rsp']<addresses[names[0]]+8192
        support(state,observed,contract,addresses,read,prepared)
        check_pages(payload(row['bootstrap_tables'],read))
    for row in observed['domain_calls'][:-1]:
        state=row['state_after']
        completed=expected_journal[:]
        completed[4]=3
        completed[12]=1
        completed[17]=state['entry'][6]
        assert state['journal']==completed
        assert state['entry'][:4]==[8590131204,0,2,1]
        # Source returns use capture_domain; whole retained banks are captured
        # independently at every adoption/rejection marker and exec/exit event.
        support(state,observed,contract,addresses,read,False,retained_banks=False)
    lookups=observed['rejected_word_lookups']
    assert len(lookups)==(1 if selection==1 else 0)
    if lookups:
        assert lookups[0]['index']==0 and lookups[0]['ptid']==first['ptid']
        functions=owned_functions(kernel,ROLE,['p.r.word'])
        assert lookups[0]['context']['registers']['rip']==functions['p.r.word']['address']
    claims=observed['phases'][0]['firmware_claims']
    base,end=wanted[8],wanted[8]+256
    assert any(k==1 and s<=base<end<=e for s,e,k in claims)
    assert all(k==1 or end<=s or e<=base for s,e,k in claims)
    assert end<=wanted[9] and observed['phases'][0]['reservations'][0]==[0,wanted[9]]
    adopted=False
    samples=observed['returned_header_samples']
    assert 8<len(samples)<=256
    for sample in samples:
        if sample['words']==wanted:adopted=True
        else:assert not adopted and sample['words']==[0]*32
    assert adopted and samples[-1]['words']==wanted
    if selection==1:
        assert not observed.get('retention_events') and observed['retention_event_count']==0
        ordinary=dict(events=0,retirement_completed=False)
    else:ordinary=ordinary_prefix(observed,layout,owners,read)
    return dict(passed=True,selection=selection,source=source,initial=initial,ordinary=ordinary,
        actual_rejection_stages=sequence,rejected_attempt_word_lookups=len(lookups),
        unchanged_header_samples=len(samples),acknowledgment_mask=0,pending_mask=3,
        native_execution=False,phase_initialized=False,returned_phase_runtime_qualified=False,
        scope='Saved native local rejection replay; halt evidence is separate, no returned phase or ordinary retirement completion')


def controls(observed,replay):
    cases=['missing-stage','invented-stage','changed-header','nonzero-reserved','wrong-view',
        'foreign-thread','invented-ack','shared-reason','invented-return','lost-word-observation',
        'lost-support-pin','lost-bank-pin','lost-immutability']
    rejected=[]
    for name in cases:
        candidate=deepcopy(observed)
        last=candidate['returned_adoption'][-1]
        if name=='missing-stage':candidate['returned_adoption'].pop()
        elif name=='invented-stage':last['stage']=2
        elif name=='changed-header':last['record_words'][12]+=1
        elif name=='nonzero-reserved':last['record_words'][-1]=1
        elif name=='wrong-view':last['context']['registers']['cr3']=0
        elif name=='foreign-thread':last['ptid']=[-1,-1,-1]
        elif name=='invented-ack':last['state']['journal'][7]=1
        elif name=='shared-reason':last['state']['journal'][1]=1
        elif name=='invented-return':candidate['domain_calls'][-1]['result']=1
        elif name=='lost-word-observation':
            if candidate['rejected_word_lookups']:candidate['rejected_word_lookups']=[]
            else:candidate['rejected_word_lookups']=[dict(index=0)]
        elif name=='lost-support-pin':last['state']['backing']['journal'][3]=0
        elif name=='lost-bank-pin':last['state']['ordinary_banks'][0]['record'][6]=0
        elif name=='lost-immutability':candidate['returned_header_samples'][-1]['words']=[0]*32
        try:replay(candidate)
        except (AssertionError,KeyError,IndexError,ValueError,struct.error):rejected.append(name)
        else:raise AssertionError('altered rejection observation accepted: '+name)
    return dict(rejected=len(rejected),cases=rejected,native_execution=False,guest_state_mutation=False)
