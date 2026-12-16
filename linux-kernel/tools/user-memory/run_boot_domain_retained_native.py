"""Bounded retained-entry candidates. Candidate execution grants no public authority."""
import argparse,ast,json,os,re,struct,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'linux-kernel/tools/user-memory'),str(ROOT/'linux-kernel/labs/qemu/x86_64')]
import run_retained_entry_component as preceding
import boot_domain_retained_native as reader
from boot_domain_retained_native import (ROLE,RUNTIME,ADAPTER,VECTOR_ROLE,CASES,read_artifacts,
    inspect_storage,inspect_native,controls,check_inputs,owned_functions,anchor_vectors,inspect_adapter_stack_accesses)
from boot_domain_retained_native_observer import compose
import frame_root_inspect as harness
import topal_gate
CACHE=preceding.CACHE
load,binding,checked=preceding.load,preceding.binding,preceding.checked
sha=preceding.preceding.sha
resource_group,save_result=preceding.preceding.resource_group,preceding.preceding.save_result

# These files are not consumed by Rust/LLVM image construction. The complete
# reader/observer cohort is separately frozen for preflight and VM execution.
NONCONSTRUCTION_SOURCES={
    'linux-kernel/tools/user-memory/boot_domain_returned_native.py',
    'linux-kernel/tools/user-memory/boot_domain_retained_native.py',
    'linux-kernel/tools/user-memory/run_boot_domain_retained_native.py',
    'linux-kernel/tools/user-memory/test_boot_domain_retained_native.py',
    'linux-kernel/labs/qemu/x86_64/boot_domain_retained_native_observer.py',
}


def sources():
    result=preceding.sources()
    name='linux-kernel/design/retained-entry-native-qualification.md'
    result[name]=binding(ROOT/name)['sha256']
    return result


def construction_sources():
    return {k:v for k,v in sources().items() if k not in NONCONSTRUCTION_SOURCES}


