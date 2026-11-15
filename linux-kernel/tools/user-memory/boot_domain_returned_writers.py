"""Independent TK-DEC-307 reader. No fixture relabeling or terminal admission."""
from copy import deepcopy
import re,struct
from boot_domain_returned_resource import (elf,symbol,source_object,one,digest,SYMBOL,RESERVATION,read_artifacts)
from boot_image_binding import symbols,check_pages
from boot_participant_source_lowering import loaded,check_inputs
from boot_domain_process_producer import decode,bind_boot_resource
from boot_domain_provider_native import owned_functions,inspect_source_calls,inspect_initial_boot,inspect_support
from boot_domain_returned_content import expected_header,expected_content,ISSUER

ROLE='boot-domain-returned-content-constructor'
RUNTIME='boot-domain-returned-writer-runtime'
SCHEMA='topal.boot-domain.returned-writer-fixture.x86_64/1'
RULE='TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-WRITERS-001'
HOOK='topal_x86_returned_phase_hook_v1'
PROCESS_RETURN='topal_x86_returned_process_return_v1'
SITES=['topal_x86_returned_hook_site_'+str(i)+'_v1' for i in range(6)]

def source_sites(kernel,contract):
    assert contract['schema']==SCHEMA and contract['mode']==2
    assert contract['provider_failure']['selection']==0
    assert contract['provider_failure']['constructor']==ROLE
    assert contract['provider_failure']['runtime']==RUNTIME
    w=contract['returned_writers']
    selection=w['selection']
    assert type(selection) is int and selection in [0,1]
    assert w==dict(schema='topal.boot-domain.returned-writers.x86_64/1',rule=RULE,
        selection=selection,runtime=RUNTIME,hook=HOOK,sites=SITES[:5+selection],process_return=PROCESS_RETURN,
        callback_kinds=['begin','returned','admitted','retired','expired','require-active'],
        controller_bytes=624,argument_bytes=104,native_qualified=False,
        returned_terminal_admission=False,public_initialization=False)
    producer=decode(kernel)
    assert contract['kernel_sha256']==producer['kernel_sha256']
    from boot_domain_returned_producer import EPILOGUE
    process_body=loaded(kernel,producer['process']['address'],producer['process']['size'])
    assert process_body.count(EPILOGUE)==1
    success_ret=producer['process']['address']+process_body.index(EPILOGUE)+len(EPILOGUE)-1
    names=['topal_x86_participant_continuation_call_v1','topal_x86_systems_fatal',HOOK,PROCESS_RETURN,*SITES[:5+selection]]
    facts=symbols(kernel,names)
    assert all(name in facts for name in names)
    root=facts['_topal_kernel_entry']
    body=loaded(kernel,root['address'],root['size'])
    calls=[]
    for at in range(5,len(body)-4):
        if body[at-5]!=0xbf or body[at]!=0xe8:continue
        target=root['address']+at+5+struct.unpack_from('<i',body,at+1)[0]
        if target!=facts[names[0]]['address']:continue
        returned=root['address']+at+5
        check=loaded(kernel,returned,10)
        assert check[:6]==bytes.fromhex('4883f8010f85')
        assert returned+10+struct.unpack_from('<i',check,6)[0]==facts[names[1]]['address']
        calls.append(dict(operation=struct.unpack_from('<I',body,at-4)[0],return_pc=returned))
    assert [r['operation'] for r in calls]==[0,1]
    hooks=[]
    for kind,name in enumerate(SITES[:5+selection]):
        site=facts[name]
        assert site['type']==2 and site['size']==0
        padded=kind in [1,2]
        low=site['address']-(23 if padded else 19)
        prefix=bytes.fromhex('4889c14889e24c89febf')+struct.pack('<I',kind)
        if padded:prefix+=bytes.fromhex('4883ec08')
        actual=loaded(kernel,low,len(prefix)+5+(4 if padded else 0))
        assert actual[:len(prefix)]==prefix and actual[len(prefix)]==0xe8
        assert low+len(prefix)+5+struct.unpack_from('<i',actual,len(prefix)+1)[0]==facts[HOOK]['address']
        if padded:assert actual[-4:]==bytes.fromhex('4883c408')
        assert root['address']<=low<low+len(actual)<=root['address']+root['size']
        hooks.append(dict(kind=kind,start=low,return_pc=site['address'],end=low+len(actual),
            bytes=actual.hex(),alignment_bytes=8 if padded else 0))
    returned=producer['root_calls'][0]['call']+5
    assert returned==facts[PROCESS_RETURN]['address']==hooks[1]['start']
    result_check=loaded(kernel,hooks[1]['end'],8)
    assert result_check[:4]==bytes.fromhex('84c00f84')
    assert hooks[1]['end']+8+struct.unpack_from('<i',result_check,4)[0]==facts[names[1]]['address']
    assert hooks[2]['start']==hooks[1]['end']+8
    assert loaded(kernel,hooks[2]['end'],4)==bytes.fromhex('4883c468')
    assert hooks[3]['start']==hooks[2]['end']+4
    assert hooks[4]['start']==hooks[3]['end']
    assert calls[-1]['return_pc']+10<=hooks[0]['start']<producer['root_calls'][0]['argument']<returned
    marker=owned_functions(kernel,RUNTIME,['v.observe',HOOK])
    failure=None
    if selection:
        restore='topal_x86_systems_static_image_process_restore_entry'
        target=symbols(kernel,[restore])[restore]['address']
        at=hooks[5]['start']-13
        b=loaded(kernel,at,13)
        assert b[:3]==bytes.fromhex('31ffe8') and b[7:]==bytes.fromhex('84c074020f0b')
        assert at+7+struct.unpack_from('<i',b,3)[0]==target
        assert loaded(kernel,hooks[5]['end'],2)==bytes.fromhex('0f0b')
        failure=dict(call=at+2,return_pc=at+7,target=target,argument=0,expected_result=0)
    return dict(schema='topal.kernel.returned-writer-sites.x86_64/1',selection=selection,
        kernel_sha256=digest(kernel),producer=producer,source_calls=calls,hooks=hooks,
        process_return=returned,success_ret=success_ret,writer_observe=marker['v.observe']['address'],restore_failure=failure,
        native_execution=False,returned_terminal_admission=False)

