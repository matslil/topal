"""Explicit retained-entry candidates; a copied frame is not terminal admission."""
from copy import deepcopy
import struct
import boot_domain_entry_anchor as raw
import boot_domain_returned_native as base
from boot_domain_returned_native import read_artifacts,check_inputs,owned_functions,inspect_adapter_stack_accesses
from boot_participant_source_lowering import loaded
from boot_image_binding import symbols

SCHEMA='topal.boot-domain.retained-native-fixture.x86_64/1'
RULE='TOPAL-SYSTEMS-BOOT-DOMAIN-RETAINED-NATIVE-001'
ROLE=base.ROLE
RUNTIME='boot-domain-retained-native-runtime'
ADAPTER='boot-domain-retained-native-adapter'
VECTOR_ROLE='boot-domain-retained-native-fault-entry'
PROBE='q.reentry'
COPY='topal_x86_boot_domain_retain_frame_v1'
DISPATCH='topal_x86_boot_domain_retained_dispatch_v1'
STOP='topal_x86_boot_domain_retained_stop_v1'
GENERIC='topal_x86_boot_domain_observe_v1'
HELPERS=['q.retained.before','q.retained.partial','q.retained.ack','q.retained.complete']
CASES={'before-record':0,'partial-record':1,'before-ack':2,'after-complete':3}


def contract(case):
    assert type(case) is int and case in range(4)
    return dict(schema='topal.boot-domain.retained-native.x86_64/1',rule=RULE,
        runtime=RUNTIME,adapter=ADAPTER,vectors=VECTOR_ROLE,case=case,helper=HELPERS[case],
        probe=PROBE,bsp=0,original_case=1,ack_mask=3 if case==3 else 0,
        pending_mask=0 if case==3 else 3,expected_record_state=min(case,2),
        retained_frame_below_top=184,landing_bytes=128,retained_bytes=3968,
        test_only=True,shared_probe_effects=False,native_qualified=False,
        public_initialization=False,production_qualified=False)


def exact(actual,expected):
    assert type(actual) is dict and set(actual)==set(expected)
    assert all(type(actual[k]) is type(value) and actual[k]==value for k,value in expected.items())


def check_contract(c):
    assert c['schema']==SCHEMA
    assert type(c['mode']) is int and c['mode']==2
    assert c['public_source_initialization'] is c['production_qualified'] is False
    case=c['retained_native']['case'];exact(c['retained_native'],contract(case))
    expected=base.candidate(1);expected.update(runtime=RUNTIME,adapter=ADAPTER)
    exact(c['returned_native'],expected)
    assert all(k not in c for k in ['normalized_view','phase_selection','record_reentry','terminal_reentry'])
    assert type(c['provider_failure']['selection']) is int and c['provider_failure']['selection']==0
    return case


def inherited_case(c):
    check_contract(c)
    return 1


def source_sites(kernel,c):
    result=base._source_sites(kernel,c,inherited_case,RUNTIME,'topal.kernel.retained-native-sites.x86_64/1')
    result['retained_case']=check_contract(c)
    return result


def calls(kernel,function,target):
    code=loaded(kernel,function['address'],function['size']);result=[]
    for at in range(len(code)-4):
        if code[at]==0xe8 and function['address']+at+5+struct.unpack_from('<i',code,at+1)[0]==target:
            result.append(dict(call=function['address']+at,return_pc=function['address']+at+5))
    return result