def inputs(construction,case):
    built=load(construction)
    assert built['passed'] is built['unchanged_inputs'] is True and built['state']=='finished'
    assert built['exit_code']==built['new_vm_runs']==0
    assert built['excluded_nonconstruction_sources']==sorted(NONCONSTRUCTION_SOURCES)
    assert built['source_hashes_before']==built['source_hashes_after']==construction_sources()
    checked(built['log']);build=(ROOT/built['candidates'][str(CASES[case])]).resolve()
    assert build.is_relative_to(CACHE.resolve())
    data,metadata=read_artifacts(build);static=inspect_storage(data,metadata)
    assert static['site']['retained_case']==CASES[case]
    c,p=metadata['contract'],metadata['plan'];own=load(build/'image-backing-bindings.json');owners=load(build/'root-backing-owners.json')
    assert own==p['bindings'] and own['root_object_sha256']==sha((build/'root.o').read_bytes())
    source=check_inputs(c,(build/'root.t').read_bytes(),(build/'root.o').read_bytes())
    ctor=load(build/(ROLE+'-component.json'));runtime=load(build/(RUNTIME+'-component.json'));adapter=load(build/(ADAPTER+'-component.json'))
    assert ctor['acyclic'] is True and ctor['conservative_stack_bytes']<=8192
    assert ctor['object_sha256']==sha((build/(ROLE+'.o')).read_bytes())
    assert ctor['returned_content']==c['returned_content'] and ctor['returned_record_adoption']==c['returned_adoption']
    assert ctor['calls']['p.r.check']==['p.park','p.r.observe']
    assert runtime['acyclic'] is True and runtime['qualification_role']==RUNTIME and adapter['qualification_role']==ADAPTER
    assert runtime['object_sha256']==sha((build/(RUNTIME+'.o')).read_bytes())
    assert adapter['object_sha256']==sha((build/(ADAPTER+'.o')).read_bytes())
    assert runtime['retained_native']==c['retained_native'] and runtime['predicate_shared_memory_access'] is False
    assert runtime['returned_view']['record_lookup'] is False and runtime['phase_selection']['returned_terminal_admission'] is False
    combined=runtime['conservative_stack_bytes']+adapter['adapter_stack_bytes']
    assert c['entry_anchor']['combined_runtime_stack_bytes']==combined<=3968
    assert adapter['raw_anchor_only'] is True and adapter['record_lookup'] is False
    roles=[row['role'] for row in metadata['linked']]
    for role in [ROLE,RUNTIME,ADAPTER,VECTOR_ROLE]:assert roles.count(role)==1
    for role in ['boot-domain-retained-fault-entry','boot-domain-anchored-fault-entry',
        'boot-domain-returned-qualification-runtime','boot-domain-record-reentry-runtime']:
        assert role not in roles
    import boot_domain_record_reentry as old
    for function,args in [(old.inspect_storage,(data,metadata)),(old.anchor_vectors,(data['kernel'],c))]:
        try:function(*args)
        except AssertionError:pass
        else:raise AssertionError('preceding guard accepted retained-entry candidate')
    site=static['site'];vectors=anchor_vectors(data['kernel'],c);symbols=vectors['runtime']
    stack=[row for row in metadata['boot_binding']['roles'] if row['role']=='bootstrap-stack'];assert len(stack)==1
    from inactive_image_tables import page_count
    adopt=owned_functions(data['kernel'],ROLE,['p.r.observe','p.r.adopt','p.r.word','p.r.view',
        'p.r.ram','p.park','p.r.phase.initialize','p.r.phase.observe'])
    profile=dict(bindings=own,pages=page_count(p['layout']),tables=True,retained=True,startup_storage=True,
        participant_backing=True,layout=p['layout'],component=load(build/'image-tables-domain-component.json'),
        active_owners=owners,participant_contract=c['continuation']['backing'],boot_contract=metadata['boot_binding'],
        process_entry=site['producer']['process'],source_lowering=True,provider_selection=0,
        producer=site['producer'],application=None,adoption_sites=adopt,returned_region=c['returned_resource']['region'],
        controller_region=dict(start=site['producer']['context']['base'],bytes=624),writer_selection=0,writer_observe=site['writer_observe'],
        returned_case=1,anchor_fault=site['anchor_fault'],anchor_vector=vectors['vector6'],anchor_observe=vectors['observer']['address'],
        view_snapshot=symbols['e.snapshot']['address'],view_observe=symbols['e.observe']['address'],
        selection_observe=symbols['r.observe']['address'],terminal_observe=symbols['t.observe']['address'],
        record_input=symbols['d.record']['address'],writer_stack_start=stack[0]['start'],writer_stack_end=stack[0]['end'],
        writer_restore_return=None,retained_case=CASES[case],reentry_fault=vectors['reentry_fault'],
        retained_compiled_entry=vectors['entry']['address'],retained_copy_return=vectors['copy_return'],retained_stop=vectors['stop']['address'])
    program=compose(profile,ROOT/'linux-kernel/tools/user-memory');ast.parse(program['prefix']+program['program'])
    reference=load(ROOT/'linux-kernel/tools/user-memory/results/stage-4-record-reentry.json');preserved={}
    for old_case,path in built['preserved'].items():
        previous=ROOT/path;preserved[old_case]={name:binding(previous/name) for name in ['kernel.elf','bzImage']}
        for name,actual in preserved[old_case].items():
            expected=reference['cases'][old_case]['artifacts'][name]
            assert all(actual[k]==expected[k] for k in ['sha256','bytes'])
    return dict(build=build,raw=data,metadata=metadata,static=static,owners=owners,program=program,source=source,
        constructor=ctor,runtime=runtime,adapter=adapter,vectors=vectors,preserved=preserved,
        stack_access=inspect_adapter_stack_accesses((build/(ADAPTER+'-disassembly.stdout.log')).read_text()))


