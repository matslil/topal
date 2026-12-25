"""Explicit nested-exception profile; original records never certify reentry."""
from copy import deepcopy
import re,struct
import boot_domain_entry_anchor as raw
import boot_domain_returned_native as base
from boot_domain_returned_native import read_artifacts,check_inputs,owned_functions,inspect_adapter_stack_accesses
from boot_participant_source_lowering import loaded
from boot_image_binding import symbols

SCHEMA='topal.boot-domain.terminal-reentry-fixture.x86_64/1'
RULE='TOPAL-SYSTEMS-BOOT-DOMAIN-TERMINAL-REENTRY-001'
ROLE=base.ROLE
RUNTIME='boot-domain-terminal-reentry-runtime'
ADAPTER='boot-domain-terminal-reentry-adapter'
VECTOR_ROLE=base.VECTOR_ROLE
PROBE='q.reentry'

def contract():
    return dict(schema='topal.boot-domain.terminal-reentry.x86_64/1',rule=RULE,
        runtime=RUNTIME,adapter=ADAPTER,probe=PROBE,observer='topal_x86_boot_domain_observe_v1',
        kind=3,slot=1,original_case=1,test_only=True,shared_probe_effects=False,
        native_qualified=False,public_initialization=False,production_qualified=False)

def check_contract(c):
    assert c['schema']==SCHEMA
    expected=base.candidate(1);expected.update(runtime=RUNTIME,adapter=ADAPTER)
    for actual,wanted in [(c['returned_native'],expected),(c['terminal_reentry'],contract())]:
        assert type(actual) is dict and set(actual)==set(wanted)
        assert all(type(actual[k]) is type(v) and actual[k]==v for k,v in wanted.items())
    assert 'normalized_view' not in c and 'phase_selection' not in c
    assert type(c['provider_failure']['selection']) is int and c['provider_failure']['selection']==0
    return 1

def source_sites(kernel,c):
    return base._source_sites(kernel,c,check_contract,RUNTIME,'topal.kernel.terminal-reentry-sites.x86_64/1')

def anchor_vectors(kernel,c):
    check_contract(c)
    required=dict(schema='topal.boot-domain.terminal-reentry-entry.x86_64/1',rule=RULE,
        vector_role=VECTOR_ROLE,adapter_role=ADAPTER,constructor=ROLE,
        preserve_gate='topal_x86_boot_domain_anchor_preserve_gate_v1',bsp_probe_gate=6,bsp_probe_ist=2,
        entry=base.ENTRY,observer=base.OBSERVE,fault=base.FAULT,anchor='interrupted-source-root-register',
        register='r15',argument='rdx',frame_words=7,frame_unchanged=True,
        old_handler='topal_x86_boot_domain_fault_entry_v1',raw_anchor_only=True,
        native_qualified=False,returned_terminal_admission=False,public_initialization=False)
    result=raw._anchor_vectors(kernel,c,required)
    names=[base.TERMINAL,base.SELECT,'r.observe','r.bindings','t.observe','t.context','t.bindings',
        'e.snapshot','e.observe','topal_x86_returned_entry_view_v1','d.record',PROBE]
    result['runtime']=owned_functions(kernel,RUNTIME,names)
    probe=result['runtime'][PROBE]
    assert probe['size']==6 and loaded(kernel,probe['address'],6)==bytes.fromhex('554889e50f0b')
    result['reentry_fault']=probe['address']+4
    return result

def inspect_storage(data,metadata):
    check_contract(metadata['contract'])
    assert metadata['plan']['terminal_reentry'] is True
    assert type(metadata['plan']['returned_native']) is int and metadata['plan']['returned_native']==1
    result=raw._inspect_storage(data,metadata,SCHEMA,source_sites)
    result['vectors']=anchor_vectors(data['kernel'],metadata['contract']);return result

def inspect_entry(o,c,kernel,site,read,owners):
    result=base._inspect_entry(o,c,kernel,site,read,owners,check_contract,anchor_vectors)
    before=o['terminal_events'][3];assert (before['kind'],before['slot'])==(3,1)
    result['terminal_reentry']=_inspect_nested(o,c,kernel,read,owners,o['terminal_reentry'],before,
        anchor_vectors(kernel,c),ack_mask=3,terminal_events=5)
    return result

