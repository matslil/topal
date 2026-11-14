"""Bounded native static entry-support qualification, with no CPU startup."""
import hashlib,json,os,re,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'linux-kernel/tools/process-memory'))
from run_policy_failure import watched,hashes


def main():
    output=Path(sys.argv[1]).resolve()
    assert output.is_relative_to(ROOT/'linux-kernel/.cache/x86_64')
    group=next(line.split(':',2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
    resources=Path('/sys/fs/cgroup')/group.lstrip('/')
    assert 'topal-bounded-' in group and (resources/'memory.swap.max').read_text().strip()=='0'
    output.mkdir(parents=True,exist_ok=False);temporary=output/'temporary';temporary.mkdir()
    paths=set(watched())
    for base in ['src/topal-language/src','src/topal-semantics/src']:
        paths.update(str(p.relative_to(ROOT)) for p in (ROOT/base).rglob('*.rs'))
    paths.update(['docs/systems-profile.md','se/requirements.md','spec/systems-profile.md',
        'src/topal-compiler/se-requirements.md','linux-kernel/design/decision-register.md',
        'linux-kernel/design/boot-participant-backing.md','linux-kernel/tools/user-memory/boot_participant_source.rs'])
    before=hashes(sorted(paths));started=time.monotonic()
    environment={k:v for k,v in os.environ.items() if not k.startswith('TOPAL_TEST_') and k!='TOPAL_PINNED_STATIC_USER_IMAGE'}
    environment.update(RUST_MIN_STACK='16777216',RUST_TEST_THREADS='1',PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(temporary))
    record=dict(schema='topal.kernel.boot-participant-backing/1',passed=False,watched_inputs=before,commands={},
        scope='Actual independently owned static root/support retained across ordinary execution; no CPU startup or entry',
        processor_startup=False,participant_arrival=False,root_activation=False,protected_context=False,production_qualified=False)
    def save():
        record['resources']={n:(resources/n).read_text().strip() for n in ['memory.max','memory.peak','memory.swap.max','memory.events']}
        (output/'qualification.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    def run(label,argv):
        log=output/(label+'.log');begin=time.monotonic()
        record['commands'][label]=dict(argv=['rtk','proxy',*argv],state='running');save()
        with log.open('w') as stream:
            result=subprocess.run(['rtk','proxy',*argv],cwd=ROOT,env=environment,stdout=stream,stderr=subprocess.STDOUT,check=False)
        data=log.read_bytes();text=data.decode();counts=re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;',text)
        record['commands'][label].update(state='finished',exit_code=result.returncode,seconds=time.monotonic()-begin,
            test_counts=[list(map(int,r)) for r in counts],log=dict(path=str(log.relative_to(ROOT)),bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
        save();print(label,result.returncode,counts,flush=True)
        assert result.returncode==0,label
        return text
    def guest(text,marker):
        matches=re.findall(re.escape(marker)+r': ([^\n]+)',text);assert len(matches)==1,matches
        path=Path(matches[0].strip()).resolve();assert path.is_relative_to(ROOT/'linux-kernel')
        return path
    save()
    try:
        test=['cargo','test','-p','topal-compiler','--lib','--locked','-j1']
        run('participant-component',test+['participant_backing_','--','--test-threads=1'])
        run('startup-component',test+['startup_storage_','--','--test-threads=1'])
        native=guest(run('participant-guest',test+[
            'systems_boot_image::participant_backing::tests::participant_backing_is_owned_rebased_retained_and_verified_in_the_vm',
            '--','--ignored','--exact','--test-threads=1','--nocapture']),'final participant backing candidate')
        record['guest_build']=str(native.relative_to(ROOT))
        for label,reader in [('retained-readback','readback_retained_image_tables.py'),
                             ('startup-readback','readback_boot_startup_storage.py'),
                             ('participant-readback','readback_participant_backing.py')]:
            run(label,['python3','-B','linux-kernel/tools/user-memory/'+reader,str(native)])
        record['native']=json.loads((native/'image-tables-observations.json').read_text())
        assert record['native']['passed'] and record['native']['native_execution']
        for label,name in [('participant_readback','participant-backing-readback.json'),
                           ('startup_readback','boot-startup-storage-readback.json'),
                           ('retained_readback','retained-image-tables-readback.json'),
                           ('component','image-tables-component.json')]:
            record[label]=json.loads((native/name).read_text())
        record['artifacts']={name:dict(bytes=(native/name).stat().st_size,sha256=hashlib.sha256((native/name).read_bytes()).hexdigest())
            for name in ['kernel.elf','bzImage','image-tables.o','root.o','participant-backing-contract.json','image-tables-plan-binding.json','kernel-image-boot-binding.json']}
        old=guest(run('old-startup-guest',test+[
            'systems_boot_image::startup::tests::startup_storage_is_loaded_claimed_probed_restored_and_retained_in_the_vm',
            '--','--ignored','--exact','--test-threads=1','--nocapture']),'final startup storage candidate')
        run('old-startup-readback',['python3','-B','linux-kernel/tools/user-memory/readback_boot_startup_storage.py',str(old)])
        record['old_startup']=dict(path=str(old.relative_to(ROOT)),
            kernel_sha256=hashlib.sha256((old/'kernel.elf').read_bytes()).hexdigest(),
            boot_sha256=hashlib.sha256((old/'bzImage').read_bytes()).hexdigest(),
            native=json.loads((old/'image-tables-observations.json').read_text()))
        assert record['old_startup']['kernel_sha256']=='0678e5f55ee880714135a7efc51cd67aab05a26e1d647cd09c5d11424c71eadd'
        assert record['old_startup']['boot_sha256']=='65b6f7860ff61a4e0a1d8cc5eff0b8e300ea8965d8a0a7f1d2db4c9cf0ba2e38'
        assert record['old_startup']['native']['passed'] and record['old_startup']['native']['native_execution']
        run('predecessor-matrix',['python3','-B','linux-kernel/tools/user-memory/run_boot_participant_source.py',str(output/'predecessor')])
        prior=json.loads((output/'predecessor/qualification.json').read_text());assert prior['passed'] and prior['unchanged_inputs']
        record['predecessor']=dict(commands=prior['commands'],legacy_build=prior['legacy_build'],seconds=prior['seconds'])
        record['passed']=True
    except BaseException:
        record['failure']=traceback.format_exc();print(record['failure'],flush=True)
    finally:
        record['unchanged_inputs']=before==hashes(sorted(paths));record['passed'] &= record['unchanged_inputs']
        record['seconds']=time.monotonic()-started;save()
    return 0 if record['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
