"""TK-DEC-318 component and TK-DEC-319 pool and publication checks via run_bounded.py.

No new VM or image construction and no execution of the privileged guest probe.
The replay mode reads preceding VM captures with their current public readers.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time
import traceback

import run_boot_domain_retained_native as lab
from run_returned_view_component import COMMANDS

ROOT, CACHE = lab.ROOT, lab.CACHE
RULE = 'TOPAL-SYSTEMS-BOOT-DOMAIN-DOUBLE-FAULT-PROBE-001'
ROLE = 'boot-domain-double-fault-probe'


def sources():
    result = lab.sources()
    for name in ('linux-kernel/design/double-fault-probe-component.md',
                 'linux-kernel/design/double-fault-native-qualification.md',
                 'linux-kernel/tools/user-memory/boot_domain_double_view.py',
                 'linux-kernel/tools/user-memory/test_boot_domain_double_view.py',
                 'linux-kernel/tools/user-memory/boot_domain_double_terminal.py',
                 'linux-kernel/tools/user-memory/test_boot_domain_double_terminal.py',
                 'linux-kernel/tools/user-memory/run_double_fault_component.py'):
        result[name] = lab.binding(ROOT / name)['sha256']
    return result


def model_cases(label, previous, current):
    """Keep the original cases and require each new pool and publication check."""
    pattern = r'^test_\w+ \(([\w.]+)\) \.\.\. ok$'
    original = set(re.findall(pattern, previous, re.M))
    expected = 412 if label == 'user-models' else 83
    assert len(original) == expected
    added = set()
    if label == 'user-models':
        added = {'test_boot_domain_double_view.DoubleView.test_' + name for name in (
            'exact_view_and_mutable_ordinary_stacks_grant_no_authority',
            'complete_inventory_and_disjoint_geometry',
            'ordinary_and_prepared_snapshots_are_not_interchangeable',
            'both_original_tables_and_other_storage_are_preserved',
            'equal_but_stale_mailboxes_do_not_match_the_inventory',
            'gate_operand_and_padding_are_all_checked',
        )}
        added.update('test_boot_domain_double_terminal.DoubleTerminal.test_' + name for name in (
            'two_inputs_before_ack_and_undefined_ip_preserved_without_authority',
            'delivery_or_ack_cannot_replace_input_record_or_completion',
            'all_record_fields_and_unused_banks_are_immutable',
            'rehashed_frames_contexts_and_original_storage_cannot_drift',
            'consistent_wrong_context_cannot_supply_a_new_base_or_purpose',
            'reject_ordinary_frame_locations_and_malformed_inputs',
            'coordinator_must_finish_within_the_original_deadline',
        ))
    names = re.findall(pattern, current, re.M)
    assert len(names) == expected + len(added) and set(names) == original | added
    assert re.findall(r'^Ran (\d+) tests? in ', current, re.M) == [str(len(names))]
    assert re.search(r'^OK\s*$', current, re.M)
    return len(names)


def component_evidence(text):
    result = {}
    for label, filename in [('component', 'component-proof.json'), ('idt', 'idt-proof.json')]:
        paths = re.findall(r'double fault ' + label + r': ([^\n]+)', text)
        assert len(paths) == 1
        work = Path(paths[0]).resolve()
        assert work.is_relative_to(CACHE.resolve())
        proof = lab.load(work / filename)
        assert proof['passed'] is True and proof['new_vm_runs'] == 0
        if label == 'component':
            assert proof['changed_object_controls'] == 13 and proof['image_role_refused'] is True
            assert proof['privileged_host_execution'] is False
            p = proof['object']
            assert p['object_sha256'] == lab.binding(work / (ROLE + '.o'))['sha256']
            c = p['double_fault_probe']
            assert c['rule'] == RULE and c['role'] == ROLE
            assert c['code_bytes'] == 12 and c['stack_selector'] == 65528
            assert (c['expected_vector'], c['expected_error'], c['expected_ist']) == (8, 0, 3)
            for key in ['image_selected', 'owner_authority', 'native_qualified',
                        'public_initialization', 'production_qualified']:
                assert c[key] is False
            assert all(p[key] == 0 for key in ['stack_accesses', 'calls', 'returns',
                                             'relocations', 'shared_memory_stores', 'actual_vm_runs'])
            assert p['native_execution'] is False
        else:
            assert (proof['cases'], proof['gates_checked']) == (512, 131072)
            assert proof['altered_table_rejections'] == 4096
            assert proof['malformed_geometry_rejections'] == 14
            assert proof['owner_authority'] is proof['native_execution'] is False
            assert proof['original_owner_sha256'] == lab.binding(work / 'original-owner.bin')['sha256']
            assert proof['alternate_idt_sha256'] == lab.binding(work / 'alternate-idt.bin')['sha256']
        result[label] = dict(proof=proof, files={path.name: lab.binding(path)
            for path in sorted(work.iterdir()) if path.is_file()})
    return result


def check(output, result, save):
    old = lab.load(ROOT / 'linux-kernel/tools/user-memory/results/stage-4-retained-native.json')
    env = {k: v for k, v in os.environ.items()
           if not k.startswith('TOPAL_TEST_') and k != 'TOPAL_PINNED_STATIC_USER_IMAGE'}
    env.update(RUST_MIN_STACK='16777216', RUST_TEST_THREADS='1', PYTHONDONTWRITEBYTECODE='1',
        CARGO_PROFILE_TEST_DEBUG='0', CARGO_PROFILE_DEV_DEBUG='0', CARGO_INCREMENTAL='0',
        CARGO_PROFILE_TEST_CODEGEN_UNITS='256')
    result['commands'] = {}
    for label, argv in COMMANDS:
        if label == 'preserved-entry-construction':
            continue
        row = dict(argv=['rtk', 'proxy', *argv], state='running')
        result['commands'][label] = row
        save()
        log = output / (label + '.log')
        started = time.monotonic()
        with log.open('w') as stream:
            process = subprocess.run(row['argv'], cwd=ROOT, env=env,
                                     stdout=stream, stderr=subprocess.STDOUT)
        text = log.read_text()
        row.update(state='finished', exit_code=process.returncode,
                   seconds=time.monotonic() - started, log=lab.binding(log))
        save()
        assert process.returncode == 0, label
        if label in ['user-models', 'process-models']:
            previous = lab.checked(old['commands'][label]['log']).read_text()
            row['tests_passed'] = model_cases(label, previous, text)
            row['preceding_test_names_preserved'] = True
        elif argv[:2] == ['cargo', 'test']:
            counts = re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;', text)
            assert len(counts) == 1 and int(counts[0][0]) > 0 and counts[0][1] == '0'
            row.update(tests_passed=int(counts[0][0]), ignored=int(counts[0][2]))
            previous = lab.checked(old['commands'][label]['log']).read_text()
            previous_names = set(re.findall(r'^test (\S+) \.\.\.', previous, re.M))
            names = set(re.findall(r'^test (\S+) \.\.\.', text, re.M))
            assert previous_names <= names
            added = names - previous_names
            assert ((len(added) == 2 and all('::double_fault::tests::' in n for n in added))
                    if label == 'compiler-domain' else not added)
            row['preceding_test_names_preserved'] = True
        if label == 'compiler-domain':
            result['component_evidence'] = component_evidence(text)
        save()
    assert sum(r.get('tests_passed', 0) for r in result['commands'].values()) == 561


def replay(output, result, save):
    import boot_domain_entry_anchor as raw
    import boot_domain_normalized_view as view
    import boot_domain_returned_native as returned
    import boot_domain_terminal_reentry as terminal
    import boot_domain_record_reentry as record
    import boot_domain_retained_native as retained
    cases = []
    receipts = ROOT / 'linux-kernel/tools/user-memory/results'
    for prefix, reader, filename in [
        ('returned', returned, 'stage-4-returned-native.json'),
        ('record', record, 'stage-4-record-reentry.json'),
        ('retained', retained, 'stage-4-retained-native.json'),
    ]:
        previous = lab.load(receipts / filename)
        cases.extend((prefix + '/' + name, reader, row, row['summary'])
                     for name, row in previous['cases'].items())
    for name, reader, filename in [
        ('raw', raw, 'stage-4-entry-anchor.json'),
        ('view', view, 'stage-4-normalized-view-native.json'),
        ('post-ack', terminal, 'stage-4-terminal-reentry.json'),
    ]:
        row = lab.load(receipts / filename)
        cases.append((name, reader, row, row['native_summary']))
    result['cases'] = {}
    for name, reader, row, expected in cases:
        for fact in [*row['artifacts'].values(), *row['evidence'].values()]:
            lab.checked(fact)
        build = lab.checked(row['artifacts']['kernel.elf']).parent
        work = lab.checked(row['evidence']['observations.json']).parent
        data, metadata = reader.read_artifacts(build)
        static = reader.inspect_storage(data, metadata)
        # The complete boot image has now been checked against its binding.
        # Only the ELF is used for the observation and negative-control passes.
        kernel = data['kernel']
        del data
        observed = lab.load(work / 'observations.json')
        owners = lab.load(build / 'root-backing-owners.json')

        def read(filename):
            path = work / filename
            return path.read_bytes() if path.is_file() else (build / filename).read_bytes()

        def inspect(candidate):
            return reader.inspect_native(candidate, metadata['contract'], kernel,
                static['site'], read, layout=metadata['plan']['layout'],
                boot_contract=metadata['boot_binding'], owners=owners)

        summary = inspect(observed)
        controls = reader.controls(observed, inspect)
        assert summary == expected and controls == row['saved_record_controls']
        del observed
        result['cases'][name] = dict(passed=True, native_reexecuted=False,
            summary=summary, saved_record_controls=controls,
            artifacts=row['artifacts'], evidence=row['evidence'])
        save()
    assert len(result['cases']) == 14


def run(mode, output):
    output = output.resolve()
    assert output.is_relative_to(CACHE.resolve())
    output.mkdir(exist_ok=False)
    resource = lab.resource_group()
    before = sources()
    started = time.monotonic()
    result = dict(schema='topal.kernel.double-fault-component-stage/1', rule=RULE,
        mode=mode, passed=False, source_hashes_before=before, new_vm_runs=0,
        new_image_constructed=False, privileged_host_execution=False,
        native_double_fault_qualified=False, public_initialization=False)

    def save():
        lab.save_result(output, result, resource)

    save()
    try:
        (check if mode == 'check' else replay)(output, result, save)
        result['source_hashes_after'] = sources()
        result['unchanged_inputs'] = before == result['source_hashes_after']
        assert result['unchanged_inputs']
        events = dict((k, int(v)) for k, v in
            (line.split() for line in (resource / 'memory.events').read_text().splitlines()))
        assert all(events[k] == 0 for k in ['oom', 'oom_kill', 'oom_group_kill'])
        result['passed'] = True
    except BaseException:
        result['error'] = traceback.format_exc()
    result['seconds'] = time.monotonic() - started
    save()
    print(json.dumps({k: result.get(k) for k in ['passed', 'error', 'seconds', 'resources']}, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['check', 'replay'])
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    raise SystemExit(run(args.mode, args.output))
