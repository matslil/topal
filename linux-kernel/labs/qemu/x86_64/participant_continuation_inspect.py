"""Observe private CPU entry followed by ordinary application execution.

Hardware breakpoints read the guest. They do not patch guest instructions,
registers, memory, firmware, CPU count, or protection settings.
"""
import json
from pathlib import Path
import sys

import frame_root_inspect as harness
import image_backing_inspect
import topal_gate


GDB_HELPERS = r'''
backing_capture_before_continuation = capture_participant_backing
def capture_participant_backing(label):
    row=backing_capture_before_continuation(label)
    row['entry_journal']=words(address('topal_x86_entry_experiment_v1'),128)
    row['bridge_state']=words(address('topal_x86_participant_continuation_bridge_v1'),16)
    row['boot_registers']=words(address('topal_x86_image_boot_observation_v1'),128)
    row['processor_registers']=words(address('topal_x86_boot_processors_v1'),128)
    region=profile['continuation_contract']['continuation_regions']['topal_x86_participant_continuation_snapshot_v1']
    start=address('topal_x86_participant_continuation_snapshot_v1')
    assert start==region['start'] and region['bytes']==617984
    data=memory(start,region['bytes'])
    path='continuation-'+label+'-snapshot.bin'
    with open(os.path.join(os.path.dirname(observation_path),path),'wb') as f:f.write(data)
    row['snapshot']=dict(start=start,bytes=len(data),file=path,sha256=hashlib.sha256(data).hexdigest())
    row['cpus']=[]
    thread=gdb.selected_thread()
    for cpu in gdb.selected_inferior().threads():
        cpu.switch()
        row['cpus'].append(dict(thread=cpu.num,ptid=list(cpu.ptid),
            registers={n:reg(n) for n in ['cr0','cr3','cr4','cs','rip','rsp','eflags']},
            monitor=monitor_registers()))
    thread.switch()
    return row

def continuation_context():
    import re
    monitor=monitor_registers()
    descriptors={name:re.search(r'^'+name+r'\s*=.*$',monitor,re.M).group(0)
                 for name in ['GDT','IDT','TR']}
    efer=re.search(r'\bEFER=([0-9a-fA-F]+)',monitor)
    assert efer
    return dict(thread=gdb.selected_thread().num,
        registers={n:reg(n) for n in ['rsp','rbx','rbp','r12','r13','r14','r15','cr0','cr3','cr4','cs','ss','ds']},
        efer=int(efer.group(1),16),descriptors=descriptors)

class ContinuationEntry(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_participant_continuation_call_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            calls=observed.setdefault('continuation_calls',[])
            operation=reg('rdi')
            assert operation==len(calls)<2 and reg('eflags')&0x700==0
            assert 0x109078<=reg('rsp')<=0x17fff8
            row=dict(operation=operation,before=continuation_context(),
                backing_before=capture_participant_backing('call-'+str(operation)),
                startup_before=capture_startup('call-'+str(operation)))
            calls.append(row)
            self.enabled=False
            if operation==0:
                boot_read_breakpoint.enabled=False
                self.entry_observer=EntryObservation()
            ContinuationReturn(self,row)
            print('PARTICIPANT_CONTINUATION_CALL',operation,flush=True)
            return False
        except Exception:fail()

class ContinuationReturn(gdb.Breakpoint):
    def __init__(self,entry,row):
        super().__init__('*topal_x86_participant_continuation_return_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
        self.entry,self.row=entry,row
    def stop(self):
        try:
            row=self.row
            row['after']=continuation_context()
            assert row['before']==row['after'], 'caller context changed across private CPU entry'
            assert reg('rax')==1 and reg('eflags')&0x700==0
            operation=row['operation']
            row['backing_after']=capture_participant_backing('return-'+str(operation))
            row['startup_after']=capture_startup('return-'+str(operation))
            state=row['backing_after']['bridge_state']
            assert state==[0,0,operation,operation+1,1]+[0]*11
            assert row['backing_after']['entry_journal'][0]==8590131204
            self.enabled=False
            if operation==0:
                self.entry.entry_observer.enabled=False
                self.entry.enabled=True
                RetainedEvent()
            print('PARTICIPANT_CONTINUATION_RETURN',operation,flush=True)
            with open(observation_path,'w') as f:json.dump(observed,f,indent=2)
            return False
        except Exception:fail()
'''


