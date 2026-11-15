"""Independent checked-source/native-call replay; no live authority is issued."""
from copy import deepcopy
import hashlib
import struct

from boot_image_binding import symbols


def check_inputs(contract, source, root):
    binding=contract['source_lowering']
    assert binding['rule']=='TOPAL-SYSTEMS-BOOT-PARTICIPANT-SOURCE-LOWERING-001'
    assert binding['source_sha256']==hashlib.sha256(source).hexdigest()
    assert binding['root_object_sha256']==hashlib.sha256(root).hexdigest()
    assert binding['initialization']=='topal.systems.boot-participants.initialize/1'
    assert binding['retention']=='topal.systems.boot-participants.retain-kernel-lifetime/1'
    assert binding['entry']=='topal.systems.entry.boot-participant/1'
    assert binding['retention_operation_index']==binding['initialization_operation_index']+1
    assert binding['console_starts_entry'] is binding['public_initialization_certified'] is False
    assert binding['healthy_bridge_operations']==[0,1,1]
    text=source.decode()
    markers=['memory console write "TOPAL_KERNEL_IMAGE_TABLES_RETAINED"',
        'memory boot participants initialize (entry is provider-selected)',
        'memory boot participants retain arrivals for-kernel-lifetime',
        'memory console write "TOPAL_BOOT_PARTICIPANTS_ARRIVED"']
    assert all(text.count(marker)==1 for marker in markers)
    positions=[text.index(marker) for marker in markers]
    assert positions==sorted(positions)
    return dict(passed=True,source_and_root_hashes_bound=True)


def loaded(kernel, address, size):
    assert kernel[:6]==b'\x7fELF\x02\x01' and 0<size<=1<<20
    start=struct.unpack_from('<Q',kernel,32)[0]
    stride,count=struct.unpack_from('<HH',kernel,54)
    assert stride==56 and start+count*stride<=len(kernel)
    found=[]
    for i in range(count):
        kind,flags,offset,virtual,physical,files,mem,align=struct.unpack_from('<II6Q',kernel,start+i*stride)
        if kind==1 and flags&1 and virtual==physical and virtual<=address and address+size<=virtual+files:
            at=offset+address-virtual
            assert at+size<=len(kernel)
            found.append(kernel[at:at+size])
    assert len(found)==1
    return found[0]


def inspect(observed, contract, kernel):
    assert hashlib.sha256(kernel).hexdigest()==contract['kernel_sha256']
    assert contract['public_source_initialization'] is contract['production_qualified'] is False
    facts=symbols(kernel,['_topal_kernel_entry','topal_x86_participant_continuation_call_v1'])
    root=facts['_topal_kernel_entry']
    bridge=facts['topal_x86_participant_continuation_call_v1']['address']
    body=loaded(kernel,root['address'],root['size'])
    calls=[]
    for i in range(len(body)-9):
        if body[i]==0xbf and body[i+5]==0xe8:
            target=root['address']+i+10+int.from_bytes(body[i+6:i+10],'little',signed=True)
            if target==bridge:
                calls.append(dict(operation=int.from_bytes(body[i+1:i+5],'little'),
                    start=root['address']+i,return_pc=root['address']+i+10))
    assert [c['operation'] for c in calls]==[0,1], 'actual root needs two explicit native operations'
    assert calls[1]['start']==calls[0]['return_pc']+10, 'consumer must immediately follow result admission'
    for call in calls:
        assert loaded(kernel,call['return_pc'],6)==bytes.fromhex('4883f8010f85')
    mode=contract['mode']
    expected=[0,1,1] if mode==0 else [0,1] if mode==2 else [0]
    rows=observed['domain_calls']
    assert [r['operation'] for r in rows]==expected
    for ordinal,row in enumerate(rows):
        assert row['ordinal']==ordinal
        if ordinal<2:
            assert row['return_pc']==calls[ordinal]['return_pc']
        else:
            assert not root['address']<=row['return_pc']<root['address']+root['size']
            instruction=loaded(kernel,row['return_pc']-5,5)
            assert instruction[0]==0xe8
            assert row['return_pc']+int.from_bytes(instruction[1:],'little',signed=True)==bridge
        returned=mode in [0,2]
        assert ('after' in row)==returned
        if returned:
            assert row['before']['registers']==row['after']['registers']
            assert row['state_after']['bridge']==[0,0,row['operation'],ordinal+1,1]+[0]*11
            assert row['state_after']['journal'][0:5]==[1,0,1,2,3]
    return dict(passed=True,actual_root_calls=calls,observed_operations=expected,
        initialized_and_retained=mode in [0,2],public_initialization_certified=False)


def altered_record_controls(observed, contract, kernel):
    """Mutate saved records only; never modify a guest or an application."""
    rejected=[]
    cases=['missing-init','wrong-init-operation','foreign-caller','wrong-ordinal','invented-return']
    if contract['mode'] in [0,2]:
        cases+=['missing-consumer','wrong-consumer-operation','foreign-consumer','lost-retention']
    for case in cases:
        changed=deepcopy(observed)
        calls=changed['domain_calls']
        if case=='missing-init': calls.pop(0)
        elif case=='wrong-init-operation': calls[0]['operation']=1
        elif case=='foreign-caller': calls[0]['return_pc']+=1
        elif case=='wrong-ordinal': calls[0]['ordinal']=99
        elif case=='invented-return':
            if 'after' in calls[0]: calls[0].pop('after')
            else: calls[0]['after']=deepcopy(calls[0]['before'])
        elif case=='missing-consumer': calls.pop(1)
        elif case=='wrong-consumer-operation': calls[1]['operation']=0
        elif case=='foreign-consumer': calls[1]['return_pc']=calls[0]['return_pc']
        elif case=='lost-retention': calls[1]['state_after']['bridge'][3]=1
        try: inspect(changed,contract,kernel)
        except (AssertionError,KeyError,ValueError): rejected.append(case)
        else: raise AssertionError('altered source/native record accepted: '+case)
    return dict(rejected=len(rejected),cases=rejected,guest_state_mutation=False)
