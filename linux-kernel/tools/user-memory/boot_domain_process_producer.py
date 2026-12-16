"""Selected x86 process-entry byte contract; decoding grants no live authority.

TOPAL-SYSTEMS-BOOT-DOMAIN-PROVIDER-FATAL-001. Native producer/owner/stack/session
observations and the existing retained boot binding remain separate obligations.
"""
import hashlib
import struct

from boot_image_binding import symbols
from boot_participant_source_lowering import loaded


PROCESS='topal_x86_systems_static_image_process_enter'
STORAGE='topal_bootstrap_storage'
JOURNAL='topal_x86_boot_domain_failure_v1'
REGISTER_SAVES=[
    ('rcx',0x48,0x0c,296),('r11',0x4c,0x1c,304),
    ('rdi',0x48,0x3c,312),('rsi',0x48,0x34,320),
    ('rdx',0x48,0x14,328),('r10',0x4c,0x14,336),
    ('r8',0x4c,0x04,344),('r9',0x4c,0x0c,352),
    ('rbx',0x48,0x1c,360),('rbp',0x48,0x2c,368),
    ('r12',0x4c,0x24,376),('r13',0x4c,0x2c,384),
    ('r14',0x4c,0x34,392),('r15',0x4c,0x3c,400),
    ('rsp',0x48,0x24,408),
]


def writable_storage(kernel, address, size):
    assert size>=928 and address%8==0
    start=struct.unpack_from('<Q',kernel,32)[0]
    stride,count=struct.unpack_from('<HH',kernel,54)
    assert stride==56 and start+count*stride<=len(kernel)
    found=[]
    for i in range(count):
        kind,flags,offset,virtual,physical,files,mem,align=struct.unpack_from('<II6Q',kernel,start+i*stride)
        if kind==1 and flags&2 and virtual==physical and virtual<=address and address+size<=virtual+mem:
            assert address+size<=1<<30
            found.append(dict(start=virtual,bytes=mem,flags=flags))
    assert len(found)==1,'private producer storage needs one complete writable identity extent'
    return found[0]


def one(body, pattern):
    assert body.count(pattern)==1,'selected producer instruction sequence must be unique'
    return body.index(pattern)