def function_fingerprint(blob,name):
    parsed=reader.raw.elf(blob,1);symbol=reader.raw.symbol(parsed,name)
    section=parsed['sections'][symbol['section']];start=section['offset']+symbol['address']-section['address']
    code=blob[start:start+symbol['bytes']];assert len(code)==symbol['bytes']
    references=[]
    for reloc in parsed['sections']:
        if reloc['kind']!=4 or reloc['info']!=symbol['section']:continue
        assert reloc['entry_bytes']==24 and reloc['bytes']%24==0
        table=parsed['sections'][reloc['link']];strings=parsed['sections'][table['link']]
        assert table['kind']==2 and table['entry_bytes']==24 and strings['kind']==3
        for at in range(reloc['offset'],reloc['offset']+reloc['bytes'],24):
            offset,info,addend=struct.unpack_from('<QQq',blob,at);index=info>>32
            assert index*24<table['bytes']
            name_at,kind,_,region,_,_=struct.unpack_from('<IBBHQQ',blob,table['offset']+index*24)
            if kind&15==3:target=parsed['sections'][region]['name']
            else:
                assert name_at<strings['bytes']
                target=blob[strings['offset']+name_at:strings['offset']+strings['bytes']].split(b'\0',1)[0].decode()
            references.append(dict(offset=offset,target=target,addend=addend,kind=info&0xffffffff))
    return dict(bytes=len(code),sha256=sha(code),references=references)


def snapshot(construction,output):
    assert output.is_relative_to(CACHE.resolve());output.mkdir(exist_ok=False)
    resource=resource_group();before=sources();data=inputs(construction,'before-record');build=data['build'];started=time.monotonic()
    result=dict(schema='topal.kernel.retained-native-snapshot/1',passed=False,new_vm_runs=0,native_execution=False,source_hashes_before=before,commands={},
        scope='Actual selected snapshot body on ordinary host arrays; no owner/hardware/stack-transfer authority')
    def save():save_result(output,result,resource)
    def command(label,argv):
        row=dict(argv=['rtk','proxy',*map(str,argv)]);result['commands'][label]=row
        process=subprocess.run(row['argv'],cwd=ROOT,capture_output=True)
        for suffix,payload in [('stdout',process.stdout),('stderr',process.stderr)]:
            path=output/(label+'.'+suffix);path.write_bytes(payload);row[suffix]=binding(path)
        row['exit_code']=process.returncode;save();return process
    save()
    try:
        full=(build/(RUNTIME+'.native.ll')).read_text()
        def function(name):
            header=next(line for line in full.splitlines() if line.startswith('define ') and '@'+name+'(' in line)
            begin=full.index(header);end=begin+full[begin:].index('\n}\n')+3
            value=full[begin:end]
            return value.replace('define internal','define',1) if name=='e.snapshot' else value
        declaration=next(line for line in full.splitlines() if line.startswith('@topal_x86_participant_slots_v1 = '))
        assert declaration=='@topal_x86_participant_slots_v1 = external dso_local global [73728 x i64]'
        text=declaration+'\n'+function('d.local')+'\n'+function('e.snapshot')+'\n'
        assert ' asm ' not in text and text.count('%w11,1792')==text.count('to i64),32584')==1
        if os.environ.get('TOPAL_LLVM_TOOLS'):directory=Path(os.environ['TOPAL_LLVM_TOOLS'])
        elif os.environ.get('LLVM_SYS_220_PREFIX'):directory=Path(os.environ['LLVM_SYS_220_PREFIX'])/'bin'
        else:
            probe=command('rust-sysroot',['rustc','--print','sysroot']);assert probe.returncode==0
            directory=Path(probe.stdout.decode().strip())/'lib/rustlib/x86_64-unknown-linux-gnu/bin'
        llc=directory/'llc';assert llc.is_file()
        selected=load(build/(RUNTIME+'-llc.command.json'));assert selected['exit_code']==0
        assert Path(selected['argv'][0]).resolve()==llc.resolve()
        version=command('llc-version',[llc,'--version']);assert version.returncode==0 and re.search(rb'LLVM version 22\.',version.stdout)
        source=output/'snapshot.c';source.write_text(r'''#include <stdint.h>
#include <stdio.h>
uint64_t topal_x86_participant_slots_v1[73728] __attribute__((aligned(4096)));
extern _Bool snapshot(uint64_t,uint64_t,uint64_t,const uint64_t *) __asm__("e.snapshot");
int main(void){
 uintptr_t base=(uintptr_t)topal_x86_participant_slots_v1;uint64_t root=0x400000,frame=base+32584;
 uint64_t context[]={0x80010011,root,32,0xd00,base+12288,base+20480,48,63,4095,16,0,2};unsigned cases=0;
 if(!snapshot(6,frame,root,context)){return 1;}cases++;
 context[11]^=1;if(!snapshot(6,frame,root,context)){return 2;}context[11]^=1;cases++;
 uint64_t wrong[]={0,base+32712,frame+8};
 for(unsigned i=0;i<3;i++){if(snapshot(6,wrong[i],root,context)){return 3;}cases++;}
 if(snapshot(2,frame,root,context)){return 4;}cases++;
 context[1]=root+1;if(snapshot(6,frame,root+1,context)){return 4;}cases++;
 context[1]=0;if(snapshot(6,frame,0,context)){return 4;}cases++;context[1]=root;
 for(unsigned i=0;i<12;i++){
  uint64_t change=i==11?1024:1;context[i]^=change;
  if(snapshot(6,frame,root,context)){return 5;}cases++;context[i]^=change;
 }
 printf("{\"passed\":true,\"cases\":%u,\"accepted\":2,\"rejected\":18}\n",cases);return 0;
}
''')
        reference=function_fingerprint((build/(RUNTIME+'.o')).read_bytes(),'e.snapshot')
        variants=[('actual',text),('old-frame',text.replace('to i64),32584','to i64),32712',1)),
            ('reversed-frame',text.replace('%frame_ok = icmp eq','%frame_ok = icmp ne',1)),
            ('ignored-critical-flags',text.replace('%w11,1792','%w11,0',1))]
        controls=[]
        for label,body in variants:
            llvm=output/(label+'.ll');llvm.write_text(body);object=output/(label+'.o');exe=output/label
            flags=['-filetype=obj','-O2','-mcpu=x86-64','-mtriple=x86_64-unknown-linux-gnu','-relocation-model=static',
                '-mattr=-mmx,-sse,-sse2,-avx,-avx2','--frame-pointer=all','-stack-size-section','-function-sections','--disable-tail-calls']
            assert command(label+'-compile',[llc,*flags,llvm,'-o',object]).returncode==0
            if label=='actual':assert function_fingerprint(object.read_bytes(),'e.snapshot')==reference
            assert command(label+'-link',['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-fno-pie','-no-pie',source,object,'-o',exe]).returncode==0
            process=command(label+'-run',[exe])
            if label=='actual':
                assert process.returncode==0;result['host_summary']=json.loads(process.stdout)
                assert result['host_summary']==dict(passed=True,cases=20,accepted=2,rejected=18)
            else:assert process.returncode in [1,2,3,4,5];controls.append(label)
        result.update(selected_function=reference,executed_negative_controls=controls,
            source_inputs=dict(runtime_llvm=binding(build/(RUNTIME+'.native.ll')),runtime_object=binding(build/(RUNTIME+'.o'))),
            exact_selected_body_and_references=True,source_hashes_after=sources())
        result['unchanged_inputs']=before==result['source_hashes_after'];assert result['unchanged_inputs'];result['passed']=True
    except BaseException:result['error']=traceback.format_exc()
    result['seconds']=time.monotonic()-started;result['artifacts']={p.name:binding(p) for p in output.iterdir() if p.is_file() and p.name!='qualification.json'}
    save();print(json.dumps({k:result.get(k) for k in ['passed','error','seconds','resources']},indent=2))
    raise SystemExit(0 if result['passed'] else 1)


