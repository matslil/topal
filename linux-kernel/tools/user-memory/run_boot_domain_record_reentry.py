"""Bounded record-publication reentry qualification; source and public authority stay closed."""
import argparse,ast,json,os,re,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'linux-kernel/tools/user-memory'),str(ROOT/'linux-kernel/labs/qemu/x86_64')]
import run_boot_domain_terminal_reentry as preceding
import run_boot_domain_phase_selection as common
from boot_domain_record_reentry import (ROLE,RUNTIME,ADAPTER,VECTOR_ROLE,read_artifacts,
    inspect_storage,inspect_native,controls,check_inputs,owned_functions,anchor_vectors,inspect_adapter_stack_accesses)
from boot_domain_record_reentry_observer import compose
from boot_domain_record_reentry import CASES
import frame_root_inspect as harness
import topal_gate
CACHE=common.CACHE
load,sha,binding,checked=common.load,common.sha,common.binding,common.checked

def sources():
    result=preceding.sources()
    name='linux-kernel/design/record-reentry-qualification.md'
    result[name]=sha((ROOT/name).read_bytes())
    return result

def inputs(construction,case):
    built=load(construction)
    assert built['passed'] is built['unchanged_inputs'] is True and built['state']=='finished'
    assert built['exit_code']==built['new_vm_runs']==0
    assert built['source_hashes_before']==built['source_hashes_after']==sources()
    checked(built['log']);build=ROOT/built['candidates'][case]
    raw,metadata=read_artifacts(build);static=inspect_storage(raw,metadata)
    assert static['site']['record_case']==CASES[case]
    c,p=metadata['contract'],metadata['plan'];own=load(build/'image-backing-bindings.json');owners=load(build/'root-backing-owners.json')
    assert own==p['bindings'] and own['root_object_sha256']==sha((build/'root.o').read_bytes())
    source=check_inputs(c,(build/'root.t').read_bytes(),(build/'root.o').read_bytes())
    ctor=load(build/(ROLE+'-component.json'));runtime=load(build/(RUNTIME+'-component.json'));adapter=load(build/(ADAPTER+'-component.json'))
    for role,proof,budget in [(ROLE,ctor,8192),(RUNTIME,runtime,4096)]:
        assert proof['object_sha256']==sha((build/(role+'.o')).read_bytes())
        assert proof['acyclic'] is True and proof['conservative_stack_bytes']<=budget
    assert ctor['returned_content']==c['returned_content'] and ctor['returned_record_adoption']==c['returned_adoption']
    assert runtime['qualification_role']==RUNTIME and adapter['qualification_role']==ADAPTER
    assert runtime['record_reentry']==c['record_reentry'] and runtime['predicate_shared_memory_access'] is False
    assert runtime['returned_view']['record_lookup'] is False
    assert runtime['phase_selection']['returned_terminal_admission'] is False
    assert runtime['returned_terminal']['local_protocol_implemented'] is True
    assert adapter['object_sha256']==sha((build/(ADAPTER+'.o')).read_bytes())
    assert adapter['raw_anchor_only'] is True and adapter['record_lookup'] is False
    assert c['entry_anchor']['combined_runtime_stack_bytes']==runtime['conservative_stack_bytes']+adapter['adapter_stack_bytes']<=4096
    roles=[r['role'] for r in metadata['linked']]
    for role in [ROLE,RUNTIME,ADAPTER,VECTOR_ROLE]:assert roles.count(role)==1
    for role in ['boot-domain-returned-terminal-runtime','boot-domain-returned-terminal-adapter',
                 'boot-domain-returned-phase-runtime','boot-domain-phase-selector-adapter']:
        assert role not in roles
    import boot_domain_terminal_reentry as old
    for function,args in [(old.inspect_storage,(raw,metadata)),(old.anchor_vectors,(raw['kernel'],c))]:
        try:function(*args)
        except AssertionError:pass
        else:raise AssertionError('preceding guard accepted native candidate')
    sites=owned_functions(raw['kernel'],ROLE,['p.r.observe','p.r.adopt','p.r.word','p.r.view',
        'p.r.ram','p.park','p.r.phase.initialize','p.r.phase.observe'])
    stack=[r for r in metadata['boot_binding']['roles'] if r['role']=='bootstrap-stack'];assert len(stack)==1
    from inactive_image_tables import page_count
    vectors=anchor_vectors(raw['kernel'],c);site=static['site'];symbols=vectors['runtime']
    profile=dict(bindings=own,pages=page_count(p['layout']),tables=True,retained=True,startup_storage=True,
        participant_backing=True,layout=p['layout'],component=load(build/'image-tables-domain-component.json'),
        active_owners=owners,participant_contract=c['continuation']['backing'],boot_contract=metadata['boot_binding'],
        process_entry=site['producer']['process'],source_lowering=True,provider_selection=0,
        producer=site['producer'],application=None,adoption_sites=sites,returned_region=c['returned_resource']['region'],
        controller_region=dict(start=site['producer']['context']['base'],bytes=624),
        writer_selection=0,writer_observe=site['writer_observe'],returned_case=1,
        anchor_fault=site['anchor_fault'],anchor_vector=vectors['vector6'],anchor_observe=vectors['observer']['address'],
        view_snapshot=symbols['e.snapshot']['address'],view_observe=symbols['e.observe']['address'],
        selection_observe=symbols['r.observe']['address'],terminal_observe=symbols['t.observe']['address'],
        record_input=symbols['d.record']['address'],writer_stack_start=stack[0]['start'],writer_stack_end=stack[0]['end'],
        writer_restore_return=None,record_reentry=CASES[case],reentry_fault=vectors['reentry_fault'])
    program=compose(profile,ROOT/'linux-kernel/tools/user-memory');ast.parse(program['prefix']+program['program'])
    previous=ROOT/built['predecessor'];receipt=load(ROOT/'linux-kernel/tools/user-memory/results/stage-4-terminal-reentry.json')
    for name in ['kernel.elf','bzImage']:
        actual=binding(previous/name);reference=receipt['artifacts'][name]
        assert all(actual[k]==reference[k] for k in ['sha256','bytes'])
    return dict(build=build,raw=raw,metadata=metadata,static=static,owners=owners,program=program,source=source,
        constructor=ctor,runtime=runtime,adapter=adapter,vectors=vectors,predecessor=previous,
        stack_access=inspect_adapter_stack_accesses((build/(ADAPTER+'-disassembly.stdout.log')).read_text()))