def anchor_vectors(kernel,c):
    case=check_contract(c)
    expected=dict(schema='topal.boot-domain.retained-native-entry.x86_64/1',rule=RULE,
        vector_role=VECTOR_ROLE,adapter_role=ADAPTER,constructor=ROLE,
        preserve_gate='topal_x86_boot_domain_anchor_preserve_gate_v1',bsp_probe_gate=6,bsp_probe_ist=2,
        entry=base.ENTRY,observer=base.OBSERVE,fault=base.FAULT,
        anchor='interrupted-source-root-register',register='r15',argument='rdx',frame_words=7,
        frame_unchanged=False,old_handler='topal_x86_boot_domain_fault_entry_v1',raw_anchor_only=True,
        native_qualified=False,returned_terminal_admission=False,public_initialization=False,
        retained_frame_below_top=184,landing_bytes=128)
    entry=c['entry_anchor'];exact({k:v for k,v in entry.items() if k!='combined_runtime_stack_bytes'},expected)
    assert type(entry['combined_runtime_stack_bytes']) is int and 0<entry['combined_runtime_stack_bytes']<=3968
    names=['topal_x86_boot_domain_vectors_v1',base.ENTRY,base.OBSERVE,base.FAULT,COPY,DISPATCH,STOP]
    facts=symbols(kernel,names);table=facts[names[0]]
    assert table['type']==2 and table['size']==8192 and table['address']%32==0
    vector_owner=owned_functions(kernel,VECTOR_ROLE,[names[0],COPY,DISPATCH,STOP])
    assert all(facts[name]==dict(vector_owner[name],type=2) for name in vector_owner)
    adapter=owned_functions(kernel,ADAPTER,[base.ENTRY,base.OBSERVE])
    assert all(facts[name]==dict(adapter[name],type=2) for name in adapter)
    for vector in range(256):
        prefix=bytes.fromhex('fcfa')
        if vector not in [8,10,11,12,13,14,17]:prefix+=bytes.fromhex('6a00')
        prefix+=b'\x68'+struct.pack('<I',vector)+bytes.fromhex('4889e6bf')+struct.pack('<I',vector)+bytes.fromhex('4c89fae9')
        pc=table['address']+vector*32;code=loaded(kernel,pc,32)
        assert code[:len(prefix)]==prefix
        end=len(prefix)+4
        assert pc+end+struct.unpack_from('<i',code,len(prefix))[0]==facts[DISPATCH]['address']
        assert code[end:]==b'\x90'*(32-end)
    common=facts[DISPATCH];code=loaded(kernel,common['address'],35)
    assert common['size']==35 and code[0]==code[20]==0xe8
    assert common['address']+5+struct.unpack_from('<i',code,1)[0]==facts[COPY]['address']
    assert code[5:20]==bytes.fromhex('4885c074154889c64889c44883e4f0')
    assert common['address']+25+struct.unpack_from('<i',code,21)[0]==facts[base.ENTRY]['address']
    assert code[25:]==bytes.fromhex('0f0b90909090faf4ebfd')
    assert facts[STOP]['address']==common['address']+31 and facts[STOP]['size']==4
    copy=bytes.fromhex('48837e3000743d488d4680')
    for offset in range(0,56,8):copy+=bytes([0x48,0x8b,0x4e,offset,0x48,0x89,0x48,offset])
    copy+=bytes.fromhex('c331c0c3')
    assert facts[COPY]['size']==len(copy)==71 and loaded(kernel,facts[COPY]['address'],71)==copy
    required=[base.TERMINAL,base.SELECT,'r.observe','r.bindings','t.observe','t.context','t.bindings',
        'e.snapshot','e.observe','topal_x86_returned_entry_view_v1','d.record','d.notify_and_wait',
        'topal_x86_boot_domain_fault_entry_v1',PROBE,HELPERS[case],GENERIC]
    runtime=owned_functions(kernel,RUNTIME,required)
    assert runtime[PROBE]['size']==6 and loaded(kernel,runtime[PROBE]['address'],6)==bytes.fromhex('554889e50f0b')
    caller=runtime[HELPERS[case] if case<2 else GENERIC]
    probe_calls=calls(kernel,caller,runtime[PROBE]['address']);assert len(probe_calls)==1
    stages=calls(kernel,runtime['d.record'],runtime[HELPERS[case]]['address']);assert len(stages)==2
    return dict(passed=True,vectors=256,stride=32,entry=facts[base.ENTRY],observer=facts[base.OBSERVE],
        vector6=table['address']+6*32,fault=facts[base.FAULT],raw_anchor_only=True,runtime=runtime,
        copy=facts[COPY],dispatch=common,stop=facts[STOP],copy_return=common['address']+5,
        reentry_fault=runtime[PROBE]['address']+4,probe_return=probe_calls[0]['return_pc'],
        boundary_return=stages[case]['return_pc'] if case<2 else None,record_stage_calls=stages)


