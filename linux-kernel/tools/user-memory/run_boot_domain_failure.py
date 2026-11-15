"""Freeze and qualify retained-domain execution, failure and old native profiles."""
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
    group=next(line.split(':',2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
    resources=Path('/sys/fs/cgroup')/group.lstrip('/')
    assert 'topal-bounded-' in group and (resources/'memory.swap.max').read_text().strip()=='0'
    output.mkdir(parents=True,exist_ok=False)
    temporary=output/'temporary';temporary.mkdir()
    paths=set(watched())
    for base in ['src/topal-language/src','src/topal-semantics/src']:
        paths.update(str(p.relative_to(ROOT)) for p in (ROOT/base).rglob('*.rs'))
    paths.update(['docs/systems-profile.md','se/requirements.md','se/traceability.md','spec/systems-profile.md',
        'src/topal-compiler/se-requirements.md','linux-kernel/design/decision-register.md',
        'linux-kernel/design/boot-domain-failure.md','linux-kernel/design/boot-participant-continuation.md',
        'linux-kernel/design/boot-domain-context.md',
        'linux-kernel/design/boot-participant-entry-experiment.md','linux-kernel/design/boot-participant-backing.md',
        'linux-kernel/tools/user-memory/boot_participant_source.rs'])
    before=hashes(sorted(paths));started=time.monotonic()
    environment={k:v for k,v in os.environ.items() if not k.startswith('TOPAL_TEST_') and k!='TOPAL_PINNED_STATIC_USER_IMAGE'}
    environment.update(RUST_MIN_STACK='16777216',RUST_TEST_THREADS='1',PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(temporary))
    record=dict(schema='topal.kernel.boot-domain-failure/2',passed=False,
        context_rule='TOPAL-SYSTEMS-BOOT-DOMAIN-CONTEXT-001',
        scope='Private native terminal current-context admission, kernel/USER interruption and unqualified-root rejection; public initialization refused',
        watched_inputs=before,commands={},cases={},source_initialization_certified=False,production_qualified=False)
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
        run('domain-component',test+['boot_domain_failure_','--','--test-threads=1'])
        run('domain-model',['python3','-B','-m','unittest','discover','-s','linux-kernel/tools/user-memory','-p','test_boot_domain_failure.py'])
        cases=[('healthy','boot_domain_failure_healthy_domain_retains_routes_through_ordinary_execution'),
            ('kernel-fault','boot_domain_failure_real_kernel_fault_enters_both_terminal_routes'),
            ('userspace-fault','boot_domain_failure_real_kernel_fault_interrupts_ordinary_userspace'),
            ('unqualified-root','boot_domain_failure_unqualified_current_root_cannot_acknowledge_terminal_entry')]
        for mode,(label,name) in enumerate(cases):
            text=run(label+'-guest',test+['systems_boot_image::domain_failure::native_tests::'+name,
                '--','--ignored','--exact','--test-threads=1','--nocapture'])
            matches=re.findall(r'final retained domain candidate: ([^\n]+)',text)
            assert len(matches)==1,matches
            build=Path(matches[0].strip()).resolve()
            assert build.is_relative_to(ROOT/'linux-kernel/.cache/x86_64')
            run(label+'-readback',['python3','-B','linux-kernel/tools/user-memory/readback_boot_domain.py',str(build)])
            native=json.loads((build/('boot-domain-observations.json' if mode==0 else 'boot-domain-fault-observations.json')).read_text())
            replay=json.loads((build/'boot-domain-readback.json').read_text())
            contract=json.loads((build/'boot-domain-contract.json').read_text())
            assert native['passed'] and replay['passed'] and contract['mode']==mode
            if mode:
                assert native['actual_terminal_participants']==(1 if mode==3 else 2) and native['hardware_halt_verified']
                assert native['userspace_interruption_verified']==(mode==2)
                assert native['native_current_context_checked'] and len(native['current_contexts'])==(1 if mode==3 else 2)
                assert replay['counterexamples']['rejected']==(13 if mode==3 else 51 if mode==2 else 46)
                if mode==3:
                    assert native['native_context_rejection_verified'] and native['pending_participants']==1
            constructor='boot-domain-user-constructor' if mode==2 else 'boot-domain-constructor'
            files=['kernel.elf','bzImage','root.o','image-tables-domain.o',constructor+'.o','boot-domain-runtime.o',
                'boot-domain-fault-entry.o','participant-continuation-bridge.o','boot-domain-contract.json','image-tables-plan-binding.json']
            record['cases'][label]=dict(build=str(build.relative_to(ROOT)),native=native,readback=replay,
                constructor=json.loads((build/(constructor+'-component.json')).read_text()),
                runtime=json.loads((build/'boot-domain-runtime-component.json').read_text()),
                artifacts={name:dict(bytes=(build/name).stat().st_size,sha256=hashlib.sha256((build/name).read_bytes()).hexdigest()) for name in files})
            save()
        run('predecessor-cohort',['python3','-B','linux-kernel/tools/user-memory/run_participant_continuation.py',str(output/'predecessor')])
        predecessor=json.loads((output/'predecessor/qualification.json').read_text())
        assert predecessor['passed'] and predecessor['unchanged_inputs']
        old=dict(normal='f3dbeb76a5f509f6d8430d969a15433c6910ddf2e1410b9972a36e8ba8d7a294',
            withheld='c33444b9732b5013a50557aff7e7c065ea5780ec5b1ccd0b10e52868405160f6',
            late='76243119b0bb44197369839e923fdc824a479682235657e7d21e9b520ee94a53')
        for label,expected in old.items():
            assert predecessor['cases'][label]['artifacts']['kernel.elf']['sha256']==expected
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
