"""Bounded terminal CPU entry, timeout and late-ack qualification with regressions."""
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
        'linux-kernel/design/boot-participant-entry-experiment.md','linux-kernel/design/boot-participant-backing.md',
        'linux-kernel/tools/user-memory/boot_participant_source.rs'])
    before=hashes(sorted(paths));started=time.monotonic()
    environment={k:v for k,v in os.environ.items() if not k.startswith('TOPAL_TEST_') and k!='TOPAL_PINNED_STATIC_USER_IMAGE'}
    environment.update(RUST_MIN_STACK='16777216',RUST_TEST_THREADS='1',PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(temporary))
    record=dict(schema='topal.kernel.boot-participant-entry-experiment/1',passed=False,
        scope='Terminal native entry, retained timeout and rejected late acknowledgment; public source initialization refused',
        watched_inputs=before,commands={},cases={},source_continuation_executed=False,production_qualified=False)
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
        run('entry-component',test+['participant_entry_','--','--test-threads=1'])
        cases=[('normal','participant_entry_runs_on_the_actual_secondary_cpu_and_retains_the_domain'),
               ('withheld','participant_entry_withheld_acknowledgment_times_out_and_retains_the_domain'),
               ('late','participant_entry_late_acknowledgment_cannot_revive_the_poisoned_domain')]
        for mode,(label,name) in enumerate(cases):
            text=run(label+'-guest',test+['systems_boot_image::participant_entry::tests::'+name,
                '--','--ignored','--exact','--test-threads=1','--nocapture'])
            matches=re.findall(r'final participant entry candidate: ([^\n]+)',text)
            assert len(matches)==1,matches
            build=Path(matches[0].strip()).resolve()
            assert build.is_relative_to(ROOT/'linux-kernel/.cache/x86_64')
            run(label+'-readback',['python3','-B','linux-kernel/tools/user-memory/readback_participant_entry.py',str(build)])
            native=json.loads((build/'participant-entry-observations.json').read_text())
            contract=json.loads((build/'participant-entry-contract.json').read_text())
            assert native['passed'] and native['actual_secondary_entry'] and contract['mode']==mode
            assert native['expected_failure']==(mode!=0) and native['late_acknowledgment_rejected']==(mode==2)
            record['cases'][label]=dict(build=str(build.relative_to(ROOT)),native=native,
                readback=json.loads((build/'participant-entry-readback.json').read_text()),
                component=json.loads((build/'participant-entry-component.json').read_text()),
                artifacts={name:dict(bytes=(build/name).stat().st_size,sha256=hashlib.sha256((build/name).read_bytes()).hexdigest())
                    for name in ['kernel.elf','bzImage','root.o','image-tables.o','participant-entry.o','participant-entry-contract.json','image-tables-plan-binding.json']})
            save()
        run('predecessor-cohort',['python3','-B','linux-kernel/tools/user-memory/run_participant_backing.py',str(output/'predecessor')])
        predecessor=json.loads((output/'predecessor/qualification.json').read_text())
        assert predecessor['passed'] and predecessor['unchanged_inputs']
        assert predecessor['artifacts']['kernel.elf']['sha256']=='2b3522a9ba8f185e5925bd672ac1c54a6888eb7cc09d05ed75846aeffc4e160d'
        assert predecessor['artifacts']['bzImage']['sha256']=='f504af1ce77c79e6333d42e5bdb3f01fa5173168eef2b7d93af2ca9d182a21d4'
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
