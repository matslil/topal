"""Fresh-construction bound native rejection runner. Use the bounded wrapper."""
import argparse
import ast
import json
from pathlib import Path
import re
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'linux-kernel/tools/user-memory'),str(ROOT/'linux-kernel/labs/qemu/x86_64'),
    str(ROOT/'linux-kernel/tools/process-memory')]
from run_boot_domain_returned_adoption import CACHE,load,sha,binding,checked,sources
from boot_domain_returned_rejection import (ROLE,read_artifacts,inspect_storage,inspect_native,
    controls,check_inputs,owned_functions,bind_boot_resource)
from boot_domain_returned_rejection_observer import compose
from boot_domain_provider_controls import inspect_halt_session,inspect_halt_controls
import frame_root_inspect as harness
import topal_gate


def inputs(construction,case):
    construction=construction.resolve()
    assert construction.is_relative_to(CACHE.resolve()) and case in ['Repeated','LaterView']
    built=load(construction)
    assert built['passed'] is built['unchanged_inputs'] is True and built['state']=='finished'
    assert built['exit_code']==0 and built['new_vm_runs']==0
    assert built['source_hashes_before']==built['source_hashes_after']
    current=sources()
    assert all(current.get(p)==value for p,value in built['source_hashes_after'].items())
    checked(built['log'])
    for candidate in built['cases'].values():
        for fact in candidate['artifacts'].values():checked(fact)
    build=(ROOT/built['cases'][case]['build']).resolve()
    baseline=(ROOT/built['cases']['Healthy']['build']).resolve()
    assert build.is_relative_to(CACHE.resolve()) and baseline.is_relative_to(CACHE.resolve())
    raw,metadata=read_artifacts(build)
    static=inspect_storage(raw,metadata)
    contract,plan=metadata['contract'],metadata['plan']
    selection=1 if case=='Repeated' else 2
    assert contract['returned_rejection']['selection']==selection
    own=load(build/'image-backing-bindings.json')
    owners=load(build/'root-backing-owners.json')
    assert own==plan['bindings'] and own['root_object_sha256']==sha((build/'root.o').read_bytes())
    source=check_inputs(contract,(build/'root.t').read_bytes(),(build/'root.o').read_bytes())
    info=load(build/(ROLE+'-component.json'))
    assert info['object_sha256']==sha((build/(ROLE+'.o')).read_bytes()) and info['acyclic'] is True
    assert info['conservative_stack_bytes']<=8192
    assert info['returned_record_adoption']==contract['returned_adoption']
    expected=['topal_x86_boot_participant_experiment_v1']
    if selection==2:expected+=['topal_x86_participant_continuation_verify_v1']
    assert [caller for caller,children in info['calls'].items() if 'p.r.adopt' in children]==expected
    assert info['calls']['p.r.check']==['p.park','p.r.observe']
    original=(build/(ROLE+'.ll')).read_text()
    healthy=(baseline/'boot-domain-returned-constructor.ll').read_text()
    split='@topal_x86_returned_phase_storage_v1 = external global'
    assert original.count(split)==healthy.count(split)==1
    assert original[original.index(split):]==healthy[healthy.index(split):]
    assert original.count('  call void @p.r.adopt()\n')==2
    sites=owned_functions(raw['kernel'],ROLE,['p.r.observe','p.r.adopt','p.r.word','p.r.view','p.r.ram','p.park'])
    reference_path=ROOT/'linux-kernel/tools/user-memory/results/stage-4-returned-record-adoption.json'
    reference=load(reference_path)
    for name in ['kernel.elf','bzImage']:
        expected=reference['artifacts'][name]
        assert sha((baseline/name).read_bytes())==expected['sha256']
        assert (baseline/name).stat().st_size==expected['bytes']
    from inactive_image_tables import page_count
    profile=dict(bindings=own,pages=page_count(plan['layout']),tables=True,retained=True,
        startup_storage=True,participant_backing=True,layout=plan['layout'],
        component=load(build/'image-tables-domain-component.json'),active_owners=owners,
        participant_contract=contract['continuation']['backing'],boot_contract=metadata['boot_binding'],
        process_entry=static['site']['producer']['process'],source_lowering=True,provider_selection=0,
        producer=static['site']['producer'],application=None,rejection_selection=selection,
        adoption_sites=sites,returned_region=contract['returned_resource']['region'])
    program=compose(profile,ROOT/'linux-kernel/tools/user-memory')
    ast.parse(program['prefix']+program['program'])
    return dict(build=build,raw=raw,metadata=metadata,static=static,owners=owners,program=program,
        source=source,sites=sites,constructor=info,baseline=baseline,reference=binding(reference_path),
        selection=selection,resource=bind_boot_resource(static['site']['producer'],metadata['boot_binding']))


