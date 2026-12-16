"""Interrupted peer publication: partial records never acknowledge membership."""
from copy import deepcopy
import struct
import boot_domain_entry_anchor as raw
import boot_domain_returned_native as base
import boot_domain_terminal_reentry as nested
from boot_domain_returned_native import read_artifacts,check_inputs,owned_functions,inspect_adapter_stack_accesses
from boot_domain_context import FIELDS
from boot_participant_source_lowering import loaded
from boot_image_binding import symbols

SCHEMA='topal.boot-domain.record-reentry-fixture.x86_64/1'
RULE='TOPAL-SYSTEMS-BOOT-DOMAIN-RECORD-REENTRY-001'
ROLE,VECTOR_ROLE=base.ROLE,base.VECTOR_ROLE
RUNTIME='boot-domain-record-reentry-runtime'
ADAPTER='boot-domain-record-reentry-adapter'
HELPERS=['q.record.before','q.record.partial','q.record.complete']
PROBE='q.reentry'
CASES={'before-record':0,'partial-record':1,'before-ack':2}

def contract(case):
    assert type(case) is int and case in CASES.values()
    return dict(schema='topal.boot-domain.record-reentry.x86_64/1',rule=RULE,
        runtime=RUNTIME,adapter=ADAPTER,case=case,helper=HELPERS[case],probe=PROBE,
        peer=1,original_case=1,ack_mask=1,pending_mask=2,expected_record_state=case,
        test_only=True,shared_probe_effects=False,native_qualified=False,
        public_initialization=False,production_qualified=False)

def check_contract(c):
    assert c['schema']==SCHEMA
    case=c['record_reentry']['case'];expected=base.candidate(1)
    expected.update(runtime=RUNTIME,adapter=ADAPTER)
    for actual,wanted in [(c['returned_native'],expected),(c['record_reentry'],contract(case))]:
        assert type(actual) is dict and set(actual)==set(wanted)
        assert all(type(actual[k]) is type(v) and actual[k]==v for k,v in wanted.items())
    assert all(k not in c for k in ['normalized_view','phase_selection','terminal_reentry'])
    assert type(c['provider_failure']['selection']) is int and c['provider_failure']['selection']==0
    return case

def inherited_case(c):
    check_contract(c)
    return 1

def source_sites(kernel,c):
    result=base._source_sites(kernel,c,inherited_case,RUNTIME,'topal.kernel.record-reentry-sites.x86_64/1')
    result['record_case']=check_contract(c)
    return result

def direct_calls(kernel,function,target):
    code=loaded(kernel,function['address'],function['size']);calls=[]
    for offset in range(len(code)-4):
        pc=function['address']+offset
        if code[offset]==0xe8 and pc+5+struct.unpack_from('<i',code,offset+1)[0]==target:
            calls.append(dict(call=pc,return_pc=pc+5))
    return calls

def anchor_vectors(kernel,c):
    case=check_contract(c)
    required=dict(schema='topal.boot-domain.record-reentry-entry.x86_64/1',rule=RULE,
        vector_role=VECTOR_ROLE,adapter_role=ADAPTER,constructor=ROLE,
        preserve_gate='topal_x86_boot_domain_anchor_preserve_gate_v1',bsp_probe_gate=6,bsp_probe_ist=2,
        entry=base.ENTRY,observer=base.OBSERVE,fault=base.FAULT,anchor='interrupted-source-root-register',
        register='r15',argument='rdx',frame_words=7,frame_unchanged=True,
        old_handler='topal_x86_boot_domain_fault_entry_v1',raw_anchor_only=True,
        native_qualified=False,returned_terminal_admission=False,public_initialization=False)
    result=raw._anchor_vectors(kernel,c,required)
    names=[base.TERMINAL,base.SELECT,'r.observe','r.bindings','t.observe','t.context','t.bindings',
        'e.snapshot','e.observe','topal_x86_returned_entry_view_v1','d.record',PROBE,HELPERS[case],
        'topal_x86_boot_domain_observe_v1','topal_x86_boot_domain_fault_entry_v1']
    code=owned_functions(kernel,RUNTIME,names);result['runtime']=code
    probe=code[PROBE]
    assert probe['size']==6 and loaded(kernel,probe['address'],6)==bytes.fromhex('554889e50f0b')
    result['reentry_fault']=probe['address']+4
    helpers=direct_calls(kernel,code['d.record'],code[HELPERS[case]]['address']);assert len(helpers)==2
    caller=code['topal_x86_boot_domain_observe_v1'] if case==2 else code[HELPERS[case]]
    calls=direct_calls(kernel,caller,probe['address']);assert len(calls)==1
    result['probe_return']=calls[0]['return_pc']
    if case==2:
        sites=direct_calls(kernel,code['topal_x86_boot_domain_fault_entry_v1'],caller['address'])
        assert len(sites)==2;result['boundary_return']=sites[0]['return_pc']
    else:result['boundary_return']=helpers[case]['return_pc']
    result['record_stage_calls']=helpers
    return result