def inspect_storage(data,metadata):
    c=metadata['contract'];case=check_contract(c)
    assert type(metadata['plan']['retained_native']) is int and metadata['plan']['retained_native']==case
    assert type(metadata['plan']['returned_native']) is int and metadata['plan']['returned_native']==1
    assert 'record_reentry' not in metadata['plan'] and 'terminal_reentry' not in metadata['plan']
    result=raw._inspect_storage(data,metadata,SCHEMA,source_sites)
    result['vectors']=anchor_vectors(data['kernel'],c)
    return result


def inspect_entry(o,c,kernel,site,read,owners):
    vector=o['anchor_vector_entry'];argument=o['anchor_argument'];frame=argument['frame_address']
    assert frame==c['continuation']['backing']['regions']['slots']['start']+32584
    assert words_at(vector,vector['context']['registers']['rsp'],5,read)==vector['hardware_frame']
    rows=[argument,*o['native_selection'],*o['native_local'],o['native_recapture'],o['native_record_input']]
    rows += [row for view in o['native_views'] for row in [view['snapshot'],*view['stages']]]
    for row in rows:assert words_at(row,frame,7,read)==argument['frame_words']
    return base._inspect_entry(o,c,kernel,site,read,owners,inherited_case,anchor_vectors,
        terminal_reader=inspect_terminal,frame_below_top=184)


def words_at(row,address,count,read):
    assert type(address) is int and address%8==0 and type(count) is int and 0<=count<=13
    stack=row['stack'];payload=read(stack['file']);offset=address-stack['start']
    assert len(payload)==stack['bytes'] and raw.digest(payload)==stack['sha256']
    assert type(address) is int and offset>=0 and offset+count*8<=len(payload)
    return list(struct.unpack_from('<'+'Q'*count,payload,offset))


def peer_input(o,c,kernel,code,read,owners,record,controller):
    vector,inp=o['retained_peer_vector'],o['retained_peer_input']
    slot=c['continuation']['backing']['regions']['slots']['start']+36864;frame=slot+36864-184
    for row in [vector,inp]:base._point(row,o,c,kernel,read,owners,record,controller,6,slot=1)
    v=vector['context']['registers'];r=inp['context']['registers'];first=(1<<32)|4102
    assert v['rip']==symbols(kernel,['topal_x86_boot_domain_vectors_v1'])['topal_x86_boot_domain_vectors_v1']['address']+64
    assert v['rsp']==slot+36864-40 and vector['ptid']==inp['ptid']
    hardware=vector['hardware_frame'];assert all(type(v) is int for v in hardware) and len(hardware)==5
    park=owned_functions(kernel,ROLE,['p.park'])['p.park']
    assert park['address']<=hardware[0]<park['address']+park['size'] and hardware[1]==16
    assert hardware[2]&0x700==0 and slot<=hardware[3]<slot+8192 and hardware[4]==24
    assert words_at(vector,v['rsp'],5,read)==hardware
    at=inp['context_address'];values=inp['context_words']
    assert r['rip']==code['runtime']['d.record']['address'] and [r[k] for k in ['rdi','rsi','rdx','rcx','r8']]==[1,2,frame,first,at]
    assert [inp[k] for k in ['slot','vector','frame_address','first']]==[1,2,frame,first]
    assert inp['frame_words']==[2,0]+hardware and words_at(inp,frame,7,read)==inp['frame_words']
    assert at%16==0 and r['rsp']+8<=at<at+104<=frame and words_at(inp,at,13,read)==values
    expected=[0x80010011,r['cr3'],32,0xd00,slot+12288,slot+20480,32,63,4095,16,0,values[11],2]
    assert len(values)==13 and values==expected and values[11]&0x700==0
    return inp