def decode(kernel):
    facts=symbols(kernel,[PROCESS,STORAGE,JOURNAL])
    process,storage,root=(facts[n] for n in [PROCESS,STORAGE,'_topal_kernel_entry'])
    assert process['type']==root['type']==2 and storage['type']==1
    extent=writable_storage(kernel,storage['address'],storage['size'])
    body=loaded(kernel,process['address'],process['size'])
    root_body=loaded(kernel,root['address'],root['size'])
    # Actual seventh argument, retained parent/current roots and privileged RSP.
    assert body.startswith(bytes.fromhex('415141505756514c8b542430'))
    self_check=bytes.fromhex('498b82000100004c39d0')
    self_at=one(body,self_check)
    save=bytes.fromhex('488b44241849894210488b04244989421849896208')
    save_at=one(body,save)
    assert self_at<save_at
    star=bytes.fromhex('b9810000c048b8')+struct.pack('<Q',0x001b001000000000)+bytes.fromhex('4889c248c1ea200f30')
    star_at=one(body,star)
    assert save_at+len(save)<star_at
    syscall=bytes.fromhex('0f01f8')
    for name,rex,register,offset in REGISTER_SAVES:
        syscall+=bytes([0x65,rex,0x89,register,0x25])+struct.pack('<I',offset)
    syscall+=bytes.fromhex('65488b24250800000065803c250000000001')
    syscall_at=one(body,syscall)
    # Bind the decoder's syscall entry to the actual emitted LSTAR writer.
    lstar=[]
    suffix=bytes.fromhex('b9820000c04889c248c1ea200f30')
    for at in range(len(body)-7-len(suffix)+1):
        if body[at:at+3]==bytes.fromhex('488d05') and body[at+7:at+7+len(suffix)]==suffix:
            target=process['address']+at+7+struct.unpack_from('<i',body,at+3)[0]
            assert target==process['address']+syscall_at
            lstar.append(at)
    assert len(lstar)==1 and star_at<lstar[0]<syscall_at
    # Actual root call and its seventh-argument producer. The source lowering
    # may also publish root/stack readiness, but cannot replace the argument.
    calls=[]
    for at in range(1,len(root_body)-4):
        if root_body[at]==0xe8:
            target=root['address']+at+5+struct.unpack_from('<i',root_body,at+1)[0]
            if target==process['address']:
                assert root_body[at-1]==0x50
                candidates=[]
                for lea in range(max(0,at-64),at-7):
                    if root_body[lea:lea+3]!=bytes.fromhex('488d05'):continue
                    pointer=root['address']+lea+7+struct.unpack_from('<i',root_body,lea+3)[0]
                    if pointer!=storage['address']+512:continue
                    tail=root_body[lea+7:at-1]
                    if tail:
                        assert len(tail)==27 and JOURNAL in facts
                        journal=facts[JOURNAL]['address']
                        for relative,opcode,index in [(0,'48892d',22),(7,'48891d',23),(20,'4c891d',24)]:
                            assert tail[relative:relative+3]==bytes.fromhex(opcode)
                            destination=root['address']+lea+7+relative+7+struct.unpack_from('<i',tail,relative+3)[0]
                            assert destination==journal+index*8
                        assert tail[14:20]==bytes.fromhex('41bb01000000')
                    candidates.append(lea)
                assert len(candidates)==1
                calls.append(dict(call=root['address']+at,argument=root['address']+candidates[0]))
    assert len(calls)==1
    return dict(schema='topal.kernel.process-entry-producer.x86_64/1',
        kernel_sha256=hashlib.sha256(kernel).hexdigest(),process=process,storage=storage,
        writable_extent=extent,root_calls=calls,
        save_continuation=process['address']+save_at,
        syscall_entry=process['address']+syscall_at,lstar_write=process['address']+lstar[0],
        syscall_admission_end=process['address']+syscall_at+len(syscall),
        process_body_sha256=hashlib.sha256(body).hexdigest(),
        context=dict(base=storage['address']+512,state=0,continuation=8,parent_root=16,
            process_root=24,self=256,saved_user_rsp=408),
        syscall_registers=[dict(name=name,offset=offset) for name,rex,register,offset in REGISTER_SAVES],
        kernel_selectors=dict(cs=16,ss=24),native_execution=False,
        current_context_certified=False,privileged_stack_owned=False,
        public_initialization_certified=False)