def inspect_storage(data,metadata):
    case=check_contract(metadata['contract']);plan=metadata['plan']
    assert type(plan['record_reentry']) is int and plan['record_reentry']==case
    assert type(plan['returned_native']) is int and plan['returned_native']==1
    assert 'terminal_reentry' not in plan
    result=raw._inspect_storage(data,metadata,SCHEMA,source_sites)
    result['vectors']=anchor_vectors(data['kernel'],metadata['contract'])
    return result

def publication_prefixes(frame,words,context,first,slot):
    """Independent saved-record model; this does not execute native publication."""
    assert len(words)==7 and len(context)==13 and type(slot) is int and slot in [0,1]
    assert all(type(v) is int and 0<=v<1<<64 for v in [frame,first,*words,*context])
    assert frame>0 and frame%8==0 and words[0] in [2,6] and words[1]==0
    current=[0]*32;result=[current[:]]
    stores=[(0,1),(1,words[0]),(3,frame)]
    stores += [(2 if i==1 else i+2,words[i]) for i in range(1,7)]
    stores += [(15,slot),(16,first),*zip(FIELDS,context),(0,2)]
    for field,value in stores:
        current[field]=value;result.append(current[:])
    return result

def _peer(o,c,kernel,code,read,owners,record,controller):
    row=o['original_peer_record_input'];base._point(row,o,c,kernel,read,owners,record,controller,6,slot=1)
    regs=row['context']['registers'];slot=c['continuation']['backing']['regions']['slots']['start']+36864
    frame=slot+36864-56;first=(1<<32)|4102;at=row['context_address'];values=row['context_words']
    assert regs['rip']==code['runtime']['d.record']['address']
    assert [regs[k] for k in ['rdi','rsi','rdx','rcx','r8']]==[1,2,frame,first,at]
    assert row['slot']==1 and row['vector']==2 and row['frame_address']==frame and row['first']==first
    assert at%16==0 and regs['rsp']+8<=at<at+104<=frame
    assert len(values)==13 and values[:11]==[0x80010011,regs['cr3'],32,0xd00,slot+12288,slot+20480,32,63,4095,16,0]
    assert values[11]&0x700==0 and values[12]==2
    stack=row['stack'];payload=read(stack['file'])
    assert struct.unpack_from('<13Q',payload,at-stack['start'])==tuple(values)
    words=row['frame_words'];park=owned_functions(kernel,ROLE,['p.park'])['p.park']
    assert len(words)==7 and words[:2]==[2,0] and park['address']<=words[2]<park['address']+park['size']
    assert words[3]==16 and words[4]&0x700==0 and slot<=words[5]<slot+8192 and words[6]==24
    assert struct.unpack_from('<7Q',payload,frame-stack['start'])==tuple(words)
    assert row['state']['journal'][160:192]==[0]*32 and row['state']['journal'][7]==1
    return row,publication_prefixes(frame,words,values,first,1)