def main():
    build = Path(sys.argv[1]).resolve()
    assert build.is_relative_to(topal_gate.LINUX_KERNEL.resolve())
    group = next(line.split(':', 2)[2] for line in Path('/proc/self/cgroup').read_text().splitlines()
                 if line.startswith('0::'))
    resources = Path('/sys/fs/cgroup') / group.lstrip('/')
    assert 'topal-bounded-' in group and (resources/'memory.swap.max').read_text().strip() == '0'
    def load(name):
        return json.loads((build/name).read_text())
    plan = load('image-tables-plan-binding.json')
    contract = load('participant-continuation-contract.json')
    binding = load('private-image-binding.json')
    kernel = topal_gate.digest(build/'kernel.elf')
    assert contract['schema'] == 'topal.boot-participant-continuation.x86_64/1'
    assert contract['kernel_sha256'] == plan['kernel_sha256'] == binding['layout']['kernel_sha256'] == kernel
    assert plan['layout'] == binding['layout']
    assert all(plan[name] is True for name in ['retained','startup_storage','participant_backing',
        'entry_experiment','participant_continuation','matched_final_partition_and_template'])
    assert contract['terminal'] is contract['source_initialization_certified'] is False
    assert contract['public_source_initialization'] is contract['production_qualified'] is False
    mode=contract['mode']
    assert type(mode) is int and mode in [0,1,2]
    assert contract['source_continuation_expected'] is (mode==0)
    owners = load('image-backing-bindings.json')
    assert owners == plan['bindings'] and owners['root_object_sha256'] == topal_gate.digest(build/'root.o')
    component = load('image-tables-continuation-component.json')
    entry_component = load('participant-continuation-component.json')
    bridge = load('participant-continuation-bridge-component.json')
    for name, record in [('image-tables-continuation',component),('participant-continuation',entry_component),
                         ('participant-continuation-bridge',bridge)]:
        assert record['object_sha256'] == topal_gate.digest(build/(name+'.o'))
    assert component['acyclic'] is entry_component['acyclic'] is True
    assert component['combined_boot_stack_bytes'] <= 8192 and entry_component['conservative_stack_bytes'] <= 8192
    assert component['external_bridge_caller_bytes'] == bridge['caller_stack_bytes'] == 64
    boot = load('kernel-image-boot-binding.json')
    assert boot['kernel_sha256'] == kernel and boot['boot_image_sha256'] == topal_gate.digest(build/'bzImage')
    sys.path.insert(0,str(topal_gate.LINUX_KERNEL/'tools/user-memory'))
    from inactive_image_tables import page_count
    from boot_image_binding import symbols
    process = 'topal_x86_systems_static_image_process_enter'
    profile = dict(bindings=owners,pages=page_count(plan['layout']),tables=True,retained=True,
        startup_storage=True,participant_backing=True,layout=plan['layout'],component=component,
        active_owners=load('root-backing-owners.json'),participant_contract=contract['backing'],
        continuation_contract=contract,boot_contract=boot,entry_mode=mode,
        process_entry=symbols((build/'kernel.elf').read_bytes(),[process])[process])
    result = dict(passed=False,native_execution_attempted=False,source_initialization_certified=False,
        production_qualified=False,kernel_sha256=kernel,
        scope='Private CPU entry and context-preserving return through ordinary exec/exit; public initialization remains refused')
    try:
        result['qemu_version'] = topal_gate.verify_host()
        from boot_processors_inspect import GDB_HELPERS as PROCESSORS
        from boot_startup_storage_inspect import GDB_HELPERS as STARTUP
        from participant_backing_inspect import GDB_HELPERS as BACKING
        from retained_tables_inspect import GDB_HELPERS as RETAINED
        from participant_entry_inspect import ENTRY_HELPERS
        from processor_monitor import GDB_HELPERS as MONITOR
        assert STARTUP.count('RetainedEvent()') == 1
        old_terminal = "terminal=kind==5 or kind==6 and (profile['entry_mode']!=2 or failures==2)"
        assert ENTRY_HELPERS.count(old_terminal) == 1
        entry_helpers = ENTRY_HELPERS.replace(old_terminal,
            "terminal=kind==6 and (profile['entry_mode']!=2 or failures==2)")
        prefix = (f'profile={profile!r}\nimport sys\nsys.path.insert(0,{str(topal_gate.LINUX_KERNEL/"tools/user-memory")!r})\n'
            'from inactive_image_tables import encode as table_encode\n'+PROCESSORS+BACKING+RETAINED+MONITOR+
            STARTUP.replace('RetainedEvent()','ContinuationEntry()')+entry_helpers+GDB_HELPERS)
        assert image_backing_inspect.PROGRAM.count('if tables: BootRead()') == 1
        harness.GDB_PROGRAM = image_backing_inspect.PROGRAM.replace('if tables: BootRead()',
            'if tables: boot_read_breakpoint=BootRead()')
        result['native_execution_attempted'] = True
        harness.main(work_name='participant-continuation-native',program_prefix=prefix,
            expect_backing=mode==0,guest_timeout_seconds=600,input_scope='ordinary source-built transfer workload',
            completion_scope='private CPU entry followed by ordinary application execution and whole inactive-owner retirement')
        native = load('participant-continuation-native/observations.json')
        if mode:
            from participant_continuation import inspect_failure
            result['independent_replay'] = inspect_failure(native,contract,plan['layout'],
                (build/'kernel.elf').read_bytes(),lambda path:(build/'participant-continuation-native'/path).read_bytes())
            serial = (build/'participant-continuation-native/serial.log').read_bytes()
            assert b'TOPAL_KERNEL_STATIC_ELF_INITIAL_RANDOM_DELIVERED_OK' not in serial
            assert b'TOPAL_KERNEL_PROCESS_EXEC_COMMITTED' not in serial
            result.update(passed=True,actual_secondary_entry=True,source_continuation_executed=False,
                successful_execs=0,bridge_returns=0,expected_failure=True,
                late_acknowledgment_rejected=mode==2,observations='participant-continuation-native/observations.json')
            return
        assert native['passed'] and [p['phase'] for p in native['phases']] == list(range(7))
        assert [c['operation'] for c in native['continuation_calls']] == [0,1]
        assert all(c['before'] == c['after'] for c in native['continuation_calls'])
        kinds = sorted(e['kind'] for e in native['entry_events'])
        assert kinds in [[0,1,2,3,5],[0,1,2,3,4,5]]
        assert len({e['thread'] for e in native['entry_events']}) == 2
        serial = (build/'participant-continuation-native/serial.log').read_bytes()
        assert serial.count(b'TOPAL_KERNEL_PROCESS_EXEC_COMMITTED') == 3
        for marker in [b'TOPAL_KERNEL_IMAGE_TABLES_PREPARED',b'TOPAL_KERNEL_IMAGE_TABLES_RETAINED',
                       b'TOPAL_KERNEL_IMAGE_RETAINED_TABLES_DISCARDED']:
            assert serial.count(marker) == 1
            serial = serial.replace(marker,b'')
        assert serial.count(b'TOPAL_USER_EXTENT_WRITE\n') == 8
        serial = serial.replace(b'TOPAL_USER_EXTENT_WRITE\n',b'')
        topal_gate.verify_process_serial(serial,external=False,process_workload='true')
        from participant_continuation import inspect
        result['independent_replay'] = inspect(native,contract,plan['layout'],(build/'kernel.elf').read_bytes(),
            boot,profile['active_owners'],lambda path:(build/'participant-continuation-native'/path).read_bytes())
        result.update(passed=True,actual_secondary_entry=True,source_continuation_executed=True,
            successful_execs=3,checked_console_copies=8,bridge_returns=2,
            observations='participant-continuation-native/observations.json')
    finally:
        result['resources'] = {name:(resources/name).read_text().strip() for name in
            ['memory.max','memory.swap.max','memory.peak','memory.events']}
        (build/'participant-continuation-observations.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
