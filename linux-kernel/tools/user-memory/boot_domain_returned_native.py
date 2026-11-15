"""Exact private four-case candidate guard. No capture grants live authority."""
import re
import struct
from copy import deepcopy
import boot_domain_entry_anchor as raw
from boot_domain_entry_anchor import read_artifacts, check_inputs, owned_functions, inspect_adapter_stack_accesses
from boot_domain_process_producer import decode
from boot_domain_returned_producer import PREFIX, CLEAR_REGISTERS, EPILOGUE
from boot_participant_source_lowering import loaded
from boot_image_binding import symbols

SCHEMA='topal.boot-domain.returned-native-fixture.x86_64/1'
RULE='TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-NATIVE-001'
ROLE=raw.ROLE
RUNTIME='boot-domain-returned-qualification-runtime'
ADAPTER='boot-domain-returned-qualification-adapter'
VECTOR_ROLE=raw.VECTOR_ROLE
ENTRY,OBSERVE,FAULT=raw.ENTRY,raw.OBSERVE,raw.FAULT
TERMINAL='topal_x86_returned_terminal_entry_v1'
SELECT='topal_x86_returned_phase_select_v1'
CASES={'healthy':0,'returned':1,'early':2,'expired':3}

def candidate(case):
    assert type(case) is int and case in CASES.values()
    return dict(schema='topal.boot-domain.returned-native-candidate.x86_64/1',rule=RULE,
        case=case,runtime=RUNTIME,adapter=ADAPTER,terminal_entry=TERMINAL,purpose=5,
        initial_invocation=1,selector_attempts=1,test_only=True,image_selected=True,native_qualified=False,
        public_initialization=False,production_qualified=False)

def check_contract(c):
    assert c['schema']==SCHEMA
    actual=c['returned_native'];wanted=candidate(actual['case'])
    assert type(actual) is dict and set(actual)==set(wanted)
    assert all(type(actual[k]) is type(v) and actual[k]==v for k,v in wanted.items())
    assert 'normalized_view' not in c and 'phase_selection' not in c
    assert c['provider_failure']['selection']==0
    return actual['case']

def anchor_vectors(kernel,c):
    check_contract(c)
    required=dict(schema='topal.boot-domain.returned-native-entry.x86_64/1',rule=RULE,
        vector_role=VECTOR_ROLE,adapter_role=ADAPTER,constructor=ROLE,
        preserve_gate='topal_x86_boot_domain_anchor_preserve_gate_v1',bsp_probe_gate=6,bsp_probe_ist=2,
        entry=ENTRY,observer=OBSERVE,fault=FAULT,anchor='interrupted-source-root-register',
        register='r15',argument='rdx',frame_words=7,frame_unchanged=True,
        old_handler='topal_x86_boot_domain_fault_entry_v1',raw_anchor_only=True,
        native_qualified=False,returned_terminal_admission=False,public_initialization=False)
    result=raw._anchor_vectors(kernel,c,required)
    names=[TERMINAL,SELECT,'r.observe','r.bindings','t.observe','t.context','t.bindings',
        'e.snapshot','e.observe','topal_x86_returned_entry_view_v1','d.record']
    result['runtime']=owned_functions(kernel,RUNTIME,names)
    return result

def source_sites(kernel,c):
    return _source_sites(kernel,c,check_contract,RUNTIME,'topal.kernel.returned-native-sites.x86_64/1')