def _inspect_nested(o,c,kernel,read,owners,extra,before,code,*,ack_mask,terminal_events,journal_check=None):
    order=['source','vector','argument','snapshot','selection','rejected']
    assert set(extra)==set(order)
    immutable=before['state']['journal'];assert immutable[7]==ack_mask
    slot=c['continuation']['backing']['regions']['slots']['start']+36864
    nmi_low,nmi_top=slot+32768,slot+36864;ordinary_top=slot+32768
    nmi_data=None;control=257
    addresses={name:value['address'] for name,value in symbols(kernel,
        ['topal_x86_participant_slots_v1','topal_x86_boot_domain_vectors_v1']).items()}
    for name in order:
        row=extra[name];regs=row['context']['registers']
        assert row['ptid']==before['ptid'] and row['ptid']!=o['domain_calls'][0]['ptid']
        assert row['record_words']==before['record_words'] and row['controller_words']==before['controller_words']
        raw.check_owners(row,owners,read)
        assert all(all(a[k]==b[k] for k in ['owner','token','record','cells','start','bytes'])
            for a,b in zip(row['active_owners'],before['active_owners']))
        raw.inspect_retained_state(row['state'],o,c,addresses,read)
        journal=row['state']['journal']
        if journal_check is None:
            assert journal[0] in [257,259] and journal[0]>=control;control=journal[0]
            assert all(journal[i]==immutable[i] for i in range(256) if i not in [0,6])
            assert journal[6] in [immutable[6],2] and journal[6]&~journal[5]==0
        else:journal_check(row)
        assert journal[192:224]==[0]*32 and journal[7]==ack_mask
        assert row['state']['entry']==before['state']['entry'] and row['state']['bridge']==before['state']['bridge']
        assert [regs[k] for k in ['cr0','cr4','cs','ss']]==[0x80010011,32,16,0]
        assert regs['cr3']==before['context']['registers']['cr3'] and base._monitor(row,'EFER')==0xd00
        assert regs['eflags']&0x700==0
        for descriptor,wanted in [('GDT',(slot+12288,63)),('IDT',(slot+20480,4095))]:
            found=re.search(descriptor+r'=\s*([0-9a-fA-F]+)\s+([0-9a-fA-F]+)',row['context']['monitor'])
            assert found and tuple(int(v,16) for v in found.groups())==wanted
        task=re.search(r'TR =([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)',row['context']['monitor'])
        assert task and tuple(int(v,16) for v in task.groups())==(32,slot+12416,103)
        stack=row['stack'];payload=read(stack['file']);top=nmi_top if name=='source' else ordinary_top
        assert stack['start']==regs['rsp'] and stack['end']==top and top-4096<=regs['rsp']<top
        assert len(payload)==stack['bytes']==top-regs['rsp'] and raw.digest(payload)==stack['sha256']
        frozen=row['nmi_stack'];data=read(frozen['file'])
        assert frozen['start']==nmi_low and frozen['bytes']==4096 and len(data)==4096 and raw.digest(data)==frozen['sha256']
        if nmi_data is None:nmi_data=data
        else:assert data==nmi_data
    source,vector,argument=(extra[k] for k in ['source','vector','argument'])
    assert source['context']['registers']['rip']==code['reentry_fault']
    assert nmi_low<=source['context']['registers']['rsp']<nmi_top
    assert vector['context']['registers']['rip']==code['vector6']
    assert vector['context']['registers']['rsp']==ordinary_top-40
    hardware=vector['hardware_frame'];assert len(hardware)==5
    assert hardware[:2]==[code['reentry_fault'],16] and hardware[2]&0x700==0
    assert hardware[3:]==[source['context']['registers']['rsp'],0]
    frame=ordinary_top-56;anchor=source['context']['registers']['r15']
    assert vector['context']['registers']['r15']==anchor
    assert argument['context']['registers']['rip']==code['observer']['address']
    assert argument['vector']==6 and argument['frame_address']==frame and argument['raw_anchor']==anchor
    assert argument['frame_words']==[6,0]+hardware
    snapshot=extra['snapshot'];regs=snapshot['context']['registers'];at=snapshot['snapshot_address'];values=snapshot['snapshot_words']
    assert regs['rip']==code['runtime']['e.snapshot']['address'] and [regs[k] for k in ['rdi','rsi','rdx','rcx']]==[6,frame,anchor,at]
    assert at%16==0 and regs['rsp']+8<=at<at+96<=frame
    assert len(values)==12 and values[:11]==[0x80010011,regs['cr3'],32,0xd00,slot+12288,slot+20480,32,63,4095,16,0]
    assert values[11]&0x700==0
    assert struct.unpack_from('<12Q',read(snapshot['stack']['file']),at-snapshot['stack']['start'])==tuple(values)
    # The BSP-only normalized view must reject this AP frame/task before lookup.
    assert frame!=c['continuation']['backing']['regions']['slots']['start']+32712 and values[6]!=48
    selection=extra['selection'];regs=selection['context']['registers']
    assert regs['rip']==code['runtime']['r.observe']['address'] and [regs['rdi'],regs['rsi'],regs['rdx']]==[3,anchor,0]
    rejected=extra['rejected'];regs=rejected['context']['registers']
    rejected_site=symbols(kernel,['topal_x86_boot_domain_context_rejected_v1'])['topal_x86_boot_domain_context_rejected_v1']['address']
    assert regs['rip']==rejected_site and [regs['rdi'],regs['rsi'],regs['rdx']]==[1,6,frame]
    assert rejected['slot']==1 and rejected['vector']==6 and rejected['frame_address']==frame
    assert rejected['frame_words']==argument['frame_words'] and len(o['terminal_events'])==terminal_events
    # Bind each decoded frame to the saved bytes, independently of its metadata.
    assert struct.unpack_from('<5Q',read(vector['stack']['file']),0)==tuple(hardware)
    for name in ['argument','snapshot','selection','rejected']:
        row=extra[name];stack=row['stack']
        assert struct.unpack_from('<7Q',read(stack['file']),frame-stack['start'])==tuple(argument['frame_words'])
    frozen=source['nmi_stack']
    assert struct.unpack_from('<7Q',read(frozen['file']),before['frame_address']-frozen['start'])==tuple(before['frame_words'])
    return dict(passed=True,native_points=6,original_ack_mask=ack_mask,new_ack_events=0,
        first_records_immutable=True,nmi_stack_bytes_preserved=4096,nested_context_rejected=True,
        ordinary_stack_distinct=True,complete_protocol=False)