def preflight(construction,case,output):
    output=output.resolve()
    assert output.is_relative_to(CACHE.resolve())
    output.mkdir(exist_ok=False)
    before=sources()
    data=inputs(construction,case)
    build=data['build']
    names=['kernel.elf','bzImage','root.t','root.o','boot-domain-contract.json','image-tables-plan-binding.json',
        'image-backing-bindings.json','root-backing-owners.json','private-image-binding.json','linked-inputs.json',
        'kernel-image-boot-binding.json',ROLE+'.ll',ROLE+'.o',ROLE+'-component.json',
        'image-tables-domain.o','linked-inputs/image-tables-domain.o','image-tables-domain.ll']
    for name in ['prefix','program']:(output/(name+'.py')).write_text(data['program'][name])
    assert before==sources()
    result=dict(passed=True,new_vm_runs=0,native_execution=False,case=case,phase_initialized=False,
        returned_phase_runtime_qualified=False,construction=binding(construction.resolve()),
        build=str(build.relative_to(ROOT)),source_hashes=before,artifacts={n:binding(build/n) for n in names},
        baseline_artifacts={n:binding(data['baseline']/n) for n in ['kernel.elf','bzImage']},
        static=data['static'],source_inputs=data['source'],constructor=data['constructor'],
        adoption_sites=data['sites'],reference=data['reference'],
        observer_prefix=binding(output/'prefix.py'),observer_body=binding(output/'program.py'),
        program_sha256=data['program']['program_sha256'],observer_ast_checked=True)
    (output/'qualification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(dict(passed=True,case=case,new_vm_runs=0,constructor_stack=data['constructor']['conservative_stack_bytes'])))


def run(preflight_path,output):
    preflight_path,output=preflight_path.resolve(),output.resolve()
    assert preflight_path.is_relative_to(CACHE.resolve()) and output.is_relative_to(CACHE.resolve())
    group=next(r.split(':',2)[2] for r in Path('/proc/self/cgroup').read_text().splitlines() if r.startswith('0::'))
    resources=Path('/sys/fs/cgroup')/group.lstrip('/')
    assert 'topal-bounded-' in group and (resources/'memory.swap.max').read_text().strip()=='0'
    proof=load(preflight_path)
    assert proof['passed'] is True and proof['new_vm_runs']==0 and proof['source_hashes']==sources()
    data=inputs(checked(proof['construction']),proof['case'])
    assert data['static']==proof['static'] and data['program']['program_sha256']==proof['program_sha256']
    assert checked(proof['observer_prefix']).read_text()==data['program']['prefix']
    assert checked(proof['observer_body']).read_text()==data['program']['program']
    for fact in [*proof['artifacts'].values(),*proof['baseline_artifacts'].values()]:checked(fact)
    work_name=output.name
    assert re.fullmatch(r'returned-rejection-(repeated|later)-native-[1-9][0-9]*',work_name)
    output.mkdir(exist_ok=False)
    work=data['build']/work_name
    assert not work.exists()
    record=dict(passed=False,case=proof['case'],preflight=binding(preflight_path),
        vm_launch_attempted=False,new_vm_runs=0,native_execution=False,phase_initialized=False,
        returned_phase_runtime_qualified=False,public_initialization_certified=False,source_hashes_before=sources())
    start=time.monotonic()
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
            harness.main(work_name=work_name,program_prefix=data['program']['prefix'],
                expect_backing=data['selection']==2,post_detach_cpu_count=2,guest_timeout_seconds=600,
                input_scope='source-built rejection fixture in owned two-CPU VM',
                completion_scope='local rejection then independent post-detach halt; no returned-phase activation')
        finally:sys.argv,harness.GDB_PROGRAM=old_argv,old_program
        record.update(new_vm_runs=1,native_execution=True)
        observed=load(work/'observations.json')
        def read(name):
            assert type(name) is str and Path(name).name==name
            return data['raw']['boot'] if name=='bzImage' else (work/name).read_bytes()
        def replay(candidate):
            return inspect_native(candidate,data['metadata']['contract'],data['raw']['kernel'],data['static']['site'],read,
                layout=data['metadata']['plan']['layout'],boot_contract=data['metadata']['boot_binding'],owners=data['owners'])
        record['replay']=replay(observed)
        record['saved_record_controls']=controls(observed,replay)
        halt=load(work/'post-detach-halt.json')
        record['halt']=inspect_halt_session(halt)
        record['halt_controls']=inspect_halt_controls(halt)
        serial=read('serial.log')
        assert serial.count(b'TOPAL_KERNEL_PROCESS_EXEC_COMMITTED')==(0 if data['selection']==1 else 3)
        assert serial.count(b'TOPAL_USER_EXTENT_WRITE\n')==(0 if data['selection']==1 else 8)
        assert b'TOPAL_KERNEL_IMAGE_RETAINED_TABLES_DISCARDED' not in serial
        record['artifacts']={n:binding(work/n) for n in
            ['observations.json','qemu.command.json','inspect.gdb','serial.log','post-detach-halt.json']}
        record.update(passed=True,native_rejection_qualified=True)
    except BaseException:record['error']=traceback.format_exc()
    record['source_hashes_after']=sources()
    record['unchanged_inputs']=record['source_hashes_before']==record['source_hashes_after']
    record['passed'] &= record['unchanged_inputs']
    record['seconds']=time.monotonic()-start
    save()
    events=dict((k,int(v)) for k,v in (row.split() for row in record['resources']['memory.events'].splitlines()))
    if any(events[k] for k in ['oom','oom_kill','oom_group_kill']):
        record['passed']=False
        save()
    print(json.dumps({k:record.get(k) for k in ['passed','case','error','seconds','new_vm_runs','replay','resources']},indent=2))
    return 0 if record['passed'] else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preflight',type=Path)
    parser.add_argument('--case',choices=['Repeated','LaterView'])
    parser.add_argument('--run',type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    assert bool(args.preflight)!=bool(args.run)
    if args.preflight:
        assert args.case
        preflight(args.preflight,args.case,args.output)
    else:
        assert args.case is None
        raise SystemExit(run(args.run,args.output))
