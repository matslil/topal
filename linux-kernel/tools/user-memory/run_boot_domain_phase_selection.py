"""Bounded TK-DEC-311 phase selection construction and read-only native qualification."""
import argparse,ast,json,re,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'linux-kernel/tools/user-memory'),str(ROOT/'linux-kernel/labs/qemu/x86_64')]
import run_boot_domain_returned_content as base
from boot_domain_phase_selection import (ROLE,RUNTIME,read_artifacts,inspect_storage,
    inspect_native,controls,check_inputs,owned_functions,anchor_vectors,inspect_adapter_stack_accesses,ADAPTER,VECTOR_ROLE)
from boot_domain_phase_selection_observer import compose
import frame_root_inspect as harness
import topal_gate
CACHE=base.CACHE
load,sha,binding,checked=base.load,base.sha,base.binding,base.checked

def sources():
    values=base.sources()
    name='linux-kernel/design/returned-phase-writers.md'
    values[name]=sha((ROOT/name).read_bytes())
    name='linux-kernel/design/returned-entry-anchor.md'
    values[name]=sha((ROOT/name).read_bytes())
    for name in ['linux-kernel/design/normalized-returned-view.md','linux-kernel/design/normalized-returned-view-native.md']:
        values[name]=sha((ROOT/name).read_bytes())
    name='linux-kernel/design/returned-phase-selection.md'
    values[name]=sha((ROOT/name).read_bytes())
    return values

