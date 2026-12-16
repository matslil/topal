"""Read-only pilot for the explicit retained-domain VM image.

This pilot checks healthy continuation. It does not certify failure handling,
terminal participation, halted state, or public source initialization.
"""
import json
from pathlib import Path
import sys

import frame_root_inspect as harness
import image_backing_inspect
import topal_gate


GDB_HELPERS = r'''
def domain_context():
    return dict(registers={n:reg(n) for n in ['rsp','rbx','rbp','r12','r13','r14','r15','cr0','cr3','cr4','cs','ss','ds']},
                monitor=monitor_registers())

def capture_domain(label):
    row=dict(journal=words(address('topal_x86_boot_domain_failure_v1'),256),
             entry=words(address('topal_x86_entry_experiment_v1'),128),
             bridge=words(address('topal_x86_participant_continuation_bridge_v1'),16),
             backing=capture_participant_backing(label),cpus=[],
             frame_context=words(address('topal_x86_frame_context_v1'),4),
             clock=dict(config=words(0xfed00010,1)[0],counter=words(0xfed000f0,1)[0]))
    thread=gdb.selected_thread()
    for cpu in gdb.selected_inferior().threads():
        cpu.switch()
        row['cpus'].append(dict(ptid=list(cpu.ptid),monitor=monitor_registers()))
    thread.switch()
    return row

class DomainAbort(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_domain_abort_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            observed['domain_failure']=dict(reason=reg('rdi'),state=capture_domain('failure'))
            observed['passed']=False
            with open(observation_path,'w') as f:json.dump(observed,f,indent=2)
            return True
        except Exception:fail()

class DomainEntry(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_participant_continuation_call_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            rows=observed.setdefault('domain_calls',[])
            operation=reg('rdi')
            expected=[0,1,1] if profile.get('source_lowering') else [0,1]
            assert len(rows)<len(expected) and operation==expected[len(rows)] and reg('eflags')&0x700==0
            row=dict(operation=operation,before=domain_context(),state_before=capture_domain('before-'+str(len(rows))))
            if profile.get('source_lowering'):
                row['return_pc']=words(reg('rsp'),1)[0]
                row['ordinal']=len(rows)
            if operation==0:
                boot=words(address('topal_x86_image_boot_observation_v1'),128)
                observed['original_gdt']=memory(boot[9],48).hex()
                observed['original_idt']=memory(boot[11],4096).hex()
                boot_read_breakpoint.enabled=False
                self.failure=DomainAbort()
            rows.append(row)
            self.enabled=False
            DomainReturn(self,row)
            return False
        except Exception:fail()

class DomainReturn(gdb.Breakpoint):
    def __init__(self,entry,row):
        super().__init__('*topal_x86_participant_continuation_return_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
        self.entry,self.row=entry,row
    def stop(self):
        try:
            row=self.row
            row['after']=domain_context()
            assert row['before']['registers']==row['after']['registers']
            assert reg('rax')==1 and reg('eflags')&0x700==0
            operation=row['operation']
            ordinal=row.get('ordinal',operation)
            row['state_after']=capture_domain('after-'+str(ordinal))
            state=row['state_after']
            assert state['entry'][0]==8590131204 and state['entry'][1]==0
            assert state['bridge']==[0,0,operation,ordinal+1,1]+[0]*11
            assert state['journal'][0:9]==[1,0,1,2,3,0,0,0,100000000]
            assert state['journal'][12]==1
            self.enabled=False
            if profile.get('source_lowering') and ordinal==0:
                self.entry.enabled=True
            elif ordinal==(1 if profile.get('source_lowering') else 0):
                if profile.get('userspace_fault'):
                    DomainUserEntry()
                else:
                    self.entry.failure.enabled=False
                    self.entry.enabled=True
                    RetainedEvent()
            with open(observation_path,'w') as f:json.dump(observed,f,indent=2)
            return False
        except Exception:fail()
'''


