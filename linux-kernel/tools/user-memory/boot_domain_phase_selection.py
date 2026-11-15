"""Strict one-shot selection fixture; phase 6 grants no terminal admission."""
from copy import deepcopy
import struct
import boot_domain_entry_anchor as raw
from boot_domain_entry_anchor import (read_artifacts,owned_functions,check_inputs,
    inspect_adapter_stack_accesses,symbols,digest)

SCHEMA='topal.boot-domain.phase-selection-fixture.x86_64/1'
RULE='TOPAL-SYSTEMS-BOOT-DOMAIN-PHASE-SELECTION-001'
ROLE=raw.ROLE
RUNTIME='boot-domain-returned-phase-runtime'
ADAPTER='boot-domain-phase-selector-adapter'
VECTOR_ROLE=raw.VECTOR_ROLE
ENTRY=raw.ENTRY
OBSERVE=raw.OBSERVE
FAULT=raw.FAULT
SELECT='topal_x86_returned_phase_select_v1'
RESULT='topal_x86_boot_domain_phase_result_v1'


def contract():
    return dict(schema='topal.boot-domain.phase-selection.x86_64/1',rule=RULE,
        runtime=RUNTIME,adapter=ADAPTER,entry=SELECT,view='topal_x86_returned_entry_view_v1',
        result_observer=RESULT,observer='r.observe',bindings='r.bindings',attempts=2,
        expected_invocation=1,candidate=4,selected=6,record_lookup=True,phase_consumption=True,
        native_qualified=False,returned_terminal_admission=False,public_initialization=False)


def check_contract(c):
    assert c['schema']==SCHEMA
    actual,wanted=c['phase_selection'],contract()
    assert type(actual) is dict and set(actual)==set(wanted)
    assert all(type(actual[k]) is type(v) and actual[k]==v for k,v in wanted.items())
    assert 'normalized_view' not in c


def anchor_vectors(kernel,c):
    check_contract(c)
    required=dict(schema='topal.boot-domain.phase-selector-entry.x86_64/1',rule=RULE,
        vector_role=VECTOR_ROLE,adapter_role=ADAPTER,constructor=ROLE,
        preserve_gate='topal_x86_boot_domain_anchor_preserve_gate_v1',bsp_probe_gate=6,bsp_probe_ist=2,
        entry=ENTRY,observer=OBSERVE,fault=FAULT,anchor='interrupted-source-root-register',
        register='r15',argument='rdx',frame_words=7,frame_unchanged=True,
        old_handler='topal_x86_boot_domain_fault_entry_v1',raw_anchor_only=False,
        native_qualified=False,returned_terminal_admission=False,public_initialization=False)
    result=raw._anchor_vectors(kernel,c,required)
    result['view']=owned_functions(kernel,RUNTIME,['topal_x86_returned_entry_view_v1','e.snapshot','e.observe','e.owners','v.tables'])
    result['selection']=owned_functions(kernel,RUNTIME,[SELECT,'r.observe','r.bindings'])
    result['result']=owned_functions(kernel,ADAPTER,[RESULT])[RESULT]
    return result


def source_sites(kernel,c):
    check_contract(c)
    result=raw._source_sites(kernel,c,SCHEMA,RUNTIME,False)
    result['schema']='topal.kernel.phase-selection-sites.x86_64/1'
    return result


def inspect_storage(data,metadata):
    c,p=metadata['contract'],metadata['plan'];check_contract(c)
    assert p['phase_selection'] is p['normalized_view'] is True
    result=raw._inspect_storage(data,metadata,SCHEMA,source_sites)
    result['vectors']=anchor_vectors(data['kernel'],c)
    return result