def _source_sites(kernel,c,guard,runtime,site_schema):
    case=guard(c)
    assert c['mode']==2 and c['provider_failure']['constructor']==ROLE
    assert c['provider_failure']['runtime']==runtime
    wanted=dict(schema='topal.boot-domain.returned-writers.x86_64/1',
        rule='TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-WRITERS-001',selection=0,runtime=runtime,
        hook=raw.HOOK,sites=raw.SITES[:5],process_return=raw.PROCESS_RETURN,
        callback_kinds=['begin','returned','admitted','retired','expired','require-active'],
        controller_bytes=624,argument_bytes=104,native_qualified=False,
        returned_terminal_admission=False,public_initialization=False)
    assert c['returned_writers']==wanted
    assert all(type(c['returned_writers'][k]) is type(v) for k,v in wanted.items())
    producer=decode(kernel);assert c['kernel_sha256']==producer['kernel_sha256']
    process=loaded(kernel,producer['process']['address'],producer['process']['size'])
    transfer=PREFIX+(b'\x0f\x0b' if case==2 else b'')+CLEAR_REGISTERS+bytes.fromhex('0f01f8e9')
    assert process.count(transfer)==process.count(EPILOGUE)==1
    at=process.index(transfer);relative=at+len(transfer)
    cleanup=relative+4+struct.unpack_from('<i',process,relative)[0]
    assert process[cleanup:cleanup+2]==bytes.fromhex('31f6')
    assert at<cleanup<process.index(EPILOGUE)
    if case==2:
        # This provider fault must not turn on the older getpid syscall probe.
        assert loaded(kernel,producer['syscall_admission_end']+6,5)!=bytes.fromhex('89c083f827')
    names=['topal_x86_participant_continuation_call_v1','topal_x86_systems_fatal',
        raw.HOOK,raw.PROCESS_RETURN,FAULT,*raw.SITES[:5]]
    facts=symbols(kernel,names);root=facts['_topal_kernel_entry']
    body=loaded(kernel,root['address'],root['size']);calls=[]
    for offset in range(5,len(body)-4):
        if body[offset-5]!=0xbf or body[offset]!=0xe8:continue
        target=root['address']+offset+5+struct.unpack_from('<i',body,offset+1)[0]
        if target!=facts[names[0]]['address']:continue
        returned=root['address']+offset+5;check=loaded(kernel,returned,10)
        assert check[:6]==bytes.fromhex('4883f8010f85')
        assert returned+10+struct.unpack_from('<i',check,6)[0]==facts[names[1]]['address']
        calls.append(dict(operation=struct.unpack_from('<I',body,offset-4)[0],return_pc=returned))
    assert [r['operation'] for r in calls]==[0,1]
    hooks=[]
    for kind,name in enumerate(raw.SITES[:5]):
        site=facts[name];padded=kind in [1,2]
        assert site['type']==2 and site['size']==0
        low=site['address']-(23 if padded else 19)
        prefix=bytes.fromhex('4889c14889e24c89febf')+struct.pack('<I',kind)
        if padded:prefix+=bytes.fromhex('4883ec08')
        actual=loaded(kernel,low,len(prefix)+5+(4 if padded else 0))
        assert actual[:len(prefix)]==prefix and actual[len(prefix)]==0xe8
        assert low+len(prefix)+5+struct.unpack_from('<i',actual,len(prefix)+1)[0]==facts[raw.HOOK]['address']
        if padded:assert actual[-4:]==bytes.fromhex('4883c408')
        assert root['address']<=low<low+len(actual)<=root['address']+root['size']
        hooks.append(dict(kind=kind,start=low,return_pc=site['address'],end=low+len(actual),
            bytes=actual.hex(),alignment_bytes=8 if padded else 0))
    returned=producer['root_calls'][0]['call']+5
    assert returned==facts[raw.PROCESS_RETURN]['address']==hooks[1]['start']
    result=loaded(kernel,hooks[1]['end'],8)
    assert result[:4]==bytes.fromhex('84c00f84')
    assert hooks[1]['end']+8+struct.unpack_from('<i',result,4)[0]==facts[names[1]]['address']
    assert hooks[2]['start']==hooks[1]['end']+8
    assert loaded(kernel,hooks[2]['end'],4)==bytes.fromhex('4883c468')
    assert hooks[3]['start']==hooks[2]['end']+4
    fault=facts[FAULT];assert fault['type']==2 and fault['size']==0
    assert loaded(kernel,fault['address'],2)==bytes.fromhex('0f0b')
    failure=None
    if case in [0,2]:
        assert loaded(kernel,hooks[3]['end'],4)==bytes.fromhex('eb020f0b')
        assert fault['address']==hooks[3]['end']+2 and hooks[4]['start']==fault['address']+2
    elif case==1:
        assert fault['address']==hooks[3]['end'] and hooks[4]['start']==fault['address']+2
    else:
        assert hooks[4]['start']==hooks[3]['end']
        start=fault['address']-13;b=loaded(kernel,start,13)
        assert hooks[4]['end']<=start and b[:3]==bytes.fromhex('31ffe8') and b[7:]==bytes.fromhex('84c074020f0b')
        restore=symbols(kernel,['topal_x86_systems_static_image_process_restore_entry'])['topal_x86_systems_static_image_process_restore_entry']
        assert start+7+struct.unpack_from('<i',b,3)[0]==restore['address']
        guard=loaded(kernel,restore['address'],9)
        assert guard[:5]==bytes.fromhex('4885ff0f84')
        reject=restore['address']+9+struct.unpack_from('<i',guard,5)[0]
        assert loaded(kernel,reject,3)==bytes.fromhex('31c0c3')
        failure=dict(call=start+2,return_pc=start+7,target=restore['address'],argument=0,expected_result=0)
    assert calls[-1]['return_pc']+10<=hooks[0]['start']<producer['root_calls'][0]['argument']<returned
    marker=owned_functions(kernel,runtime,['v.observe'])
    actual_fault=producer['process']['address']+at+len(PREFIX) if case==2 else fault['address']
    return dict(schema=site_schema,case=case,selection=0,
        kernel_sha256=raw.digest(kernel),producer=producer,source_calls=calls,hooks=hooks,
        anchor_fault=actual_fault,compiled_view_fault=fault['address'],process_return=returned,
        success_ret=producer['process']['address']+process.index(EPILOGUE)+len(EPILOGUE)-1,
        writer_observe=marker['v.observe']['address'],restore_failure=failure,
        early_state2_store=actual_fault-9 if case==2 else None,
        native_execution=False,returned_terminal_admission=False)

