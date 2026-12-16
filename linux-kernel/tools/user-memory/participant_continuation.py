"""Replay actual private entry, caller restoration and retained-domain bytes.

This reader grants neither source initialization nor a protection witness.
Historical terminal evidence continues to use its unchanged default profile.
"""
import hashlib
import struct

from boot_image_binding import symbols
from kernel_image_plan import require
from participant_backing import ISSUER, NAMES, STRIDE, loaded_bytes
from participant_entry import inspect as inspect_entry, captured, check_monitor, normalized_root, u64s
from retained_image_tables import inspect as inspect_retained

CALL = 'topal_x86_participant_continuation_call_v1'
RETURN = 'topal_x86_participant_continuation_return_v1'
VERIFY = 'topal_x86_participant_continuation_verify_v1'
STATE = 'topal_x86_participant_continuation_bridge_v1'
SNAPSHOT = 'topal_x86_participant_continuation_snapshot_v1'
COMPLETE = (1 << 33) | (3 << 16) | 4
WORDS = 77248


def packed(values):
    return b''.join(v.to_bytes(8,'little') for v in values)


def continuation_bindings(native,contract,layout,kernel):
    actual = symbols(kernel,[CALL,RETURN,VERIFY,STATE,SNAPSHOT,'p.park'])
    regions = contract['continuation_regions']
    require(set(regions)=={CALL,VERIFY,STATE,SNAPSHOT}, 'closed continuation roles')
    boot = native['phases'][0]['boot_registers']
    bounds=[]
    for name in [CALL,VERIFY,STATE,SNAPSHOT]:
        found=actual[name];region=regions[name]
        mutable=name in [STATE,SNAPSHOT]
        role='mutable' if mutable else 'code'
        require(found['type']==(1 if mutable else 2) and found['size']>0 and
                region==dict(start=found['address'],bytes=found['size'],role=role), 'actual exact continuation symbol')
        start,end=found['address'],found['address']+found['size']
        require(any(s['role']==role and s['start']<=start and end<=s['end'] for s in layout['spans']),
                'whole linked continuation role')
        require(0x200000<=start<end<=boot[19]<=boot[17]<boot[18], 'whole image and resource exclusion')
        claims=native['phases'][0]['firmware_claims']
        require(any(k==1 and a<=start and end<=b for a,b,k in claims) and
                all(k==1 or a==b or b<=start or end<=a for a,b,k in claims), 'complete unconflicted RAM provenance')
        if mutable:
            length=128 if name==STATE else WORDS*8
            require(start%8==0 and found['size']==length and loaded_bytes(kernel,start,length)==bytes(length),
                    'complete aligned loaded zero provenance')
        bounds.append((start,end))
    bounds.extend((r['start'],r['start']+r['bytes']) for r in contract['backing']['regions'].values())
    bounds.sort()
    require(all(a[1]<=b[0] for a,b in zip(bounds,bounds[1:])), 'disjoint static owners')
    returned=actual[RETURN]
    require(returned['type']==2 and returned['size']==0 and returned['address']==contract['bridge_return'] and
            actual[CALL]['address']<=returned['address']<actual[CALL]['address']+actual[CALL]['size'] and
            loaded_bytes(kernel,returned['address'],1)==b'\xc3', 'actual bridge return instruction')
    require(contract['snapshot_words']==WORDS and contract['bridge_caller_stack_bytes']==64,
            'complete snapshot and independently bounded caller stack')
    return actual,regions,bounds