def preflight(construction,case,output):
    assert output.is_relative_to(CACHE.resolve());output.mkdir(exist_ok=False)
    before=sources();data=inputs(construction,case);build=data['build']
    names=['kernel.elf','bzImage','root.t','root.o','boot-domain-contract.json','image-tables-plan-binding.json',
        'image-backing-bindings.json','root-backing-owners.json','private-image-binding.json','linked-inputs.json',
        'kernel-image-boot-binding.json','image-tables-domain.o','linked-inputs/image-tables-domain.o','image-tables-domain.ll',
        VECTOR_ROLE+'.o',VECTOR_ROLE+'-component.json',ADAPTER+'-disassembly.stdout.log']
    names += [role+suffix for role in [ROLE,RUNTIME,ADAPTER] for suffix in ['.ll','.o','-component.json']]
    for key in ['prefix','program']:(output/(key+'.py')).write_text(data['program'][key])
    assert before==sources()
    proof=dict(passed=True,new_vm_runs=0,case=case,construction=binding(construction),source_hashes=before,
        artifacts={n:binding(build/n) for n in names},baseline_artifacts={n:binding(data['predecessor']/n) for n in ['kernel.elf','bzImage']},
        build=str(build.relative_to(ROOT)),static=data['static'],source_inputs=data['source'],constructor=data['constructor'],
        runtime=data['runtime'],adapter=data['adapter'],vectors=data['vectors'],stack_access=data['stack_access'],
        observer_prefix=binding(output/'prefix.py'),observer_body=binding(output/'program.py'),
        program_sha256=data['program']['program_sha256'],public_initialization=False)
    (output/'qualification.json').write_text(json.dumps(proof,indent=2,sort_keys=True)+'\n')
    print(json.dumps(dict(passed=True,new_vm_runs=0,case=case,build=proof['build'])))

def run(proof_path,output):
    proof=load(proof_path);assert proof['passed'] is True and proof['source_hashes']==sources()
    data=inputs(checked(proof['construction']),proof['case'])
    assert data['static']==proof['static'] and data['program']['program_sha256']==proof['program_sha256']
    assert checked(proof['observer_prefix']).read_text()==data['program']['prefix']
    assert checked(proof['observer_body']).read_text()==data['program']['program']
    for fact in [*proof['artifacts'].values(),*proof['baseline_artifacts'].values()]:checked(fact)
    assert output.is_relative_to(CACHE.resolve()) and re.fullmatch(r'record-reentry-'+re.escape(proof['case'])+r'-native-[1-9][0-9]*',output.name)
    output.mkdir(exist_ok=False);work=data['build']/output.name;assert not work.exists()
    resource=resource_group();started=time.monotonic()
    result=dict(passed=False,preflight=binding(proof_path),case=proof['case'],source_hashes_before=sources(),
        vm_launch_attempted=False,new_vm_runs=0,public_initialization=False)
    def save():save_result(output,result,resource)
    save()
    try:
        topal_gate.verify_host();old_argv,old_program=sys.argv,harness.GDB_PROGRAM
        result.update(vm_launch_attempted=True,new_vm_runs=None);save()
        try:
            sys.argv=[old_argv[0],str(data['build'])];harness.GDB_PROGRAM=data['program']['program']
            harness.main(work_name=output.name,program_prefix=data['program']['prefix'],expect_backing=False,
                post_detach_cpu_count=2,guest_timeout_seconds=600,
                input_scope='source-built ordinary workload inside the owned two-CPU returned-purpose qualification VM',
                completion_scope='actual interrupted record boundary, nested rejection and retained pending membership')
        finally:sys.argv,harness.GDB_PROGRAM=old_argv,old_program
        result['new_vm_runs']=1;observed=load(work/'observations.json')
        def read(name):
            path=work/name
            return path.read_bytes() if path.is_file() else (data['build']/name).read_bytes()
        def replay(candidate):return inspect_native(candidate,data['metadata']['contract'],data['raw']['kernel'],
            data['static']['site'],read,layout=data['metadata']['plan']['layout'],
            boot_contract=data['metadata']['boot_binding'],owners=data['owners'])
        result['native_summary']=replay(observed);result['saved_record_controls']=controls(observed,replay)
        from boot_domain_provider_controls import inspect_halt_session,inspect_halt_controls
        halt=load(work/'post-detach-halt.json');result['halt']=inspect_halt_session(halt)
        result['halt_controls']=inspect_halt_controls(halt)
        result['evidence']={p.name:binding(p) for p in work.iterdir() if p.is_file()};result['passed']=True
    except BaseException:result['error']=traceback.format_exc()
    result.update(seconds=time.monotonic()-started,source_hashes_after=sources())
    result['unchanged_inputs']=result['source_hashes_before']==result['source_hashes_after'];result['passed'] &= result['unchanged_inputs']
    save();print(json.dumps({k:result.get(k) for k in ['passed','case','new_vm_runs','seconds','error','resources']},indent=2))
    raise SystemExit(0 if result['passed'] else 1)

