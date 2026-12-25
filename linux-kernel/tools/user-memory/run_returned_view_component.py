#!/usr/bin/env python3
"""TK-DEC-309 component qualification; invoke through scripts/run_bounded.py.

This runs no VM. Compiled local snapshot predicates are ordinary host programs;
the real normalized entry, owners and phase consumption remain unqualified.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import traceback

import run_boot_domain_entry_anchor as base

ROOT, CACHE = base.ROOT, base.CACHE
ROLE = 'boot-domain-returned-view-runtime'
ENTRY = 'topal_x86_returned_entry_view_v1'


def binding(path):
    path = path.resolve()
    assert path.is_relative_to(ROOT)
    raw = path.read_bytes()
    return dict(path=path.relative_to(ROOT).as_posix(), bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest())


def sources():
    result = base.sources()
    path = 'linux-kernel/design/normalized-returned-view.md'
    result[path] = binding(ROOT / path)['sha256']
    return result


COMMANDS = [
    ('compiler-domain', ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1',
                         'systems_boot_image::domain_failure', '--', '--test-threads=1', '--nocapture']),
    ('compiler-entry', ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1',
                        'systems_boot_image::participant_entry', '--', '--test-threads=1']),
    ('compiler-backing', ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1',
                          'systems_image_backing', '--', '--test-threads=1']),
    ('provider-refusal', ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1',
                          'provider_failure_', '--', '--test-threads=1']),
    ('source-order', ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1',
                      'boot_participant_source_lowering_', '--', '--test-threads=1']),
    ('returned-encoder', ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1',
                          'returned_writer_encoder_tests', '--', '--test-threads=1']),
    ('compiler-check', ['cargo', 'check', '-p', 'topal-compiler', '--lib', '--locked', '-j1']),
    ('user-models', ['python3', '-B', '-m', 'unittest', 'discover', '-v', '-s',
                     'linux-kernel/tools/user-memory', '-p', 'test_*.py']),
    ('process-models', ['python3', '-B', '-m', 'unittest', 'discover', '-v', '-s',
                        'linux-kernel/tools/process-memory', '-p', 'test_*.py']),
    ('format', ['cargo', 'fmt', '--all', '--', '--check']),
    ('rust-size', ['python3', '-B', 'scripts/check_rust_file_sizes.py']),
    ('whitespace', ['git', '-c', 'core.whitespace=blank-at-eol,blank-at-eof,space-before-tab',
                    'diff', '--check']),
    ('preserved-entry-construction', ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1',
        'systems_boot_image::domain_failure::entry_anchor::tests::entry_anchor_constructs_and_preserves_preceding_writer_image',
        '--', '--exact', '--ignored', '--nocapture', '--test-threads=1']),
]


def run(output):
    output = output.resolve()
    assert output.is_relative_to(CACHE.resolve())
    output.mkdir(exist_ok=False)
    group = next(row.split(':', 2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines()
                 if row.startswith('0::'))
    resource = Path('/sys/fs/cgroup') / group.lstrip('/')
    assert 'topal-bounded-' in group and (resource / 'memory.swap.max').read_text().strip() == '0'
    before = sources()
    began = time.monotonic()
    result = dict(schema='topal.kernel.returned-view-component-stage/1', passed=False,
                  rule='TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-VIEW-001', commands={},
                  source_hashes_before=before, new_vm_runs=0, native_exception_execution=False,
                  linked_entry_qualified=False, record_lookup=False, phase_consumption=False,
                  returned_terminal_admission=False, public_initialization=False)

    def save():
        result['resources'] = {name: (resource / name).read_text().strip() for name in
                               ['memory.max', 'memory.peak', 'memory.swap.max', 'memory.events']}
        (output / 'qualification.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')

    env = {key: value for key, value in os.environ.items()
           if not key.startswith('TOPAL_TEST_') and key != 'TOPAL_PINNED_STATIC_USER_IMAGE'}
    env.update(RUST_MIN_STACK='16777216', RUST_TEST_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    save()
    try:
        for label, arguments in COMMANDS:
            row = dict(argv=['rtk', 'proxy', *arguments], state='running')
            result['commands'][label] = row
            save()
            log = output / (label + '.log')
            started = time.monotonic()
            with log.open('w') as stream:
                process = subprocess.run(row['argv'], cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
            text = log.read_text()
            row.update(state='finished', exit_code=process.returncode,
                       seconds=time.monotonic() - started, log=binding(log))
            save()
            assert process.returncode == 0, label
            if label in ['user-models', 'process-models']:
                count = re.findall(r'^Ran (\d+) tests? in ', text, re.M)
                assert count == [str(388 if label == 'user-models' else 83)]
                assert re.search(r'^OK\s*$', text, re.M)
                row['tests_passed'] = int(count[0])
            elif arguments[:2] == ['cargo', 'test']:
                counts = re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;', text)
                assert len(counts) == 1 and int(counts[0][0]) > 0 and int(counts[0][1]) == 0
                row.update(tests_passed=int(counts[0][0]), ignored=int(counts[0][2]))
            if label == 'compiler-domain':
                artifacts = {}
                for key in ['component', 'snapshots']:
                    paths = re.findall(r'returned view ' + key + r': ([^\n]+)', text)
                    assert len(paths) == 1
                    work = Path(paths[0]).resolve()
                    assert work.is_relative_to(CACHE.resolve())
                    name = 'snapshot-proof.json' if key == 'snapshots' else 'component-proof.json'
                    proof = json.loads((work / name).read_text())
                    if key == 'component':
                        assert proof['conservative_stack_bytes'] <= 4096
                        assert proof['returned_view']['entry'] == ENTRY
                        assert proof['returned_view']['record_lookup'] is False
                        assert proof['returned_view']['linked_entry_qualified'] is False
                        files = [name, ROLE + '.ll', ROLE + '.o', ROLE + '-disassembly.stdout.log',
                            'returned-view-forbidden-record.o', 'returned-view-forbidden-direct-record.o']
                    else:
                        assert proof['passed'] and proof['snapshot_verdicts'] == 32
                        assert proof['new_vm_runs'] == 0 and proof['actual_exception_execution'] is False
                        assert proof['source_sha256'] == binding(work / 'snapshots.ll')['sha256']
                        assert proof['executable_sha256'] == binding(work / 'snapshots')['sha256']
                        files = [name, 'snapshots.ll', 'snapshots.o', 'snapshots']
                    artifacts[key] = dict(proof=proof, files={name: binding(work / name) for name in files})
                result['component_evidence'] = artifacts
            if label == 'preserved-entry-construction':
                paths = re.findall(r'entry anchor build-only: ([^\n]+)', text)
                assert len(paths) == 1
                build = Path(paths[0]).resolve()
                assert build.is_relative_to(CACHE.resolve())
                reference = ROOT / 'linux-kernel/tools/user-memory/results/stage-4-entry-anchor.json'
                old = json.loads(reference.read_text())
                assert old['passed'] is True
                files = {name: binding(build / name) for name in ['kernel.elf', 'bzImage']}
                for name, actual in files.items():
                    assert all(actual[key] == old['artifacts'][name][key] for key in ['sha256', 'bytes'])
                result['preserved_entry'] = dict(reference=binding(reference), artifacts=files,
                    scope='Fresh preceding entry-anchor and writer construction, byte identity; no VM rerun')
            save()
        result['source_hashes_after'] = sources()
        result['unchanged_inputs'] = before == result['source_hashes_after']
        assert result['unchanged_inputs']
        events = dict((key, int(value)) for key, value in
                      (row.split() for row in (resource / 'memory.events').read_text().splitlines()))
        assert all(events[key] == 0 for key in ['max', 'oom', 'oom_kill', 'oom_group_kill'])
        result['passed'] = True
    except BaseException:
        result['error'] = traceback.format_exc()
    result['seconds'] = time.monotonic() - began
    save()
    print(json.dumps({key: result.get(key) for key in ['passed', 'error', 'seconds', 'resources']}, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    raise SystemExit(run(parser.parse_args().output))
