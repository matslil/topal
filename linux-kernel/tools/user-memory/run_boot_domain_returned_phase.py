"""Qualify the returned-phase ordering model and historical instruction binding.

Run through scripts/run_bounded.py. This does not build, launch or activate a
kernel. Compiler identity and historical native evidence are checked separately.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / 'linux-kernel/.cache/x86_64'
sys.path.insert(0, str(ROOT / 'linux-kernel/tools/process-memory'))
from run_policy_failure import hashes, watched
from boot_domain_returned_producer import inspect_kernel


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(path.read_text())


def binding(path):
    data = path.read_bytes()
    return dict(path=str(path.relative_to(ROOT)), bytes=len(data), sha256=sha(data))


def checked(value):
    path = (ROOT / value['path']).resolve()
    assert path.is_relative_to(CACHE.resolve())
    assert all(binding(path)[key] == value[key] for key in ['bytes', 'sha256'])
    return path


def historical_binding():
    receipt = ROOT / 'linux-kernel/tools/user-memory/results/stage-4-boot-domain-provider-fatal.json'
    published = load(CACHE / 'boot-domain-provider-fatal-stage-2/publication.json')
    assert published['published'] is True
    assert all(binding(receipt)[key] == published['receipt'][key] for key in ['bytes', 'sha256'])
    baseline = load(receipt)
    matrix = checked(baseline['original_matrix_receipt'])
    cohort = load(matrix)
    assert cohort['passed'] is cohort['unchanged_inputs'] is True
    preflight = CACHE / 'provider-return-preflight-6/qualification.json'
    native = CACHE / 'provider-return-native-2/qualification.json'
    assert all(binding(native)[key] == published['separate_return_investigation'][key]
               for key in ['bytes', 'sha256'])
    proof, observed = load(preflight), load(native)
    assert proof['passed'] and proof['new_vm_runs'] == 0
    assert observed['passed'] and observed['new_vm_runs'] == 1 and observed['unchanged_inputs']
    assert observed['context_admission_qualified'] is False
    assert checked(observed['preflight']) == preflight
    assert checked(observed['original_cohort']) == matrix
    assert proof['source_hashes'] == observed['source_hashes_before'] == observed['source_hashes_after']
    assert observed['source_hashes_before'] == cohort['watched_inputs']
    for value in observed['artifacts'].values():
        checked(value)
    for original, value in proof['extra_source_archives'].items():
        archive = checked(value)
        assert archive.name == Path(original).name
    implementation = {path: digest for path, digest in cohort['watched_inputs'].items()
                      if path.startswith('src/topal-compiler/src/') and path.endswith(('.rs', '.ll'))}
    current = {str(path.relative_to(ROOT)) for path in (ROOT / 'src/topal-compiler/src').rglob('*')
               if path.is_file() and path.suffix in ['.rs', '.ll']}
    assert current == set(implementation)
    assert hashes(sorted(current)) == implementation
    build = ROOT / proof['build']
    kernel = build / 'kernel.elf'
    assert sha(kernel.read_bytes()) == cohort['cases']['Healthy']['native']['kernel_sha256']
    built = load(checked(cohort['builds']))['cases']['Healthy']
    assert (ROOT / built['build']).resolve() == build.resolve()
    images = {}
    for name in ['kernel.elf', 'bzImage', 'root.o', 'root.t', 'static-elf-abi-fixture.elf']:
        value = binding(build / name)
        assert all(value[key] == built['artifacts'][name][key] for key in ['bytes', 'sha256'])
        images[name] = value
    decoded = inspect_kernel(kernel.read_bytes(), proof['facts'])
    assert decoded['new_vm_runs'] == 0 and decoded['live_authority'] is False
    return dict(published_head=published['head'], publication=binding(CACHE / 'boot-domain-provider-fatal-stage-2/publication.json'),
        receipt=binding(receipt), matrix=binding(matrix),
        historical_preflight=binding(preflight), historical_native=binding(native),
        historical_native_vm_runs=1, historical_facts_reexecuted=False,
        compiler_source_files=len(current), compiler_source_hashes=implementation,
        images=images, decoded=decoded,
        scope='Current independent static decoding of unchanged published code; historical native facts remain separately bound')


def main():
    output = Path(sys.argv[1]).resolve()
    assert output.is_relative_to(CACHE.resolve())
    group = next(row.split(':', 2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines()
                 if row.startswith('0::'))
    resources = Path('/sys/fs/cgroup') / group.lstrip('/')
    assert 'topal-bounded-' in group and (resources / 'memory.swap.max').read_text().strip() == '0'
    output.mkdir(parents=True, exist_ok=False)
    paths = set(watched()) | {
        'docs/systems-profile.md', 'se/requirements.md', 'se/traceability.md',
        'spec/systems-profile.md', 'src/topal-compiler/se-requirements.md',
        'linux-kernel/design/decision-register.md', 'linux-kernel/design/returned-provider-phase.md'}
    before = hashes(sorted(paths))
    record = dict(schema='topal.kernel.returned-provider-phase-model/1', passed=False,
        rule='TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-PHASE-001', source_hashes_before=before,
        commands={}, new_vm_runs=0, native_execution=False,
        returned_phase_runtime_qualified=False, public_initialization_certified=False,
        scope='Returned-provider ordering-model foundation and unchanged historical code binding only')
    start = time.monotonic()

    def save():
        record['resources'] = {name: (resources / name).read_text().strip() for name in
            ['memory.max', 'memory.peak', 'memory.swap.max', 'memory.events']}
        (output / 'qualification.json').write_text(json.dumps(record, indent=2, sort_keys=True) + '\n')

    save()
    try:
        for name in ['boot_domain_returned_phase.py', 'boot_domain_returned_producer.py',
                     'test_boot_domain_returned_phase.py', Path(__file__).name]:
            ast.parse((ROOT / 'linux-kernel/tools/user-memory' / name).read_text())
        record['historical_code'] = historical_binding()
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        for label, directory, expected in [('user-models', 'user-memory', 387),
                                           ('process-models', 'process-memory', 83)]:
            argv = ['rtk', 'proxy', 'python3', '-B', '-m', 'unittest', 'discover', '-v',
                    '-s', 'linux-kernel/tools/' + directory, '-p', 'test_*.py']
            log = output / (label + '.log')
            record['commands'][label] = dict(argv=argv, state='running')
            save()
            with log.open('w') as stream:
                process = subprocess.run(argv, cwd=ROOT, env=environment,
                                         stdout=stream, stderr=subprocess.STDOUT)
            text = log.read_text()
            counts = re.findall(r'^Ran (\d+) tests? in ', text, re.M)
            record['commands'][label].update(state='finished', exit_code=process.returncode,
                                             log=binding(log), tests=list(map(int, counts)))
            save()
            assert process.returncode == 0 and counts == [str(expected)]
            assert re.search(r'^OK\s*$', text, re.M)
            if label == 'user-models':
                selected = re.findall(r'^test_.*\(test_boot_domain_returned_phase\.ReturnedPhaseModel\..*\) \.\.\. ok$', text, re.M)
                assert len(selected) == 15
                record['selected_ordering_model_tests'] = len(selected)
            print(label, expected, 'passed', flush=True)
        record['passed'] = True
    except BaseException:
        record['failure'] = traceback.format_exc()
        print(record['failure'], flush=True)
    finally:
        record['source_hashes_after'] = hashes(sorted(paths))
        record['unchanged_inputs'] = record['source_hashes_after'] == before
        record['passed'] &= record['unchanged_inputs']
        events = dict((key, int(value)) for key, value in
            (line.split() for line in (resources / 'memory.events').read_text().splitlines()))
        record['passed'] &= all(events[key] == 0 for key in ['oom', 'oom_kill', 'oom_group_kill'])
        record['seconds'] = time.monotonic() - start
        save()
    print(json.dumps({key: record.get(key) for key in ['passed', 'selected_ordering_model_tests',
        'new_vm_runs', 'returned_phase_runtime_qualified', 'unchanged_inputs', 'seconds']}, indent=2))
    return 0 if record['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
