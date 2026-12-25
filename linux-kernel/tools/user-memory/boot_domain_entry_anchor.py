"""Independent TK-DEC-308 entry ABI reader; raw arguments grant no admission."""
from copy import deepcopy
import hashlib,re,struct
from boot_domain_returned_resource import (elf,symbol,source_object,one,digest,SYMBOL,RESERVATION,read_artifacts)
from boot_image_binding import symbols,check_pages
from boot_participant_source_lowering import loaded,check_inputs
from boot_domain_process_producer import decode,bind_boot_resource
from boot_domain_provider_native import owned_functions,inspect_source_calls,inspect_initial_boot,inspect_support
from boot_domain_returned_content import expected_header,expected_content,ISSUER

ROLE='boot-domain-entry-anchor-constructor'
RUNTIME='boot-domain-returned-writer-runtime'
SCHEMA='topal.boot-domain.entry-anchor-fixture.x86_64/1'
RULE='TOPAL-SYSTEMS-BOOT-DOMAIN-ENTRY-ANCHOR-001'
HOOK='topal_x86_returned_phase_hook_v1'
PROCESS_RETURN='topal_x86_returned_process_return_v1'
SITES=['topal_x86_returned_hook_site_'+str(i)+'_v1' for i in range(6)]


ADAPTER='boot-domain-root-anchor-adapter'
VECTOR_ROLE='boot-domain-anchored-fault-entry'
ENTRY='topal_x86_boot_domain_anchored_entry_v1'
OBSERVE='topal_x86_boot_domain_anchor_observe_v1'
FAULT='topal_x86_returned_entry_anchor_fault_v1'

def anchor_vectors(kernel,contract):
    c=contract['entry_anchor']
    required=dict(schema='topal.boot-domain.entry-anchor.x86_64/1',rule=RULE,
        vector_role=VECTOR_ROLE,adapter_role=ADAPTER,constructor=ROLE,
        preserve_gate='topal_x86_boot_domain_anchor_preserve_gate_v1',bsp_probe_gate=6,bsp_probe_ist=2,
        entry=ENTRY,observer=OBSERVE,fault=FAULT,
        anchor='interrupted-source-root-register',register='r15',argument='rdx',frame_words=7,
        frame_unchanged=True,old_handler='topal_x86_boot_domain_fault_entry_v1',raw_anchor_only=True,
        native_qualified=False,returned_terminal_admission=False,public_initialization=False)
    return _anchor_vectors(kernel,contract,required)

def _anchor_vectors(kernel,contract,required):
    c=contract['entry_anchor']
    assert set(c)==set(required)|{'combined_runtime_stack_bytes'}
    assert all(c[k]==v and type(c[k]) is type(v) for k,v in required.items())
    assert type(c['combined_runtime_stack_bytes']) is int and 0<c['combined_runtime_stack_bytes']<=4096
    facts=symbols(kernel,['topal_x86_boot_domain_vectors_v1',ENTRY,OBSERVE,FAULT])
    table=facts['topal_x86_boot_domain_vectors_v1']
    assert table['type']==2 and table['size']==8192 and table['address']%32==0
    marker=owned_functions(kernel,required['adapter_role'],[ENTRY,OBSERVE])
    assert all(facts[n]==dict(marker[n],type=2) for n in [ENTRY,OBSERVE])
    # Decode every selected stub independently of the Rust object generator.
    for vector in range(256):
        expected=bytes.fromhex('fcfa')
        if vector not in [8,10,11,12,13,14,17]:expected+=bytes.fromhex('6a00')
        expected+=b'\x68'+struct.pack('<I',vector)+bytes.fromhex('4889e6bf')+struct.pack('<I',vector)
        expected+=bytes.fromhex('4c89fa4883e4f0e8')
        pc=table['address']+32*vector
        actual=loaded(kernel,pc,32)
        assert actual[:len(expected)]==expected
        relative=struct.unpack_from('<i',actual,len(expected))[0]
        assert pc+len(expected)+4+relative==facts[ENTRY]['address']
        end=len(expected)+4
        assert actual[end:]==bytes.fromhex('0f0b')+b'\x90'*(32-end-2)
    return dict(passed=True,vectors=256,stride=32,entry=facts[ENTRY],observer=facts[OBSERVE],
        vector6=table['address']+6*32,fault=facts[FAULT],raw_anchor_only=required['raw_anchor_only'])

