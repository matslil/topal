"""Actual unqualified AP context stays pending despite fault/NMI and HLT."""
from copy import deepcopy
import hashlib
import struct

from boot_domain_context import inspect as inspect_context
from boot_domain_failure_native import inspect_halt
from boot_domain_healthy import exception_bytes
from boot_image_binding import symbols


def inspect(observed,contract,kernel,read,**unused):
    assert contract['mode']==3 and contract['schema']=='topal.boot-domain.x86_64/1'
    assert hashlib.sha256(kernel).hexdigest()==contract['kernel_sha256']
    assert contract['public_source_initialization'] is contract['production_qualified'] is False
    assert observed['passed'] is True and len(observed['phases'])==4
    assert len(observed['domain_calls'])==1 and 'after' not in observed['domain_calls'][0]
    names=['topal_x86_participant_root_v1','topal_x86_participant_slots_v1',
           'topal_x86_boot_domain_vectors_v1','topal_x86_boot_domain_kernel_probe_v1']
    definitions=symbols(kernel,names)
    root,base,vectors,probe=(definitions[n]['address'] for n in names)
    initial=observed['domain_calls'][0]
    boot_root=initial['before']['registers']['cr3']
    assert boot_root==0x101000 and boot_root!=root
    attempted=observed['unqualified_probe']
    assert attempted['registers']['rip']==probe and attempted['registers']['cr3']==boot_root
    assert attempted['registers']['cr0']==0x80010011 and attempted['registers']['cr4']==0x20
    rejections=observed['context_rejections']
    assert [(r['slot'],r['vector']) for r in rejections]==[(1,6),(1,2)]
    assert all(r['ptid']==attempted['ptid'] for r in rejections)
    assert rejections[0]['state']['journal'][:2]==[1,0]
    assert rejections[0]['state']['journal'][7]==0
    for row in rejections:
        assert row['registers']['cr3']==boot_root
        assert row['registers']['cr0']==0x80010011 and row['registers']['cr4']==0x20
        frame=row['frame_words']
        assert len(frame)==7 and frame[:2]==[row['vector'],0] and frame[3]==16
        assert frame[6]==(24 if row['vector']==6 else 0)
        top=base+36864+(32768 if row['vector']==6 else 36864)
        assert row['frame']==top-56
        region=row['state']['backing']['regions']['slots']
        payload=read(region['file'])
        assert hashlib.sha256(payload).hexdigest()==region['sha256']
        offset=row['frame']-base
        assert list(struct.unpack('<7Q',payload[offset:offset+56]))==frame
        assert row['state']['journal'][160:224]==[0]*64
    fault=rejections[0]['frame_words'][2]
    assert probe<=fault<probe+definitions[names[-1]]['size']
    phoff=struct.unpack_from('<Q',kernel,32)[0]
    stride,count=struct.unpack_from('<HH',kernel,54)
    assert stride==56 and phoff+stride*count<=len(kernel)
    matches=[]
    for index in range(count):
        kind,flags,offset,virtual,_,filesz,_,_=struct.unpack_from('<IIQQQQQQ',kernel,phoff+stride*index)
        if kind==1 and virtual<=fault and fault+2<=virtual+filesz:
            assert flags&1 and offset+filesz<=len(kernel)
            at=offset+fault-virtual
            matches.append(kernel[at:at+2])
    assert matches==[b'\x0f\x0b']
    events=observed['terminal_events']
    assert [(r['kind'],r['slot']) for r in events]==[(2,0),(3,0),(5,0)]
    first=(1<<32)|309
    complete=events[-1]['state']['journal']
    assert complete[:9]==[257,first,1,2,3,2,2,1,100000000]
    assert complete[10:13]==[4,1,1] and complete[20]==3
    assert complete[9]>0 and events[-1]['state']['clock']['counter']>=complete[9]
    assert events[-1]['state']['entry'][1]==309
    assert events[-1]['state']['clock']['config']==1
    immutable=None
    checked_owners=0
    for row in events:
        state=row['state'];journal=state['journal']
        assert journal[1:5]==[first,1,2,3]
        assert journal[7]==(0 if row['kind']==2 else 1)
        assert journal[160:224]==[0]*64
        assert state['bridge']==[initial['before']['registers']['rsp']-48,1,0,0,1]+[0]*11
        record=journal[64:96]
        assert record[:3]==[2,2,0] and record[3]==base+36864-56
        assert record[5]==16 and record[8]==24 and record[15:17]==[0,first]
        assert base<record[7]<base+8192
        if immutable is not None:assert record==immutable
        immutable=list(record)
        if row['kind']==2:
            selected=[c for c in state['cpus'] if c['ptid']==row['ptid']]
            assert len(selected)==1
            capture=inspect_context(record,row['registers'],selected[0]['monitor'],
                slot=0,slot_base=base,userspace=False)
            assert row['registers']['cr3']==boot_root
        region=state['backing']['regions']['slots'];data=read(region['file'])
        assert region['start']==base and len(data)==region['bytes']==16*36864
        assert hashlib.sha256(data).hexdigest()==region['sha256']
        for member in range(2):
            expected=exception_bytes(base+member*36864,state['entry'][4],vectors,
                bytes.fromhex(observed['original_gdt']),bytes.fromhex(observed['original_idt']),member==0)
            assert data[member*36864+12288:member*36864+24576]==expected[:12288]
            checked_owners+=1
        for index,bank in enumerate(row['ordinary_banks']):
            previous=observed['phases'][3]['banks'][index]
            assert all(bank[key]==previous[key] for key in ['token','record','cells'])
            payload=read(bank['file'])
            assert len(payload)==bank['bytes']==previous['bytes']
            assert hashlib.sha256(payload).hexdigest()==bank['sha256']==previous['data_sha256']
    return dict(passed=True,kernel_sha256=contract['kernel_sha256'],native_execution=True,
        actual_kernel_fault=True,actual_terminal_participants=1,pending_participants=1,
        rejected_context_entries=2,native_context_rejection_verified=True,
        native_current_context_checked=True,current_contexts=[capture],
        checked_exception_metadata=checked_owners,source_continuation_executed=False,
        hardware_halt_verified=False,userspace_interruption_verified=False,
        public_source_initialization=False,protected_context=False,production_qualified=False)


