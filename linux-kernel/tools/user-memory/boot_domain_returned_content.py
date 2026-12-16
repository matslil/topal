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

ROLE = 'boot-domain-returned-content-constructor'
SCHEMA = 'topal.boot-domain.returned-content-fixture.x86_64/1'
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
    assert plan['returned_content'] is True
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
    content=inspect_content(observed,contract,kernel,site,read,layout,boot_contract,wanted)
    initialized=expected_content(kernel,boot_contract,wanted)
    adopted=False
    published=False
    for sample in samples:
        if sample['words']==initialized:
            assert adopted
            published=True
        elif sample['words']==wanted:
            assert not published
            adopted=True
        else:
            assert not adopted and sample['words']==[0]*32
    assert adopted and published and samples[-1]['words']==initialized
    return dict(passed=True,source=source,initial=initial,ordinary_retirement=ordinary,
        native_adoption_markers=3,header_words=32,immutable_header_samples=len(samples),
        content_initialization=content,content_initialized=True,
        phase_initialized=False,returned_phase_runtime_qualified=False,
        native_execution=False,scope='Replay of actual initial header adoption and ordinary retained execution; no later-context or phase authority')


def adoption_controls(observed, replay):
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


def expected_content(kernel,boot_contract,header):
    s=symbols(kernel,['topal_x86_systems_static_image_process_enter','topal_bootstrap_storage'])
    provider=s['topal_x86_systems_static_image_process_enter']
    storage=s['topal_bootstrap_storage']
    assert provider['type']==2 and provider['size']>0
    assert storage['type']==1 and storage['size']==65536 and storage['address']%64==0
    stack=[r for r in boot_contract['roles'] if r['role']=='bootstrap-stack']
    assert len(stack)==1 and stack[0]['start']%4096==stack[0]['end']%4096==0
    assert 0<stack[0]['start']<stack[0]['end']<=2097152
    return header[:20]+[1,0,0,provider['address'],storage['address']+512,0,104,0,0,
        stack[0]['start'],stack[0]['end'],0]


def decode_return_boundary(kernel,producer):
    from boot_domain_returned_producer import EPILOGUE,inspect_kernel
    process=producer['process']
    body=loaded(kernel,process['address'],process['size'])
    assert body.count(EPILOGUE)==1
    success=process['address']+body.index(EPILOGUE)
    assert len(producer['root_calls'])==1
    call=producer['root_calls'][0]['call']
    returned=call+5
    checked=loaded(kernel,returned,12)
    fatal=symbols(kernel,['topal_x86_systems_fatal'])['topal_x86_systems_fatal']['address']
    facts=dict(producer,root_call=call,caller_return=returned,
        caller_check_bytes=checked.hex(),caller_fatal=fatal,argument_bytes=104,
        after_argument_unwind=returned+12,success_epilogue=success,
        success_ret=success+len(EPILOGUE)-1)
    return dict(facts=facts,inspection=inspect_kernel(kernel,facts))