def inspect_failure(native,contract,layout,kernel,read):
    mode=contract['mode']
    require(type(mode) is int and mode in [1,2], 'explicit private failure profile')
    result=inspect_entry(native,contract,layout,kernel,read,continuation=True)
    continuation_bindings(native,contract,layout,kernel)
    require(native['terminal_entry_experiment'] is True and native['source_continuation_executed'] is False and
            not native.get('retention_events'), 'failure cannot reach ordinary application execution')
    calls=native['continuation_calls']
    require(len(calls)==1 and calls[0]['operation']==0 and 'after' not in calls[0],
            'failed initial borrow never returns or performs late verification')
    before=calls[0]['backing_before']
    require(before['bridge_state']==[0]*16 and before['entry_journal']==[1]+[0]*127,
            'fresh failure experiment before initialization')
    for event in native['entry_events']:
        backing=event['backing'];state=backing['bridge_state']
        require(state==[calls[0]['before']['registers']['rsp']-48,1,0,0,0]+[0]*11,
                'failed domain retains original caller reference and exclusive stack borrow')
        require(captured(backing['snapshot'],read,WORDS*8)==bytes(WORDS*8),
                'incomplete entry never publishes a lifetime snapshot')
    return dict(result,bridge_returns=0,source_continuation_executed=False,
                source_initialization_certified=False,final_owner_retained=True)