def _terminal(o,c,kernel,site,read,owners,record,controller,prior,local,env):
    case=check_contract(c);code=anchor_vectors(kernel,c);peer,prefixes=_peer(o,c,kernel,code,read,owners,record,controller)
    extra=o['record_reentry'];order=['source','vector','argument','snapshot','selection','rejected'];assert set(extra)==set(order)
    events=o['terminal_events'];pairs=[(r['kind'],r['slot']) for r in events]
    assert pairs[:2]==[(2,0),(3,0)] and len(pairs)==3+(case==2)
    assert sorted(pairs[2:])==sorted([(5,0)]+([(2,1)] if case==2 else []))
    rows=[*events,peer,*[extra[k] for k in order]]
    assert all(type(r['record_sequence']) is int for r in rows)
    assert sorted(r['record_sequence'] for r in rows)==list(range(len(rows)))
    assert [r['record_sequence'] for r in events]==sorted(r['record_sequence'] for r in events)
    assert [r['record_sequence'] for r in events[:2]]==[0,1]
    assert 1<peer['record_sequence']<extra['source']['record_sequence']
    assert [extra[k]['record_sequence'] for k in order]==sorted(extra[k]['record_sequence'] for k in order)
    if case==2:
        published=next(r for r in events if (r['kind'],r['slot'])==(2,1))
        assert peer['record_sequence']<published['record_sequence']<extra['source']['record_sequence']
    first=(1<<32)|4102;bsp=events[0]
    expected_bsp=publication_prefixes(bsp['frame_address'],bsp['frame_words'],local,first,0)[-1]
    assert bsp['frame_words']==o['anchor_argument']['frame_words']
    selected=prefixes[0] if case==0 else prefixes[3] if case==1 else prefixes[-1]
    limit=0 if case==0 else 3 if case==1 else len(prefixes)-1
    def check(row):
        j=row['state']['journal'];assert len(j)==256 and j[0]==257 and j[1]==first
        assert j[2:5]==prior[2:5] and j[8]==100000000 and j[12:64]==prior[12:64]
        assert j[5] in [0,2] and j[6] in [0,2] and j[6]&~j[5]==0 and j[10] in [0,4] and j[11] in [0,1]
        assert j[7]==(0 if row is bsp else 1)
        assert j[64:96]==[0]*32 and j[96:128]==expected_bsp and j[128:160]==[0]*32 and j[192:]==[0]*64
        assert row['state']['entry'][0]==base.source_entry(o)[0]|256 and row['state']['entry'][1]==4102
        assert row['state']['entry'][2:]==base.source_entry(o)[2:] and row['state']['bridge']==o['anchor_source_fault']['state']['bridge']
        if row['record_sequence']>=extra['source']['record_sequence']:assert j[160:192]==selected
        else:assert j[160:192] in prefixes[:limit+1]
        if row['record_sequence']<=1:assert j[160:192]==[0]*32
        else:assert j[9]==peer['state']['journal'][9]>0 and j[11]==1
    for row in rows:check(row)
    for row in events:
        base._point(row,o,c,kernel,read,owners,record,controller,6,slot=row['slot'])
        if (row['kind'],row['slot'])==(2,1):
            assert row['state']['journal'][160:192]==prefixes[-1] and row['frame_words']==peer['frame_words']
    ordered=sorted(rows,key=lambda r:r['record_sequence'])
    for index in [5,6,10]:
        values=[r['state']['journal'][index] for r in ordered];assert values==sorted(values)
    exhausted=next(r for r in events if r['kind']==5);final=exhausted['state']['journal']
    assert final[:9]==[257,first,1,2,3,2,2,1,100000000] and final[10:13]==[4,1,1]
    clock=exhausted['state']['clock'];assert clock['config']==1 and clock['counter']>=final[9]>0
    env.update(peer=peer,check=check,selected=selected,code=code)
    return dict(passed=True,records=1+(case==2),purposes=[5]+([2] if case==2 else []),
        ack_mask=1,pending_mask=2,reason=4102,notification_mask=2,delivery_mask=2,
        terminal_complete=False,bounded_wait_failed=True,peer_record_state=case,
        original_peer_admitted=True,ordered_observation_points=len(rows))

