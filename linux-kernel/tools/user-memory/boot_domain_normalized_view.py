"""Exact TK-DEC-310 fixture guard and independent native view reconstruction."""
from copy import deepcopy
import re,struct
import boot_domain_entry_anchor as raw
from boot_domain_entry_anchor import (read_artifacts,owned_functions,check_inputs,
    inspect_adapter_stack_accesses,symbols,digest)

SCHEMA='topal.boot-domain.normalized-view-fixture.x86_64/1'
RULE='TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-VIEW-NATIVE-001'
ROLE=raw.ROLE
RUNTIME='boot-domain-returned-view-runtime'
ADAPTER='boot-domain-normalized-view-adapter'
VECTOR_ROLE=raw.VECTOR_ROLE
ENTRY=raw.ENTRY
OBSERVE=raw.OBSERVE
FAULT=raw.FAULT
VIEW='topal_x86_returned_entry_view_v1'
RESULT='topal_x86_boot_domain_view_result_v1'


def contract():
    return dict(schema='topal.boot-domain.normalized-view.x86_64/1',rule=RULE,
        component_rule='TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-VIEW-001',adapter=ADAPTER,
        runtime=RUNTIME,entry=VIEW,result_observer=RESULT,snapshot='e.snapshot',observe='e.observe',
        stages=['scalar','frame','owners','tables'],record_lookup=False,phase_consumption=False,
        native_qualified=False,returned_terminal_admission=False,public_initialization=False)


def check_contract(c):
    assert c['schema']==SCHEMA
    actual,wanted=c['normalized_view'],contract()
    assert type(actual) is dict and set(actual)==set(wanted)
    assert all(type(actual[key]) is type(value) and actual[key]==value for key,value in wanted.items())


def anchor_vectors(kernel,c):
    required=dict(schema='topal.boot-domain.normalized-view-entry.x86_64/1',rule=RULE,
        vector_role=VECTOR_ROLE,adapter_role=ADAPTER,constructor=ROLE,
        preserve_gate='topal_x86_boot_domain_anchor_preserve_gate_v1',bsp_probe_gate=6,bsp_probe_ist=2,
        entry=ENTRY,observer=OBSERVE,fault=FAULT,anchor='interrupted-source-root-register',
        register='r15',argument='rdx',frame_words=7,frame_unchanged=True,
        old_handler='topal_x86_boot_domain_fault_entry_v1',raw_anchor_only=False,
        native_qualified=False,returned_terminal_admission=False,public_initialization=False)
    check_contract(c)
    result=raw._anchor_vectors(kernel,c,required)
    result['view']=owned_functions(kernel,RUNTIME,[VIEW,'e.snapshot','e.observe','e.owners','v.tables'])
    result['result']=owned_functions(kernel,ADAPTER,[RESULT])[RESULT]
    return result


def source_sites(kernel,c):
    check_contract(c)
    result=raw._source_sites(kernel,c,SCHEMA,RUNTIME,False)
    result['schema']='topal.kernel.normalized-view-sites.x86_64/1'
    return result


def inspect_storage(data,metadata):
    c,p=metadata['contract'],metadata['plan']
    assert c['schema']==SCHEMA and p['normalized_view'] is True
    check_contract(c)
    result=raw._inspect_storage(data,metadata,SCHEMA,source_sites)
    result['vectors']=anchor_vectors(data['kernel'],c)
    return result