def inspect_storage(data,metadata):
    c=metadata['contract'];case=check_contract(c)
    assert type(metadata['plan']['returned_native']) is int and metadata['plan']['returned_native']==case
    result=raw._inspect_storage(data,metadata,SCHEMA,source_sites)
    result['vectors']=anchor_vectors(data['kernel'],c)
    return result

def _monitor(row,name):
    found=re.search(r'\b'+name+r'=\s*([0-9a-fA-F]+)',row['context']['monitor'])
    assert found
    return int(found.group(1),16)

def _point(row,o,c,kernel,read,owners,record,controller,phase,*,source=False,slot=0):
    expected=record[:];expected[21]=phase
    assert row['record_words']==expected and row['controller_words']==controller
    ranges=raw.check_owners(row,owners,read)
    first=o['returned_writers'][0]
    assert all(all(a[k]==b[k] for k in ['owner','token','record','cells','start','bytes'])
        for a,b in zip(row['active_owners'],first['active_owners']))
    needed=['topal_x86_participant_slots_v1','topal_x86_boot_domain_vectors_v1']
    addresses={n:v['address'] for n,v in symbols(kernel,needed).items()}
    raw.inspect_retained_state(row['state'],o,c,addresses,read)
    regs=row['context']['registers'];stack=row['stack'];payload=read(stack['file'])
    base=addresses[needed[0]]+slot*36864
    top=record[30] if source else base+(32768 if slot==0 else 36864)
    low=record[29] if source else top-4096
    assert low<=regs['rsp']<=top and stack['start']==regs['rsp'] and stack['end']==top
    assert len(payload)==stack['bytes']==top-regs['rsp']<=4096 and raw.digest(payload)==stack['sha256']
    assert (row['ptid']==o['domain_calls'][0]['ptid'])==(slot==0)
    assert regs['cs']==16 and regs['ss']==(24 if source else 0) and regs['eflags']&0x700==0
    assert regs['cr0']==0x80010011
    if slot==0:assert regs['cr3']==ranges[0][0]
    else:
        assert regs['cr3']==symbols(kernel,['topal_x86_participant_root_v1'])['topal_x86_participant_root_v1']['address']
    if c['returned_native']['case']!=2 or slot:
        assert regs['cr4']==32 and _monitor(row,'EFER')==0xd00
    for name,wanted in [('GDT',(base+12288,63)),('IDT',(base+20480,4095))]:
        found=re.search(name+r'=\s*([0-9a-fA-F]+)\s+([0-9a-fA-F]+)',row['context']['monitor'])
        assert found and tuple(int(v,16) for v in found.groups())==wanted
    task=re.search(r'TR =([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)',row['context']['monitor'])
    assert task and tuple(int(v,16) for v in task.groups())==(48 if slot==0 else 32,base+12416,103)
    return ranges