def decode_failure_site(kernel, contract):
    """Bind the selected native call sites; this cannot qualify live entry."""
    assert contract['schema']=='topal.boot-domain.provider-fatal.x86_64/1'
    assert contract['mode']==2 and contract['public_source_initialization'] is False
    assert contract['production_qualified'] is False
    choice=contract['provider_failure']
    selected=choice['selection']
    assert type(selected) is int and selected in range(5)
    assert choice['rule']=='TOPAL-SYSTEMS-BOOT-DOMAIN-PROVIDER-FATAL-001'
    assert choice['bootstrap_reason']==30201 and choice['syscall_reason']==30202
    assert choice['runtime']=='boot-domain-syscall-runtime'
    assert choice['constructor']=='boot-domain-syscall-constructor' and choice['native_qualified'] is False
    producer=decode(kernel)
    assert contract['kernel_sha256']==producer['kernel_sha256']
    abort='topal_x86_boot_domain_abort_v1'
    bridge='topal_x86_participant_continuation_call_v1'
    marker='topal_x86_boot_provider_syscall_failure_v1'
    fatal='topal_x86_systems_fatal'
    facts=symbols(kernel,[abort,bridge,marker,fatal])
    root=facts['_topal_kernel_entry']
    body=loaded(kernel,root['address'],root['size'])
    entries=[];failures=[]
    for at in range(6,len(body)-5):
        if body[at-6]!=0xbf or body[at-1]!=0xe8:continue
        target=root['address']+at+4+struct.unpack_from('<i',body,at)[0]
        argument=struct.unpack_from('<I',body,at-5)[0]
        returned=root['address']+at+4
        if target==facts[bridge]['address']:
            check=loaded(kernel,returned,10)
            assert check[:6]==bytes.fromhex('4883f8010f85')
            assert returned+10+struct.unpack_from('<i',check,6)[0]==facts[fatal]['address']
            entries.append(dict(operation=argument,return_pc=returned))
        if target==facts[abort]['address']:
            assert argument==30201 and body[at+4:at+6]==bytes.fromhex('0f0b')
            failures.append(dict(call=root['address']+at-1,return_pc=returned))
    assert [row['operation'] for row in entries]==[0,1]
    boundary=entries[1]['return_pc']+10
    assert failures and all(row['call']-5>=boundary for row in failures)
    direct=[row for row in failures if row['call']-5==boundary]
    assert len(direct)==(1 if selected==1 else 0)
    site=None
    if selected in [2,4]:
        address=facts[marker]['address']
        assert facts[marker]['type']==2 and producer['process']['address']<=address
        assert address==producer['syscall_admission_end']+17
        admission=loaded(kernel,producer['syscall_admission_end'],17)
        assert admission[:2]==bytes.fromhex('0f85')
        old_fatal=producer['syscall_admission_end']+6+struct.unpack_from('<i',admission,2)[0]
        assert loaded(kernel,old_fatal,4)==bytes.fromhex('faf4ebfd')
        assert admission[6:13]==bytes.fromhex('89c083f8270f85')
        ordinary=address+struct.unpack_from('<i',admission,13)[0]
        negative=bytes.fromhex('41ba00101000410f22da') if selected==4 else b''
        aligned=bytes.fromhex('4883ec08')
        probe=loaded(kernel,address,len(aligned)+len(negative)+12)
        assert probe.startswith(aligned+negative+bytes.fromhex('bf')+struct.pack('<I',30202)+bytes.fromhex('e8'))
        call=len(aligned)+len(negative)+5
        assert address+call+5+struct.unpack_from('<i',probe,call+1)[0]==facts[abort]['address']
        assert probe[-2:]==bytes.fromhex('0f0b') and ordinary==address+len(probe)
        site=dict(address=address,bytes=len(probe),reason=30202,
            call_alignment_bytes=8,saved_continuation_modulo16=8,callee_entry_below_continuation=16,
            rejected_adapter_root=selected==4,body_sha256=hashlib.sha256(probe).hexdigest())
    else:
        assert marker not in facts
    return dict(schema='topal.kernel.provider-fatal-site.x86_64/1',selection=selected,
        kernel_sha256=producer['kernel_sha256'],producer=producer,source_calls=entries,
        retained_bootstrap_boundary=boundary,bootstrap_failures=failures,syscall_failure=site,
        native_execution=False,current_context_certified=False,privileged_stack_owned=False)


def bind_boot_resource(producer, boot):
    """Describe the existing producer resource; no owner is created here."""
    assert boot['schema']=='topal.kernel-image.boot-binding.x86_64/1'
    assert boot['kernel_sha256']==producer['kernel_sha256']
    assert boot['protected_context'] is boot['production_qualified'] is False
    roles=[r for r in boot['roles'] if r['role']=='bootstrap-stack']
    assert len(roles)==1
    role=roles[0]
    assert 0<role['start']<role['end']<=2_097_152
    assert role['start']%4096==role['end']%4096==0
    return dict(resource=role,geometry_only=True,live_ownership_certified=False,
        remaining='Complete retained boot binding plus actual phase, producer, owner, stack and session observations')


