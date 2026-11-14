"""Recompute actual backing evidence and altered-saved controls; never write the VM."""
import copy
import hashlib
import json
import struct
import sys
from pathlib import Path
from participant_backing import inspect,STRIDE


def main():
    root=Path(__file__).resolve().parents[3];build=Path(sys.argv[1]).resolve()
    assert build.is_relative_to(root/'linux-kernel/.cache/x86_64')
    native=json.loads((build/'image-tables-native/observations.json').read_text())
    outcome=json.loads((build/'image-tables-observations.json').read_text())
    contract=json.loads((build/'participant-backing-contract.json').read_text())
    layout=json.loads((build/'image-tables-plan-binding.json').read_text())['layout']
    kernel=(build/'kernel.elf').read_bytes();read=lambda p:(build/'image-tables-native'/p).read_bytes()
    assert native['passed'] and outcome['passed'] and outcome['native_execution']
    answer=inspect(native,contract,kernel,layout,read);assert answer==outcome['participant_backing']
    cases=['root-pointer','root-unused','stack','exception','mailbox-identity','mailbox-tail','unused-capacity',
           'generation','startup','lost-event','aliased-region','firmware-conflict','activated-root','lost-phase']
    rejected=[]
    for case in cases:
        changed=copy.deepcopy(native);selected=copy.deepcopy(contract);overrides={}
        row=changed['phases'][3]['participant_backing']
        if case in ['root-pointer','root-unused','stack','exception','mailbox-identity','mailbox-tail','unused-capacity']:
            role='root' if case.startswith('root-') else 'slots';fact=row['regions'][role]
            data=bytearray(read(fact['file']))
            at={'root-pointer':0,'root-unused':8,'stack':0,'exception':12288,'mailbox-identity':8192+24,
                'mailbox-tail':8192+128,'unused-capacity':15*STRIDE}[case]
            data[at]^=1;overrides[fact['file']]=bytes(data);fact['sha256']=hashlib.sha256(data).hexdigest()
        elif case=='generation':
            for p in changed['phases'][3:]:p['participant_backing']['journal'][2]+=1
            for e in changed['retention_events']:e['participant_backing']['journal'][2]+=1
            changed['final_bootstrap']['participant_backing']['journal'][2]+=1
        elif case=='startup':selected['processor_startup']=True
        elif case=='lost-event':changed['retention_events'][0].pop('participant_backing')
        elif case=='aliased-region':selected['regions']['root']['start']=selected['regions']['slots']['start']
        elif case=='firmware-conflict':
            target=selected['regions']['slots']['start']
            changed['phases'][0]['firmware_claims'].append([target,target+4096,2])
        elif case=='activated-root':changed['retention_events'][0]['controls']['cr3']=selected['regions']['root']['start']
        elif case=='lost-phase':changed['phases'][4].pop('participant_backing')
        try:inspect(changed,selected,kernel,layout,lambda p:overrides[p] if p in overrides else read(p))
        except ValueError:rejected.append(case)
        else:raise AssertionError('altered saved backing accepted: '+case)
    answer['rejected_offline_controls']=rejected
    (build/'participant-backing-readback.json').write_text(json.dumps(answer,indent=2)+'\n')
    print(json.dumps(answer))


if __name__=='__main__':main()