def _snapshot(row,code,root,frame,slot,read,*,valid):
    regs=row['context']['registers'];at=row['snapshot_address'];values=row['snapshot_words']
    assert regs['rip']==code['e.snapshot']['address']
    assert [regs[k] for k in ['rdi','rsi','rdx','rcx']]==[6,frame,root,at]
    assert row['vector']==6 and row['raw_anchor']==root and row['frame_address']==frame
    assert len(values)==12 and at%16==0 and regs['rsp']+8<=at<at+96<=frame
    stack=row['stack'];assert struct.unpack_from('<12Q',read(stack['file']),at-stack['start'])==tuple(values)
    # Match the compiled scalar predicate independently, including the anchor
    # versus current-root distinction. No record value establishes this view.
    wanted=[0x80010011,root,32,0xd00,slot+12288,slot+20480,48,63,4095,16,0]
    assert values[:3]==[regs['cr0'],regs['cr3'],regs['cr4']]
    assert values[3]==_monitor(row,'EFER') and values[9:11]==[regs['cs'],regs['ss']]
    scalar=values[:11]==wanted and values[11]&0x700==0 and root!=0 and root%4096==0
    assert scalar is valid

def inspect_entry(o,c,kernel,site,read,owners):
    return _inspect_entry(o,c,kernel,site,read,owners,check_contract,anchor_vectors)