def bind_application(image, linked, component, source):
    """Bind the first-party direct entry and syscall bytes; no execution claim.

    The synthetic startup also calls getpid. Its later request cannot stand in
    for the C caller. Native capture must observe this exact syscall instruction
    and bind its saved return PC and source caller independently.
    """
    digest=lambda data:hashlib.sha256(data).hexdigest()
    assert component['mode']=='boot-domain-syscall' and component['boot_domain'] is None
    assert component['image_sha256']==digest(image) and component['linked_sha256']==digest(linked)
    binding=component['boot_domain_syscall']
    assert binding['source_sha256']==digest(source)
    assert binding['syscall']==39 and binding['unexpected_return_statuses']==[29902,29903]
    assert binding['application_signal_write'] is False
    names=['topal_user_extent_boot_domain_syscall_cases','topal_process_exec_entry',
           'topal_test_image_entry','topal_test_syscall3']
    facts=symbols(linked,names)
    application,direct,adapter,syscall=(facts[n] for n in names)
    assert all(facts[n]['type']==2 and facts[n]['size']>0 for n in names)
    assert component['entry']==binding['entry']==application['address']
    assert binding['bytes']==application['size'] and binding['direct_entry']==direct['address']
    assert component['image_entry']==adapter['address'] and component['syscall']==syscall['address']
    assert component['base']==0x570000 and 0<component['text_bytes']<=65536
    body=loaded(linked,component['base'],component['text_bytes'])
    assert loaded(image,component['base'],len(body))==body
    assert struct.unpack_from('<Q',linked,24)[0]==application['address']
    entry=struct.unpack_from('<Q',image,24)[0]
    assert entry==0x4a6580
    jump=loaded(image,entry,5)
    assert jump[0]==0xe9 and entry+5+struct.unpack_from('<i',jump,1)[0]==adapter['address']
    # Complete adapter save/alignment, ordinary C call, restore and fallback.
    code=loaded(linked,adapter['address'],adapter['size'])
    prefix=bytes.fromhex('4881ec0004000050535152565755415041514152415341544155415641574989e4488dbc24780400004883e4f0')
    assert code.startswith(prefix) and code[len(prefix)]==0xe8
    call=len(prefix)
    assert adapter['address']+call+5+struct.unpack_from('<i',code,call+1)[0]==direct['address']
    suffix=bytes.fromhex('4c89e4415f415e415d415c415b415a415941585d5f5e5a595b584881c400040000')
    assert code[call+5:-5]==suffix and code[-5]==0xe9
    assert adapter['address']+len(code)+struct.unpack_from('<i',code,len(code)-4)[0]==0x4a6100
    instruction=bytes.fromhex('4889f84889f74889d64889ca0f05c3')
    assert syscall['size']==len(instruction)
    assert loaded(linked,syscall['address'],syscall['size'])==instruction
    return dict(schema='topal.kernel.provider-fatal-application.x86_64/1',
        image_sha256=digest(image),linked_sha256=digest(linked),source_sha256=digest(source),
        application=application,direct_entry=direct,image_entry=adapter,
        syscall_instruction=syscall['address']+12,saved_user_return_pc=syscall['address']+14,
        synthetic_startup=0x4a6100,synthetic_startup_is_test_evidence=False,
        native_execution=False,current_context_certified=False)


def check_bsp_first_progress(events, *, unready_peer=False):
    """Ordering only for an explicitly selected BSP/parked-peer diagnostic.

    This does not replace frame, context, producer, ownership, epoch, reason,
    inventory, delivery, deadline or hardware-halt verification. In this profile
    the BSP enters and acknowledges before notifying its already parked peer.
    No general first-reason/coordinator ordering is inferred.
    """
    terminal=5 if unready_peer else 4
    final_mask=1 if unready_peer else 3
    assert type(unready_peer) is bool and events
    assert events[-1]['kind']==terminal and events[-1]['slot']==0
    entered=acknowledged=post_ack=0
    for ordinal,row in enumerate(events):
        kind,cpu=row['kind'],row['slot']
        assert type(cpu) is int and cpu in [0,1]
        bit=1<<cpu
        mask=row['state']['journal'][7]
        assert type(mask) is int and 0<=mask<=3 and mask&acknowledged==acknowledged
        if kind==2:
            assert entered&bit==0 and mask&bit==0
            if cpu==0:
                assert entered==mask==0
            else:
                assert not unready_peer and entered==mask==1
            entered|=bit
        elif kind==3:
            assert entered&bit and mask&bit and post_ack&bit==0
            post_ack|=bit
        else:
            assert kind==terminal and ordinal==len(events)-1
            assert entered==mask==final_mask
        assert mask&~entered==0
        acknowledged=mask
    assert entered==acknowledged==final_mask
    return dict(ordering_checked=True,profile='bsp-first-parked-peer',
        observed_entry_mask=entered,pending_mask=3&~entered,
        complete_ordering=not unready_peer,native_execution=False)