def resource_group():
    group=next(row.split(':',2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines() if row.startswith('0::'))
    result=Path('/sys/fs/cgroup')/group.lstrip('/')
    assert 'topal-bounded-' in group and (result/'memory.swap.max').read_text().strip()=='0'
    return result

def save_result(output,result,resource):
    result['resources']={name:(resource/name).read_text().strip() for name in ['memory.max','memory.peak','memory.swap.max','memory.events']}
    (output/'qualification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')

def construct(output):
    assert output.is_relative_to(CACHE.resolve());output.mkdir(exist_ok=False)
    resource=resource_group();before=sources();started=time.monotonic()
    result=dict(passed=False,state='running',new_vm_runs=0,source_hashes_before=before)
    env={k:v for k,v in os.environ.items() if not k.startswith('TOPAL_TEST_') and k!='TOPAL_PINNED_STATIC_USER_IMAGE'}
    env.update(RUST_MIN_STACK='16777216',RUST_TEST_THREADS='1',PYTHONDONTWRITEBYTECODE='1',CARGO_PROFILE_TEST_DEBUG='0',CARGO_INCREMENTAL='0',CARGO_PROFILE_TEST_CODEGEN_UNITS='256')
    command=['rtk','proxy','cargo','test','-p','topal-compiler','--lib','--locked','-j1',
        'systems_boot_image::domain_failure::record_reentry::tests::record_reentry_constructs_three_candidates_and_preserves_post_ack_image',
        '--','--exact','--ignored','--nocapture','--test-threads=1']
    result.update(argv=command,host_test_debug=0,host_incremental=False,host_codegen_units=256);save_result(output,result,resource)
    try:
        log=output/'construction.log'
        with log.open('w') as stream:process=subprocess.run(command,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT)
        result.update(exit_code=process.returncode,log=binding(log));assert process.returncode==0
        text=log.read_text();result['candidates']={}
        for case in CASES:
            values=re.findall(r'record reentry build-only '+str(CASES[case])+r': ([^\n]+)',text);assert len(values)==1
            path=Path(values[0]).resolve();assert path.is_relative_to(CACHE.resolve())
            result['candidates'][case]=str(path.relative_to(ROOT))
        previous=re.findall(r'record reentry preserved post-ack: ([^\n]+)',text);assert len(previous)==1
        result['predecessor']=str(Path(previous[0]).resolve().relative_to(ROOT))
        assert re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored;',text);result['passed']=True
    except BaseException:result['error']=traceback.format_exc()
    result.update(state='finished',seconds=time.monotonic()-started,source_hashes_after=sources())
    result['unchanged_inputs']=before==result['source_hashes_after'];result['passed'] &= result['unchanged_inputs']
    save_result(output,result,resource)
    print(json.dumps({k:result.get(k) for k in ['passed','seconds','error','resources']},indent=2))
    raise SystemExit(0 if result['passed'] else 1)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('construct');p.add_argument('output',type=Path)
    p=sub.add_parser('preflight');p.add_argument('construction',type=Path);p.add_argument('case',choices=CASES);p.add_argument('output',type=Path)
    p=sub.add_parser('run');p.add_argument('proof',type=Path);p.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.command=='construct':construct(args.output.resolve())
    elif args.command=='preflight':preflight(args.construction.resolve(),args.case,args.output.resolve())
    else:run(args.proof.resolve(),args.output.resolve())