def _inspect_entry(o,c,kernel,site,read,owners,guard,vectors_reader,terminal_reader=None,frame_below_top=56):
    assert frame_below_top in [56,184]
    case=guard(c);assert case in [1,2,3]
    code=vectors_reader(kernel,c);runtime=code['runtime']
    source=o['anchor_source_fault'];vector=o['anchor_vector_entry'];argument=o['anchor_argument']
    last=o['returned_writers'][-1];record=last['record_words'];phase={1:4,2:1,3:5}[case]
    controller=source['controller_words'] if case==2 else last['controller_words']
    assert record[21]==phase and record[22]==1 and record[31]==(0 if case==2 else 1)
    if case==2:assert len(controller)==78 and controller[0]==2 and controller!=last['controller_words']
    _point(source,o,c,kernel,read,owners,record,controller,phase,source=True)
    for row in [vector,argument]:_point(row,o,c,kernel,read,owners,record,controller,phase)
    assert source['context']['registers']['rip']==site['anchor_fault']
    assert vector['context']['registers']['rip']==code['vector6']
    assert argument['context']['registers']['rip']==code['observer']['address']
    root=source['context']['registers']['r15'];sp=source['context']['registers']['rsp']
    assert vector['context']['registers']['r15']==argument['raw_anchor']==root
    hardware=vector['hardware_frame'];slot=c['continuation']['backing']['regions']['slots']['start']
    assert len(hardware)==5 and hardware[:2]==[site['anchor_fault'],16]
    assert hardware[2]&0x700==0 and hardware[3:]==[sp,24]
    assert vector['context']['registers']['rsp']==slot+32768-40
    frame=slot+32768-frame_below_top
    assert argument['vector']==6 and argument['frame_address']==frame
    assert argument['frame_words']==[6,0]+hardware
    if case==2:
        assert sp==controller[1] and sp<record[30]
    else:assert sp==record[27]==record[30] and root==record[28]==source['active_owners'][0]['start']
    views=o['native_views'];expected_views=2 if case==1 else 1
    assert len(views)==expected_views and [v['attempt'] for v in views]==list(range(expected_views))
    points=3
    for attempt,view in enumerate(views):
        selected=6 if attempt else phase
        snapshot=view['snapshot'];_point(snapshot,o,c,kernel,read,owners,record,controller,selected)
        _snapshot(snapshot,runtime,root,frame,slot,read,valid=case!=2)
        stages=view['stages'];assert [r['stage'] for r in stages]==([] if case==2 else list(range(4)))
        for stage,row in enumerate(stages):
            _point(row,o,c,kernel,read,owners,record,controller,selected)
            regs=row['context']['registers']
            assert regs['rip']==runtime['e.observe']['address'] and [regs['rdi'],regs['rsi']]==[stage,root]
        points+=1+len(stages)
    events=o['native_selection'];expected={1:[(0,0),(1,4),(2,6)],2:[(3,0)],3:[(0,0),(3,0)]}[case]
    assert [(r['stage'],r['value']) for r in events]==expected
    for row in events:
        selected=6 if row['stage']==2 else phase
        _point(row,o,c,kernel,read,owners,record,controller,selected)
        regs=row['context']['registers']
        assert regs['rip']==runtime['r.observe']['address'] and [regs['rdi'],regs['rsi'],regs['rdx']]==[row['stage'],root,row['value']]
    points+=len(events)
    prior=source['state']['journal'];assert prior[:9]==[1,0,1,2,3,0,0,0,100000000]
    assert prior[64:]==[0]*192
    for row in [source,vector,argument,*events,*[r for v in views for r in [v['snapshot'],*v['stages']]]]:
        assert row['state']['journal']==prior and row['state']['entry']==source['state']['entry']
        assert row['state']['bridge']==source['state']['bridge']
    if case!=1:
        rejected=o['anchor_rejected'];_point(rejected,o,c,kernel,read,owners,record,controller,phase)
        assert rejected['state']['journal']==prior and rejected['slot']==0 and rejected['vector']==6
        assert rejected['frame_address']==frame and rejected['frame_words']==argument['frame_words']
        assert not o.get('terminal_events') and not o.get('native_local') and 'native_record_input' not in o
        if case==3:
            failure=o['writer_restore_failure'];_point(failure,o,c,kernel,read,owners,record,controller,5,source=True)
            assert failure['result']==0 and failure['return_pc']==site['restore_failure']['return_pc']
            assert failure['context']['registers']['rip']==failure['return_pc']
            assert failure['context']['registers']['rsp']==record[30]
            assert failure['state']['journal']==prior
        return dict(passed=True,case=case,native_points=points+1,view_attempts=1,
            selection_won=False,phase=phase,pending_mask=3,terminal_acknowledgment=False)
    local=o['native_local'];assert [r['stage'] for r in local]==[0,1]
    for row in local:
        _point(row,o,c,kernel,read,owners,record,controller,6)
        assert row['state']['journal']==prior
        regs=row['context']['registers']
        assert regs['rip']==runtime['t.observe']['address'] and [regs['rdi'],regs['rsi']]==[row['stage'],root]
    recapture=o['native_recapture'];_point(recapture,o,c,kernel,read,owners,record,controller,6)
    _snapshot(recapture,runtime,root,frame,slot,read,valid=True)
    assert recapture['state']['journal']==prior
    inp=o['native_record_input'];_point(inp,o,c,kernel,read,owners,record,controller,6)
    regs=inp['context']['registers'];at=inp['context_address'];words=inp['context_words']
    first=(1<<32)|4102
    assert regs['rip']==runtime['d.record']['address']
    assert [regs[k] for k in ['rdi','rsi','rdx','rcx','r8']]==[0,6,frame,first,at]
    assert inp['slot']==0 and inp['vector']==6 and inp['first']==first
    assert at==recapture['snapshot_address'] and words==recapture['snapshot_words']+[5]
    assert struct.unpack_from('<13Q',read(inp['stack']['file']),at-inp['stack']['start'])==tuple(words)
    poisoned=prior[:];poisoned[0]=257;poisoned[1]=first
    assert inp['state']['journal']==poisoned
    consume=inspect_terminal if terminal_reader is None else terminal_reader
    terminal=consume(o,c,kernel,site,read,owners,record,controller,prior,words)
    return dict(passed=True,case=case,native_points=points+4+len(o['terminal_events']),view_attempts=2,
        selection_won=True,phase=6,actual_local_context_words=13,terminal=terminal,
        pending_mask=terminal.get('pending_mask',0),terminal_acknowledgment=terminal.get('bsp_acknowledgment',True),hardware_halt_verified=False)