def inspect_native(o,c,kernel,site,read,*,layout,boot_contract,owners):
    return base._inspect_native(o,c,kernel,site,read,layout=layout,boot_contract=boot_contract,owners=owners,
        guard=check_contract,entry_reader=inspect_entry,schema=SCHEMA)

def controls(o,replay):
    prior=base.controls(o,replay)
    mutations={
        'missing-nested-fault':lambda d:d['terminal_reentry'].pop('source'),
        'invented-nested-ack':lambda d:d['terminal_reentry']['rejected']['state']['journal'].__setitem__(7,1),
        'overwritten-first-record':lambda d:d['terminal_reentry']['rejected']['state']['journal'].__setitem__(164,0),
        'changed-first-reason':lambda d:d['terminal_reentry']['rejected']['state']['journal'].__setitem__(1,0),
        'wrong-nested-saved-ss':lambda d:d['terminal_reentry']['vector']['hardware_frame'].__setitem__(4,24),
        'missing-retained-nmi-stack':lambda d:d['terminal_reentry']['rejected'].pop('nmi_stack'),
        'foreign-nested-view':lambda d:d['terminal_reentry']['snapshot']['snapshot_words'].__setitem__(6,48),
    };rejected=[]
    for name,mutate in mutations.items():
        altered=deepcopy(o);mutate(altered)
        try:replay(altered)
        except (AssertionError,KeyError,ValueError,IndexError,struct.error):rejected.append(name)
        else:raise AssertionError('altered reentry evidence accepted: '+name)
    return dict(rejected=prior['rejected']+len(rejected),cases=prior['cases']+rejected,
        native_execution=False,guest_state_mutation=False)