def snapshot_proof(path,data):
    proof=load(path)
    assert proof['schema']=='topal.kernel.retained-native-snapshot/1'
    assert proof['passed'] is proof['unchanged_inputs'] is proof['exact_selected_body_and_references'] is True
    assert proof['new_vm_runs']==0 and proof['native_execution'] is False
    assert proof['source_hashes_before']==proof['source_hashes_after']==sources()
    assert proof['host_summary']==dict(passed=True,cases=20,accepted=2,rejected=18)
    assert proof['executed_negative_controls']==['old-frame','reversed-frame','ignored-critical-flags']
    for fact in [*proof['artifacts'].values(),*proof['source_inputs'].values()]:checked(fact)
    assert function_fingerprint((data['build']/(RUNTIME+'.o')).read_bytes(),'e.snapshot')==proof['selected_function']
    return proof


def preflight(construction,case,output,snapshot_path):
    assert output.is_relative_to(CACHE.resolve());output.mkdir(exist_ok=False)
    before=sources();data=inputs(construction,case);build=data['build']
    snapshot_proof(snapshot_path,data)
    names=['kernel.elf','bzImage','root.t','root.o','boot-domain-contract.json','image-tables-plan-binding.json',
        'image-backing-bindings.json','root-backing-owners.json','private-image-binding.json','linked-inputs.json',
        'kernel-image-boot-binding.json','image-tables-domain.o','linked-inputs/image-tables-domain.o','image-tables-domain.ll',
        VECTOR_ROLE+'.o',VECTOR_ROLE+'-component.json',ADAPTER+'-disassembly.stdout.log',RUNTIME+'.native.ll',RUNTIME+'-llc.command.json']
    names += [role+suffix for role in [ROLE,RUNTIME,ADAPTER] for suffix in ['.ll','.o','-component.json']]
    for key in ['prefix','program']:(output/(key+'.py')).write_text(data['program'][key])
    assert before==sources()
    proof=dict(passed=True,new_vm_runs=0,case=case,construction=binding(construction),source_hashes=before,snapshot=binding(snapshot_path),
        artifacts={name:binding(build/name) for name in names},preserved_images=data['preserved'],build=str(build.relative_to(ROOT)),
        static=data['static'],source_inputs=data['source'],constructor=data['constructor'],runtime=data['runtime'],adapter=data['adapter'],
        vectors=data['vectors'],stack_access=data['stack_access'],observer_prefix=binding(output/'prefix.py'),
        observer_body=binding(output/'program.py'),program_sha256=data['program']['program_sha256'],public_initialization=False,
        invariant_review=dict(risk='high',single_agent=True,independent_review=False,retained_bytes=3968,landing_bytes=128,
            complete_stack_bytes=data['metadata']['contract']['entry_anchor']['combined_runtime_stack_bytes'],
            exact_final_vector_dispatch_copy=True,complete_current_owner_checks_preserved=True,
            pure_diagnostic_predicates=True,second_compiled_entry_refused=True,
            early_asynchronous_copy_window_qualified=False,full_domain_failure_qualified=False))
    (output/'qualification.json').write_text(json.dumps(proof,indent=2,sort_keys=True)+'\n')
    print(json.dumps(dict(passed=True,new_vm_runs=0,case=case,build=proof['build'])))