def inspect_terminal(o,c,kernel,site,read,owners,record,controller,prior,local):
    from boot_domain_process_producer import check_bsp_first_progress
    from boot_domain_context import FIELDS
    events=o['terminal_events'];ordering=check_bsp_first_progress(events)
    assert [(r['kind'],r['slot']) for r in events]==[(2,0),(3,0),(2,1),(3,1),(4,0)]
    first=(1<<32)|4102;slotbase=c['continuation']['backing']['regions']['slots']['start']
    immutable={};park=owned_functions(kernel,ROLE,['p.park'])['p.park']
    for row in events:
        slot=row['slot'];_point(row,o,c,kernel,read,owners,record,controller,6,slot=slot)
        state=row['state'];j=state['journal'];regs=row['context']['registers']
        assert j[0]==(259 if row['kind']==4 else 257) and j[1]==first
        assert j[2:5]==prior[2:5] and j[8]==100000000 and j[10]==0 and j[12:64]==prior[12:64]
        assert j[5] in [0,2] and j[6] in [0,2] and j[6]&~j[5]==0 and j[11] in [0,1]
        assert j[64:96]==[0]*32 and j[128:160]==[0]*32 and j[192:]==[0]*64
        assert state['entry'][0]==source_entry(o)[0]|256 and state['entry'][1]==4102
        assert state['entry'][2:]==source_entry(o)[2:]
        assert state['bridge']==o['anchor_source_fault']['state']['bridge']
        for previous,start in immutable.values():assert j[start:start+32]==previous
        if row['kind']==2:
            start=96 if slot==0 else 160;entry=j[start:start+32]
            assert entry[:4]==[2,6 if slot==0 else 2,0,row['frame_address']]
            assert entry[5]==16 and entry[8]==24 and entry[6]&0x700==0
            assert row['frame_words']==[entry[1],entry[2],*entry[4:9]]
            assert entry[15:17]==[slot,first] and entry[24:]==[0]*8
            if slot==0:
                assert entry[4]==site['anchor_fault'] and entry[7]==record[30]
                assert [entry[i] for i in FIELDS]==local
            else:
                base=slotbase+36864
                assert park['address']<=entry[4]<park['address']+park['size']
                assert base<=entry[7]<base+8192
                wanted=[0x80010011,regs['cr3'],32,0xd00,base+12288,base+20480,32,63,4095,16,0,entry[22],2]
                assert entry[22]&0x700==0 and [entry[i] for i in FIELDS]==wanted
            immutable[slot]=(entry,start)
    final=events[-1]['state']['journal']
    assert final[:9]==[259,first,1,2,3,2,2,3,100000000]
    assert final[9]>0 and final[10:13]==[0,1,1]
    clock=events[-1]['state']['clock'];assert clock['config']==1 and 0<=clock['counter']-final[9]<final[8]
    assert set(immutable)=={0,1}
    return dict(passed=True,ordering=ordering,records=2,purposes=[5,2],ack_mask=3,reason=4102,
        notification_mask=2,delivery_mask=2,terminal_complete=True)

def source_entry(o):return o['anchor_source_fault']['state']['entry']

def inspect_native(o,c,kernel,site,read,*,layout,boot_contract,owners):
    return _inspect_native(o,c,kernel,site,read,layout=layout,boot_contract=boot_contract,owners=owners,
        guard=check_contract,entry_reader=inspect_entry,schema=SCHEMA)

