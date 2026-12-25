"""Freeze source/native participant initialization and the full preceding cohort."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'linux-kernel/tools/process-memory'))
from run_policy_failure import watched,hashes


def main():
    output=Path(sys.argv[1]).resolve()
    assert output.is_relative_to(ROOT/'linux-kernel/.cache/x86_64')
    group=next(row.split(':',2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines() if row.startswith('0::'))
    resources=Path('/sys/fs/cgroup')/group.lstrip('/')
    assert 'topal-bounded-' in group and (resources/'memory.swap.max').read_text().strip()=='0'
    output.mkdir(parents=True,exist_ok=False)
    temporary=output/'temporary';temporary.mkdir()
    paths=set(watched())
    for base in ['src/topal-language/src','src/topal-semantics/src']:
        paths.update(str(p.relative_to(ROOT)) for p in (ROOT/base).rglob('*.rs'))
    paths.update(str(p.relative_to(ROOT)) for p in (ROOT/'linux-kernel/design').rglob('*.md'))
    paths.update(['docs/systems-profile.md','se/requirements.md','se/traceability.md','spec/systems-profile.md',
        'src/topal-compiler/se-requirements.md','linux-kernel/tools/user-memory/boot_participant_source.rs'])
    before=hashes(sorted(paths));started=time.monotonic()
    environment={k:v for k,v in os.environ.items() if not k.startswith('TOPAL_TEST_') and k!='TOPAL_PINNED_STATIC_USER_IMAGE'}
    environment.update(RUST_MIN_STACK='16777216',RUST_TEST_THREADS='1',PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(temporary))
    record=dict(schema='topal.kernel.boot-participant-source-lowering/1',passed=False,
        rule='TOPAL-SYSTEMS-BOOT-PARTICIPANT-SOURCE-LOWERING-001',
        scope='Actual checked-source entry and immediate retained validation in the explicit qualification fixture',
        watched_inputs=before,commands={},cases={},public_initialization_certified=False,production_qualified=False)
    def save():
        record['resources']={name:(resources/name).read_text().strip() for name in ['memory.max','memory.peak','memory.swap.max','memory.events']}
        (output/'qualification.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    def run(label,argv):
        log=output/(label+'.log');begin=time.monotonic()
        record['commands'][label]=dict(argv=['rtk','proxy',*argv],state='running');save()
        with log.open('w') as stream:
            result=subprocess.run(['rtk','proxy',*argv],cwd=ROOT,env=environment,stdout=stream,stderr=subprocess.STDOUT,check=False)
        data=log.read_bytes();text=data.decode()
        counts=re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;',text)
        record['commands'][label].update(state='finished',exit_code=result.returncode,seconds=time.monotonic()-begin,
            test_counts=[list(map(int,row)) for row in counts],
            log=dict(path=str(log.relative_to(ROOT)),bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
        save();print(label,result.returncode,counts,flush=True)
        assert result.returncode==0,label
        return text
    save()
    try:
        test=['cargo','test','-p','topal-compiler','--lib','--locked','-j1']
        run('source-emission',test+['boot_participant_source_lowering_','--','--test-threads=1'])
        run('terminal-progress-model',['python3','-B','-m','unittest','discover',
            '-s','linux-kernel/tools/user-memory','-p','test_boot_domain_terminal_progress.py'])
        cases=[('healthy','healthy'),('kernel-fault','kernel_fault'),
            ('userspace-fault','user_fault'),('unqualified-root','rejected_context')]
        for mode,(label,suffix) in enumerate(cases):
            text=run(label+'-guest',test+['systems_boot_image::domain_failure::source_lowering::boot_participant_source_native_'+suffix,
                '--','--ignored','--exact','--test-threads=1','--nocapture'])
            builds=re.findall(r'final retained domain candidate: ([^\n]+)',text)
            assert len(builds)==1,builds
            build=Path(builds[0].strip()).resolve()
            assert build.is_relative_to(ROOT/'linux-kernel/.cache/x86_64')
            run(label+'-readback',['python3','-B','linux-kernel/tools/user-memory/readback_boot_domain.py',str(build)])
            replay=json.loads((build/'boot-domain-readback.json').read_text())
            contract=json.loads((build/'boot-domain-contract.json').read_text())
            assert replay['passed'] and contract['mode']==mode
            assert contract['source_lowering']['console_starts_entry'] is False
            assert replay['source_controls']['rejected']==(9 if mode in [0,2] else 5)
            assert replay['source_inputs']['source_and_root_hashes_bound'] is True
            if mode:
                assert replay['hardware_halt_verified'] and replay['actual_terminal_participants']==(1 if mode==3 else 2)
                assert replay['counterexamples']['rejected']==(13 if mode==3 else 51 if mode==2 else 46)
            constructor='boot-domain-user-constructor' if mode==2 else 'boot-domain-constructor'
            names=['root.t','root.o','kernel.elf','bzImage','initramfs.cpio','static-elf-abi-fixture.elf',
                'root-backing-owners.json','boot-domain-contract.json','image-tables-plan-binding.json',
                constructor+'.o','boot-domain-runtime.o','boot-domain-fault-entry.o','participant-continuation-bridge.o']
            record['cases'][label]=dict(build=str(build.relative_to(ROOT)),native=replay,
                artifacts={name:dict(bytes=(build/name).stat().st_size,sha256=hashlib.sha256((build/name).read_bytes()).hexdigest()) for name in names})
            save()
        run('compiler-library',test+['--','--test-threads=1'])
        run('predecessor-cohort',['python3','-B','linux-kernel/tools/user-memory/run_boot_domain_failure.py',str(output/'predecessor')])
        predecessor=json.loads((output/'predecessor/qualification.json').read_text())
        assert predecessor['passed'] and predecessor['unchanged_inputs']
        expected=dict(healthy='82262d0357f0c61502747a15319204036a27cb128a9ce25251177f6c86301e66',
            **{'kernel-fault':'3de4d4705a3c82a51b740d6c4e428daea82d6065520ec1dc8ebc10be13c70ce3',
               'userspace-fault':'fdd5c99531da5c1a46f0ac6a690b2c8c410ccd63d3b443599a29e356d993d693',
               'unqualified-root':'d0f89a5a7455cf4477688bed7b5236b5bcc6cf4807cf906302eca8030d754306'})
        for label,identity in expected.items():
            assert predecessor['cases'][label]['artifacts']['kernel.elf']['sha256']==identity
        record['predecessor']=predecessor
        record['passed']=True
    except BaseException:
        record['failure']=traceback.format_exc();print(record['failure'],flush=True)
    finally:
        record['unchanged_inputs']=before==hashes(sorted(paths))
        record['passed'] &= record['unchanged_inputs']
        record['seconds']=time.monotonic()-started;save()
    return 0 if record['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