def main(*, fault=False, work_name=None, verify_halt=False, userspace=False, reject_context=False):
    build = Path(sys.argv[1]).resolve()
    assert build.is_relative_to((topal_gate.LINUX_KERNEL/'.cache/x86_64').resolve())
    def load(name):
        return json.loads((build/name).read_text())
    contract = load('boot-domain-contract.json')
    plan = load('image-tables-plan-binding.json')
    binding = load('private-image-binding.json')
    kernel = topal_gate.digest(build/'kernel.elf')
    assert contract['schema'] == 'topal.boot-domain.x86_64/1'
    assert contract['kernel_sha256'] == plan['kernel_sha256'] == binding['layout']['kernel_sha256'] == kernel
    assert plan['layout'] == binding['layout'] and plan['domain_failure'] is True
    assert contract['public_source_initialization'] is contract['production_qualified'] is False
    assert contract.get('mode',0) == (3 if reject_context else 2 if userspace else 1 if fault else 0)
    assert not reject_context or fault and not userspace
    assert not userspace or fault
    assert not verify_halt or fault
    constructor = 'boot-domain-user-constructor' if userspace else 'boot-domain-constructor'
    for role in ['image-tables-domain',constructor,'boot-domain-runtime','participant-continuation-bridge']:
        component = load(role+'-component.json')
        assert component['object_sha256'] == topal_gate.digest(build/(role+'.o'))
    owners = load('image-backing-bindings.json')
    assert owners == plan['bindings'] and owners['root_object_sha256'] == topal_gate.digest(build/'root.o')
    boot = load('kernel-image-boot-binding.json')
    assert boot['kernel_sha256'] == kernel and boot['boot_image_sha256'] == topal_gate.digest(build/'bzImage')
    sys.path.insert(0,str(topal_gate.LINUX_KERNEL/'tools/user-memory'))
    from inactive_image_tables import page_count
    from boot_image_binding import symbols
    process = 'topal_x86_systems_static_image_process_enter'
    profile = dict(bindings=owners,pages=page_count(plan['layout']),tables=True,retained=True,
        startup_storage=True,participant_backing=True,layout=plan['layout'],
        component=load('image-tables-domain-component.json'),active_owners=load('root-backing-owners.json'),
        participant_contract=contract['continuation']['backing'],boot_contract=boot,
        process_entry=symbols((build/'kernel.elf').read_bytes(),[process])[process])
    profile['userspace_fault'] = userspace
    profile['context_rejection'] = reject_context
    profile['source_lowering'] = bool(contract.get('source_lowering'))
    if profile['source_lowering']:
        assert plan['source_operations_lowered'] is True
        from boot_participant_source_lowering import check_inputs
        check_inputs(contract,(build/'root.t').read_bytes(),(build/'root.o').read_bytes())
    if userspace:
        source = load('source-component.json')
        assert source['mode'] == 'boot-domain'
        profile['user_probe'] = source['boot_domain']
    from boot_processors_inspect import GDB_HELPERS as PROCESSORS
    from boot_startup_storage_inspect import GDB_HELPERS as STARTUP
    from participant_backing_inspect import GDB_HELPERS as BACKING
    from retained_tables_inspect import GDB_HELPERS as RETAINED
    from processor_monitor import GDB_HELPERS as MONITOR
    assert STARTUP.count('RetainedEvent()') == 1
    selected_helpers = GDB_HELPERS
    if fault:
        from boot_domain_fault_inspect import helpers
        selected_helpers = helpers(selected_helpers,context_rejection=reject_context)
    prefix = (f'profile={profile!r}\nimport sys\nsys.path.insert(0,{str(topal_gate.LINUX_KERNEL/"tools/user-memory")!r})\n'
        'from inactive_image_tables import encode as table_encode\n'+PROCESSORS+BACKING+RETAINED+MONITOR+
        STARTUP.replace('RetainedEvent()','DomainEntry()')+selected_helpers)
    assert image_backing_inspect.PROGRAM.count('if tables: BootRead()') == 1
    harness.GDB_PROGRAM = image_backing_inspect.PROGRAM.replace('if tables: BootRead()',
        'if tables: boot_read_breakpoint=BootRead()')
    topal_gate.verify_host()
    work_name = work_name or ('boot-domain-fault-native' if fault else 'boot-domain-native')
    assert '/' not in work_name and work_name.startswith('boot-domain-')
    harness.main(work_name=work_name,
        program_prefix=prefix,expect_backing=not fault,
        guest_timeout_seconds=600,input_scope='ordinary source-built transfer workload',
        completion_scope=('actual unqualified AP context remains pending' if reject_context else
            'actual AP kernel fault and peer terminal entry' if fault else
            'retained-domain healthy continuation pilot; fault handling unqualified'),
        post_detach_cpu_count=contract['required_members'] if verify_halt else None)
    if fault:
        from boot_domain_fault_inspect import finish as finish_fault
        print(json.dumps(finish_fault(build,work_name=work_name,require_halt=verify_halt),indent=2))
    else:
        print(json.dumps(finish(build),indent=2))


def finish(build):
    """Replay saved healthy observations; this never resumes or alters a VM."""
    contract = json.loads((build/'boot-domain-contract.json').read_text())
    kernel = topal_gate.digest(build/'kernel.elf')
    assert contract['kernel_sha256'] == kernel
    observed = json.loads((build/'boot-domain-native/observations.json').read_text())
    source = bool(contract.get('source_lowering'))
    assert observed['passed'] and [r['operation'] for r in observed['domain_calls']] == ([0,1,1] if source else [0,1])
    assert 'domain_failure' not in observed
    serial = (build/'boot-domain-native/serial.log').read_bytes()
    assert serial.count(b'TOPAL_KERNEL_PROCESS_EXEC_COMMITTED') == 3
    for marker in [b'TOPAL_KERNEL_IMAGE_TABLES_PREPARED',b'TOPAL_KERNEL_IMAGE_TABLES_RETAINED',
            b'TOPAL_KERNEL_IMAGE_RETAINED_TABLES_DISCARDED']:
        assert serial.count(marker) == 1
        serial = serial.replace(marker,b'')
    if source:
        marker=b'TOPAL_BOOT_PARTICIPANTS_ARRIVED'
        assert serial.count(marker)==1
        serial=serial.replace(marker,b'')
    assert serial.count(b'TOPAL_USER_EXTENT_WRITE\n') == 8
    serial = serial.replace(b'TOPAL_USER_EXTENT_WRITE\n',b'')
    topal_gate.verify_process_serial(serial,external=False,process_workload='true')
    sys.path.insert(0,str(topal_gate.LINUX_KERNEL/'tools/user-memory'))
    from boot_domain_healthy import inspect
    replay = inspect(observed,contract,(build/'kernel.elf').read_bytes(),
        lambda path:(build/'boot-domain-native'/path).read_bytes())
    if source:
        from boot_participant_source_lowering import inspect
        replay['source_lowering']=inspect(observed,contract,(build/'kernel.elf').read_bytes())
    result = dict(passed=True,kernel_sha256=kernel,bridge_returns=3 if source else 2,successful_execs=3,
        native_execution=True,failure_qualified=False,public_source_initialization=False,
        production_qualified=False,independent_replay=replay,observations='boot-domain-native/observations.json')
    (build/'boot-domain-observations.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__ == '__main__':
    main()