def inspect_entry(observed,c,kernel,site,read,owners):
    snapshot=observed['normalized_snapshot'];stages=observed['normalized_stages']
    returned=observed['normalized_result']
    assert len(stages)==4 and [r['stage'] for r in stages]==[0,1,2,3]
    points=[snapshot,*stages,returned]
    evidence=raw._inspect_entry(observed,c,kernel,site,read,owners,anchor_vectors,points)
    code=anchor_vectors(kernel,c)
    argument=observed['anchor_argument']
    root=argument['raw_anchor'];frame=argument['frame_address']
    slot=c['continuation']['backing']['regions']['slots']['start']
    assert snapshot['context']['registers']['rip']==code['view']['e.snapshot']['address']
    assert [snapshot[k] for k in ['vector','frame_address','raw_anchor']]==[6,frame,root]
    registers=snapshot['context']['registers']
    assert [registers[k] for k in ['rdi','rsi','rdx','rcx']]==[6,frame,root,snapshot['snapshot_address']]
    values=snapshot['snapshot_words']
    assert len(values)==12 and values[:11]==[0x80010011,root,32,0xd00,
        slot+12288,slot+20480,48,63,4095,16,0]
    assert values[11]&0x700==0
    address=snapshot['snapshot_address'];stack=snapshot['stack']
    assert address%16==0 and registers['rsp']+8<=address<address+96<=frame
    payload=read(stack['file'])
    offset=address-stack['start']
    assert struct.unpack_from('<12Q',payload,offset)==tuple(values)
    for stage,row in enumerate(stages):
        regs=row['context']['registers']
        assert regs['rip']==code['view']['e.observe']['address']
        assert [regs['rdi'],regs['rsi']]==[stage,root]
        assert row['raw_anchor']==root
    assert returned['context']['registers']['rip']==code['result']['address']
    assert [returned[k] for k in ['vector','frame_address','raw_anchor','result']]==[6,frame,root,1]
    assert [returned['context']['registers'][k] for k in ['rdi','rsi','rdx','rcx']]==[6,frame,root,1]
    assert all(row['frame_address']==frame and row['frame_words']==argument['frame_words'] for row in points)
    evidence.update(normalized_view=True,local_snapshot_words=12,validation_stages=4,
        actual_view_result=1,phase_consumption=False,record_lookup=False,
        scope='Actual local scalar/frame/whole-owner/full-table view validation and unchanged-handler rejection; no phase/terminal admission')
    return evidence


def inspect_native(observed,c,kernel,site,read,*,layout,boot_contract,owners):
    check_contract(c)
    return raw._inspect_native(observed,c,kernel,site,read,layout=layout,boot_contract=boot_contract,
        owners=owners,schema=SCHEMA,entry_reader=inspect_entry)


def controls(observed,replay):
    previous=raw.controls(observed,replay)
    mutations={
        'missing-local-input':lambda d:d.pop('normalized_snapshot'),
        'wrong-captured-root':lambda d:d['normalized_snapshot']['snapshot_words'].__setitem__(1,1),
        'wrong-captured-ss':lambda d:d['normalized_snapshot']['snapshot_words'].__setitem__(10,24),
        'wrong-captured-efer':lambda d:d['normalized_snapshot']['snapshot_words'].__setitem__(3,0xd01),
        'foreign-snapshot-buffer':lambda d:d['normalized_snapshot'].__setitem__('snapshot_address',1),
        'snapshot-byte-disagreement':lambda d:d['normalized_snapshot']['snapshot_words'].__setitem__(11,d['normalized_snapshot']['snapshot_words'][11]^1),
        'missing-validation-stage':lambda d:d['normalized_stages'].pop(2),
        'wrong-stage-order':lambda d:d['normalized_stages'][1].__setitem__('stage',2),
        'foreign-stage-root':lambda d:d['normalized_stages'][2].__setitem__('raw_anchor',1),
        'lost-view-pin':lambda d:d['normalized_stages'][2]['active_owners'][0]['record'].__setitem__(6,0),
        'wrong-view-controller-tail':lambda d:d['normalized_stages'][3]['controller_words'].__setitem__(77,1),
        'missing-returned-result':lambda d:d.pop('normalized_result'),
        'invented-valid-result':lambda d:d['normalized_result'].__setitem__('result',0),
        'foreign-result-register':lambda d:d['normalized_result']['context']['registers'].__setitem__('rcx',0),
        'premature-phase-consumption':lambda d:d['normalized_result']['record_words'].__setitem__(21,6),
        'invented-stage-ack':lambda d:d['normalized_stages'][3]['state']['journal'].__setitem__(7,1),
    }
    rejected=[]
    for name,mutate in mutations.items():
        changed=deepcopy(observed);mutate(changed)
        try:replay(changed)
        except (AssertionError,ValueError,KeyError,IndexError,struct.error):rejected.append(name)
        else:raise AssertionError('altered normalized view accepted: '+name)
    return dict(rejected=previous['rejected']+len(rejected),cases=previous['cases']+rejected,
        native_execution=False,guest_state_mutation=False)
