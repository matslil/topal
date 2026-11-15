#!/usr/bin/env python3
"""TK-DEC-312 component checks; run through scripts/run_bounded.py.

No VM is launched. Host execution assumes view/ownership/CPU/route predicates.
The complete native activation matrix remains outstanding.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time
import traceback

import run_boot_domain_phase_selection as base
from run_returned_view_component import COMMANDS

ROOT, CACHE = base.ROOT, base.CACHE


def sources():
    values = base.sources()
    for name in ['linux-kernel/design/returned-terminal-component.md',
                 'linux-kernel/tools/user-memory/returned_terminal_component.c',
                 'linux-kernel/tools/user-memory/run_returned_terminal_component.py']:
        values[name] = base.binding(ROOT / name)['sha256']
    return values


def run(output):
    output = output.resolve()
    assert output.is_relative_to(CACHE.resolve())
    output.mkdir(exist_ok=False)
    group = next(row.split(':', 2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines()
                 if row.startswith('0::'))
    resource = Path('/sys/fs/cgroup') / group.lstrip('/')
    assert 'topal-bounded-' in group and (resource / 'memory.swap.max').read_text().strip() == '0'
    before = sources()
    started = time.monotonic()
    result = dict(schema='topal.kernel.returned-terminal-component-stage/1', passed=False,
                  rule='TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-TERMINAL-001', commands={},
                  source_hashes_before=before, new_vm_runs=0, image_selected=False,
                  native_exception_execution=False, returned_terminal_admission=False,
                  public_initialization=False)

    def memory():
        stat = dict(row.split() for row in (resource / 'memory.stat').read_text().splitlines())
        return dict(current=(resource / 'memory.current').read_text().strip(),
                    peak=(resource / 'memory.peak').read_text().strip(),
                    events=(resource / 'memory.events').read_text().strip(),
                    stat={key: stat[key] for key in ['anon', 'file', 'kernel']})

    def save():
        result['resources'] = {key: (resource / key).read_text().strip() for key in
                               ['memory.max', 'memory.peak', 'memory.swap.max', 'memory.events']}
        (output / 'qualification.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')

    env = {key: value for key, value in os.environ.items()
           if not key.startswith('TOPAL_TEST_') and key != 'TOPAL_PINNED_STATIC_USER_IMAGE'}
    env.update(RUST_MIN_STACK='16777216', RUST_TEST_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    save()
    try:
        for label, arguments in COMMANDS:
            if label == 'preserved-entry-construction':
                continue
            row = dict(argv=['rtk', 'proxy', *arguments], state='running', memory_before=memory())
            result['commands'][label] = row
            save()
            log = output / (label + '.log')
            began = time.monotonic()
            with log.open('w') as stream:
                process = subprocess.run(row['argv'], cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
            text = log.read_text()
            row.update(state='finished', exit_code=process.returncode,
                       seconds=time.monotonic() - began, log=base.binding(log), memory_after=memory())
            save()
            assert process.returncode == 0, label
            if label in ['user-models', 'process-models']:
                count = re.findall(r'^Ran (\d+) tests? in ', text, re.M)
                assert count == [str(394 if label == 'user-models' else 83)]
                assert re.search(r'^OK\s*$', text, re.M)
                row['tests_passed'] = int(count[0])
            elif arguments[:2] == ['cargo', 'test']:
                counts = re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;', text)
                assert len(counts) == 1 and int(counts[0][0]) > 0 and counts[0][1] == '0'
                row.update(tests_passed=int(counts[0][0]), ignored=int(counts[0][2]))
            if label == 'compiler-domain':
                artifacts = {}
                for key in ['component', 'controls', 'host']:
                    paths = re.findall(r'returned terminal ' + key + r': ([^\n]+)', text)
                    assert len(paths) == 1
                    work = Path(paths[0]).resolve()
                    assert work.is_relative_to(CACHE.resolve())
                    proof = json.loads((work / (key.rstrip('s') + '-proof.json')).read_text())
                    if key == 'component':
                        assert proof['combined_stack_bytes'] <= 4096
                        added = {'t.observe', 't.bindings', 't.context', 'topal_x86_returned_terminal_entry_v1'}
                        assert set(proof['preserved_function_bytes_and_frames']) == set(proof['runtime']['frames']) - added
                        assert proof['runtime']['returned_view']['record_lookup'] is False
                        assert proof['runtime']['phase_selection']['returned_terminal_admission'] is False
                        assert proof['runtime']['returned_terminal']['image_selected'] is False
                    elif key == 'controls':
                        assert proof['passed'] is True and proof['compiled_negative_controls'] == 3
                    else:
                        assert proof['passed'] is True and proof['cases'] == 19
                        assert proof['executed_negative_controls'] == ['purpose', 'ack-order', 'local-bypass']
                        assert proof['assumed_view_owner_route_cpu_predicates'] is True
                        assert proof['native_kernel_qualification'] is False
                        assert proof['source_sha256'] == base.binding(work / 'host.ll')['sha256']
                        assert proof['executable_sha256'] == base.binding(work / 'host')['sha256']
                    assert proof['new_vm_runs'] == 0
                    artifacts[key] = dict(proof=proof,
                        files={path.name: base.binding(path) for path in work.iterdir() if path.is_file()})
                result['component_evidence'] = artifacts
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
    result['seconds'] = time.monotonic() - started
    save()
    print(json.dumps({key: result.get(key) for key in ['passed', 'error', 'seconds', 'resources']}, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    raise SystemExit(run(parser.parse_args().output))