def inputs(construction,case):
    built=load(construction)
    assert built['passed'] is built['unchanged_inputs'] is True and built['state']=='finished'
    assert built['exit_code']==built['new_vm_runs']==0
    assert built['source_hashes_before']==built['source_hashes_after']
    current=sources()
    assert all(current.get(k)==v for k,v in built['source_hashes_after'].items())
    checked(built['log'])
    build=(ROOT/built['selected']).resolve()
    assert build.is_relative_to(CACHE.resolve())
    raw,metadata=read_artifacts(build)
    static=inspect_storage(raw,metadata)
    assert case=='selection'
    selection=0
    assert static['site']['selection']==selection
    contract,plan=metadata['contract'],metadata['plan']
    own=load(build/'image-backing-bindings.json')
    owners=load(build/'root-backing-owners.json')
    assert own==plan['bindings'] and own['root_object_sha256']==sha((build/'root.o').read_bytes())
    source=check_inputs(contract,(build/'root.t').read_bytes(),(build/'root.o').read_bytes())
    constructor=load(build/(ROLE+'-component.json'))
    runtime=load(build/(RUNTIME+'-component.json'))
    for role,info,budget in [(ROLE,constructor,8192),(RUNTIME,runtime,4096)]:
        assert info['object_sha256']==sha((build/(role+'.o')).read_bytes())
        assert info['acyclic'] is True and info['conservative_stack_bytes']<=budget
    assert constructor['returned_content']==contract['returned_content']
    assert constructor['returned_record_adoption']==contract['returned_adoption']
    assert constructor['calls']['p.r.check']==['p.park','p.r.observe']
    assert runtime['returned_writer_runtime'] is True and runtime['returned_terminal_admission'] is False
    assert runtime['expired_rejection_site']==bool(selection)
    assert runtime['calls']['v.require']==['d.park','v.observe']
    assert runtime['source_argument_and_alignment_bytes']==112
    roles=[r['role'] for r in metadata['linked']]
    assert roles.count(ROLE)==roles.count(RUNTIME)==1 and 'boot-domain-syscall-runtime' not in roles
    assert roles.count(ADAPTER)==roles.count(VECTOR_ROLE)==1
    assert 'boot-domain-returned-writer-runtime' not in roles and 'boot-domain-root-anchor-adapter' not in roles
    sites=owned_functions(raw['kernel'],ROLE,['p.r.observe','p.r.adopt','p.r.word','p.r.view',
        'p.r.ram','p.park','p.r.phase.initialize','p.r.phase.observe'])
    stack=[r for r in metadata['boot_binding']['roles'] if r['role']=='bootstrap-stack']
    assert len(stack)==1
    from inactive_image_tables import page_count
    site=static['site']
    vectors=anchor_vectors(raw['kernel'],contract)
    adapter=load(build/(ADAPTER+'-component.json'))
    assert adapter['object_sha256']==sha((build/(ADAPTER+'.o')).read_bytes())
    assert adapter['record_lookup'] is True and adapter['returned_terminal_admission'] is False
    assert adapter['raw_anchor_only'] is False and adapter['phase_selection']==contract['phase_selection']
    assert runtime['returned_view']['record_lookup'] is False
    assert runtime['returned_view']['phase_consumption'] is False
    assert runtime['returned_view']['linked_entry_qualified'] is False
    assert runtime['phase_selection']['phase_consumption'] is True
    assert runtime['phase_selection']['attempts']==2
    assert 'boot-domain-returned-view-runtime' not in roles and 'boot-domain-normalized-view-adapter' not in roles
    import boot_domain_entry_anchor as preceding
    for check,args in [(preceding.inspect_storage,(raw,metadata)),(preceding.source_sites,(raw['kernel'],contract)),(preceding.anchor_vectors,(raw['kernel'],contract))]:
        try:check(*args)
        except AssertionError:pass
        else:raise AssertionError('old fixture guard accepted normalized-view selection')
    import boot_domain_normalized_view as normal
    for check,args in [(normal.inspect_storage,(raw,metadata)),(normal.source_sites,(raw['kernel'],contract)),(normal.anchor_vectors,(raw['kernel'],contract))]:
        try:check(*args)
        except AssertionError:pass
        else:raise AssertionError('normalizer guard accepted phase selection')
    assert contract['entry_anchor']['combined_runtime_stack_bytes']==runtime['conservative_stack_bytes']+adapter['adapter_stack_bytes']<=4096
    stack_access=inspect_adapter_stack_accesses((build/(ADAPTER+'-disassembly.stdout.log')).read_text())
    profile=dict(bindings=own,pages=page_count(plan['layout']),tables=True,retained=True,
        startup_storage=True,participant_backing=True,layout=plan['layout'],
        component=load(build/'image-tables-domain-component.json'),active_owners=owners,
        participant_contract=contract['continuation']['backing'],boot_contract=metadata['boot_binding'],
        process_entry=site['producer']['process'],source_lowering=True,provider_selection=0,
        producer=site['producer'],application=None,adoption_sites=sites,
        returned_region=contract['returned_resource']['region'],
        controller_region=dict(start=site['producer']['context']['base'],bytes=416),
        writer_selection=selection,writer_observe=site['writer_observe'],
        anchor_fault=site['anchor_fault'],anchor_vector=vectors['vector6'],anchor_observe=vectors['observer']['address'],
        view_snapshot=vectors['view']['e.snapshot']['address'],view_observe=vectors['view']['e.observe']['address'],
        selection_result=vectors['result']['address'],selection_observe=vectors['selection']['r.observe']['address'],
        writer_stack_start=stack[0]['start'],writer_stack_end=stack[0]['end'],
        writer_restore_return=site['restore_failure']['return_pc'] if selection else None)
    program=compose(profile,ROOT/'linux-kernel/tools/user-memory')
    ast.parse(program['prefix']+program['program'])
    predecessor=ROOT/built['predecessor']
    prior=load(ROOT/'linux-kernel/tools/user-memory/results/stage-4-normalized-view-native.json')
    for name in ['kernel.elf','bzImage']:
        fact=prior['artifacts'][name]
        data=(predecessor/name).read_bytes()
        assert sha(data)==fact['sha256'] and len(data)==fact['bytes']
    return dict(build=build,raw=raw,metadata=metadata,static=static,owners=owners,program=program,
        source=source,constructor=constructor,runtime=runtime,predecessor=predecessor,
        vectors=vectors,adapter=adapter,stack_access=stack_access)