def _inspect_native(o,c,kernel,site,read,*,layout,boot_contract,owners,guard,entry_reader,schema):
    case=guard(c)
    assert o['passed'] is True and o['target_state_injected'] is False
    assert c['kernel_sha256']==site['kernel_sha256']==raw.digest(kernel)
    assert all(not o.get(k) for k in ['provider_abort','context_rejection','early_ap','process_entry','application_syscall','kernel_failure_site'])
    assert [row['operation'] for row in o['domain_calls']]==([0,1,1] if case==0 else [0,1])
    returned=symbols(kernel,['topal_x86_participant_continuation_return_v1'])['topal_x86_participant_continuation_return_v1']['address']
    for i,row in enumerate(o['domain_calls']):
        assert row['ordinal']==i and row['ptid']==o['domain_calls'][0]['ptid']
        assert row['result']==1 and row['return_site']==returned and row['before']['registers']==row['after']['registers']
        if i<2:assert row['return_pc']==site['source_calls'][i]['return_pc']
        else:
            code=loaded(kernel,row['return_pc']-5,5)
            bridge=symbols(kernel,['topal_x86_participant_continuation_call_v1'])['topal_x86_participant_continuation_call_v1']['address']
            assert code[0]==0xe8 and row['return_pc']+struct.unpack_from('<i',code,1)[0]==bridge
    initial=raw.inspect_initial_boot(o,boot_contract,c,layout,kernel,read('bzImage'),read)
    initialized=raw.inspect_initialization(o,c,kernel,site,read,layout,boot_contract)
    writers=raw._inspect_writer_prefix(o,c,kernel,site,read,layout,boot_contract,owners,schema,{0:5,1:4,2:1,3:5}[case])
    ordinary=entry=None
    if case==0:
        from retained_image_tables import inspect as retirement
        assert not o.get('terminal_events') and 'anchor_argument' not in o
        ordinary=retirement(o,layout,boot_contract,owners,read)
        assert len(o['phases'])==7
    else:
        assert len(o['phases'])==4
        entry=entry_reader(o,c,kernel,site,read,owners)
    assert len(o['retention_events'])==33
    content=initialized['initial_content'];fixed=[i for i in range(32) if i not in [21,22,25,27,28,31]]
    adopted=published=False;final_phase={0:5,1:6,2:1,3:5}[case]
    for sample in o['returned_header_samples']:
        words=sample['words']
        if words==[0]*32:assert not adopted
        elif words==initialized['immutable_header']+[0]*12:assert not published;adopted=True
        else:
            assert adopted and all(words[i]==content[i] for i in fixed)
            assert words[21] in range(7)
            if words[21]==0:assert words==content
            else:
                assert words[22]==1 and words[25]==site['process_return'] and words[27]==content[30]
                assert words[28]==o['returned_writers'][2]['record_words'][28] and words[31]==(0 if words[21]==1 else 1)
            published=True
    assert adopted and published and o['returned_header_samples'][-1]['words'][21]==final_phase
    return dict(passed=True,case=case,initial=initial,initialization=initialized,writers=writers,entry=entry,
        ordinary_retirement=ordinary,phase=final_phase,actual_returned_admission=case==1,
        public_initialization=False,native_execution=False)

def controls(o,replay):
    case=bool(o.get('terminal_events'))
    mutations={
        'changed-invocation':lambda d:d['returned_writers'][2]['record_words'].__setitem__(22,2),
        'missing-writer':lambda d:d['returned_writers'].pop(),
        'missing-owner-pin':lambda d:d['returned_writers'][0]['active_owners'][0]['record'].__setitem__(6,0),
        'changed-frame':lambda d:d['anchor_argument']['frame_words'].__setitem__(5,0),
        'lost-view-input':lambda d:d['native_views'][0]['snapshot']['snapshot_words'].__setitem__(0,0),
    } if 'anchor_argument' in o else {
        'missing-expiration':lambda d:d['returned_writers'].pop(),
        'changed-invocation':lambda d:d['returned_writers'][2]['record_words'].__setitem__(22,2),
        'lost-retirement-phase':lambda d:d['phases'].pop(),
    }
    if case:
        mutations.update({
            'lost-local-purpose':lambda d:d['native_record_input']['context_words'].__setitem__(12,4),
            'missing-second-view':lambda d:d['native_views'].pop(),
            'early-ack':lambda d:d['terminal_events'][0]['state']['journal'].__setitem__(7,1),
            'foreign-peer-purpose':lambda d:d['terminal_events'][2]['state']['journal'].__setitem__(183,5),
            'missing-peer-ack':lambda d:d['terminal_events'].pop(3),
            'lost-record':lambda d:d['terminal_events'][0]['state']['journal'].__setitem__(96,0),
        })
    rejected=[]
    for name,mutate in mutations.items():
        changed=deepcopy(o);mutate(changed)
        try:replay(changed)
        except (AssertionError,ValueError,KeyError,IndexError,struct.error):rejected.append(name)
        else:raise AssertionError('altered native evidence accepted: '+name)
    return dict(rejected=len(rejected),cases=rejected,native_execution=False,guest_state_mutation=False)