def run(proof_path,output):
    proof=load(proof_path);assert proof['passed'] is True and proof['source_hashes']==sources()
    data=inputs(checked(proof['construction']),proof['case'])
    snapshot_proof(checked(proof['snapshot']),data)
    assert data['static']==proof['static'] and data['program']['program_sha256']==proof['program_sha256']
    assert checked(proof['observer_prefix']).read_text()==data['program']['prefix']
    assert checked(proof['observer_body']).read_text()==data['program']['program']
    for fact in proof['artifacts'].values():checked(fact)
    for images in proof['preserved_images'].values():
        for fact in images.values():checked(fact)
    assert output.is_relative_to(CACHE.resolve()) and re.fullmatch(r'retained-native-'+re.escape(proof['case'])+r'-native-[1-9][0-9]*',output.name)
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
                input_scope='source-built workload inside the owned two-CPU retained-frame qualification VM',
                completion_scope='actual same-IST rejection, retained lower stack and exact original publication state')
        finally:sys.argv,harness.GDB_PROGRAM=old_argv,old_program
        result['new_vm_runs']=1;observed=load(work/'observations.json')
        def read(name):
            path=work/name
            return path.read_bytes() if path.is_file() else (data['build']/name).read_bytes()
        def replay(candidate):return inspect_native(candidate,data['metadata']['contract'],data['raw']['kernel'],data['static']['site'],read,
            layout=data['metadata']['plan']['layout'],boot_contract=data['metadata']['boot_binding'],owners=data['owners'])
        result['native_summary']=replay(observed);result['saved_record_controls']=controls(observed,replay)
        from boot_domain_provider_controls import inspect_halt_session,inspect_halt_controls
        halt=load(work/'post-detach-halt.json');result['halt']=inspect_halt_session(halt);result['halt_controls']=inspect_halt_controls(halt)
        result['evidence']={path.name:binding(path) for path in work.iterdir() if path.is_file()};result['passed']=True
    except BaseException:result['error']=traceback.format_exc()
    result.update(seconds=time.monotonic()-started,source_hashes_after=sources())
    result['unchanged_inputs']=result['source_hashes_before']==result['source_hashes_after'];result['passed'] &= result['unchanged_inputs']
    save();print(json.dumps({k:result.get(k) for k in ['passed','case','new_vm_runs','seconds','error','resources']},indent=2))
    raise SystemExit(0 if result['passed'] else 1)