def inspect_entry(o,c,kernel,site,read,owners):
    env={}
    def terminal(*args):return _terminal(*args,env)
    result=base._inspect_entry(o,c,kernel,site,read,owners,inherited_case,anchor_vectors,terminal_reader=terminal)
    extra=o['record_reentry'];peer=env['peer'];code=env['code']
    result['record_reentry']=nested._inspect_nested(o,c,kernel,read,owners,extra,peer,code,
        ack_mask=1,terminal_events=len(o['terminal_events']),journal_check=env['check'])
    source=extra['source'];regs=source['context']['registers'];stack=source['stack'];data=read(stack['file'])
    def word(at):
        assert at%8==0 and stack['start']<=at<at+8<=stack['end']
        return struct.unpack_from('<Q',data,at-stack['start'])[0]
    assert regs['rbp']==regs['rsp']
    parent=word(regs['rbp']);assert word(regs['rbp']+8)==code['probe_return']
    assert word(parent+8)==code['boundary_return']
    for row in extra.values():
        frozen=row['nmi_stack'];payload=read(frozen['file']);at=peer['context_address']
        assert struct.unpack_from('<13Q',payload,at-frozen['start'])==tuple(peer['context_words'])
    result['record_reentry'].update(case=check_contract(c),peer_record_state=check_contract(c),pending_mask=2,
        original_peer_context_words=13,compiled_boundary_bound=True)
    return result

def inspect_native(o,c,kernel,site,read,*,layout,boot_contract,owners):
    result=base._inspect_native(o,c,kernel,site,read,layout=layout,boot_contract=boot_contract,owners=owners,
        guard=inherited_case,entry_reader=inspect_entry,schema=SCHEMA)
    result['record_reentry_case']=check_contract(c)
    return result

def controls(o,replay):
    changes={
        'changed-invocation':lambda d:d['returned_writers'][2]['record_words'].__setitem__(22,2),
        'missing-owner-pin':lambda d:d['returned_writers'][0]['active_owners'][0]['record'].__setitem__(6,0),
        'lost-local-purpose':lambda d:d['native_record_input']['context_words'].__setitem__(12,4),
        'missing-second-view':lambda d:d['native_views'].pop(),
        'missing-original-peer-context':lambda d:d.pop('original_peer_record_input'),
        'foreign-original-peer-purpose':lambda d:d['original_peer_record_input']['context_words'].__setitem__(12,5),
        'invented-peer-ack':lambda d:d['record_reentry']['rejected']['state']['journal'].__setitem__(7,3),
        'invented-completion':lambda d:d['record_reentry']['rejected']['state']['journal'].__setitem__(0,259),
        'changed-first-record':lambda d:d['record_reentry']['rejected']['state']['journal'].__setitem__(100,0),
        'changed-first-reason':lambda d:d['record_reentry']['source']['state']['journal'].__setitem__(1,0),
        'promoted-or-reset-peer-record':lambda d:d['record_reentry']['rejected']['state']['journal'].__setitem__(160,2 if d['record_reentry']['rejected']['state']['journal'][160]!=2 else 1),
        'missing-exhaustion':lambda d:d['terminal_events'].__setitem__(slice(None),[r for r in d['terminal_events'] if r['kind']!=5]),
        'missing-nested-fault':lambda d:d['record_reentry'].pop('source'),
        'foreign-nested-task':lambda d:d['record_reentry']['snapshot']['snapshot_words'].__setitem__(6,48),
        'wrong-nested-saved-ss':lambda d:d['record_reentry']['vector']['hardware_frame'].__setitem__(4,24),
        'missing-nmi-stack':lambda d:d['record_reentry']['rejected'].pop('nmi_stack'),
        'invented-observation-order':lambda d:d['record_reentry']['source'].__setitem__('record_sequence',0),
    };rejected=[]
    for name,change in changes.items():
        altered=deepcopy(o);change(altered)
        try:replay(altered)
        except (AssertionError,KeyError,ValueError,IndexError,struct.error):rejected.append(name)
        else:raise AssertionError('altered record-reentry evidence accepted: '+name)
    return dict(rejected=len(rejected),cases=rejected,native_execution=False,guest_state_mutation=False)