def inspect_terminal(o,c,kernel,site,read,owners,record,controller,prior,local):
    from boot_domain_record_reentry import publication_prefixes
    case=check_contract(c);code=anchor_vectors(kernel,c);events=o['terminal_events'];extra=o['retained_reentry']
    assert set(extra)=={'source','vector','copy_return','stop'} and not o.get('unexpected_nested_compiled_entry')
    pairs=[(row['kind'],row['slot']) for row in events]
    if case==3:
        assert pairs[:3]==[(2,0),(3,0),(2,1)] and len(pairs)==5 and set(pairs[3:])=={(3,1),(4,0)}
        peer=peer_input(o,c,kernel,code,read,owners,record,controller)
    else:
        assert pairs==([(2,0)] if case==2 else [])
        assert 'retained_peer_vector' not in o and 'retained_peer_input' not in o
        peer=None
    inp=o['native_record_input'];first=(1<<32)|4102
    prefixes=publication_prefixes(inp['frame_address'],inp['frame_words'],local,first,0)
    expected=prefixes[0 if case==0 else 3 if case==1 else -1]
    points=[*events,*extra.values()]
    if peer:points += [o['retained_peer_vector'],peer]
    assert all(type(row['retained_sequence']) is int for row in points)
    points.sort(key=lambda row:row['retained_sequence'])
    assert [row['retained_sequence'] for row in points]==list(range(len(points)))
    assert [extra[name]['retained_sequence'] for name in ['source','vector','copy_return','stop']]==sorted(extra[name]['retained_sequence'] for name in ['source','vector','copy_return','stop'])
    if case>=2:
        boundary=next(row for row in events if (row['kind'],row['slot'])==((4,0) if case==3 else (2,0)))
        assert boundary['retained_sequence']<extra['source']['retained_sequence']
    if peer:
        assert o['retained_peer_vector']['retained_sequence']<peer['retained_sequence']<events[2]['retained_sequence']
    progress=0;control=257;ack=requests=deliveries=coordinator=0;start=None;counter=0
    peer_prefixes=publication_prefixes(peer['frame_address'],peer['frame_words'],peer['context_words'],first,1) if peer else [[0]*32]
    peer_progress=0
    for row in points:
        slot=row.get('slot',1 if row is o.get('retained_peer_vector') else 0)
        base._point(row,o,c,kernel,read,owners,record,controller,6,slot=slot)
        state=row['state'];j=state['journal'];assert len(j)==256 and all(type(v) is int and 0<=v<1<<64 for v in j)
        assert j[0] in [257,259] and j[0]>=control;control=j[0]
        assert j[1]==first and j[2:5]==prior[2:5] and j[8]==100000000 and j[10]==0 and j[12:64]==prior[12:64]
        assert j[64:96]==[0]*32 and j[128:160]==[0]*32 and j[192:]==[0]*64
        allowed=[i for i,value in enumerate(prefixes) if i>=progress and value==j[96:128]];assert allowed;progress=min(allowed)
        allowed=[i for i,value in enumerate(peer_prefixes) if i>=peer_progress and value==j[160:192]];assert allowed;peer_progress=min(allowed)
        assert state['entry'][0]==base.source_entry(o)[0]|256 and state['entry'][1]==4102
        assert state['entry'][2:]==base.source_entry(o)[2:] and state['bridge']==o['anchor_source_fault']['state']['bridge']
        assert j[7]&ack==ack and j[5]&requests==requests and j[6]&deliveries==deliveries and j[11]>=coordinator
        ack,requests,deliveries,coordinator=j[7],j[5],j[6],j[11]
        if start is not None:assert j[9]==start
        elif j[9]:start=j[9]
        clock=state['clock'];assert clock['config']==1 and type(clock['counter']) is int and clock['counter']>=counter
        counter=clock['counter']
        if case<3:
            assert j[0]==257 and j[5:8]==[0,0,0] and j[9:12]==[0,0,0]
        else:
            assert j[5] in [0,2] and j[6] in [0,2] and j[6]&~j[5]==0
            assert j[7] in [0,1,3] and j[11] in [0,1]
            if j[7]&1:assert j[96:128]==prefixes[-1]
            if j[7]&2:assert j[160:192]==peer_prefixes[-1]
        if row['retained_sequence']>=extra['source']['retained_sequence']:
            assert j[96:128]==expected and j[7]==(3 if case==3 else 0)
            assert j[0]==(259 if case==3 else 257) and j[5:8]==([2,2,3] if case==3 else [0,0,0])
            assert j[11]==(1 if case==3 else 0)
            if case==3:assert j[160:192]==peer_prefixes[-1] and j[9]>0
        if any(row is event for event in events):
            assert row['context']['registers']['rip']==code['runtime'][GENERIC]['address']
            assert [row['context']['registers'][k] for k in ['rdi','rsi']]==[row['kind'],slot]
            frame=c['continuation']['backing']['regions']['slots']['start']+slot*36864+(32768 if slot==0 else 36864)-184
            assert row['frame_address']==frame and words_at(row,frame,7,read)==row['frame_words']
            assert row['frame_words']==(inp['frame_words'] if slot==0 else peer['frame_words'])
            if row['kind']==2:
                assert j[96:128]==prefixes[-1]
                if slot==1:assert j[160:192]==peer_prefixes[-1]
            if row['kind']==3:assert j[7]&(1<<slot)
            if row['kind']==4:
                assert slot==0 and j[0]==259 and j[5:8]==[2,2,3] and j[9]>0 and j[10:13]==[0,1,1]
                assert 0<=clock['counter']-j[9]<j[8]
    nested=inspect_nested(o,c,kernel,code,read,owners,record,controller)
    return dict(passed=True,records=2 if case==3 else int(case>=2),purposes=[5,2] if case==3 else [5] if case==2 else [],
        ack_mask=3 if case==3 else 0,pending_mask=0 if case==3 else 3,reason=4102,
        notification_mask=2 if case==3 else 0,delivery_mask=2 if case==3 else 0,
        terminal_complete=case==3,coordinator_entered=case==3,bsp_acknowledgment=case==3,
        bsp_record_state=min(case,2),same_ist=nested)


