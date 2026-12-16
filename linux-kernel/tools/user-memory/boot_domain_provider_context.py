"""Independent selected producer/owner/stack checks; snapshots grant no authority."""
import hashlib
import re
import struct

from boot_domain_process_producer import REGISTER_SAVES
from boot_domain_context import FIELDS
from boot_participant_source_lowering import loaded


def inspect_frame_context(record, current, monitor, *, slot, slot_base, purpose):
    """Compare this selected purpose directly; never relabel another capture."""
    assert type(slot) is int and type(purpose) is int
    assert (slot,purpose) in [(0,1),(0,4),(1,2)]
    assert len(record)==32 and record[0]==2 and all(type(v) is int and 0<=v<1<<64 for v in record)
    text=monitor.replace('\r','')
    def descriptor(name):
        match=re.search(r'^'+name+r'=\s*([0-9a-f]+)\s+([0-9a-f]+)',text,re.M|re.I)
        assert match
        return tuple(int(v,16) for v in match.groups())
    gdt,idt=descriptor('GDT'),descriptor('IDT')
    task=re.search(r'^TR\s*=\s*([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)',text,re.M|re.I)
    code=re.search(r'^CS\s*=\s*([0-9a-f]+)',text,re.M|re.I)
    stack=re.search(r'^SS\s*=\s*([0-9a-f]+)',text,re.M|re.I)
    efer=re.search(r'\bEFER=([0-9a-f]+)',text,re.I)
    assert task and code and stack and efer
    task=tuple(int(v,16) for v in task.groups())
    assert gdt==(slot_base+12288,63) and idt==(slot_base+20480,4095)
    assert task==(48 if slot==0 else 32,slot_base+12416,103)
    assert int(code.group(1),16)==current['cs']==16 and int(stack.group(1),16)==0
    flags=record[22]
    assert flags&1792==0
    expected=[current['cr0'],current['cr3'],current['cr4'],int(efer.group(1),16),
        gdt[0],idt[0],task[0],gdt[1],idt[1],16,0,flags,purpose]
    assert [record[index] for index in FIELDS]==expected and record[24:]==[0]*8
    return dict(context_fields_checked=True,purpose=purpose,participant=slot,
        captured_words=len(FIELDS),live_authority=False,native_execution=False)


def stack_window(resource, continuation, stack):
    """Numeric geometry only; actual resource/producer/session binding is separate."""
    assert resource['role']=='bootstrap-stack'
    start,end=resource['start'],resource['end']
    assert all(type(v) is int for v in [start,end,continuation,stack])
    assert 0<start<end<=2_097_152 and start%4096==end%4096==0
    assert start+4096<=continuation<=end and continuation%16==0
    assert start<=stack<end and stack%8==0
    assert 0<=continuation-stack<=4096
    return dict(geometry_checked=True,live_ownership_certified=False,call_stack_bytes=4096)


def syscall_stack_window(resource, continuation, stack):
    """Actual saved resume ABI plus the adapted call; no ownership is minted."""
    assert resource['role']=='bootstrap-stack'
    start,end=resource['start'],resource['end']
    assert all(type(value) is int for value in [start,end,continuation,stack])
    assert 0<start<end<=2_097_152 and start%4096==end%4096==0
    assert start+4096<=continuation<end and continuation%16==8
    assert start<=stack<end and stack%8==0
    assert 16<=continuation-stack<=4096
    return dict(geometry_checked=True,live_ownership_certified=False,call_stack_bytes=4096,
        call_alignment_bytes=8,callee_entry_below_continuation=16)


