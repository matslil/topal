"""Bounded private entry/continuation and failure qualification with regressions."""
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
    paths.update(['docs/systems-profile.md','se/requirements.md','spec/systems-profile.md',
        'src/topal-compiler/se-requirements.md','linux-kernel/design/decision-register.md',
        'linux-kernel/design/boot-participant-continuation.md','linux-kernel/design/boot-participant-entry-experiment.md',
        'linux-kernel/design/boot-participant-backing.md','linux-kernel/tools/user-memory/boot_participant_source.rs'])
    before=hashes(sorted(paths));started=time.monotonic()
    environment={k:v for k,v in os.environ.items() if not k.startswith('TOPAL_TEST_') and k!='TOPAL_PINNED_STATIC_USER_IMAGE'}
    environment.update(RUST_MIN_STACK='16777216',RUST_TEST_THREADS='1',PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(temporary))
    record=dict(schema='topal.kernel.boot-participant-continuation/1',passed=False,
        scope='Private native CPU entry through ordinary application execution and retained failure; public initialization refused',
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
        run('continuation-component',test+['participant_continuation_','--','--test-threads=1'])
        cases=[('normal','source_root_retains_real_participants_through_ordinary_application_continuation'),
               ('withheld','source_root_participant_continuation_withheld_acknowledgment_never_returns'),
               ('late','source_root_participant_continuation_late_acknowledgment_never_returns')]
        for mode,(label,name) in enumerate(cases):
            text=run(label+'-guest',test+['systems_boot_image::participant_continuation::tests::'+name,
                '--','--ignored','--exact','--test-threads=1','--nocapture'])
            matches=re.findall(r'final participant continuation candidate: ([^\n]+)',text)
            assert len(matches)==1,matches
            build=Path(matches[0].strip()).resolve()
            assert build.is_relative_to(ROOT/'linux-kernel/.cache/x86_64')
            run(label+'-readback',['python3','-B','linux-kernel/tools/user-memory/readback_participant_continuation.py',str(build)])
            native=json.loads((build/'participant-continuation-observations.json').read_text())
            contract=json.loads((build/'participant-continuation-contract.json').read_text())
            assert native['passed'] and native['actual_secondary_entry'] and contract['mode']==mode
            assert native['source_continuation_executed']==(mode==0) and native['source_initialization_certified'] is False
            record['cases'][label]=dict(build=str(build.relative_to(ROOT)),native=native,
                readback=json.loads((build/'participant-continuation-readback.json').read_text()),
                component=json.loads((build/'participant-continuation-component.json').read_text()),
                artifacts={name:dict(bytes=(build/name).stat().st_size,sha256=hashlib.sha256((build/name).read_bytes()).hexdigest())
                    for name in ['kernel.elf','bzImage','root.o','image-tables-continuation.o','participant-continuation.o',
                                 'participant-continuation-bridge.o','participant-continuation-contract.json','image-tables-plan-binding.json']})
            save()
        run('predecessor-cohort',['python3','-B','linux-kernel/tools/user-memory/run_participant_entry.py',str(output/'predecessor')])
        predecessor=json.loads((output/'predecessor/qualification.json').read_text())
        assert predecessor['passed'] and predecessor['unchanged_inputs']
        old_kernels=dict(normal='b589f89f638d5de118146c9baacb1e8cce01a5058f8f871b2b4b53716d702d99',
            withheld='a98b37f0d6a3c45328d444c96c490e43ab5bdb28997824cc5d0dec910c0bc6dd',
            late='5f349d2f1d37944d17f412d322d7857a6cc623cc349971321967e1a145e4fa79')
        for label,expected in old_kernels.items():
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