def inspect_nested(o,c,kernel,code,read,owners,record,controller):
    case=check_contract(c);extra=o['retained_reentry'];source,vector,returned,stop=(extra[name] for name in ['source','vector','copy_return','stop'])
    slot=c['continuation']['backing']['regions']['slots']['start'];top=slot+32768;low=top-4096
    frozen=None
    for row in extra.values():
        base._point(row,o,c,kernel,read,owners,record,controller,6)
        item=row['retained_stack'];data=read(item['file'])
        assert item['start']==low and item['bytes']==len(data)==3968 and raw.digest(data)==item['sha256']
        if frozen is None:frozen=data
        else:assert data==frozen
    assert frozen is not None
    regs=source['context']['registers'];sp=regs['rsp'];bp=regs['rbp']
    assert regs['rip']==code['reentry_fault'] and low<=sp<top-184 and bp==sp
    parent,return_pc=words_at(source,bp,2,read);assert return_pc==code['probe_return'] and sp<parent<parent+16<=top-184
    boundary=words_at(source,parent+8,1,read)[0]
    if case<2:assert boundary==code['boundary_return']
    else:
        original=next(row for row in o['terminal_events'] if (row['kind'],row['slot'])==((4,0) if case==3 else (2,0)))
        assert parent+8==original['context']['registers']['rsp'] and boundary==words_at(original,parent+8,1,read)[0]
        owner=code['runtime']['d.notify_and_wait' if case==3 else base.TERMINAL]
        assert boundary in [r['return_pc'] for r in calls(kernel,owner,code['runtime'][GENERIC]['address'])]
    v=vector['context']['registers'];hardware=vector['hardware_frame']
    assert v['rip']==code['vector6'] and v['rsp']==top-40 and v['r15']==regs['r15']
    assert len(hardware)==5 and all(type(word) is int for word in hardware)
    assert hardware[:2]==[code['reentry_fault'],16] and hardware[2]&0x700==0 and hardware[3:]==[sp,0]
    assert words_at(vector,top-40,5,read)==hardware
    for name,row in [('copy_return',returned),('stop',stop)]:
        r=row['context']['registers'];assert r['rip']==(code['copy_return'] if name=='copy_return' else code['stop']['address'])
        assert type(row['result']) is int
        assert r['rax']==row['result']==0 and r['rsp']==r['rsi']==row['frame_address']==top-56
        assert r['rdi']==6 and r['rdx']==row['raw_anchor']==regs['r15']
        assert row['frame_words']==[6,0]+hardware and words_at(row,top-56,7,read)==row['frame_words']
    original=o['native_record_input']
    assert list(struct.unpack_from('<7Q',frozen,original['frame_address']-low))==original['frame_words']
    assert list(struct.unpack_from('<13Q',frozen,original['context_address']-low))==original['context_words']
    return dict(passed=True,native_points=4,retained_bytes_preserved=3968,hardware_landing_reused=True,
        same_ordinary_ist=True,nested_copy_result=0,nested_compiled_calls=0,first_context_words_preserved=13,
        hardware_halt_verified=False,pre_copy_asynchronous_reentry_qualified=False)


