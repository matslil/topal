"""Replay complete saved entry evidence and altered records; never modify a VM."""
import copy
import hashlib
import json
from pathlib import Path
import sys

from participant_entry import inspect, DISPATCH, TEMPLATE
from participant_backing import STRIDE


def main():
    root=Path(__file__).resolve().parents[3]
    build=Path(sys.argv[1]).resolve()
    assert build.is_relative_to(root/'linux-kernel/.cache/x86_64')
    native=json.loads((build/'participant-entry-native/observations.json').read_text())
    outcome=json.loads((build/'participant-entry-observations.json').read_text())
    contract=json.loads((build/'participant-entry-contract.json').read_text())
    layout=json.loads((build/'image-tables-plan-binding.json').read_text())['layout']
    kernel=(build/'kernel.elf').read_bytes()
    read=lambda path:(build/'participant-entry-native'/path).read_bytes()
    answer=inspect(native,contract,layout,kernel,read)
    assert outcome['passed'] and all(outcome[k]==v for k,v in answer.items())
    cases=['code','lookup','bootstrap-gdt','real-idt','root-unused','fixed-mtrr','variable-mtrr','pat',
           'descriptor','generation','ordinary-bank','ordinary-owner','support-owner','startup-owner',
           'same-cpu','same-ptid','current-root','interrupt-flags','ack-authority','poison-authority',
           'completion-phase','dispatch-completion','deadline','missing-target','missing-member',
           'source-execution','nonterminal-contract','code-role','unsupported-membership','unknown-mode']
    rejected=[]
    for case in cases:
        changed=copy.deepcopy(native)
        selected=copy.deepcopy(contract)
        overrides={}
        row=changed['entry_events'][-1]
        target=next(r for r in changed['entry_events'] if r['kind']==3)
        if case in ['code','lookup','bootstrap-gdt','real-idt','root-unused','fixed-mtrr','variable-mtrr','pat','descriptor','generation','ordinary-bank']:
            if case in ['code','lookup','bootstrap-gdt','real-idt']:
                fact=row['startup']['regions']['page']
                at={'code':0,'lookup':256,'bootstrap-gdt':384,'real-idt':1024}[case]
            elif case=='root-unused':
                fact=row['backing']['regions']['root'];at=8
            elif case=='ordinary-bank':
                fact=row['ordinary_banks'][0];at=0
            else:
                fact=row['backing']['regions']['slots']
                at=STRIDE+{'fixed-mtrr':8192+48*8,'variable-mtrr':8192+64*8,
                    'pat':8192+34*8,'descriptor':12288+8192,'generation':8192+8}[case]
            data=bytearray(read(fact['file']));data[at]^=1
            overrides[fact['file']]=bytes(data)
            fact['sha256']=hashlib.sha256(data).hexdigest()
        elif case=='ordinary-owner':row['ordinary_banks'][0]['token'][0]=0
        elif case=='support-owner':row['backing']['journal'][0]=1
        elif case=='startup-owner':row['startup']['journal'][0]=3
        elif case=='same-cpu':target['thread']=changed['entry_events'][0]['thread']
        elif case=='same-ptid':target['ptid']=changed['entry_events'][0]['ptid']
        elif case=='current-root':target['registers']['cr3']=0x101000
        elif case=='interrupt-flags':target['registers']['eflags']|=0x200
        elif case=='ack-authority':row['entry_journal'][0]^=1<<17
        elif case=='poison-authority':row['entry_journal'][0]^=256
        elif case=='completion-phase':row['entry_journal'][0]^=6
        elif case=='dispatch-completion':row['entry_journal'][0]&=~DISPATCH
        elif case=='deadline':row['entry_journal'][8]=0
        elif case=='missing-target':changed['entry_events'].remove(target)
        elif case=='missing-member':changed['phases'][0]['processor_registers'][13]-=1
        elif case=='source-execution':changed['source_continuation_executed']=True
        elif case=='nonterminal-contract':selected['terminal']=False
        elif case=='code-role':selected['regions'][TEMPLATE]['role']='mutable'
        elif case=='unsupported-membership':selected['required_members']=1
        elif case=='unknown-mode':selected['mode']=3
        try:
            inspect(changed,selected,layout,kernel,lambda path:overrides.get(path,read(path)))
        except ValueError:
            rejected.append(case)
        else:
            raise AssertionError('altered saved entry evidence accepted: '+case)
    answer['rejected_offline_controls']=rejected
    (build/'participant-entry-readback.json').write_text(json.dumps(answer,indent=2)+'\n')
    print(json.dumps(answer))


if __name__=='__main__':
    main()