def inspect_entry(observed,c,kernel,site,read,owners):
    views,events=observed['phase_views'],observed['phase_selection_events']
    assert len(views)==2 and [r['attempt'] for r in views]==[0,1]
    assert [(r['attempt'],r['stage'],r['value']) for r in events]==[(0,0,0),(0,1,4),(0,2,6),(1,0,0),(1,3,0)]
    points=[];phases=[4,4,4,6]
    for attempt,view in enumerate(views):
        assert len(view['stages'])==4 and [r['stage'] for r in view['stages']]==[0,1,2,3]
        points += [view['snapshot'],*view['stages'],view['result']]
        phases += ([4]*5+[6]) if attempt==0 else [6]*6
    points += events;phases += [4,4,6,6,6]
    evidence=raw._inspect_entry(observed,c,kernel,site,read,owners,anchor_vectors,points,phases)
    code=anchor_vectors(kernel,c);argument=observed['anchor_argument']
    root,frame=argument['raw_anchor'],argument['frame_address']
    slot=c['continuation']['backing']['regions']['slots']['start']
    for attempt,view in enumerate(views):
        snapshot=view['snapshot'];registers=snapshot['context']['registers']
        assert registers['rip']==code['view']['e.snapshot']['address']
        assert [snapshot[k] for k in ['vector','frame_address','raw_anchor']]==[6,frame,root]
        address=snapshot['snapshot_address'];values=snapshot['snapshot_words']
        assert [registers[k] for k in ['rdi','rsi','rdx','rcx']]==[6,frame,root,address]
        assert len(values)==12 and values[:11]==[0x80010011,root,32,0xd00,slot+12288,slot+20480,48,63,4095,16,0]
        assert values[11]&0x700==0
        assert address%16==0 and registers['rsp']+8<=address<address+96<=frame
        stack=snapshot['stack'];payload=read(stack['file'])
        assert struct.unpack_from('<12Q',payload,address-stack['start'])==tuple(values)
        for stage,row in enumerate(view['stages']):
            regs=row['context']['registers']
            assert regs['rip']==code['view']['e.observe']['address']
            assert [regs['rdi'],regs['rsi']]==[stage,root] and row['raw_anchor']==root
        result=view['result'];regs=result['context']['registers']
        assert regs['rip']==code['result']['address']
        assert [result[k] for k in ['attempt','vector','frame_address','raw_anchor','result']]==[attempt,6,frame,root,1-attempt]
        assert [regs[k] for k in ['rdi','rsi','rdx','rcx','r8']]==[attempt,6,frame,root,1-attempt]
    for row in events:
        regs=row['context']['registers']
        assert regs['rip']==code['selection']['r.observe']['address']
        assert [regs['rdi'],regs['rsi'],regs['rdx']]==[row['stage'],root,row['value']]
        assert row['raw_anchor']==root
    assert all(row['frame_address']==frame and row['frame_words']==argument['frame_words'] for row in points)
    evidence.update(actual_selection_results=[1,0],selected_phase=6,attempts=2,
        independently_validated_views=2,selection_markers=5,phase_consumption=True,
        terminal_acknowledgment=False,returned_terminal_admission=False,
        scope='Actual complete view/producer binding, one-shot selection and repeated-attempt rejection; no terminal admission')
    return evidence


def inspect_native(observed,c,kernel,site,read,*,layout,boot_contract,owners):
    check_contract(c)
    return raw._inspect_native(observed,c,kernel,site,read,layout=layout,boot_contract=boot_contract,
        owners=owners,schema=SCHEMA,entry_reader=inspect_entry,final_phase=6)


def controls(observed,replay):
    previous=raw.controls(observed,replay)
    mutations={
        'missing-second-view':lambda d:d['phase_views'].pop(),
        'missing-first-view-input':lambda d:d['phase_views'][0].pop('snapshot'),
        'foreign-second-view-root':lambda d:d['phase_views'][1]['snapshot']['snapshot_words'].__setitem__(1,1),
        'foreign-second-view-ss':lambda d:d['phase_views'][1]['snapshot']['snapshot_words'].__setitem__(10,24),
        'missing-producer-binding':lambda d:d['phase_selection_events'].pop(1),
        'missing-actual-selection':lambda d:d['phase_selection_events'].pop(2),
        'premature-selection':lambda d:d['phase_selection_events'][1]['record_words'].__setitem__(21,6),
        'lost-selection':lambda d:d['phase_selection_events'][2]['record_words'].__setitem__(21,4),
        'reopened-phase':lambda d:d['phase_views'][1]['snapshot']['record_words'].__setitem__(21,4),
        'accepted-repeat':lambda d:d['phase_views'][1]['result'].__setitem__('result',1),
        'wrong-first-result-register':lambda d:d['phase_views'][0]['result']['context']['registers'].__setitem__('r8',0),
        'foreign-bound-invocation':lambda d:d['phase_selection_events'][1]['record_words'].__setitem__(22,2),
        'wrong-complete-controller':lambda d:d['phase_selection_events'][1]['controller_words'].__setitem__(77,1),
        'lost-consumer-owner-pin':lambda d:d['phase_selection_events'][1]['active_owners'][0]['record'].__setitem__(6,0),
        'invented-consumer-ack':lambda d:d['phase_views'][0]['result']['state']['journal'].__setitem__(7,1),
        'lost-final-selected-state':lambda d:d['anchor_rejected']['record_words'].__setitem__(21,4),
    }
    rejected=[]
    for name,mutate in mutations.items():
        changed=deepcopy(observed);mutate(changed)
        try:replay(changed)
        except (AssertionError,ValueError,KeyError,IndexError,struct.error):rejected.append(name)
        else:raise AssertionError('altered phase selection accepted: '+name)
    return dict(rejected=previous['rejected']+len(rejected),cases=previous['cases']+rejected,
        native_execution=False,guest_state_mutation=False)