def inspect_content(observed,contract,kernel,site,read,layout,boot_contract,header):
    from boot_domain_returned_rejection import support
    c=contract['returned_content']
    assert c['schema']=='topal.boot-domain.returned-content.x86_64/1'
    assert c['rule']=='TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-CONTENT-001'
    assert c['constructor']==ROLE and c['initializer']=='p.r.phase.initialize'
    assert c['observer']=='p.r.phase.observe' and c['observer_stages']==[0,1,2]
    assert c['content_words']==[20,32] and c['publication_word']==20
    assert c['version']==1 and c['initializing']==(1<<64)-1
    assert c['phases']==dict(inactive=0,in_provider=1,native_returned=2,result_admitted=3,active=4,expired=5,selected=6)
    assert c['provider']=='topal_x86_systems_static_image_process_enter'
    assert c['controller']==dict(symbol='topal_bootstrap_storage',allocation_bytes=65536,offset=512,bytes=416)
    assert c['argument_bytes']==104 and c['initial_invocation']==c['initial_phase']==0
    assert all(c[k] is False for k in ['native_qualified','writers_activated','returned_admission_qualified','public_initialization'])
    initialized=expected_content(kernel,boot_contract,header)
    assert c['stack_resource']==initialized[29:31]
    producer=site['producer']
    assert producer['process']['address']==initialized[23]
    decoded=decode_return_boundary(kernel,producer)
    assert decoded['facts']['argument_bytes']==initialized[26]
    storage=initialized[24]-512
    assert any(r['role']=='mutable' and r['start']<=storage and storage+65536<=r['end'] for r in layout['spans'])
    assert storage+65536<=header[9]
    claims=observed['phases'][0]['firmware_claims']
    for low,high in [(storage,storage+65536),tuple(initialized[29:31])]:
        assert any(k==1 and a<=low<high<=b for a,b,k in claims)
        assert all(k==1 or high<=a or b<=low for a,b,k in claims)
    names=['topal_x86_participant_slots_v1','topal_x86_boot_domain_vectors_v1',
        'topal_x86_boot_processors_v1','topal_x86_entry_experiment_v1','topal_x86_image_boot_observation_v1']
    addresses={n:v['address'] for n,v in symbols(kernel,names).items()}
    markers=owned_functions(kernel,ROLE,['p.r.phase.initialize','p.r.phase.observe'])
    rows=observed['returned_content']
    assert [r['stage'] for r in rows]==[0,1,2]
    first=observed['domain_calls'][0]
    for index,row in enumerate(rows):
        assert row['ptid']==first['ptid']
        assert row['controller_words']==[0]*52
        assert row['boot']==observed['phases'][0]['boot_registers']
        assert row['record_words']==(initialized if index==2 else header)
        regs=row['context']['registers']
        assert regs['rip']==markers['p.r.phase.observe']['address']
        assert [regs[n] for n in ['cr0','cr3','cr4','cs','ss']]==[0x80000011,0x101000,32,16,24]
        assert regs['eflags']&0x700==0 and addresses[names[0]]<regs['rsp']<addresses[names[0]]+8192
        efer=re.search(r'\bEFER=([0-9a-fA-F]+)',row['context']['monitor'])
        assert efer and int(efer.group(1),16)==0x500
        state=row['state']
        assert state['journal']==observed['returned_adoption'][2]['state']['journal']
        assert state['entry']==[1]+[0]*127
        assert state['bridge']==[first['before']['registers']['rsp']-48,1,0,0,0]+[0]*11
        selected=[cpu for cpu in state['cpus'] if cpu['ptid']==row['ptid']]
        assert len(selected)==1 and selected[0]['monitor'].replace('\r','')==row['context']['monitor'].replace('\r','')
        support(state,observed,contract,addresses,read,True)
        fact=row['bootstrap_tables']
        data=read(fact['file'])
        assert len(data)==fact['bytes']==16384 and digest(data)==fact['sha256']
        check_pages(data)
    return dict(passed=True,markers=3,version=1,header_unchanged=True,initial_invocation=0,
        initial_phase=0,argument_bytes=104,provider=initialized[23],controller=initialized[24],
        stack_resource=initialized[29:31],producer=decoded,native_execution=False,
        invocation_writers_activated=False,returned_phase_runtime_qualified=False)


def controls(observed,replay):
    result=adoption_controls(observed,replay)
    cases=['lost-content-stage','duplicate-content-stage','early-content','lost-content-version',
        'changed-adoption-header','active-content','issued-invocation','foreign-provider','foreign-controller',
        'invented-caller-boundary','wrong-argument-extent','invented-retired-sp','invented-invocation-root',
        'foreign-stack-resource','invented-result','nonzero-controller','foreign-content-thread','foreign-content-view']
    for name in cases:
        candidate=deepcopy(observed)
        rows=candidate['returned_content']
        final=rows[2]['record_words']
        if name=='lost-content-stage':rows.pop(1)
        elif name=='duplicate-content-stage':rows.append(deepcopy(rows[-1]))
        elif name=='early-content':rows[0]['record_words']=final[:]
        elif name=='lost-content-version':final[20]=0
        elif name=='changed-adoption-header':final[12]+=1
        elif name=='active-content':final[21]=4
        elif name=='issued-invocation':final[22]=1
        elif name=='foreign-provider':final[23]+=1
        elif name=='foreign-controller':final[24]+=8
        elif name=='invented-caller-boundary':final[25]=1
        elif name=='wrong-argument-extent':final[26]=96
        elif name=='invented-retired-sp':final[27]=1
        elif name=='invented-invocation-root':final[28]=1
        elif name=='foreign-stack-resource':final[29]+=4096
        elif name=='invented-result':final[31]=1
        elif name=='nonzero-controller':rows[1]['controller_words'][0]=1
        elif name=='foreign-content-thread':rows[1]['ptid']=[-1,-1,-1]
        elif name=='foreign-content-view':rows[1]['context']['registers']['cr3']+=4096
        try:replay(candidate)
        except (AssertionError,KeyError,IndexError,ValueError,struct.error):result['cases'].append(name)
        else:raise AssertionError('altered inactive content accepted: '+name)
    result['rejected']=len(result['cases'])
    return result
