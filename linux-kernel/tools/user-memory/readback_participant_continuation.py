"""Replay saved continuation evidence and reject altered records, without a VM."""
import copy
import hashlib
import json
from pathlib import Path
import sys

from participant_continuation import inspect, inspect_failure, WORDS
from participant_backing import STRIDE


def altered_record_controls(native,contract,layout,kernel,boot,ordinary,read):
    mode=contract['mode']
    def replay(n,c,reader):
        return (inspect(n,c,layout,kernel,boot,ordinary,reader) if mode==0 else
                inspect_failure(n,c,layout,kernel,reader))
    cases=['public-initialization','mode','missing-target','monitor-cpu','monitor-register','entry-poison',
           'caller-stack','missing-call','support-owner','code-role']
    if mode==0:
        cases+=['returned-register','returned-root','uncleared-borrow','live-stack-reference','call-count',
                'snapshot-phase','snapshot-padding','snapshot-word','snapshot-tail','startup-code',
                'boot-parameters','unused-root','mailbox','descriptor','unused-slot','ordinary-alias',
                'target-root','target-mode','target-stack','target-code','target-monitor','late-poison',
                'late-support','late-startup','late-boot-facts','late-inventory','early-retirement']
    else:
        cases+=['failure-returned','failure-ordinary','released-loan','failure-snapshot','late-authority']
    rejected=[]
    for case in cases:
        changed=copy.deepcopy(native);selected=copy.deepcopy(contract);overrides={}
        row=changed['entry_events'][-1]
        if case=='public-initialization':selected['public_source_initialization']=True
        elif case=='mode':selected['mode']=3
        elif case=='missing-target':changed['entry_events']=[r for r in changed['entry_events'] if r['kind']!=3]
        elif case=='monitor-cpu':row['cpus'][1]['monitor']=row['cpus'][0]['monitor']
        elif case=='monitor-register':row['cpus'][1]['registers']['cr3']^=4096
        elif case=='entry-poison':row['entry_journal'][0]^=256
        elif case=='caller-stack':changed['continuation_calls'][0]['before']['registers']['rsp']=0
        elif case=='missing-call':changed['continuation_calls'].pop()
        elif case=='support-owner':row['backing']['journal'][1]^=1
        elif case=='code-role':selected['continuation_regions']['topal_x86_participant_continuation_call_v1']['role']='mutable'
        elif case=='failure-returned':changed['continuation_calls'][0]['after']=copy.deepcopy(changed['continuation_calls'][0]['before'])
        elif case=='failure-ordinary':changed['retention_events']=[dict(syscall=59)]
        elif case=='released-loan':row['backing']['bridge_state'][1]=0
        elif case=='failure-snapshot':
            fact=row['backing']['snapshot'];data=bytearray(read(fact['file']));data[0]=1
            overrides[fact['file']]=bytes(data);fact['sha256']=hashlib.sha256(data).hexdigest()
        elif case=='late-authority':row['entry_journal'][0]|=1<<17
        else:
            call=changed['continuation_calls'][0]
            event=changed['retention_events'][0]
            backing=event['participant_backing']
            target=next(c for c in backing['cpus'] if c['thread']!=changed['entry_events'][0]['thread'])
            if case=='returned-register':call['after']['registers']['r12']^=1
            elif case=='returned-root':call['after']['registers']['cr3']^=4096
            elif case=='uncleared-borrow':call['backing_after']['bridge_state'][1]=1
            elif case=='live-stack-reference':call['backing_after']['bridge_state'][0]=0x17ffc8
            elif case=='call-count':backing['bridge_state'][3]+=1
            elif case=='snapshot-phase':backing['bridge_state'][4]=0
            elif case=='snapshot-padding':backing['bridge_state'][15]=1
            elif case=='ordinary-alias':event['ordinary_owners'][0]['base']=contract['continuation_regions']['topal_x86_participant_continuation_snapshot_v1']['start']
            elif case=='target-root':target['registers']['cr3']=0x101000
            elif case=='target-mode':target['registers']['cr0']&=~(1<<16)
            elif case=='target-stack':target['registers']['rsp']=0x17fff8
            elif case=='target-code':target['registers']['rip']=0
            elif case=='target-monitor':target['monitor']=backing['cpus'][0]['monitor']
            elif case=='late-poison':backing['entry_journal'][0]|=256
            elif case=='late-support':backing['journal'][0]=2
            elif case=='late-startup':event['startup_storage']['journal'][0]=4
            elif case=='late-boot-facts':backing['boot_registers'][4]^=1
            elif case=='late-inventory':backing['processor_registers'][13]=1
            elif case=='early-retirement':changed['phases'][3]['banks'][0]['token'][0]=0
            else:
                if case.startswith('snapshot-'):
                    fact=backing['snapshot'];at=0 if case=='snapshot-word' else WORDS*8-1
                elif case in ['startup-code','boot-parameters']:
                    fact=event['startup_storage']['regions']['page' if case=='startup-code' else 'parameters'];at=0
                elif case=='unused-root':fact=backing['regions']['root'];at=8
                else:
                    fact=backing['regions']['slots']
                    at={'mailbox':STRIDE+8192+8,'descriptor':STRIDE+12288,'unused-slot':2*STRIDE}[case]
                data=bytearray(read(fact['file']));data[at]^=1
                overrides[fact['file']]=bytes(data);fact['sha256']=hashlib.sha256(data).hexdigest()
        try:
            replay(changed,selected,lambda name:overrides.get(name,read(name)))
        except (ValueError,AssertionError):
            rejected.append(case)
        else:
            raise AssertionError('altered saved continuation evidence accepted: '+case)
    return rejected


def main():
    root=Path(__file__).resolve().parents[3]
    build=Path(sys.argv[1]).resolve()
    assert build.is_relative_to(root/'linux-kernel/.cache/x86_64')
    load=lambda name:json.loads((build/name).read_text())
    native=load('participant-continuation-native/observations.json')
    outcome=load('participant-continuation-observations.json')
    contract=load('participant-continuation-contract.json')
    layout=load('image-tables-plan-binding.json')['layout']
    kernel=(build/'kernel.elf').read_bytes()
    read=lambda name:(build/'participant-continuation-native'/name).read_bytes()
    boot=load('kernel-image-boot-binding.json')
    ordinary=load('root-backing-owners.json')
    mode=contract['mode']
    def replay(n,c,reader):
        return (inspect(n,c,layout,kernel,boot,ordinary,reader) if mode==0 else
                inspect_failure(n,c,layout,kernel,reader))
    answer=replay(native,contract,read)
    assert outcome['passed'] and outcome['source_initialization_certified'] is False
    assert outcome['independent_replay']==answer
    rejected=altered_record_controls(native,contract,layout,kernel,boot,ordinary,read)
    answer['rejected_offline_controls']=rejected
    (build/'participant-continuation-readback.json').write_text(json.dumps(answer,indent=2)+'\n')
    print(json.dumps(answer))


if __name__=='__main__':
    main()
