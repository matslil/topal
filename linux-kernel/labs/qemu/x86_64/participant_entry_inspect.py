"""Read-only observations of the explicit terminal two-CPU entry experiment."""
import json
from pathlib import Path
import sys

import frame_root_inspect as harness
import image_backing_inspect
import topal_gate

ENTRY_HELPERS = r'''
class EntryObservation(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_entry_experiment_observe_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            kind,slot=reg('rdi'),reg('rsi')
            assert kind in range(7)
            rows=observed.setdefault('entry_events',[])
            assert len(rows)<16
            label='entry-'+str(len(rows))
            thread=gdb.selected_thread()
            row=dict(kind=kind,slot=slot,thread=thread.num,ptid=list(thread.ptid),
                registers={n:reg(n) for n in ['cr0','cr3','cr4','cs','rip','rsp','eflags']},
                entry_journal=words(address('topal_x86_entry_experiment_v1'),128),
                backing=capture_participant_backing(label),startup=capture_startup(label),
                processor_registers=words(address('topal_x86_boot_processors_v1'),128),cpus=[])
            row['frame_context']=words(address('topal_x86_frame_context_v1'),4)
            assert row['frame_context']==observed['phases'][3]['context']
            row['ordinary_banks']=[]
            token_base=address('topal_x86_frame_root_tokens_v1')
            for index,owner in enumerate(extent_owners):
                previous=observed['phases'][3]['banks'][index]
                token=words(token_base+owner['slot']*24,3)
                assert token==previous['token']
                record=words(address('topal_x86_frame_registry_v1')+token[2]*64,8)
                assert record==previous['record']
                cells=words(address('topal_x86_frame_table_v1')+128+record[2]*24,record[3]*3)
                assert cells==previous['cells']
                data=memory(previous['base'],previous['bytes'])
                path='entry-'+str(len(rows))+'-ordinary-'+str(index)+'.bin'
                with open(os.path.join(os.path.dirname(observation_path),path),'wb') as f:f.write(data)
                row['ordinary_banks'].append(dict(token=token,record=record,cells=cells,
                    start=previous['base'],bytes=len(data),file=path,sha256=hashlib.sha256(data).hexdigest()))
            for cpu in gdb.selected_inferior().threads():
                cpu.switch()
                row['cpus'].append(dict(thread=cpu.num,ptid=list(cpu.ptid),
                    registers={n:reg(n) for n in ['cr0','cr3','cr4','cs','rip','rsp','eflags']},
                    monitor=monitor_registers()))
            thread.switch()
            rows.append(row)
            print('PARTICIPANT_ENTRY_EVENT',kind,slot,thread.num,flush=True)
            failures=sum(r['kind']==6 for r in rows)
            terminal=kind==5 or kind==6 and (profile['entry_mode']!=2 or failures==2)
            if terminal:
                observed['passed']=(kind==5 if profile['entry_mode']==0 else kind==6)
                observed['terminal_entry_experiment']=True
                observed['source_continuation_executed']=False
            with open(observation_path,'w') as f:json.dump(observed,f,indent=2)
            return terminal
        except Exception:fail()
'''