def preflight(construction,case,output):
    assert output.is_relative_to(CACHE.resolve())
    output.mkdir(exist_ok=False)
    before=sources();data=inputs(construction,case);build=data['build']
    artifacts={name:binding(build/name) for name in ['kernel.elf','bzImage','root.t','root.o',
        'boot-domain-contract.json','image-tables-plan-binding.json','image-backing-bindings.json',
        'root-backing-owners.json','private-image-binding.json','linked-inputs.json',
        'kernel-image-boot-binding.json','image-tables-domain.o','linked-inputs/image-tables-domain.o',
        'image-tables-domain.ll',VECTOR_ROLE+'.o',VECTOR_ROLE+'-component.json',ADAPTER+'-disassembly.stdout.log',*[role+suffix for role in [ROLE,RUNTIME,ADAPTER] for suffix in ['.ll','.o','-component.json']]]}
    for label,key in [('prefix','prefix'),('program','program')]:
        (output/(label+'.py')).write_text(data['program'][key])
    assert before==sources()
    result=dict(passed=True,new_vm_runs=0,native_execution=False,case=case,
        construction=binding(construction),source_hashes=before,artifacts=artifacts,
        build=str(build.relative_to(ROOT)),static=data['static'],source_inputs=data['source'],
        constructor=data['constructor'],runtime=data['runtime'],vectors=data['vectors'],adapter=data['adapter'],stack_access=data['stack_access'],
        baseline_artifacts={n:binding(data['predecessor']/n) for n in ['kernel.elf','bzImage']},
        observer_prefix=binding(output/'prefix.py'),observer_body=binding(output/'program.py'),
        program_sha256=data['program']['program_sha256'],returned_terminal_admission=False)
    (output/'qualification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(dict(passed=True,new_vm_runs=0,case=case,build=result['build']),indent=2))

def run(proof_path,output):
    proof=load(proof_path)
    assert proof['passed'] is True and proof['new_vm_runs']==0 and proof['source_hashes']==sources()
    data=inputs(checked(proof['construction']),proof['case'])
    assert data['static']==proof['static'] and data['program']['program_sha256']==proof['program_sha256']
    assert checked(proof['observer_prefix']).read_text()==data['program']['prefix']
    assert checked(proof['observer_body']).read_text()==data['program']['program']
    for fact in [*proof['artifacts'].values(),*proof['baseline_artifacts'].values()]:checked(fact)
    assert output.is_relative_to(CACHE.resolve()) and re.fullmatch(r'phase-selection-native-[1-9][0-9]*',output.name)
    output.mkdir(exist_ok=False)
    work=data['build']/output.name
    assert not work.exists()
    group=next(r.split(':',2)[2] for r in Path('/proc/self/cgroup').read_text().splitlines() if r.startswith('0::'))
    resource=Path('/sys/fs/cgroup')/group.lstrip('/')
    assert 'topal-bounded-' in group and (resource/'memory.swap.max').read_text().strip()=='0'
    record=dict(passed=False,preflight=binding(proof_path),case=proof['case'],source_hashes_before=sources(),
        vm_launch_attempted=False,new_vm_runs=0,returned_terminal_admission=False,public_initialization=False)
    started=time.monotonic()
    def save():
        record['resources']={n:(resource/n).read_text().strip() for n in ['memory.max','memory.peak','memory.swap.max','memory.events']}
        (output/'qualification.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    save()
    try:
        topal_gate.verify_host()
        old_argv,old_program=sys.argv,harness.GDB_PROGRAM
        record.update(vm_launch_attempted=True,new_vm_runs=None);save()
        try:
            sys.argv=[old_argv[0],str(data['build'])];harness.GDB_PROGRAM=data['program']['program']
            harness.main(work_name=output.name,program_prefix=data['program']['prefix'],
                expect_backing=False,post_detach_cpu_count=2 if proof['case']=='selection' else None,
                guest_timeout_seconds=600,input_scope='source-built ordinary workload in the owned two-CPU phase-selection VM',
                completion_scope='actual one-shot phase selection and repeated-attempt rejection')
        finally:sys.argv,harness.GDB_PROGRAM=old_argv,old_program
        record['new_vm_runs']=1
        observed=load(work/'observations.json')
        def read(name):
            path=work/name
            return path.read_bytes() if path.is_file() else (data['build']/name).read_bytes()
        def replay(candidate):return inspect_native(candidate,data['metadata']['contract'],data['raw']['kernel'],
            data['static']['site'],read,layout=data['metadata']['plan']['layout'],
            boot_contract=data['metadata']['boot_binding'],owners=data['owners'])
        record['native_summary']=replay(observed)
        record['saved_record_controls']=controls(observed,replay)
        if proof['case']=='selection':
            from boot_domain_provider_controls import inspect_halt_session,inspect_halt_controls
            halt=load(work/'post-detach-halt.json')
            record['halt']=inspect_halt_session(halt);record['halt_controls']=inspect_halt_controls(halt)
        names=['observations.json','inspect.gdb','qemu.command.json','serial.log']
        if proof['case']=='selection':names.append('post-detach-halt.json')
        record['evidence']={n:binding(work/n) for n in names}
        record['passed']=True
    except BaseException:record['error']=traceback.format_exc()
    record.update(seconds=time.monotonic()-started,source_hashes_after=sources())
    record['unchanged_inputs']=record['source_hashes_before']==record['source_hashes_after']
    record['passed'] &= record['unchanged_inputs']
    save()
    print(json.dumps({k:record.get(k) for k in ['passed','case','new_vm_runs','seconds','error','resources']},indent=2))
    raise SystemExit(0 if record['passed'] else 1)


def construct(output):
    import os,subprocess
    assert output.is_relative_to(CACHE.resolve());output.mkdir(exist_ok=False)
    group=next(r.split(':',2)[2] for r in Path('/proc/self/cgroup').read_text().splitlines() if r.startswith('0::'))
    resource=Path('/sys/fs/cgroup')/group.lstrip('/')
    assert 'topal-bounded-' in group and (resource/'memory.swap.max').read_text().strip()=='0'
    before=sources();started=time.monotonic()
    result=dict(passed=False,state='running',new_vm_runs=0,source_hashes_before=before)
    def save():
        result['resources']={n:(resource/n).read_text().strip() for n in ['memory.max','memory.peak','memory.swap.max','memory.events']}
        (output/'qualification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    env={k:v for k,v in os.environ.items() if not k.startswith('TOPAL_TEST_') and k!='TOPAL_PINNED_STATIC_USER_IMAGE'}
    env.update(RUST_MIN_STACK='16777216',RUST_TEST_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    command=['rtk','proxy','cargo','test','-p','topal-compiler','--lib','--locked','-j1',
        'systems_boot_image::domain_failure::phase_selection::tests::phase_selection_constructs_and_preserves_preceding_view_image',
        '--','--exact','--ignored','--nocapture','--test-threads=1']
    result['argv']=command;save()
    try:
        log=output/'construction.log'
        with log.open('w') as stream:process=subprocess.run(command,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT)
        result.update(exit_code=process.returncode,log=binding(log));assert process.returncode==0
        text=log.read_text()
        for key,marker in [('selected','phase selection build-only: '),('predecessor','phase selection unchanged view: ')]:
            paths=re.findall(re.escape(marker)+r'([^\n]+)',text);assert len(paths)==1
            path=Path(paths[0]).resolve();assert path.is_relative_to(CACHE.resolve())
            result[key]=str(path.relative_to(ROOT))
        assert re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored;',text)
        result['passed']=True
    except BaseException:result['error']=traceback.format_exc()
    result.update(state='finished',seconds=time.monotonic()-started,source_hashes_after=sources())
    result['unchanged_inputs']=before==result['source_hashes_after'];result['passed'] &= result['unchanged_inputs']
    save();print(json.dumps({k:result.get(k) for k in ['passed','seconds','error','resources']},indent=2))
    raise SystemExit(0 if result['passed'] else 1)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('construct');p.add_argument('output',type=Path)
    p=sub.add_parser('preflight');p.add_argument('construction',type=Path);p.add_argument('case',choices=['selection']);p.add_argument('output',type=Path)
    p=sub.add_parser('run');p.add_argument('proof',type=Path);p.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.command=='construct':construct(args.output.resolve())
    elif args.command=='preflight':preflight(args.construction.resolve(),args.case,args.output.resolve())
    else:run(args.proof.resolve(),args.output.resolve())