def inspect_native(o,c,kernel,site,read,*,layout,boot_contract,owners):
    assert type(o['retained_case']) is int and o['retained_case']==check_contract(c)
    return base._inspect_native(o,c,kernel,site,read,layout=layout,boot_contract=boot_contract,owners=owners,
        guard=inherited_case,entry_reader=inspect_entry,schema=SCHEMA)


def controls(o,replay):
    case=o['retained_case']
    mutations={
        'changed-invocation':lambda d:d['returned_writers'][2]['record_words'].__setitem__(22,2),
        'missing-writer':lambda d:d['returned_writers'].pop(),
        'missing-owner-pin':lambda d:d['returned_writers'][0]['active_owners'][0]['record'].__setitem__(6,0),
        'landing-as-retained':lambda d:d['anchor_argument'].__setitem__('frame_address',d['anchor_argument']['frame_address']+128),
        'lost-local-purpose':lambda d:d['native_record_input']['context_words'].__setitem__(12,4),
        'missing-second-view':lambda d:d['native_views'].pop(),
        'changed-first-reason':lambda d:d['retained_reentry']['stop']['state']['journal'].__setitem__(1,0),
        'changed-acknowledgment':lambda d:d['retained_reentry']['stop']['state']['journal'].__setitem__(7,0 if case==3 else 1),
        'changed-record-publication':lambda d:d['retained_reentry']['stop']['state']['journal'].__setitem__(96,1 if case>=2 else 2),
        'overwritten-first-record-vector':lambda d:d['retained_reentry']['stop']['state']['journal'].__setitem__(97,7),
        'lost-member':lambda d:d['retained_reentry']['stop']['state']['journal'].__setitem__(3,1),
        'wrong-nested-saved-ss':lambda d:d['retained_reentry']['vector']['hardware_frame'].__setitem__(4,24),
        'missing-local-stop':lambda d:d['retained_reentry'].pop('stop'),
        'invented-copy-success':lambda d:d['retained_reentry']['copy_return'].__setitem__('result',1),
        'nested-compiled-entry':lambda d:d.__setitem__('unexpected_nested_compiled_entry',dict(invented=True)),
        'changed-retained-extent':lambda d:d['retained_reentry']['stop']['retained_stack'].__setitem__('bytes',3960),
        'duplicate-observation-ordinal':lambda d:d['retained_reentry']['stop'].__setitem__('retained_sequence',d['retained_reentry']['source']['retained_sequence']),
    }
    if case==3:
        mutations.update({
            'missing-original-peer-input':lambda d:d.pop('retained_peer_input'),
            'foreign-peer-purpose':lambda d:d['retained_peer_input']['context_words'].__setitem__(12,5),
            'lost-coordinator-completion':lambda d:d['terminal_events'].pop(next(i for i,r in enumerate(d['terminal_events']) if r['kind']==4)),
        })
    else:
        mutations.update({
            'invented-coordinator-entry':lambda d:d['retained_reentry']['stop']['state']['journal'].__setitem__(11,1),
            'invented-notification':lambda d:d['retained_reentry']['stop']['state']['journal'].__setitem__(5,2),
        })
    rejected=[]
    for name,mutate in mutations.items():
        changed=deepcopy(o);mutate(changed)
        try:replay(changed)
        except (AssertionError,ValueError,KeyError,IndexError,struct.error):rejected.append(name)
        else:raise AssertionError('altered retained-entry evidence accepted: '+name)
    return dict(rejected=len(rejected),cases=rejected,native_execution=False,guest_state_mutation=False)
