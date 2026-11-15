"""Replay the healthy retained-domain VM pilot; grants no native authority."""
import json
from pathlib import Path
import sys
import argparse

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'linux-kernel/labs/qemu/x86_64'))
from boot_domain_inspect import finish as healthy
from boot_domain_fault_inspect import finish as fault


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build',type=Path)
    parser.add_argument('--work-name')
    args=parser.parse_args()
    build = args.build.resolve()
    assert build.is_relative_to((ROOT/'linux-kernel/.cache/x86_64').resolve())
    contract=json.loads((build/'boot-domain-contract.json').read_text())
    if contract.get('mode',0) == 0:
        result=healthy(build)
    else:
        work_name=args.work_name or 'boot-domain-fault-native'
        assert '/' not in work_name and work_name.startswith('boot-domain-fault-native')
        result=fault(build,work_name=work_name,require_halt=True)
        work=build/work_name
        user=contract['mode']==2
        if contract['mode']==3:
            from boot_domain_context_rejection import controls as inspect_controls
            inputs={}
        else:
            from boot_domain_controls import inspect_controls
            inputs=dict(source=json.loads((build/'source-component.json').read_text()) if user else None,
                owners=json.loads((build/'root-backing-owners.json').read_text()) if user else None,
                user_image=(build/'static-elf-abi-fixture.elf').read_bytes() if user else None)
        controls=inspect_controls(json.loads((work/'observations.json').read_text()),contract,
            (build/'kernel.elf').read_bytes(),lambda name:(work/name).read_bytes(),
            json.loads((work/'post-detach-halt.json').read_text()),
            **inputs)
        result['counterexamples']=controls
    if contract.get('source_lowering'):
        from boot_participant_source_lowering import check_inputs,altered_record_controls
        result['source_inputs']=check_inputs(contract,(build/'root.t').read_bytes(),(build/'root.o').read_bytes())
        work=build/(args.work_name or ('boot-domain-native' if contract['mode']==0 else 'boot-domain-fault-native'))
        result['source_controls']=altered_record_controls(json.loads((work/'observations.json').read_text()),
            contract,(build/'kernel.elf').read_bytes())
    (build/'boot-domain-readback.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