def controls(observed,contract,kernel,read,halt):
    cases=[
        ('missing-rejected-entry',lambda o:o['context_rejections'].pop()),
        ('wrong-probe-root',lambda o:o['unqualified_probe']['registers'].__setitem__('cr3',0)),
        ('wrong-fault-vector',lambda o:o['context_rejections'][0].__setitem__('vector',2)),
        ('fabricated-early-reason',lambda o:o['context_rejections'][0]['state']['journal'].__setitem__(1,4102)),
        ('unqualified-ap-ack',lambda o:o['terminal_events'][-1]['state']['journal'].__setitem__(7,3)),
        ('false-domain-completion',lambda o:o['terminal_events'][-1]['state']['journal'].__setitem__(0,259)),
        ('lost-pending-membership',lambda o:o['terminal_events'][-1]['state']['journal'].__setitem__(3,1)),
        ('missing-expiry',lambda o:o['terminal_events'][-1]['state']['journal'].__setitem__(10,0)),
        ('missing-delivery',lambda o:o['terminal_events'][-1]['state']['journal'].__setitem__(6,0)),
        ('fabricated-context-capture',lambda o:o['terminal_events'][0]['state']['journal'].__setitem__(74,0)),
        ('lost-retained-owner',lambda o:o['terminal_events'][-1]['ordinary_banks'][0]['record'].__setitem__(6,0)),
        ('expired-owner-bytes',lambda o:o['terminal_events'][-1]['ordinary_banks'][0].__setitem__('sha256','0'*64)),
        ('disabled-clock',lambda o:o['terminal_events'][-1]['state']['clock'].__setitem__('config',0)),
    ]
    rejected=[]
    for name,change in cases:
        candidate=deepcopy(observed);change(candidate)
        try:inspect(candidate,contract,kernel,read)
        except (AssertionError,ValueError,KeyError,IndexError):rejected.append(name)
        else:raise AssertionError('altered rejection accepted: '+name)
    assert inspect_halt(halt)['actual_halted_cpus']==2
    return dict(passed=True,rejected=len(rejected),controls=rejected,
        scope='Altered saved records only; native pending membership remains separate from HLT')