def table_view(data, *, metadata=False):
    """Ignore architected A/D only at the actual closed producer's table levels."""
    assert len(data)==(4096 if metadata else 5*4096)
    result=[]
    for index in range(len(data)//8):
        word=struct.unpack_from('<Q',data,index*8)[0]
        page=index//512
        leaf=metadata or page==4 or page in [2,3] and bool(word&128)
        mask=(96 if leaf else 32) if word&1 else 0
        result.append(word&~mask)
    return tuple(result)


def inspect_owners(state, reference, owners, image, application, read, *, allow_stack_write=False):
    expected=[owners['bootstrap'],*owners['roles']]
    current,original=state['active_owners'],reference['active_owners']
    context,prior=state['frame_context'],reference['frame_context']
    assert len(context)==len(prior)==4 and context[0]==1
    assert all(type(value) is int and 0<=value<1<<64 for value in context+prior)
    assert context[:2]==prior[:2] and context[3]==prior[3] and context[2]>=prior[2]
    assert len(current)==len(original)==len(expected)==5
    extents=[];identities=[];indices=[]
    for index,(actual,before,owner) in enumerate(zip(current,original,expected)):
        assert all(type(owner[key]) is int for key in ['count','alignment','pins'])
        assert actual['owner']==before['owner']==owner and owner['alignment']==1
        assert owner['count']==[5,5,1,503,2][index]
        assert owner['pins']==([1]*4+[2])[index]
        assert all(actual[k]==before[k] for k in ['token','record','cells','start','bytes'])
        token,record,cells=actual['token'],actual['record'],actual['cells']
        count=owner['count']
        assert type(count) is int and count in [1,2,5,503]
        assert len(token)==3 and len(record)==8 and len(cells)==count*3
        assert all(type(value) is int and 0<=value<1<<64 for value in token+record+cells)
        assert token[0]==context[1] and 0<token[1]<context[2] and 0<=token[2]<context[3]
        assert record[:2]==token[:2] and record[3:5]==[count,1] and record[5]>0 and record[6:]==[owner['pins'],1]
        assert 0<=record[2] and record[2]+count<=context[3]
        assert cells[0::3]==[token[1]]*count and cells[1::3]==[record[5]]*count
        assert cells[2::3]==list(range(cells[2],cells[2]+count))
        start,size=actual['start'],actual['bytes']
        assert start==cells[2]*4096 and size==count*4096 and 0<start<start+size<=1<<30
        assert all(start+size<=lo or start>=hi for lo,hi in extents)
        assert token[1] not in identities and token[2] not in indices
        extents.append((start,start+size));identities.append(token[1]);indices.append(token[2])
        payload,baseline=read(actual['file']),read(before['file'])
        assert len(payload)==len(baseline)==size
        assert hashlib.sha256(payload).hexdigest()==actual['sha256']
        assert hashlib.sha256(baseline).hexdigest()==before['sha256']
        if index in [0,1,2]:
            assert table_view(payload,metadata=index==2)==table_view(baseline,metadata=index==2)
        elif index==3 or not allow_stack_write:
            assert payload==baseline
    # Bind the actual live code to the unchanged source-built application's
    # functions and adapter; a saved hash alone cannot provide this comparison.
    payload=read(current[3]['file'])
    for function in [application['application'],application['direct_entry'],application['image_entry']]:
        offset=function['address']-0x400000
        assert 0<=offset and offset+function['size']<=len(payload)
        assert payload[offset:offset+function['size']]==loaded(image,function['address'],function['size'])
    instruction=application['syscall_instruction']-12
    offset=instruction-0x400000
    assert payload[offset:offset+15]==loaded(image,instruction,15)
    return dict(whole_owners_checked=5,immutable_user_stack=not allow_stack_write,live_authority=False)


def inspect_syscall(observed, site, owners, image, application, resource, read):
    """Actual process entry, USER instruction, kernel marker and C ABI call."""
    assert site['selection'] in [2,4]
    producer=site['producer']
    process,user,kernel,abort=(observed[n] for n in
        ['process_entry','application_syscall','kernel_failure_site','provider_abort'])
    assert process['ptid']==user['ptid']==kernel['ptid']==abort['ptid']==observed['domain_calls'][0]['ptid']
    p,u,k,a=(row['context']['registers'] for row in [process,user,kernel,abort])
    own=user['state']['active_owners']
    parent,root,metadata,payload,stack=(row['start'] for row in own)
    assert p['rip']==producer['process']['address'] and p['cr3']==parent and p['cs']==16
    assert process['return_pc']==producer['root_calls'][0]['call']+5
    assert process['context_argument']==producer['context']['base']
    assert [p[n] for n in ['rdi','rsi','rcx','r8','r9']]==[payload,metadata,root,parent,stack+4096]
    assert u['rip']==application['syscall_instruction'] and u['rax']==39 and u['cs']==43 and u['ss']==35
    assert [u[n] for n in ['rdi','rsi','rdx']]==[0,0,0] and u['cr3']==root
    assert 0x7fe000<=u['rsp']<=0x800000-8
    assert any(function['address']<=user['caller_return_pc']<function['address']+function['size']
        for function in [application['application'],application['direct_entry']])
    stack_bytes=read(own[4]['file'])
    caller=struct.unpack_from('<Q',stack_bytes,u['rsp']-0x7fe000)[0]
    assert caller==user['caller_return_pc']
    controls=observed['phases'][0]['controls']
    boot_efer=observed['phases'][0]['boot_registers'][4]
    assert p['cr0']==controls['cr0'] and p['cr4']==controls['cr4']
    for row in [process,user,kernel,abort]:
        actual=row['context']['registers']
        match=re.search(r'\bEFER=([0-9a-f]+)',row['context']['monitor'],re.I)
        assert match and int(match.group(1),16)==boot_efer|(2048 if row is process else 2049)
        assert actual['eflags']&0x700==0
    for actual in [u,k,a]:
        assert actual['cr0']==controls['cr0']|65536 and actual['cr4']==controls['cr4']|1536
    assert k['rip']==site['syscall_failure']['address'] and k['cr3']==root and k['cs']==16 and k['ss']==24
    assert k['rax']==39 and [k[n] for n in ['rdi','rsi','rdx']]==[0,0,0]
    context=kernel['state']['controller']
    assert len(context)==52 and context[0]==1 and context[2:4]==[parent,root]
    assert context[32]==producer['context']['base'] and k['rsp']==context[1]==p['rsp']-40
    assert context[:37]==user['state']['controller'][:37]
    assert process['state']['controller'][0:4]==[0,0,0,0]
    assert process['state']['controller'][32]==producer['context']['base']
    for name,rex,register,offset in REGISTER_SAVES:
        expected=(application['saved_user_return_pc'] if name=='rcx' else u['eflags'] if name=='r11' else u[name])
        assert context[offset//8]==expected
    assert abort['reason']==30202 and a['rdi']==30202 and a['cs']==16 and a['ss']==24
    assert site['syscall_failure']['call_alignment_bytes']==8
    assert site['syscall_failure']['saved_continuation_modulo16']==8
    assert site['syscall_failure']['callee_entry_below_continuation']==16
    assert a['rsp']==context[1]-16 and a['rsp']%16==8
    assert a['cr3']==(0x101000 if site['selection']==4 else root)
    assert abort['return_pc']==site['syscall_failure']['address']+site['syscall_failure']['bytes']-2
    assert kernel['state']['controller']==abort['state']['controller']
    syscall_stack_window(resource,context[1],a['rsp'])
    inspect_owners(process['state'],process['state'],owners,image,application,read,allow_stack_write=True)
    inspect_owners(user['state'],process['state'],owners,image,application,read,allow_stack_write=True)
    for row in [kernel,abort]:
        inspect_owners(row['state'],user['state'],owners,image,application,read)
    first=observed['phases'][0]
    for owner in own:
        low,high=owner['start'],owner['start']+owner['bytes']
        assert any(kind==1 and start<=low and high<=end for start,end,kind in first['firmware_claims'])
        assert all(kind==1 or start==end or high<=start or low>=end for start,end,kind in first['firmware_claims'])
        assert all(high<=start or low>=end for start,end in first['reservations'])
        assert all(high<=bank['start'] or low>=bank['start']+bank['bytes']
            for bank in user['state']['ordinary_banks'])
    # Complete supervisor identity translation for the retained privileged stack.
    for index in [0,1]:
        table=read(own[index]['file']);base=own[index]['start']
        assert struct.unpack_from('<Q',table,0)[0]&~32==(base+4096)|7
        assert struct.unpack_from('<Q',table,4096)[0]&~32==(base+8192)|7
        assert struct.unpack_from('<Q',table,8192)[0]&~96==131
    return dict(actual_process_entry=True,actual_application_syscall=True,actual_kernel_site=True,
        complete_saved_registers=15,whole_owners_checked=5,privileged_stack_window_checked=True,
        native_execution=False,live_authority=False)
