"""Observe one previously built private provider-failure image in the owned VM.

Build-only qualification, native observation, independent replay and saved-record
controls remain separate. No source/public protection witness is issued.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

import frame_root_inspect as harness
import topal_gate

ROOT = topal_gate.LINUX_KERNEL.parent
CACHE = topal_gate.LINUX_KERNEL / '.cache/x86_64'
LABELS = ['Healthy', 'BootstrapFatal', 'SyscallFatal', 'UnreadySecondary', 'RejectedSyscallContext']


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(path.read_text())


def source_hashes():
    sys.path.insert(0, str(topal_gate.LINUX_KERNEL / 'tools/process-memory'))
    from run_policy_failure import watched
    paths = set(watched())
    paths.update(['docs/systems-profile.md', 'se/requirements.md', 'se/traceability.md',
        'spec/systems-profile.md', 'src/topal-compiler/se-requirements.md',
        'linux-kernel/design/boot-domain-provider-fatal.md', 'linux-kernel/design/decision-register.md'])
    for directory in ['src/topal-language/src', 'src/topal-semantics/src']:
        paths.update(str(path.relative_to(ROOT)) for path in (ROOT / directory).rglob('*.rs'))
    assert 'topal-as-dsl.md' not in paths
    return {path: digest((ROOT / path).read_bytes()) for path in sorted(paths)}


def fixture(build, qualification):
    """Require an actual five-image result and recheck its complete static binding."""
    sys.path.insert(0, str(topal_gate.LINUX_KERNEL / 'tools/user-memory'))
    from boot_domain_process_producer import decode_failure_site, bind_boot_resource, bind_application
    from boot_participant_source_lowering import check_inputs
    build, qualification = build.resolve(), qualification.resolve()
    assert build.is_relative_to(CACHE.resolve()) and qualification.is_relative_to(CACHE.resolve())
    proof = load(qualification)
    assert proof['passed'] is True and proof['unchanged_inputs'] is True
    assert proof['new_vm_runs'] == 0 and proof['native_qualified'] is False
    assert set(proof['cases']) == set(LABELS)
    assert proof['command']['state'] == 'finished' and proof['command']['exit_code'] == 0
    assert proof['command']['test_counts'] == [[1, 0, 0]]
    assert proof['source_hashes_before'] == proof['source_hashes_after']
    assert all(digest((ROOT / path).read_bytes()) == sha for path, sha in proof['source_hashes_after'].items())
    components_path = ROOT / proof['components']['path']
    assert components_path.resolve().is_relative_to(CACHE.resolve())
    assert digest(components_path.read_bytes()) == proof['components']['sha256']
    components = load(components_path)
    assert components['passed'] is components['unchanged_inputs'] is True
    assert all(row['state'] == 'finished' and row['exit_code'] == 0 for row in components['commands'].values())
    contract = load(build / 'boot-domain-contract.json')
    selected = contract['provider_failure']['selection']
    assert type(selected) is int and selected in range(5)
    case = proof['cases'][LABELS[selected]]
    assert case['selection'] == selected and (ROOT / case['build']).resolve() == build
    assert case['static_replay_passed'] is True and case['native_execution'] is False
    for name, binding in case['artifacts'].items():
        assert Path(name).name == name
        data = (build / name).read_bytes()
        assert len(data) == binding['bytes'] and digest(data) == binding['sha256']
    kernel = (build / 'kernel.elf').read_bytes()
    static = load(build / 'provider-fatal-static-binding.json')
    site = decode_failure_site(kernel, contract)
    boot = load(build / 'kernel-image-boot-binding.json')
    resource = bind_boot_resource(site['producer'], boot)
    assert site == static['site'] and resource == static['boot_resource']
    assert digest((build / 'kernel-image-boot-binding.json').read_bytes()) == static['boot_binding_sha256']
    assert digest((build / 'source-component.json').read_bytes()) == static['source_component_sha256']
    assert digest((build / 'linked-inputs.json').read_bytes()) == static['linked_inputs_sha256']
    assert check_inputs(contract, (build / 'root.t').read_bytes(), (build / 'root.o').read_bytes()) == static['source_inputs']
    application = None
    image = (build / 'static-elf-abi-fixture.elf').read_bytes()
    if selected in [2, 4]:
        application = bind_application(image, (build / 'provider-fatal-user-linked.elf').read_bytes(),
            load(build / 'source-component.json'),
            (topal_gate.LINUX_KERNEL / 'labs/qemu/x86_64/user_extent_boot_domain_syscall_cases.c').read_bytes())
    assert application == static['application']
    plan, private = (load(build / name) for name in ['image-tables-plan-binding.json', 'private-image-binding.json'])
    assert plan['layout'] == private['layout'] and plan['layout']['kernel_sha256'] == digest(kernel)
    assert plan['provider_failure'] == selected and plan['source_operations_lowered'] is True
    assert plan['domain_failure'] is plan['participant_continuation'] is plan['retained'] is True
    owners = load(build / 'image-backing-bindings.json')
    assert owners == plan['bindings'] and owners['root_object_sha256'] == digest((build / 'root.o').read_bytes())
    for role, limit in [('boot-domain-syscall-constructor', 8192), ('boot-domain-syscall-runtime', 4096)]:
        info = load(build / (role + '-component.json'))
        assert info['acyclic'] is True and info['conservative_stack_bytes'] <= limit
        assert info['object_sha256'] == digest((build / (role + '.o')).read_bytes())
    return dict(build=build, qualification=qualification, contract=contract, kernel=kernel,
        site=site, boot=boot, resource=resource['resource'], application=application,
        image=image, plan=plan, backing=owners, owners=load(build / 'root-backing-owners.json'))


def profile(inputs):
    from inactive_image_tables import page_count
    from boot_domain_provider_observer import compose
    selected = inputs['site']['selection']
    result = dict(bindings=inputs['backing'], pages=page_count(inputs['plan']['layout']),
        tables=True, retained=True, startup_storage=True, participant_backing=True,
        layout=inputs['plan']['layout'], component=load(inputs['build'] / 'image-tables-domain-component.json'),
        active_owners=inputs['owners'], participant_contract=inputs['contract']['continuation']['backing'],
        boot_contract=inputs['boot'], process_entry=inputs['site']['producer']['process'],
        source_lowering=True, provider_selection=selected, producer=inputs['site']['producer'],
        application=inputs['application'])
    program = compose(result, topal_gate.LINUX_KERNEL / 'tools/user-memory')
    ast.parse(program['prefix'] + program['program'])
    return program


def observer_qualification(path, inputs):
    path = path.resolve()
    assert path.is_relative_to(CACHE.resolve())
    result = load(path)
    assert result['passed'] is result['unchanged_inputs'] is True
    assert result['new_vm_runs'] == 0 and result['native_qualified'] is False
    assert result['models'] == dict(run=16, failures=0, errors=0)
    assert result['source_hashes_before'] == result['source_hashes_after'] == source_hashes()
    assert set(result['cases']) == set(LABELS)
    case = result['cases'][LABELS[inputs['site']['selection']]]
    assert (ROOT / case['build']).resolve() == inputs['build']
    assert case['kernel_sha256'] == digest(inputs['kernel'])
    return path


def finish(inputs, work_name, *, include_controls=True):
    """Replay immutable saved observations; never launch, resume or change a VM."""
    from boot_domain_provider_native import inspect_initial_boot, inspect_healthy, inspect_terminal, inspect_rejected
    from boot_domain_provider_controls import inspect_halt_session, inspect_halt_controls
    build, selected = inputs['build'], inputs['site']['selection']
    work = build / work_name
    observed = load(work / 'observations.json')
    launch = load(work / 'provider-launch.json')
    assert launch['kernel_sha256'] == digest(inputs['kernel'])
    assert launch['qualification_sha256'] == digest(inputs['qualification'].read_bytes())
    assert launch['observer_qualification_sha256'] == digest(inputs['observer_qualification'].read_bytes())
    assert launch['selection'] == selected and launch['source_hashes'] == source_hashes()
    assert launch['qemu_command_sha256'] == digest((work / 'qemu.command.json').read_bytes())
    assert launch['observer_script_sha256'] == digest((work / 'inspect.gdb').read_bytes())

    def read(name):
        assert type(name) is str and Path(name).name == name
        path = (work / name).resolve()
        assert path.is_relative_to(work.resolve())
        return path.read_bytes()

    def replay(candidate, captured_read=read):
        prefix = inspect_initial_boot(candidate, inputs['boot'], inputs['contract'],
            inputs['plan']['layout'], inputs['kernel'], (build / 'bzImage').read_bytes(), captured_read)
        from participant_backing import root_bytes
        root_region = inputs['contract']['continuation']['backing']['regions']['root']
        expected = struct.unpack('<2048Q', root_bytes(root_region['start']))
        backing_captures = []
        for call in candidate['domain_calls']:
            backing_captures.append(call['state_before']['backing'])
            if 'state_after' in call:
                backing_captures.append(call['state_after']['backing'])
        for key in ['provider_abort', 'process_entry', 'application_syscall', 'kernel_failure_site',
                    'early_ap', 'context_rejection']:
            if key in candidate:
                backing_captures.append(candidate[key]['state']['backing'])
        backing_captures.extend(row['state']['backing'] for row in candidate.get('terminal_events', []))
        if selected == 0:
            backing_captures.append(candidate['final_bootstrap']['participant_backing'])
            backing_captures.extend(row['participant_backing'] for row in candidate['retention_events'])
        for capture in backing_captures:
            region = capture['regions']['root']
            assert region['start'] == root_region['start'] and region['bytes'] == root_region['bytes'] == 16384
            data = captured_read(region['file'])
            assert len(data) == 16384 and digest(data) == region['sha256']
            for index, (actual, wanted) in enumerate(zip(struct.unpack('<2048Q', data), expected)):
                mask = (96 if index >= 1024 else 32) if wanted else 0
                assert actual & ~mask == wanted
        if selected == 0:
            result = inspect_healthy(candidate, inputs['contract'], inputs['kernel'], inputs['site'], captured_read,
                layout=inputs['plan']['layout'], boot_contract=inputs['boot'], owners=inputs['owners'])
        else:
            checker = inspect_rejected if selected == 4 else inspect_terminal
            result = checker(candidate, inputs['contract'], inputs['kernel'], inputs['site'], inputs['resource'], captured_read,
                owners=inputs['owners'], image=inputs['image'], application=inputs['application'])
            if selected == 1:
                from boot_domain_provider_context import stack_window
                caller_sp = candidate['domain_calls'][1]['before']['registers']['rsp']
                assert candidate['provider_abort']['context']['registers']['rsp'] == caller_sp
                for row in candidate['terminal_events']:
                    if row['kind'] == 2 and row['slot'] == 0:
                        stack_window(inputs['resource'], caller_sp + 8, row['state']['journal'][71])
            elif selected == 3:
                # This shared value may already belong to the qualified BSP;
                # the early AP cannot publish its own reason before readiness.
                assert candidate['early_ap']['state']['journal'][1] in [0, (1 << 32) | 1001]
        return dict(initial=prefix, selected=result, retained_support_root_captures=len(backing_captures))

    replayed = replay(observed)
    serial = read('serial.log')
    assert serial.count(b'TOPAL_BOOT_PARTICIPANTS_ARRIVED') == (1 if selected in [0, 2, 4] else 0)
    if selected == 0:
        assert serial.count(b'TOPAL_KERNEL_PROCESS_EXEC_COMMITTED') == 3
        for marker in [b'TOPAL_KERNEL_IMAGE_TABLES_PREPARED', b'TOPAL_KERNEL_IMAGE_TABLES_RETAINED',
                       b'TOPAL_KERNEL_IMAGE_RETAINED_TABLES_DISCARDED', b'TOPAL_BOOT_PARTICIPANTS_ARRIVED']:
            assert serial.count(marker) == 1
            serial = serial.replace(marker, b'')
        assert serial.count(b'TOPAL_USER_EXTENT_WRITE\n') == 8
        topal_gate.verify_process_serial(serial.replace(b'TOPAL_USER_EXTENT_WRITE\n', b''),
                                        external=False, process_workload='true')
    else:
        assert b'TOPAL_KERNEL_PROCESS_EXEC_COMMITTED' not in serial
        assert (b'TOPAL_KERNEL_STATIC_ELF_INITIAL_RANDOM_DELIVERED_OK' in serial) == (selected in [2, 4])
    halt = None
    halt_controls = None
    if selected:
        saved = load(work / 'post-detach-halt.json')
        halt = inspect_halt_session(saved)
        if include_controls:
            halt_controls = inspect_halt_controls(saved)
    controls = None
    if include_controls:
        from boot_domain_provider_controls import inspect_controls
        controls = inspect_controls(observed, selected, replay, read)
    result = dict(passed=True, selection=selected, kernel_sha256=digest(inputs['kernel']),
        replay=replayed, halt_replay=halt, halt_controls=halt_controls, saved_record_controls=controls,
        native_execution=True, hardware_halt_verified=bool(selected), public_initialization_certified=False,
        current_context_witness=False, protected_context=False, production_qualified=False,
        observations=work_name + '/observations.json')
    (work / 'provider-readback.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('--build-qualification', required=True, type=Path)
    parser.add_argument('--observer-qualification', required=True, type=Path)
    parser.add_argument('--work-name', default='boot-domain-provider-native')
    parser.add_argument('--replay-only', action='store_true')
    args = parser.parse_args()
    assert re.fullmatch(r'boot-domain-provider-native(?:-retry-[1-9][0-9]*)?', args.work_name)
    inputs = fixture(args.build, args.build_qualification)
    inputs['observer_qualification'] = observer_qualification(args.observer_qualification, inputs)
    if args.replay_only:
        print(json.dumps(finish(inputs, args.work_name), indent=2))
        return
    group = next(row.split(':', 2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines() if row.startswith('0::'))
    resources = Path('/sys/fs/cgroup') / group.lstrip('/')
    assert 'topal-bounded-' in group and (resources / 'memory.swap.max').read_text().strip() == '0'
    before = source_hashes()
    from boot_domain_provider_native import owned_functions
    owned_functions(inputs['kernel'], 'boot-domain-syscall-constructor', ['p.park'])
    owned_functions(inputs['kernel'], 'boot-domain-syscall-runtime',
        ['d.send', 'd.park', 'd.counter', 'd.read', 'd.time_ok', 'topal_x86_boot_domain_abort_v1'])
    program = profile(inputs)
    topal_gate.verify_host()
    original_argv, original_program = sys.argv, harness.GDB_PROGRAM
    sys.argv = [original_argv[0], str(inputs['build'])]
    harness.GDB_PROGRAM = program['program']
    try:
        selected = inputs['site']['selection']
        harness.main(work_name=args.work_name, program_prefix=program['prefix'],
            expect_backing=selected == 0, guest_timeout_seconds=600,
            input_scope='source-built ordinary application in the owned two-CPU provider fixture',
            completion_scope='selected provider-failure observation; complete replay still required',
            post_detach_cpu_count=2 if selected else None)
    finally:
        sys.argv, harness.GDB_PROGRAM = original_argv, original_program
    assert before == source_hashes()
    work = inputs['build'] / args.work_name
    launch = dict(selection=inputs['site']['selection'], kernel_sha256=digest(inputs['kernel']),
        qualification_sha256=digest(inputs['qualification'].read_bytes()), source_hashes=before,
        observer_qualification_sha256=digest(inputs['observer_qualification'].read_bytes()),
        qemu_command_sha256=digest((work / 'qemu.command.json').read_bytes()),
        observer_script_sha256=digest((work / 'inspect.gdb').read_bytes()))
    (work / 'provider-launch.json').write_text(json.dumps(launch, indent=2) + '\n')
    print(json.dumps(finish(inputs, args.work_name), indent=2))


if __name__ == '__main__':
    main()
