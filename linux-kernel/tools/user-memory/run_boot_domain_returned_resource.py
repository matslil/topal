"""Qualify inactive returned-phase storage and its unchanged predecessor.

Use scripts/run_bounded.py. This consumes a separately recorded fresh image
construction with matching compiler inputs; it does not launch any new VM.
"""
import argparse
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
from boot_domain_returned_resource import controls, inspect, read_artifacts


def load(path):
    return json.loads(path.read_text())


def binding(path):
    raw = path.read_bytes()
    return dict(path=str(path.relative_to(ROOT)), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--construction', required=True, type=Path)
    parser.add_argument('--construction-reader-before', type=Path,
        help='Exact archived previous version of this observer-only runner, if repaired after construction')
    args = parser.parse_args()
    output, construction = args.output.resolve(), args.construction.resolve()
    assert output.is_relative_to(CACHE.resolve()) and construction.is_relative_to(CACHE.resolve())
    output.mkdir(exist_ok=False)
    group = next(row.split(':', 2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines()
                 if row.startswith('0::'))
    resources = Path('/sys/fs/cgroup') / group.lstrip('/')
    assert 'topal-bounded-' in group and (resources / 'memory.swap.max').read_text().strip() == '0'
    paths = sorted(set(watched()) | {'docs/systems-profile.md', 'spec/systems-profile.md',
        'se/traceability.md', 'src/topal-compiler/se-requirements.md',
        'linux-kernel/design/returned-provider-phase.md', 'scripts/check_rust_file_sizes.py'})
    before = hashes(paths)
    result = dict(schema='topal.kernel.returned-provider-inactive-storage/1', passed=False,
        rule='TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-PHASE-001', source_hashes_before=before,
        commands={}, new_vm_runs=0, native_execution=False, live_ownership_certified=False,
        returned_phase_runtime_qualified=False, public_initialization_certified=False,
        scope='Fresh inactive source/object/image storage plus independent packaging readback; no phase activation')
    started = time.monotonic()

    def save():
        result['resources'] = {name: (resources / name).read_text().strip() for name in
            ['memory.max', 'memory.peak', 'memory.swap.max', 'memory.events']}
        (output / 'qualification.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')

    save()
    try:
        built = load(construction)
        assert built['passed'] is built['unchanged_inputs'] is True and built['exit_code'] == 0
        assert built['state'] == 'finished' and built['new_vm_runs'] == 0
        assert built['source_hashes_before'] == built['source_hashes_after']
        # The reader/runner may be added after construction. Every existing
        # construction input, including the complete compiler set, must match.
        changed = {path for path, value in built['source_hashes_before'].items()
                   if before.get(path) != value}
        observer = 'linux-kernel/tools/user-memory/run_boot_domain_returned_resource.py'
        if changed:
            assert changed == {observer} and args.construction_reader_before is not None
            archive = args.construction_reader_before.resolve()
            assert archive.is_relative_to(CACHE.resolve()) and archive.name == Path(observer).name
            assert binding(archive)['sha256'] == built['source_hashes_before'][observer]
            assert built['argv'] == ['rtk', 'proxy', 'cargo', 'test', '-p', 'topal-compiler',
                '--lib', '--locked', '-j1',
                'systems_boot_image::domain_failure::returned_resource::tests::returned_resource_final_image_binds_declared_storage_without_phase_activation',
                '--', '--ignored', '--exact', '--test-threads=1', '--nocapture']
            result['construction_reader_delta'] = dict(path=observer, before=binding(archive),
                after_sha256=before[observer],
                scope='Observer runner repair only; this Python runner is not executed by the recorded cargo construction')
        else:
            assert args.construction_reader_before is None
        compiler = {p for p in before if p.startswith('src/topal-compiler/src/') and p.endswith(('.rs', '.ll'))}
        assert compiler == {p for p in built['source_hashes_before'] if p.startswith('src/topal-compiler/src/') and p.endswith(('.rs', '.ll'))}
        log = ROOT / built['log']['path']
        assert log.resolve().is_relative_to(CACHE.resolve()) and binding(log) == built['log']
        cases = {}
        for label, prefix in [('selected', 'returned resource build-only'),
                              ('predecessor', 'returned resource unchanged baseline')]:
            path = (ROOT / built[label]).resolve()
            assert path.is_relative_to(CACHE.resolve())
            matches = re.findall(re.escape(prefix) + r': ([^\n]+)', log.read_text())
            assert len(matches) == 1 and Path(matches[0]).resolve() == path
            cases[label] = dict(build=str(path.relative_to(ROOT)), artifacts={name: binding(path / name)
                for name in ['kernel.elf', 'bzImage', 'boot-domain-contract.json', 'image-tables-plan-binding.json',
                    'image-tables-domain.o', 'image-tables-domain.ll', 'linked-inputs/image-tables-domain.o',
                    'linked-inputs.json', 'private-image-binding.json', 'kernel-image-boot-binding.json']})
        reference_path = ROOT / 'linux-kernel/tools/user-memory/results/stage-4-boot-domain-provider-fatal.json'
        reference = load(reference_path)
        historical = ROOT / reference['cases']['Healthy']['build']
        assert historical.resolve().is_relative_to(CACHE.resolve())
        def historical_file(fact):
            path = (ROOT / fact['path']).resolve()
            assert path.is_relative_to(CACHE.resolve()) and binding(path) == fact
            return path
        original_matrix = load(historical_file(reference['original_matrix_receipt']))
        assert original_matrix['passed'] is original_matrix['unchanged_inputs'] is True
        historical_builds = load(historical_file(original_matrix['builds']))
        original_case = historical_builds['cases']['Healthy']
        assert (ROOT / original_case['build']).resolve() == historical.resolve()
        assert cases['predecessor']['artifacts']['kernel.elf']['sha256'] == reference['cases']['Healthy']['native']['kernel_sha256']
        for name in ['kernel.elf', 'bzImage']:
            expected = original_case['artifacts'][name]
            assert set(expected) == {'bytes', 'sha256'}
            assert all(binding(historical / name)[key] == value for key, value in expected.items())
            assert (ROOT / cases['predecessor']['build'] / name).read_bytes() == (historical / name).read_bytes()
        selected = ROOT / cases['selected']['build']
        raw, metadata = read_artifacts(selected)
        result.update(construction=binding(construction), construction_seconds=built['seconds'],
            construction_resources=built['resources'], cases=cases,
            historical_reference=binding(reference_path), predecessor_bytes_preserved=True,
            independent=inspect(raw, metadata), controls=controls(raw, metadata))
        for name in ['boot_domain_returned_resource.py', Path(__file__).name]:
            ast.parse((ROOT / 'linux-kernel/tools/user-memory' / name).read_text())
        env = {k: v for k, v in os.environ.items()
               if not k.startswith('TOPAL_TEST_') and k != 'TOPAL_PINNED_STATIC_USER_IMAGE'}
        env.update(RUST_MIN_STACK='16777216', RUST_TEST_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
        # The selected filters include real LLVM compilation and existing
        # ownership/context/ABI checks. Ignored native cases stay separate.
        commands = [
            ('compiler-domain', ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1',
                                'systems_boot_image::domain_failure', '--', '--test-threads=1']),
            ('compiler-backing', ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1',
                                 'systems_image_backing', '--', '--test-threads=1']),
            ('provider-refusal', ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1',
                                 'provider_failure_', '--', '--test-threads=1']),
            ('source-order', ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1',
                             'boot_participant_source_lowering_', '--', '--test-threads=1']),
            ('compiler-check', ['cargo', 'check', '-p', 'topal-compiler', '--lib', '--locked', '-j1']),
            ('user-models', ['python3', '-B', '-m', 'unittest', 'discover', '-v', '-s',
                             'linux-kernel/tools/user-memory', '-p', 'test_*.py']),
            ('process-models', ['python3', '-B', '-m', 'unittest', 'discover', '-v', '-s',
                                'linux-kernel/tools/process-memory', '-p', 'test_*.py']),
            ('format', ['cargo', 'fmt', '--all', '--', '--check']),
            ('rust-size', ['python3', '-B', 'scripts/check_rust_file_sizes.py']),
            ('whitespace', ['git', '-c', 'core.whitespace=blank-at-eol,blank-at-eof,space-before-tab',
                            'diff', '--check'])]
        for label, argv in commands:
            argv = ['rtk', 'proxy', *argv]
            log = output / (label + '.log')
            row = dict(argv=argv, state='running')
            result['commands'][label] = row
            save()
            command_start = time.monotonic()
            with log.open('w') as stream:
                process = subprocess.run(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
            text = log.read_text()
            row.update(state='finished', exit_code=process.returncode, log=binding(log),
                seconds=time.monotonic() - command_start)
            assert process.returncode == 0, label
            if label in ['user-models', 'process-models']:
                row['tests'] = [int(n) for n in re.findall(r'^Ran (\d+) tests? in ', text, re.M)]
                assert row['tests'] == [387 if label == 'user-models' else 83]
                assert re.search(r'^OK\s*$', text, re.M)
            elif label in ['compiler-domain', 'compiler-backing', 'provider-refusal', 'source-order']:
                matches = re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;', text)
                assert len(matches) == 1 and int(matches[0][0]) > 0 and int(matches[0][1]) == 0
                row.update(tests_passed=int(matches[0][0]), ignored=int(matches[0][2]))
            save()
        result['source_hashes_after'] = hashes(paths)
        result['unchanged_inputs'] = result['source_hashes_after'] == before
        assert result['unchanged_inputs']
        assert set(watched()) <= set(before)
        events = dict((k, int(v)) for k, v in
            (line.split() for line in (resources / 'memory.events').read_text().splitlines()))
        assert all(events[k] == 0 for k in ['oom', 'oom_kill', 'oom_group_kill'])
        result['passed'] = True
    except BaseException as error:
        result['error'] = repr(error)
        result['traceback'] = traceback.format_exc()
    result['seconds'] = time.monotonic() - started
    save()
    print(json.dumps({k: result.get(k) for k in ['passed', 'error', 'seconds', 'resources', 'controls']}, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