def construct(output):
    assert output.is_relative_to(CACHE.resolve());output.mkdir(exist_ok=False)
    resource=resource_group();before=construction_sources();started=time.monotonic()
    result=dict(passed=False,state='running',new_vm_runs=0,source_hashes_before=before,
        excluded_nonconstruction_sources=sorted(NONCONSTRUCTION_SOURCES),scope='Construction only; complete reader/observer qualification remains required')
    env={k:v for k,v in os.environ.items() if not k.startswith('TOPAL_TEST_') and k!='TOPAL_PINNED_STATIC_USER_IMAGE'}
    env.update(RUST_MIN_STACK='16777216',RUST_TEST_THREADS='1',PYTHONDONTWRITEBYTECODE='1',CARGO_PROFILE_TEST_DEBUG='0',
        CARGO_PROFILE_DEV_DEBUG='0',CARGO_INCREMENTAL='0',CARGO_PROFILE_TEST_CODEGEN_UNITS='256')
    argv=['rtk','proxy','cargo','test','-p','topal-compiler','--lib','--locked','-j1',
        'systems_boot_image::domain_failure::retained_native::tests::retained_native_constructs_four_candidates_and_preserves_preceding_images',
        '--','--exact','--ignored','--test-threads=1','--nocapture']
    result['argv']=argv
    def save():save_result(output,result,resource)
    save()
    try:
        log=output/'construction.log'
        with log.open('w') as stream:process=subprocess.run(argv,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT)
        result.update(exit_code=process.returncode,log=binding(log));assert process.returncode==0
        text=log.read_text();built=re.findall(r'retained native build-only (\d): ([^\n]+)',text)
        preserved=re.findall(r'retained native preserved (\S+): ([^\n]+)',text)
        assert len(built)==4 and {k for k,_ in built}=={'0','1','2','3'}
        assert len(preserved)==3 and {k for k,_ in preserved}=={'before-record','partial-record','before-ack'}
        result['candidates']={k:Path(p).resolve().relative_to(ROOT).as_posix() for k,p in built}
        result['preserved']={k:Path(p).resolve().relative_to(ROOT).as_posix() for k,p in preserved}
        result['source_hashes_after']=construction_sources();result['unchanged_inputs']=before==result['source_hashes_after'];assert result['unchanged_inputs']
        events=dict((k,int(v)) for k,v in (row.split() for row in (resource/'memory.events').read_text().splitlines()))
        assert all(events[k]==0 for k in ['oom','oom_kill','oom_group_kill']);result['passed']=True
    except BaseException:result['error']=traceback.format_exc()
    result.update(state='finished',seconds=time.monotonic()-started);save()
    print(json.dumps({k:result.get(k) for k in ['passed','error','seconds','resources']},indent=2))
    raise SystemExit(0 if result['passed'] else 1)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('construct');p.add_argument('output',type=Path)
    p=sub.add_parser('snapshot');p.add_argument('construction',type=Path);p.add_argument('output',type=Path)
    p=sub.add_parser('preflight');p.add_argument('construction',type=Path);p.add_argument('case',choices=CASES);p.add_argument('output',type=Path);p.add_argument('--snapshot',type=Path,required=True)
    p=sub.add_parser('run');p.add_argument('proof',type=Path);p.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.command=='construct':construct(args.output.resolve())
    elif args.command=='snapshot':snapshot(args.construction.resolve(),args.output.resolve())
    elif args.command=='preflight':preflight(args.construction.resolve(),args.case,args.output.resolve(),args.snapshot.resolve())
    else:run(args.proof.resolve(),args.output.resolve())
