#!/usr/bin/env python3
"""TK-DEC-316 component checks; run through scripts/run_bounded.py.

Runs ordinary host copy programs and constructs preceding images. No new image
is selected and no VM, privileged host instruction or host stack pivot executes.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time
import traceback

import run_boot_domain_record_reentry as preceding
from run_returned_view_component import COMMANDS as PRECEDING_COMMANDS

ROOT, CACHE = preceding.ROOT, preceding.CACHE
RULE = 'TOPAL-SYSTEMS-BOOT-DOMAIN-RETAINED-ENTRY-001'
ROLE = 'boot-domain-retained-fault-entry'
binding, checked, load = preceding.binding, preceding.checked, preceding.load


def sources():
    result = preceding.sources()
    for name in ['linux-kernel/design/retained-exception-entry.md',
                 'linux-kernel/tools/user-memory/run_retained_entry_component.py']:
        result[name] = binding(ROOT / name)['sha256']
    return result


COMMANDS = [(label, list(argv)) for label, argv in PRECEDING_COMMANDS
            if label != 'preserved-entry-construction'] + [
    ('preserved-record-images', ['cargo', 'test', '-p', 'topal-compiler', '--lib',
        '--locked', '-j1', 'systems_boot_image::domain_failure::retained_entry::tests::'
        'retained_entry_preserves_all_three_preceding_record_reentry_images',
        '--', '--exact', '--ignored', '--nocapture', '--test-threads=1']),
]


def component_evidence(text):
    result = {}
    for key, name in [('component', 'component-proof.json'), ('host', 'host-proof.json')]:
        paths = re.findall(r'retained entry ' + key + r': ([^\n]+)', text)
        assert len(paths) == 1
        work = Path(paths[0]).resolve()
        assert work.is_relative_to(CACHE.resolve())
        proof = load(work / name)
        assert proof['passed'] is True
        if key == 'component':
            assert proof['changed_generated_object_controls'] == 9
            assert proof['image_role_refused'] is True
            assert proof['actual_vm_runs'] == 0 and proof['image_selected'] is False
            p = proof['object']
            assert p['object_sha256'] == binding(work / (ROLE + '.o'))['sha256']
            assert p['retained_entry']['rule'] == RULE
            assert p['retained_entry']['landing_bytes'] == 128
            assert p['retained_entry']['retained_frame_below_top'] == 184
            assert p['retained_entry']['retained_stack_available_bytes'] == 3968
            assert p['nested_retained_writes'] == p['nested_compiled_calls'] == 0
            assert p['copy_shared_references'] == p['copy_stack_writes'] == p['copy_calls'] == 0
            assert p['entry_call_after_complete_copy'] is True
            for field in ['image_selected', 'native_qualified', 'public_initialization',
                          'pre_copy_asynchronous_reentry_qualified', 'production_qualified']:
                assert p['retained_entry'][field] is False
        else:
            assert (proof['cases'], proof['copied'], proof['rejected']) == (5120, 4096, 1024)
            assert proof['executed_malformed_generated_leaf_controls'] == 5
            for field in ['native_exception_execution', 'hardware_frame_producer_qualified',
                          'stack_pivot_executed', 'privileged_instructions_executed']:
                assert proof[field] is False
        result[key] = dict(proof=proof, files={path.name: binding(path)
            for path in sorted(work.iterdir()) if path.is_file()})
    return result


def run(output):
    output = output.resolve()
    assert output.is_relative_to(CACHE.resolve())
    output.mkdir(exist_ok=False)
    resource = preceding.resource_group()
    before = sources()
    started = time.monotonic()
    result = dict(schema='topal.kernel.retained-entry-component-stage/1', rule=RULE,
        passed=False, source_hashes_before=before, commands={}, new_vm_runs=0,
        native_exception_execution=False, new_image_selected=False,
        public_initialization=False, pre_copy_asynchronous_reentry_qualified=False)

    def save():
        preceding.save_result(output, result, resource)

    env = {key: value for key, value in os.environ.items()
           if not key.startswith('TOPAL_TEST_') and key != 'TOPAL_PINNED_STATIC_USER_IMAGE'}
    env.update(RUST_MIN_STACK='16777216', RUST_TEST_THREADS='1', PYTHONDONTWRITEBYTECODE='1',
        CARGO_PROFILE_TEST_DEBUG='0', CARGO_PROFILE_DEV_DEBUG='0', CARGO_INCREMENTAL='0',
        CARGO_PROFILE_TEST_CODEGEN_UNITS='256')
    old = load(ROOT / 'linux-kernel/tools/user-memory/results/stage-4-record-reentry.json')
    save()
    try:
        for label, argv in COMMANDS:
            row = dict(argv=['rtk', 'proxy', *argv], state='running')
            result['commands'][label] = row
            save()
            log = output / (label + '.log')
            began = time.monotonic()
            with log.open('w') as stream:
                process = subprocess.run(row['argv'], cwd=ROOT, env=env,
                                         stdout=stream, stderr=subprocess.STDOUT)
            text = log.read_text()
            row.update(state='finished', exit_code=process.returncode,
                seconds=time.monotonic() - began, log=binding(log))
            save()
            assert process.returncode == 0, label
            if label in ['user-models', 'process-models']:
                counts = re.findall(r'^Ran (\d+) tests? in ', text, re.M)
                assert counts == [str(406 if label == 'user-models' else 83)]
                assert re.search(r'^OK\s*$', text, re.M)
                row['tests_passed'] = int(counts[0])
            elif argv[:2] == ['cargo', 'test']:
                counts = re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;', text)
                assert len(counts) == 1 and int(counts[0][0]) > 0 and counts[0][1] == '0'
                row.update(tests_passed=int(counts[0][0]), ignored=int(counts[0][2]))
                if label != 'preserved-record-images':
                    previous = checked(old['commands'][label]['log']).read_text()
                    previous_names = set(re.findall(r'^test (\S+) \.\.\.', previous, re.M))
                    names = set(re.findall(r'^test (\S+) \.\.\.', text, re.M))
                    assert previous_names <= names
                    added = names - previous_names
                    assert ((len(added) == 3 and all('::retained_entry::tests::' in n for n in added))
                            if label == 'compiler-domain' else not added)
                    row['preceding_test_names_preserved'] = True
            if label == 'compiler-domain':
                result['component_evidence'] = component_evidence(text)
            if label == 'preserved-record-images':
                result['preserved_images'] = {}
                paths = re.findall(r'retained entry preserved (\S+): ([^\n]+)', text)
                assert {case for case, _ in paths} == set(preceding.CASES) and len(paths) == 3
                for case, directory in paths:
                    work = Path(directory).resolve()
                    assert work.is_relative_to(CACHE.resolve())
                    images = {name: binding(work / name) for name in ['kernel.elf', 'bzImage']}
                    for name, fact in images.items():
                        reference = old['cases'][case]['artifacts'][name]
                        assert all(fact[k] == reference[k] for k in ['bytes', 'sha256'])
                    result['preserved_images'][case] = images
            save()
        # Include the separately requested ignored construction test explicitly.
        assert sum(row.get('tests_passed', 0) for row in result['commands'].values()) == 538
        result['source_hashes_after'] = sources()
        result['unchanged_inputs'] = before == result['source_hashes_after']
        assert result['unchanged_inputs']
        events = dict((key, int(value)) for key, value in
                      (line.split() for line in (resource / 'memory.events').read_text().splitlines()))
        assert all(events[key] == 0 for key in ['oom', 'oom_kill', 'oom_group_kill'])
        result['passed'] = True
    except BaseException:
        result['error'] = traceback.format_exc()
    result['seconds'] = time.monotonic() - started
    save()
    print(json.dumps({key: result.get(key) for key in ['passed', 'error', 'seconds', 'resources']}, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    raise SystemExit(run(parser.parse_args().output))
