"""Build-bound, read-only native returned-record adoption qualification.

Use the bounded wrapper. Preflight constructs no image and launches no VM.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT/'linux-kernel/.cache/x86_64'
sys.path[:0] = [str(ROOT/'linux-kernel/tools/user-memory'),
               str(ROOT/'linux-kernel/labs/qemu/x86_64'),
               str(ROOT/'linux-kernel/tools/process-memory')]
from run_policy_failure import watched, hashes
from boot_domain_returned_content import (inspect_storage, inspect_native, controls,
    read_artifacts, owned_functions, check_inputs, bind_boot_resource, decode_return_boundary, ROLE)
from boot_domain_returned_content_observer import compose
import frame_root_inspect as harness
import topal_gate


def load(path):return json.loads(path.read_text())
def sha(data):return hashlib.sha256(data).hexdigest()
def binding(path):
    data=path.read_bytes()
    return dict(path=str(path.relative_to(ROOT)),bytes=len(data),sha256=sha(data))
def checked(fact):
    path=(ROOT/fact['path']).resolve()
    assert path.is_relative_to(ROOT) and binding(path)==fact
    return path
def sources():
    paths=set(watched())|{'docs/systems-profile.md','spec/systems-profile.md','se/traceability.md',
        'src/topal-compiler/se-requirements.md','linux-kernel/design/returned-phase-adoption.md',
        'linux-kernel/design/returned-provider-phase.md','linux-kernel/design/decision-register.md',
        'linux-kernel/design/returned-phase-content.md'}
    return hashes(sorted(paths))


def inputs(construction):
    construction=construction.resolve()
    assert construction.is_relative_to(CACHE.resolve())
    built=load(construction)
    assert built['passed'] is built['unchanged_inputs'] is True and built['state']=='finished'
    assert built['exit_code']==0 and built['new_vm_runs']==0
    assert built['source_hashes_before']==built['source_hashes_after']
    current=sources()
    assert all(current.get(p)==value for p,value in built['source_hashes_after'].items())
    checked(built['log'])
    build=(ROOT/built['selected']).resolve()
    baseline=(ROOT/built['predecessor']).resolve()
    assert build.is_relative_to(CACHE.resolve()) and baseline.is_relative_to(CACHE.resolve())
    raw,metadata=read_artifacts(build)
    static=inspect_storage(raw,metadata)
    contract,plan=metadata['contract'],metadata['plan']
    own=load(build/'image-backing-bindings.json')
    owners=load(build/'root-backing-owners.json')
    assert own==plan['bindings'] and own['root_object_sha256']==sha((build/'root.o').read_bytes())
    source=check_inputs(contract,(build/'root.t').read_bytes(),(build/'root.o').read_bytes())
    info=load(build/(ROLE+'-component.json'))
    component=(build/(ROLE+'.o')).read_bytes()
    assert info['object_sha256']==sha(component) and info['acyclic'] is True
    assert info['conservative_stack_bytes']<=8192
    assert info['returned_record_adoption']==contract['returned_adoption']
    assert info['returned_content']==contract['returned_content']
    assert [caller for caller,children in info['calls'].items() if 'p.r.phase.initialize' in children]==['topal_x86_boot_participant_experiment_v1']
    assert [caller for caller,children in info['calls'].items() if 'p.r.adopt' in children]==['topal_x86_boot_participant_experiment_v1']
    assert info['calls']['p.r.check']==['p.park','p.r.observe']
    original=(build/(ROLE+'.ll')).read_text()
    assert original.count('  call void @p.r.adopt()\n')==1
    assert '  %low = call i64 @p.inputs()\n  call void @p.domain.prepare()\n  call void @p.r.adopt()\n' in original
    sites=owned_functions(raw['kernel'],ROLE,['p.r.observe','p.r.adopt','p.r.word','p.r.view','p.r.ram','p.park','p.r.phase.initialize','p.r.phase.observe'])
    reference_path=ROOT/'linux-kernel/tools/user-memory/results/stage-4-returned-record-rejection.json'
    reference=load(reference_path)
    for name in ['kernel.elf','bzImage']:
        expected=reference['cases']['Repeated']['baseline_artifacts'][name]
        assert sha((baseline/name).read_bytes())==expected['sha256']
        assert (baseline/name).stat().st_size==expected['bytes']
    from inactive_image_tables import page_count
    profile=dict(bindings=own,pages=page_count(plan['layout']),tables=True,retained=True,
        startup_storage=True,participant_backing=True,layout=plan['layout'],
        component=load(build/'image-tables-domain-component.json'),active_owners=owners,
        participant_contract=contract['continuation']['backing'],boot_contract=metadata['boot_binding'],
        process_entry=static['site']['producer']['process'],source_lowering=True,provider_selection=0,
        producer=static['site']['producer'],application=None,
        adoption_sites=sites,returned_region=contract['returned_resource']['region'],
        controller_region=dict(start=static['site']['producer']['context']['base'],bytes=416))
    program=compose(profile,ROOT/'linux-kernel/tools/user-memory')
    ast.parse(program['prefix']+program['program'])
    return dict(build=build,raw=raw,metadata=metadata,static=static,owners=owners,program=program,
        source=source,sites=sites,constructor=info,baseline=baseline,reference=binding(reference_path),
        resource=bind_boot_resource(static['site']['producer'],metadata['boot_binding']),
        returned_producer=decode_return_boundary(raw['kernel'],static['site']['producer']))


def preflight(construction,output):
    output=output.resolve()
    assert output.is_relative_to(CACHE.resolve())
    output.mkdir(exist_ok=False)
    before=sources()
    data=inputs(construction)
    build=data['build']
    artifacts={name:binding(build/name) for name in [
        'kernel.elf','bzImage','root.t','root.o','boot-domain-contract.json','image-tables-plan-binding.json',
        'image-backing-bindings.json','root-backing-owners.json','private-image-binding.json','linked-inputs.json',
        'kernel-image-boot-binding.json',ROLE+'.ll',ROLE+'.o',ROLE+'-component.json',
        'image-tables-domain.o','linked-inputs/image-tables-domain.o','image-tables-domain.ll']}
    for name in ['prefix','program']:
        (output/(name+'.py')).write_text(data['program'][name])
    assert before==sources()
    result=dict(passed=True,new_vm_runs=0,native_execution=False,phase_initialized=False,
        returned_phase_runtime_qualified=False,construction=binding(construction.resolve()),
        build=str(build.relative_to(ROOT)),source_hashes=before,artifacts=artifacts,
        baseline_artifacts={name:binding(data['baseline']/name) for name in ['kernel.elf','bzImage']},
        static=data['static'],source_inputs=data['source'],constructor=data['constructor'],
        adoption_sites=data['sites'],reference=data['reference'],returned_producer=data['returned_producer'],
        observer_prefix=binding(output/'prefix.py'),observer_body=binding(output/'program.py'),
        program_sha256=data['program']['program_sha256'],
        observer_ast_checked=True,scope='Fresh-construction input binding and observer preflight only')
    (output/'qualification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(dict(passed=True,new_vm_runs=0,build=result['build'],
        constructor_stack=result['constructor']['conservative_stack_bytes']),indent=2))


def run(preflight_path,output):
    preflight_path,output=preflight_path.resolve(),output.resolve()
    assert preflight_path.is_relative_to(CACHE.resolve()) and output.is_relative_to(CACHE.resolve())
    group=next(row.split(':',2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines() if row.startswith('0::'))
    resources=Path('/sys/fs/cgroup')/group.lstrip('/')
    assert 'topal-bounded-' in group and (resources/'memory.swap.max').read_text().strip()=='0'
    proof=load(preflight_path)
    assert proof['passed'] is True and proof['new_vm_runs']==0 and proof['source_hashes']==sources()
    data=inputs(checked(proof['construction']))
    assert data['static']==proof['static'] and data['program']['program_sha256']==proof['program_sha256']
    assert checked(proof['observer_prefix']).read_text()==data['program']['prefix']
    assert checked(proof['observer_body']).read_text()==data['program']['program']
    for fact in proof['artifacts'].values():checked(fact)
    for fact in proof['baseline_artifacts'].values():checked(fact)
    work_name=output.name
    assert re.fullmatch(r'returned-content-native-[1-9][0-9]*',work_name)
    output.mkdir(exist_ok=False)
    work=data['build']/work_name
    assert not work.exists()
    record=dict(passed=False,preflight=binding(preflight_path),vm_launch_attempted=False,new_vm_runs=0,
        native_execution=False,phase_initialized=False,returned_phase_runtime_qualified=False,
        public_initialization_certified=False,source_hashes_before=sources())
    started=time.monotonic()
    def save():
        record['resources']={n:(resources/n).read_text().strip() for n in
            ['memory.max','memory.peak','memory.swap.max','memory.events']}
        (output/'qualification.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    save()
    try:
        topal_gate.verify_host()
        old_argv,old_program=sys.argv,harness.GDB_PROGRAM
        record.update(vm_launch_attempted=True,new_vm_runs=None)
        save()
        try:
            sys.argv=[old_argv[0],str(data['build'])]
            harness.GDB_PROGRAM=data['program']['program']
            harness.main(work_name=work_name,program_prefix=data['program']['prefix'],expect_backing=True,
                guest_timeout_seconds=600,input_scope='source-built ordinary workload in the owned two-CPU adoption VM',
                completion_scope='inactive invocation-content initialization and ordinary retirement; independent replay remains required')
        finally:
            sys.argv,harness.GDB_PROGRAM=old_argv,old_program
        record.update(new_vm_runs=1,native_execution=True)
        observed=load(work/'observations.json')
        def read(name):
            assert type(name) is str and Path(name).name==name
            return data['raw']['boot'] if name=='bzImage' else (work/name).read_bytes()
        def replay(candidate):
            return inspect_native(candidate,data['metadata']['contract'],data['raw']['kernel'],
                data['static']['site'],read,layout=data['metadata']['plan']['layout'],
                boot_contract=data['metadata']['boot_binding'],owners=data['owners'])
        record['replay']=replay(observed)
        record['saved_record_controls']=controls(observed,replay)
        serial=read('serial.log')
        assert serial.count(b'TOPAL_KERNEL_PROCESS_EXEC_COMMITTED')==3
        for marker in [b'TOPAL_KERNEL_IMAGE_TABLES_PREPARED',b'TOPAL_KERNEL_IMAGE_TABLES_RETAINED',
            b'TOPAL_KERNEL_IMAGE_RETAINED_TABLES_DISCARDED',b'TOPAL_BOOT_PARTICIPANTS_ARRIVED']:
            assert serial.count(marker)==1
            serial=serial.replace(marker,b'')
        assert serial.count(b'TOPAL_USER_EXTENT_WRITE\n')==8
        topal_gate.verify_process_serial(serial.replace(b'TOPAL_USER_EXTENT_WRITE\n',b''),
            external=False,process_workload='true')
        record['artifacts']={name:binding(work/name) for name in
            ['observations.json','qemu.command.json','inspect.gdb','serial.log']}
        record['native_content_initialization_qualified']=True
        record['content_initialized']=True
        record['passed']=True
    except BaseException:
        record['error']=traceback.format_exc()
    record['source_hashes_after']=sources()
    record['unchanged_inputs']=record['source_hashes_before']==record['source_hashes_after']
    record['passed'] &= record['unchanged_inputs']
    record['seconds']=time.monotonic()-started
    save()
    events=dict((k,int(v)) for k,v in (line.split() for line in record['resources']['memory.events'].splitlines()))
    if any(events[k] for k in ['oom','oom_kill','oom_group_kill']):
        record['passed']=False
        save()
    print(json.dumps({k:record.get(k) for k in ['passed','error','seconds','new_vm_runs','replay','saved_record_controls','resources']},indent=2))
    return 0 if record['passed'] else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preflight',type=Path,help='Completed construction receipt')
    parser.add_argument('--run',type=Path,help='Completed preflight receipt')
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    assert bool(args.preflight)!=bool(args.run)
    if args.preflight:preflight(args.preflight,args.output)
    else:raise SystemExit(run(args.run,args.output))