def main():
    build = Path(sys.argv[1]).resolve()
    assert build.is_relative_to(topal_gate.LINUX_KERNEL.resolve())
    group = next(line.split(':', 2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines()
                 if line.startswith('0::'))
    resources = Path('/sys/fs/cgroup') / group.lstrip('/')
    assert 'topal-bounded-' in group and (resources / 'memory.swap.max').read_text().strip() == '0'
    plan = json.loads((build/'image-tables-plan-binding.json').read_text())
    entry = json.loads((build/'participant-entry-contract.json').read_text())
    binding = json.loads((build/'private-image-binding.json').read_text())
    kernel = topal_gate.digest(build/'kernel.elf')
    assert entry['kernel_sha256'] == plan['kernel_sha256'] == binding['layout']['kernel_sha256'] == kernel
    assert plan['layout'] == binding['layout']
    assert all(plan[name] is True for name in ['retained','startup_storage','participant_backing','entry_experiment','matched_final_partition_and_template'])
    assert entry['terminal'] is True and entry['source_continuation_executed'] is False
    assert entry['public_source_initialization'] is entry['production_qualified'] is False
    assert type(entry['mode']) is int and entry['mode'] in [0,1,2]
    owners = json.loads((build/'image-backing-bindings.json').read_text())
    assert owners == plan['bindings'] and owners['root_object_sha256'] == topal_gate.digest(build/'root.o')
    component = json.loads((build/'image-tables-component.json').read_text())
    native_component = json.loads((build/'participant-entry-component.json').read_text())
    assert component['object_sha256'] == topal_gate.digest(build/'image-tables.o')
    assert native_component['object_sha256'] == topal_gate.digest(build/'participant-entry.o')
    assert component['combined_boot_stack_bytes'] <= 8192 and native_component['conservative_stack_bytes'] <= 8192
    assert component['acyclic'] is native_component['acyclic'] is True
    boot_contract = json.loads((build/'kernel-image-boot-binding.json').read_text())
    assert boot_contract['kernel_sha256'] == kernel and boot_contract['boot_image_sha256'] == topal_gate.digest(build/'bzImage')
    sys.path.insert(0,str(topal_gate.LINUX_KERNEL/'tools/user-memory'))
    from inactive_image_tables import page_count
    profile = dict(bindings=owners,pages=page_count(plan['layout']),tables=True,retained=True,
        startup_storage=True,participant_backing=True,layout=plan['layout'],component=component,
        active_owners=json.loads((build/'root-backing-owners.json').read_text()),
        participant_contract=entry['backing'],boot_contract=boot_contract,entry_mode=entry['mode'])
    result = dict(passed=False,native_execution_attempted=False,actual_secondary_entry=False,
        source_continuation_executed=False,production_qualified=False,kernel_sha256=kernel,
        scope='Terminal native entry and acknowledgment; all owners retained; ordinary source continuation excluded')
    try:
        result['qemu_version'] = topal_gate.verify_host()
        from boot_processors_inspect import GDB_HELPERS as PROCESSORS
        from boot_startup_storage_inspect import GDB_HELPERS as STARTUP
        from participant_backing_inspect import GDB_HELPERS as BACKING
        from processor_monitor import GDB_HELPERS as MONITOR
        assert STARTUP.count('RetainedEvent()') == 1
        prefix = (f'profile={profile!r}\nimport sys\nsys.path.insert(0,{str(topal_gate.LINUX_KERNEL/"tools/user-memory")!r})\n'
            'from inactive_image_tables import encode as table_encode\n'+PROCESSORS+BACKING+MONITOR+
            STARTUP.replace('RetainedEvent()','EntryObservation()')+ENTRY_HELPERS)
        # All ordinary preparation checks are retained. The freed startup
        # observation slot becomes the entry breakpoint; at most four are live.
        harness.GDB_PROGRAM = image_backing_inspect.PROGRAM
        result['native_execution_attempted'] = True
        harness.main(work_name='participant-entry-native',program_prefix=prefix,
            expect_backing=False,guest_timeout_seconds=180,
            completion_scope='terminal participant-entry experiment; complete owners retained')
        observed = json.loads((build/'participant-entry-native/observations.json').read_text())
        from participant_entry import inspect
        result.update(inspect(observed,entry,plan['layout'],(build/'kernel.elf').read_bytes(),
            lambda path:(build/'participant-entry-native'/path).read_bytes()))
        result['observations'] = 'participant-entry-native/observations.json'
        result['passed'] = True
    finally:
        result['resources'] = {name:(resources/name).read_text().strip() for name in
            ['memory.max','memory.swap.max','memory.peak','memory.events']}
        (build/'participant-entry-observations.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