def check_owners(row,owners,read):
    ctx=row['frame_context']
    assert len(ctx)==4 and ctx[:2]==[1,1]
    actuals=row['active_owners']
    assert len(actuals)==5
    ranges=[]
    for actual,expected in zip(actuals,[owners['bootstrap'],*owners['roles']]):
        assert actual['owner']==expected
        token,record,cells=actual['token'],actual['record'],actual['cells']
        assert len(token)==3 and len(record)==8
        assert token[0]==ctx[1] and 0<token[1]<ctx[2] and 0<=token[2]<ctx[3]
        assert record[:2]==token[:2] and record[3:5]==[expected['count'],1]
        assert record[5]>0 and record[6:]==[expected['pins'],1]
        assert 0<=record[2] and record[2]+record[3]<=ctx[3]
        assert len(cells)==record[3]*3
        assert cells[0::3]==[token[1]]*record[3] and cells[1::3]==[record[5]]*record[3]
        assert cells[2::3]==list(range(actual['start']//4096,actual['start']//4096+record[3]))
        data=read(actual['file'])
        assert len(data)==actual['bytes']==record[3]*4096 and digest(data)==actual['sha256']
        ranges.append((actual['start'],actual['start']+len(data)))
    assert all(a1<=b0 or b1<=a0 for i,(a0,a1) in enumerate(ranges) for b0,b1 in ranges[:i])
    bank=actuals[0]
    data=read(bank['file'])
    for i,actual in enumerate(struct.unpack('<2560Q',data)):
        wanted=0
        if i==0:wanted=(bank['start']+4096)|7
        elif i==512:wanted=(bank['start']+8192)|7
        elif i==515:wanted=(bank['start']+12288)|3
        elif 1024<=i<1536:wanted=((i-1024)<<21)|131
        elif i==2038:wanted=0xfec0009b
        elif i==2039:wanted=0xfee0009b
        assert actual==0 if wanted==0 else actual&~(32 if i<1024 else 96)==wanted
    return ranges

def inspect_writers(observed,contract,kernel,site,read,layout,boot,owners):
    from boot_domain_provider_native import inspect_retained_state
    assert contract['schema']==SCHEMA and contract['kernel_sha256']==digest(kernel)
    assert observed['passed'] is True and observed['target_state_injected'] is False
    selection=site['selection']
    sequence=[(stage,kind) for kind in range(5) for stage in range(3)]
    if selection:sequence += [(0,5),(1,5),(3,255)]
    rows=observed['returned_writers']
    assert [(r['stage'],r['kind']) for r in rows]==sequence
    first=observed['domain_calls'][0]
    initial=observed['returned_content'][2]['record_words']
    wanted=expected_content(kernel,boot,expected_header(kernel,observed['returned_content'][2]['boot'],
        observed['returned_content'][2]['state']['journal']))
    assert initial==wanted and len(initial)==32
    support_names=['topal_x86_participant_slots_v1','topal_x86_boot_domain_vectors_v1']
    support_addresses={n:v['address'] for n,v in symbols(kernel,support_names).items()}
    for ordinal,row in enumerate(rows):
        kind,stage=row['kind'],row['stage']
        assert row['ptid']==first['ptid']
        regs=row['context']['registers']
        assert regs['rip']==site['writer_observe'] and regs['rdi']==stage and regs['rsi']==kind
        assert regs['cr0']==(0x80000011 if kind==0 else 0x80010011)
        assert regs['cr4']==32 and regs['cs']==16 and regs['ss']==24 and regs['eflags']&0x700==0
        efer=re.search(r'\bEFER=([0-9a-fA-F]+)',row['context']['monitor'])
        assert efer and int(efer.group(1),16)==0xd00
        ranges=check_owners(row,owners,read)
        root,process=ranges[0][0],ranges[1][0]
        assert regs['cr3']==regs['r15']==root
        stack=row['stack']
        data=read(stack['file'])
        assert len(data)==stack['bytes']==stack['end']-stack['start'] and digest(data)==stack['sha256']
        assert initial[29]<=stack['start']==regs['rsp']<stack['end']==initial[30]
        assert 0<len(data)<=4096 and len(data)%8==0
        expected_site=site['hooks'][kind if kind!=255 else 5]['return_pc']
        assert expected_site in struct.unpack('<'+'Q'*(len(data)//8),data)
        record=initial[:]
        if ordinal>=2:
            record[22]=1;record[25]=site['process_return'];record[27]=initial[30];record[28]=root
            record[21]=1
        if ordinal>=5:record[21]=2;record[31]=1
        if ordinal>=8:record[21]=3
        if ordinal>=11:record[21]=4
        if ordinal>=14:record[21]=5
        assert row['record_words']==record
        controller=row['controller_words']
        assert len(controller)==78
        if kind==0:
            assert controller[23]==1 and controller[32]==initial[24]
            assert all(v==0 for i,v in enumerate(controller) if i not in {21,22,23,24,25,26,27,32})
        else:
            quiescent=[0]*78
            quiescent[0]=2;quiescent[2]=root;quiescent[3]=process;quiescent[13]=6
            assert controller==quiescent
        state=row['state']
        inspect_retained_state(state,observed,contract,support_addresses,read)
        assert all(high<=bank['start'] or bank['start']+bank['bytes']<=low
            for low,high in ranges for bank in state['ordinary_banks'])
        journal=observed['domain_calls'][1]['state_after']['journal'][:]
        if ordinal>=3:journal[22:25]=[process,ranges[4][0]+4096,1]
        assert state['journal']==journal
        assert all(actual['record']==previous['record'] and actual['token']==previous['token'] and actual['cells']==previous['cells']
            for actual,previous in zip(row['active_owners'],rows[0]['active_owners']))
    if selection:
        failure=observed['writer_restore_failure']
        assert failure['result']==0 and failure['return_pc']==site['restore_failure']['return_pc']
        assert failure['context']['registers']['rip']==failure['return_pc']
        assert failure['context']['registers']['rsp']==initial[30]
        assert failure['record_words']==rows[14]['record_words']==rows[-1]['record_words']
        assert failure['controller_words']==rows[14]['controller_words']
        check_owners(failure,owners,read)
        inspect_retained_state(failure['state'],observed,contract,support_addresses,read)
    return dict(passed=True,writer_markers=len(rows),begin_return_admission_retirement_expiration=True,
        invocation=1,final_phase=5,bootstrap_words_checked_per_marker=2560,complete_live_owners=5,
        controller_bytes=624,actual_failed_restore=bool(selection),local_rejection=bool(selection),
        returned_terminal_admission=False,public_initialization=False)


def inspect_storage(raw, metadata):
    """New fixture guard; earlier fixture guards are intentionally unchanged."""
    c, plan = metadata['contract'], metadata['plan']
    assert c['schema'] == SCHEMA and plan['returned_adoption'] is True
    assert plan['returned_content'] is True
    assert plan['returned_writers'] == c['returned_writers']['selection']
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

def inspect_initialization(observed,contract,kernel,site,read,layout,boot):
    from boot_domain_returned_rejection import support
    header=expected_header(kernel,observed['returned_adoption'][2]['boot'],
        observed['returned_adoption'][2]['state']['journal'])
    initialized=expected_content(kernel,boot,header)
    assert [r['stage'] for r in observed['returned_adoption']]==[0,1,2]
    assert [r['stage'] for r in observed['returned_content']]==[0,1,2]
    names=['topal_x86_participant_slots_v1','topal_x86_boot_domain_vectors_v1',
        'topal_x86_boot_processors_v1','topal_x86_entry_experiment_v1','topal_x86_image_boot_observation_v1']
    addresses={n:v['address'] for n,v in symbols(kernel,names).items()}
    markers=owned_functions(kernel,ROLE,['p.r.observe','p.r.phase.observe'])
    first=observed['domain_calls'][0]
    for category in ['returned_adoption','returned_content']:
        for ordinal,row in enumerate(observed[category]):
            wanted=([0]*32 if ordinal<2 else header) if category=='returned_adoption' else (initialized if ordinal==2 else header)
            assert row['record_words']==wanted and row['ptid']==first['ptid']
            assert row['boot']==observed['phases'][0]['boot_registers']
            regs=row['context']['registers']
            marker='p.r.observe' if category=='returned_adoption' else 'p.r.phase.observe'
            assert regs['rip']==markers[marker]['address'] and regs['rdi']==ordinal
            assert [regs[n] for n in ['cr0','cr3','cr4','cs','ss']]==[0x80000011,0x101000,32,16,24]
            assert regs['eflags']&0x700==0 and addresses[names[0]]<regs['rsp']<addresses[names[0]]+8192
            efer=re.search(r'\bEFER=([0-9a-fA-F]+)',row['context']['monitor'])
            assert efer and int(efer.group(1),16)==0x500
            state=row['state']
            assert state['journal']==observed['returned_adoption'][2]['state']['journal']
            assert state['entry']==[1]+[0]*127
            assert state['bridge']==[first['before']['registers']['rsp']-48,1,0,0,0]+[0]*11
            support(state,observed,contract,addresses,read,True)
            fact=row['bootstrap_tables'];data=read(fact['file'])
            assert len(data)==fact['bytes']==16384 and digest(data)==fact['sha256']
            check_pages(data)
            if category=='returned_content':assert row['controller_words']==[0]*52
    assert initialized[24]-512+65536<=header[9]
    assert any(r['role']=='mutable' and r['start']<=initialized[24]-512 and initialized[24]-512+65536<=r['end'] for r in layout['spans'])
    claims=observed['phases'][0]['firmware_claims']
    for low,high in [(header[8],header[8]+256),(initialized[24]-512,initialized[24]-512+65536),tuple(initialized[29:31])]:
        assert any(k==1 and a<=low<high<=b for a,b,k in claims)
        assert all(k==1 or high<=a or b<=low for a,b,k in claims)
    return dict(passed=True,adoption_markers=3,content_markers=3,immutable_header=header[:20],initial_content=initialized)

def inspect_native(observed,contract,kernel,site,read,*,layout,boot_contract,owners):
    assert contract['schema']==SCHEMA and site['kernel_sha256']==digest(kernel)
    assert all(not observed.get(k) for k in ['provider_abort','terminal_events','context_rejection',
        'early_ap','process_entry','application_syscall','kernel_failure_site'])
    source=inspect_source_calls(observed,site,kernel)
    initial=inspect_initial_boot(observed,boot_contract,contract,layout,kernel,read('bzImage'),read)
    initialization=inspect_initialization(observed,contract,kernel,site,read,layout,boot_contract)
    writers=inspect_writers(observed,contract,kernel,site,read,layout,boot_contract,owners)
    ordinary=None
    if site['selection']==0:
        from retained_image_tables import inspect as retirement
        ordinary=retirement(observed,layout,boot_contract,owners,read)
        assert len(observed['phases'])==7 and len(observed['domain_calls'])==3
    else:
        assert len(observed['phases'])==4 and len(observed['domain_calls'])==2
    # Samples are captured throughout all constructor, callback and ordinary
    # checkpoints. They must preserve the published header and fixed content.
    initialized=initialization['initial_content']
    fixed=[i for i in range(32) if i not in [21,22,25,27,28,31]]
    adopted=published=False
    for sample in observed['returned_header_samples']:
        words=sample['words']
        if words==[0]*32:
            assert not adopted
        elif words==initialization['immutable_header']+[0]*12:
            assert not published
            adopted=True
        else:
            assert adopted and all(words[i]==initialized[i] for i in fixed)
            assert words[21] in range(6)
            if words[21]==0:assert words==initialized
            else:
                assert words[22]==1 and words[25]==site['process_return'] and words[27]==initialized[30]
                assert words[28]==observed['returned_writers'][2]['record_words'][28]
                assert words[31]==(0 if words[21]==1 else 1)
            published=True
    assert adopted and published and observed['returned_header_samples'][-1]['words'][21]==5
    return dict(passed=True,source=source,initial=initial,initialization=initialization,
        writers=writers,ordinary_retirement=ordinary,returned_terminal_admission=False,
        public_initialization=False,native_execution=False)

def controls(observed,replay):
    mutations={
        'lost-marker':lambda d:d['returned_writers'].pop(4),
        'invented-phase':lambda d:d['returned_writers'][11]['record_words'].__setitem__(21,6),
        'early-admission':lambda d:d['returned_writers'][5]['record_words'].__setitem__(21,3),
        'lost-expiration':lambda d:d['returned_writers'][14]['record_words'].__setitem__(21,4),
        'foreign-provider':lambda d:d['returned_writers'][2]['record_words'].__setitem__(23,1),
        'foreign-controller':lambda d:d['returned_writers'][2]['record_words'].__setitem__(24,1),
        'foreign-caller':lambda d:d['returned_writers'][2]['record_words'].__setitem__(25,1),
        'wrong-extent':lambda d:d['returned_writers'][2]['record_words'].__setitem__(26,96),
        'wrong-retired-sp':lambda d:d['returned_writers'][11]['record_words'].__setitem__(27,1),
        'foreign-root':lambda d:d['returned_writers'][11]['record_words'].__setitem__(28,1),
        'lost-native-result':lambda d:d['returned_writers'][5]['record_words'].__setitem__(31,0),
        'foreign-invocation':lambda d:d['returned_writers'][5]['record_words'].__setitem__(22,2),
        'lost-pin':lambda d:d['returned_writers'][5]['active_owners'][0]['record'].__setitem__(6,0),
        'lost-generation':lambda d:d['returned_writers'][5]['active_owners'][0]['record'].__setitem__(5,0),
        'foreign-thread':lambda d:d['returned_writers'][5].__setitem__('ptid',[-1,-1,-1]),
        'foreign-view':lambda d:d['returned_writers'][5]['context']['registers'].__setitem__('cr3',0x101000),
        'dirty-producer-tail':lambda d:d['returned_writers'][5]['controller_words'].__setitem__(77,1),
        'unprepared-producer':lambda d:d['returned_writers'][0]['controller_words'].__setitem__(23,0),
        'invented-acknowledgment':lambda d:d['returned_writers'][5]['state']['journal'].__setitem__(5,1),
    }
    if observed.get('writer_restore_failure'):
        mutations['successful-restore-invented']=lambda d:d['writer_restore_failure'].__setitem__('result',1)
        mutations['lost-local-rejection']=lambda d:d['returned_writers'].pop()
    rejected=[]
    for name,mutate in mutations.items():
        altered=deepcopy(observed);mutate(altered)
        try:replay(altered)
        except (AssertionError,ValueError,KeyError,IndexError,struct.error):rejected.append(name)
        else:raise AssertionError('altered saved writer observation accepted: '+name)
    return dict(rejected=len(rejected),cases=rejected,native_execution=False,guest_state_mutation=False)