def inspect_adapter_stack_accesses(disassembly):
    count=0
    for line in disassembly.splitlines():
        if ':' not in line:continue
        address,body=line.split(':',1)
        if not address.strip() or any(c not in '0123456789abcdefABCDEF' for c in address.strip()):continue
        fields=body.split()
        if not fields:continue
        instruction=fields[0]
        if instruction.startswith('nop'):continue
        for operand in re.findall(r'\(([^)]*)\)',body):
            assert operand in ['%rsp','%rbp'],'raw adapter has nonstack memory operand: '+body
            count+=1
    return dict(passed=True,stack_memory_operands=count,pointed_to_anchor_access=False)


def source_sites(kernel,contract):
    return _source_sites(kernel,contract,SCHEMA,RUNTIME,True)

def _source_sites(kernel,contract,schema,runtime_role,raw_only):
    assert contract['schema']==schema and contract['mode']==2
    assert contract['provider_failure']['selection']==0
    assert contract['provider_failure']['constructor']==ROLE
    assert contract['provider_failure']['runtime']==runtime_role
    w=contract['returned_writers']
    selection=w['selection']
    assert selection==0 and contract['entry_anchor']['raw_anchor_only'] is raw_only
    assert type(selection) is int and selection in [0,1]
    assert w==dict(schema='topal.boot-domain.returned-writers.x86_64/1',rule='TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-WRITERS-001',
        selection=selection,runtime=runtime_role,hook=HOOK,sites=SITES[:5+selection],process_return=PROCESS_RETURN,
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
    fault=symbols(kernel,[FAULT])[FAULT]
    assert fault['type']==2 and fault['size']==0
    assert fault['address']==hooks[3]['end']
    assert loaded(kernel,fault['address'],2)==bytes.fromhex('0f0b')
    assert hooks[4]['start']==hooks[3]['end']+2
    assert calls[-1]['return_pc']+10<=hooks[0]['start']<producer['root_calls'][0]['argument']<returned
    marker=owned_functions(kernel,runtime_role,['v.observe',HOOK])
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
    return dict(schema='topal.kernel.entry-anchor-sites.x86_64/1',selection=selection,
        kernel_sha256=digest(kernel),producer=producer,source_calls=calls,hooks=hooks,
        anchor_fault=fault['address'],process_return=returned,success_ret=success_ret,writer_observe=marker['v.observe']['address'],restore_failure=failure,
        native_execution=False,returned_terminal_admission=False)

def inspect_storage(raw,metadata):
    assert metadata['contract']['schema']==SCHEMA
    return _inspect_storage(raw,metadata,SCHEMA,source_sites)

def _inspect_storage(raw,metadata,schema,source_reader):
    c, plan = metadata['contract'], metadata['plan']
    assert c['schema'] == schema and plan['returned_adoption'] is True
    assert plan['returned_content'] is True
    assert plan['returned_writers'] == c['returned_writers']['selection']
    assert plan['entry_anchor'] is True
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
    site = source_reader(raw['kernel'],c)
    return dict(passed=True,region=r['region'],site=site,native_execution=False,
        returned_phase_runtime_qualified=False)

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

def inspect_writer_prefix(observed,contract,kernel,site,read,layout,boot,owners):
    return _inspect_writer_prefix(observed,contract,kernel,site,read,layout,boot,owners,SCHEMA)

def _inspect_writer_prefix(observed,contract,kernel,site,read,layout,boot,owners,schema,writer_kinds=None):
    assert contract['schema']==schema and contract['kernel_sha256']==digest(kernel)
    assert observed['passed'] is True and observed['target_state_injected'] is False
    selection=site['selection']
    assert writer_kinds is None or type(writer_kinds) is int and writer_kinds in [1,4,5]
    count=4 if writer_kinds is None else writer_kinds
    sequence=[(stage,kind) for kind in range(count) for stage in range(3)]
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
    return dict(passed=True,writer_markers=len(rows),begin_return_admission_retirement=count>=4,
        invocation=1,final_phase=4 if writer_kinds is None else {1:1,4:4,5:5}[count],bootstrap_words_checked_per_marker=2560,complete_live_owners=5,
        controller_bytes=624,actual_failed_restore=bool(selection),local_rejection=bool(selection),
        returned_terminal_admission=False,public_initialization=False)

def inspect_entry(observed,contract,kernel,site,read,owners):
    return _inspect_entry(observed,contract,kernel,site,read,owners,anchor_vectors,[])

def _inspect_entry(observed,contract,kernel,site,read,owners,vectors_reader,additional_points,point_phases=None):
    source=observed['anchor_source_fault'];vector=observed['anchor_vector_entry']
    argument=observed['anchor_argument'];rejected=observed['anchor_rejected']
    points=[source,vector,argument,rejected]+additional_points
    if point_phases is None:point_phases=[4]*len(points)
    assert len(point_phases)==len(points) and all(type(v) is int and v in [4,6] for v in point_phases)
    code=vectors_reader(kernel,contract)
    slot=contract['continuation']['backing']['regions']['slots']['start']
    symbols_needed=['topal_x86_participant_slots_v1','topal_x86_boot_domain_vectors_v1']
    addresses={n:v['address'] for n,v in symbols(kernel,symbols_needed).items()}
    last=observed['returned_writers'][-1]
    record=last['record_words']
    assert record[21:23]==[4,1] and record[31]==1
    for ordinal,row in enumerate(points):
        assert row['ptid']==observed['domain_calls'][0]['ptid']
        expected=record[:];expected[21]=point_phases[ordinal]
        assert row['record_words']==expected and row['controller_words']==last['controller_words']
        assert row['state']['journal']==last['state']['journal']
        assert row['state']['entry']==last['state']['entry']
        assert row['state']['bridge']==last['state']['bridge']
        assert row['state']['journal'][:9]==[1,0,1,2,3,0,0,0,100000000]
        assert row['state']['journal'][64:]==[0]*192
        ranges=check_owners(row,owners,read)
        assert all(all(a[k]==b[k] for k in ['owner','token','record','cells','start','bytes'])
            for a,b in zip(row['active_owners'],last['active_owners']))
        inspect_retained_state(row['state'],observed,contract,addresses,read)
        regs=row['context']['registers']
        assert [regs[k] for k in ['cr0','cr3','cr4','cs','ss']]==[0x80010011,ranges[0][0],32,16,24 if ordinal==0 else 0]
        assert regs['eflags']&0x700==0
        efer=re.search(r'\bEFER=([0-9a-fA-F]+)',row['context']['monitor'])
        assert efer and int(efer.group(1),16)==0xd00
        for name,wanted in [('GDT',(slot+12288,63)),('IDT',(slot+20480,4095))]:
            m=re.search(name+r'=\s*([0-9a-fA-F]+)\s+([0-9a-fA-F]+)',row['context']['monitor'])
            assert m and tuple(int(v,16) for v in m.groups())==wanted
        tr=re.search(r'TR =([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)',row['context']['monitor'])
        assert tr and tuple(int(v,16) for v in tr.groups())==(48,slot+12416,103)
        stack=row['stack'];payload=read(stack['file'])
        top=record[30] if ordinal==0 else slot+32768
        assert stack['start']==regs['rsp'] and stack['end']==top
        assert len(payload)==stack['bytes']==top-regs['rsp']<=4096 and digest(payload)==stack['sha256']
        if ordinal==0:assert len(payload)==0
        else:assert slot+28672<=regs['rsp']<top
    assert source['context']['registers']['rip']==site['anchor_fault']
    assert vector['context']['registers']['rip']==code['vector6']
    assert argument['context']['registers']['rip']==code['observer']['address']
    assert source['context']['registers']['rsp']==record[27]==record[30]
    original=source['context']['registers']['r15']
    assert original==record[28]==source['active_owners'][0]['start']
    assert vector['context']['registers']['r15']==original
    hardware=vector['hardware_frame']
    assert len(hardware)==5 and hardware[:2]==[site['anchor_fault'],16]
    assert hardware[2]&0x700==0 and hardware[3:]==[record[30],24]
    assert vector['context']['registers']['rsp']==slot+32768-40
    assert argument['vector']==6 and argument['raw_anchor']==original
    assert argument['frame_address']==slot+32768-56
    assert argument['frame_words']==[6,0]+hardware
    assert rejected['slot']==0 and rejected['vector']==6
    assert rejected['frame_address']==argument['frame_address'] and rejected['frame_words']==argument['frame_words']
    return dict(passed=True,native_points=len(points),raw_anchor=original,hardware_frame_words=5,
        normalized_frame_words=7,actual_fault_vector=6,actual_ss_after_entry=0,
        legacy_rejection=True,phase_after_rejection=point_phases[3],terminal_acknowledgment=False,
        returned_terminal_admission=False,scope='Actual raw entry ABI and existing-handler rejection only')

def inspect_native(observed,contract,kernel,site,read,*,layout,boot_contract,owners):
    return _inspect_native(observed,contract,kernel,site,read,layout=layout,boot_contract=boot_contract,owners=owners,
        schema=SCHEMA,entry_reader=inspect_entry)

def _inspect_native(observed,contract,kernel,site,read,*,layout,boot_contract,owners,schema,entry_reader,final_phase=4):
    assert type(final_phase) is int and final_phase in [4,6]
    assert contract['schema']==schema and contract['kernel_sha256']==digest(kernel)
    assert observed['passed'] is True and observed['target_state_injected'] is False
    assert [p['phase'] for p in observed['phases']]==[0,1,2,3]
    calls=observed['domain_calls']
    assert [c['operation'] for c in calls]==[0,1]
    returned=symbols(kernel,['topal_x86_participant_continuation_return_v1'])['topal_x86_participant_continuation_return_v1']['address']
    for ordinal,call in enumerate(calls):
        assert call['ordinal']==ordinal and call['ptid']==calls[0]['ptid']
        assert call['return_pc']==site['source_calls'][ordinal]['return_pc']
        assert call['result']==1 and call['return_site']==returned
        assert call['before']['registers']==call['after']['registers']
    assert all(not observed.get(k) for k in ['provider_abort','terminal_events','context_rejection',
        'early_ap','process_entry','application_syscall','kernel_failure_site'])
    initial=inspect_initial_boot(observed,boot_contract,contract,layout,kernel,read('bzImage'),read)
    initialization=inspect_initialization(observed,contract,kernel,site,read,layout,boot_contract)
    writers=_inspect_writer_prefix(observed,contract,kernel,site,read,layout,boot_contract,owners,schema)
    entry=entry_reader(observed,contract,kernel,site,read,owners)
    assert len(observed['retention_events'])==33
    fixed=[i for i in range(32) if i not in [21,22,25,27,28,31]]
    initialized=initialization['initial_content'];adopted=published=False
    for sample in observed['returned_header_samples']:
        words=sample['words']
        if words==[0]*32:assert not adopted
        elif words==initialization['immutable_header']+[0]*12:
            assert not published;adopted=True
        else:
            assert adopted and all(words[i]==initialized[i] for i in fixed)
            assert words[21] in range(5) or final_phase==6 and words[21]==6
            if words[21]==0:assert words==initialized
            else:
                assert words[22]==1 and words[25]==site['process_return'] and words[27]==initialized[30]
                assert words[28]==observed['returned_writers'][2]['record_words'][28]
                assert words[31]==(0 if words[21]==1 else 1)
            published=True
    assert adopted and published and observed['returned_header_samples'][-1]['words'][21]==final_phase
    return dict(passed=True,initial=initial,initialization=initialization,writers=writers,entry=entry,
        source_returns=2,exec_exit_observations=33,ordinary_retirement_completed=False,
        returned_terminal_admission=False,public_initialization=False,native_execution=False)

def controls(observed,replay):
    mutations={
        'lost-native-vector':lambda d:d.pop('anchor_vector_entry'),
        'lost-native-argument':lambda d:d.pop('anchor_argument'),
        'foreign-raw-anchor':lambda d:d['anchor_argument'].__setitem__('raw_anchor',1),
        'foreign-interrupted-register':lambda d:d['anchor_vector_entry']['context']['registers'].__setitem__('r15',1),
        'foreign-source-register':lambda d:d['anchor_source_fault']['context']['registers'].__setitem__('r15',1),
        'wrong-vector':lambda d:d['anchor_argument'].__setitem__('vector',14),
        'wrong-normalized-frame':lambda d:d['anchor_argument']['frame_words'].__setitem__(2,1),
        'wrong-hardware-frame':lambda d:d['anchor_vector_entry']['hardware_frame'].__setitem__(3,1),
        'foreign-current-root':lambda d:d['anchor_argument']['context']['registers'].__setitem__('cr3',0x101000),
        'invented-admission':lambda d:d['anchor_rejected']['state']['journal'].__setitem__(7,1),
        'invented-shared-reason':lambda d:d['anchor_rejected']['state']['journal'].__setitem__(1,1),
        'lost-live-pin':lambda d:d['anchor_argument']['active_owners'][0]['record'].__setitem__(6,0),
        'lost-rejection':lambda d:d.pop('anchor_rejected'),
        'wrong-actual-ss':lambda d:d['anchor_argument']['context']['registers'].__setitem__('ss',24),
        'wrong-frame-address':lambda d:d['anchor_argument'].__setitem__('frame_address',1),
        'foreign-thread':lambda d:d['anchor_argument'].__setitem__('ptid',[-1,-1,-1]),
        'wrong-controller-tail':lambda d:d['anchor_rejected']['controller_words'].__setitem__(77,1),
        'premature-expiration':lambda d:d['anchor_argument']['record_words'].__setitem__(21,5),
        'lost-invocation':lambda d:d['returned_writers'][11]['record_words'].__setitem__(22,0),
        'invented-terminal-record':lambda d:d['anchor_rejected']['state']['journal'].__setitem__(64,2),
    }
    rejected=[]
    for name,mutate in mutations.items():
        changed=deepcopy(observed);mutate(changed)
        try:replay(changed)
        except (AssertionError,ValueError,KeyError,IndexError,struct.error):rejected.append(name)
        else:raise AssertionError('altered raw-anchor observation accepted: '+name)
    return dict(rejected=len(rejected),cases=rejected,native_execution=False,guest_state_mutation=False)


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


def exception_bytes_anchor(slot,low,vectors,original_gdt,original_idt,bsp):
    from boot_domain_healthy import exception_bytes
    data=bytearray(exception_bytes(slot,low,vectors,original_gdt,original_idt,bsp))
    if bsp:
        target=vectors+6*32
        lo=(target&65535)|((target&0xffff0000)<<32)|(16<<16)|(2<<32)|(0x8e<<40)
        struct.pack_into('<QQ',data,8192+6*16,lo,target>>32)
    return bytes(data)

def inspect_support_anchor(state, observed, contract, addresses, read):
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
        expected = exception_bytes_anchor(base + member * 36864, state['entry'][4],
                                   addresses['topal_x86_boot_domain_vectors_v1'], gdt, idt, member == 0)
        offset = member * 36864 + 12288
        assert data[offset:offset + 12288] == expected[:12288]
    return data

def inspect_retained_state(state, observed, contract, addresses, read):
    """Support plus every ordinary bank retained during selected failure."""
    data = inspect_support_anchor(state, observed, contract, addresses, read)
    previous = observed['phases'][3]['banks']
    assert len(state['ordinary_banks']) == len(previous)
    for bank, original in zip(state['ordinary_banks'], previous):
        assert all(bank[key] == original[key] for key in ['token', 'record', 'cells'])
        assert bank['start'] == original['base']
        payload = read(bank['file'])
        assert len(payload) == bank['bytes'] == original['bytes']
        assert hashlib.sha256(payload).hexdigest() == bank['sha256'] == original['data_sha256']
    return data