def inspect(native, contract, layout, kernel, boot_contract, ordinary, read):
    require(contract['mode']==0 and type(contract['mode']) is int, 'normal private continuation profile')
    entry = inspect_entry(native,contract,layout,kernel,read,continuation=True)
    retained = inspect_retained(native,layout,boot_contract,ordinary,read)
    actual,regions,bounds=continuation_bindings(native,contract,layout,kernel)
    boot = native['phases'][0]['boot_registers']
    inventory = native['phases'][0]['processor_registers']
    root = contract['backing']['regions']['root']['start']
    slots = contract['backing']['regions']['slots']['start']
    support = contract['backing']['regions']['journal']['start']
    calls=native['continuation_calls']
    require(len(calls)==2 and [c['operation'] for c in calls]==[0,1], 'initial entry and later same-owner verification')
    first_return=calls[0]['backing_after']
    frozen=captured(first_return['snapshot'],read,WORDS*8,regions[SNAPSHOT]['start'])
    require(frozen!=bytes(len(frozen)), 'actual retained snapshot publication')
    expected_support=[3,ISSUER,1,1,1,root,16384,slots,16*STRIDE,STRIDE,16,2,0,
                      boot[16],boot[19],boot[17],boot[18],0x101000,12288,0x107000,4096]+[0]*11
    expected_startup=[5]+native['phases'][3]['startup_storage']['journal'][1:]
    captured_count=0

    def normalized_view(backing,startup):
        low=captured(startup['regions']['page'],read,4096,boot[16]+4096)
        parameters=captured(startup['regions']['parameters'],read,4096,boot[16])
        rawroot=captured(backing['regions']['root'],read,16384,root)
        normalized_root(rawroot,root)
        roots=list(struct.unpack('<2048Q',rawroot))
        roots=[v&~0x60 if v&1 else v for v in roots]
        storage=bytearray(captured(backing['regions']['slots'],read,16*STRIDE,slots))
        for i in range(2):
            storage[i*STRIDE:i*STRIDE+8192]=bytes(8192)
        return (low+parameters+packed(roots)+bytes(storage)+packed(backing['journal'])+
                packed(startup['journal'])+packed(backing['entry_journal'])+packed(boot)+packed(inventory))

    completed=[e for e in native['entry_events'] if e['kind']==5]
    require(len(completed)==1 and normalized_view(completed[0]['backing'],completed[0]['startup'])==frozen and
            captured(completed[0]['backing']['snapshot'],read,WORDS*8,regions[SNAPSHOT]['start'])==frozen,
            'lifetime snapshot binds independently checked actual completed entry, not only itself')

    def retained_domain(backing,startup,call_count,operation):
        nonlocal captured_count
        require(backing['journal_start']==support and backing['journal']==expected_support,
                'complete retained consumed support identity')
        require(backing['boot_registers']==boot and backing['processor_registers']==inventory,
                'unchanged historical boot facts and complete membership')
        state=backing['bridge_state'];u64s(state,16)
        require(state==[0,0,operation,call_count,1]+[0]*11, 'cleared live stack references and ordered bridge lifetime')
        journal=backing['entry_journal'];u64s(journal,128)
        require(journal==first_return['entry_journal'] and journal[0]==COMPLETE and journal[1]==0,
                'complete acknowledgment never regressed or poisoned')
        require(startup['journal']==expected_startup, 'same complete retained consumed startup owner')
        expected=normalized_view(backing,startup)
        require(len(expected)==WORDS*8 and expected==frozen,
                'complete normalized lifetime view; only present-root A/D and two used stacks vary')
        require(captured(backing['snapshot'],read,WORDS*8,regions[SNAPSHOT]['start'])==frozen,
                'snapshot owner unchanged throughout ordinary execution and retirement')
        cpus=backing['cpus']
        require(len(cpus)==2 and {c['ptid'][1] for c in cpus}=={1,2}, 'complete actual lifetime CPU membership')
        for cpu in cpus:
            efer=check_monitor(cpu)
            if cpu['thread']==native['entry_events'][0]['thread']:
                continue
            registers=cpu['registers'];park=actual['p.park']
            require(registers['cr0']==0x80010011 and registers['cr3']==root and registers['cr4']==32 and
                    registers['cs']==16 and registers['eflags']&0x700==0 and efer==0xd00,
                    'actual target retains qualified protected mode and its own root')
            require(slots+STRIDE<registers['rsp']<slots+STRIDE+8192 and
                    park['address']<=registers['rip']<park['address']+park['size'],
                    'actual target parked on its retained stack through ordinary execution')
        captured_count+=1

    for i,call in enumerate(calls):
        require(call['before']==call['after'], 'actual complete observed caller context restored')
        context=call['before'];registers=context['registers']
        require(set(registers)=={'rsp','rbx','rbp','r12','r13','r14','r15','cr0','cr3','cr4','cs','ss','ds'} and
                context['thread']==native['entry_events'][0]['thread'] and
                0x109078<=registers['rsp']<=0x17fff8 and registers['cs']==16 and registers['ss']==24,
                'actual BSP with separate retained original stack owner')
        require(set(context['descriptors'])=={'GDT','IDT','TR'}, 'complete observed descriptor context')
        before=call['backing_before'];u64s(before['bridge_state'],16)
        if i==0:
            require(before['bridge_state']==[0]*16 and before['entry_journal']==[1]+[0]*127 and
                    captured(before['snapshot'],read,WORDS*8,regions[SNAPSHOT]['start'])==bytes(WORDS*8),
                    'fresh initial constructor and snapshot')
            require([registers[n] for n in ['cr0','cr3','cr4']]==boot[1:4] and context['efer']==boot[4],
                    'original unmodified BSP controls before initialization')
            require(registers['ds']==24, 'initial boot data selector')
        else:
            require({n:registers[n] for n in ['cr0','cr3','cr4']}==native['phases'][4]['controls'] and
                    context['efer']==boot[4]|0x801 and registers['ds']==0,
                    'ordinary restored root and processor state, including null data selector after user execution')
            retained_domain(before,call['startup_before'],1,0)
        retained_domain(call['backing_after'],call['startup_after'],i+1,i)
    for event in native['retention_events']:
        retained_domain(event['participant_backing'],event['startup_storage'],1,0)
        for owner in event['ordinary_owners']:
            start=owner['base'];end=start+owner['record'][3]*4096
            require(all(end<=a or b<=start for a,b in bounds), 'all ordinary owners exclude every retained static owner')
    for phase in native['phases'][4:]:
        retained_domain(phase['participant_backing'],phase['startup_storage'],2,1)
    final=native['final_bootstrap']
    retained_domain(final['participant_backing'],final['startup_storage'],2,1)
    return dict(passed=True,actual_secondary_entry=entry['actual_secondary_entry'],participants=2,
        source_continuation_executed=True,bridge_returns=2,checked_retained_snapshots=captured_count,
        snapshot_bytes=WORDS*8,inactive_owner_replay=retained,final_owner_retained=True,
        reclamation=False,source_initialization_certified=False,production_qualified=False)
