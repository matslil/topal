"""Qualify selected provider-failure paths and the preceding kernel cohort.

TOPAL-SYSTEMS-BOOT-DOMAIN-PROVIDER-FATAL-001.
Invoke through scripts/run_bounded.py. Component/model/build-only evidence,
selected VM protocols and full compiler legacy VM fixtures remain distinct.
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
sys.path.insert(0, str(ROOT / 'linux-kernel/labs/qemu/x86_64'))
import boot_domain_provider_inspect as observer
from boot_domain_process_producer import decode_failure_site, bind_boot_resource, bind_application
from boot_participant_source_lowering import check_inputs
from boot_domain_provider_native import owned_functions


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(path.read_text())


def binding(path):
    data = path.read_bytes()
    return dict(path=str(path.relative_to(ROOT)), bytes=len(data), sha256=sha(data))


def write(path, value):
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


class Cohort:
    def __init__(self, output):
        self.output = output
        output.mkdir(parents=True, exist_ok=False)
        temporary = output / 'temporary'
        temporary.mkdir()
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith('TOPAL_TEST_') and key != 'TOPAL_PINNED_STATIC_USER_IMAGE'}
        self.env.update(RUST_MIN_STACK='16777216', RUST_TEST_THREADS='1',
                        PYTHONDONTWRITEBYTECODE='1', TMPDIR=str(temporary))
        group = next(row.split(':', 2)[2] for row in Path('/proc/self/cgroup').read_text().splitlines()
                     if row.startswith('0::'))
        self.resources = Path('/sys/fs/cgroup') / group.lstrip('/')
        assert 'topal-bounded-' in group and (self.resources / 'memory.swap.max').read_text().strip() == '0'
        self.before = observer.source_hashes()
        self.record = dict(schema='topal.kernel.boot-domain-provider-fatal/1', passed=False,
            rule='TOPAL-SYSTEMS-BOOT-DOMAIN-PROVIDER-FATAL-001', watched_inputs=self.before,
            commands={}, cases={}, public_initialization_certified=False, production_qualified=False,
            scope='Selected native provider-failure paths plus unchanged preceding kernel qualification')
        self.start = time.monotonic()
        self.save()

    def save(self):
        self.record['resources'] = {name: (self.resources / name).read_text().strip()
            for name in ['memory.max', 'memory.peak', 'memory.swap.max', 'memory.events']}
        write(self.output / 'qualification.json', self.record)

    def run(self, label, arguments, expected=None):
        argv = ['rtk', 'proxy', *arguments]
        row = dict(argv=argv, state='running')
        self.record['commands'][label] = row
        self.save()
        start = time.monotonic()
        log = self.output / (label + '.log')
        with log.open('w') as stream:
            result = subprocess.run(argv, cwd=ROOT, env=self.env,
                stdout=stream, stderr=subprocess.STDOUT, check=False)
        data = log.read_bytes()
        counts = [list(map(int, values)) for values in
            re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;', data.decode())]
        row.update(state='finished', exit_code=result.returncode, seconds=time.monotonic() - start,
                   test_counts=counts, log=binding(log))
        self.save()
        print(label, result.returncode, counts, flush=True)
        assert result.returncode == 0, label
        if expected is not None:
            assert counts == expected, (label, counts)
        return data.decode()

    def components(self):
        test = ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1']
        files = ['systems_boot_domain_syscall_context', 'systems_artifact_tests_boot_participants',
            'systems_boot_domain_native_tests', 'systems_boot_domain_failure_tests',
            'systems_boot_domain_inspection', 'systems_root_encoder_boot_participants']
        commands = {
            'format': ['cargo', 'fmt', '--all', '--', '--check'],
            'included-format': ['rustfmt', '--check', '--edition', '2024',
                *['src/topal-compiler/src/' + name + '.rs' for name in files]],
            'context-models': ['python3', '-B', '-m', 'unittest', 'discover', '-s',
                'linux-kernel/tools/user-memory', '-p', 'test_boot_domain_provider_context.py'],
            'source-order': test + ['boot_participant_source_lowering_', '--', '--test-threads=1'],
            'phase-refusal': test + ['systems_artifact::tests::provider_failure_dispatch_refuses_unqualified_phase_without_shared_reads',
                '--', '--exact', '--test-threads=1'],
            'retained-source-calls': test + ['systems_artifact::tests::provider_failure_source_calls_require_prior_successful_native_retention',
                '--', '--exact', '--test-threads=1'],
            'runtime-constructor-application': test + [
                'systems_boot_image::domain_failure::tests::boot_domain_failure_user_probe_binds_actual_source_owners_and_preserves_global_inspection',
                '--', '--exact', '--test-threads=1', '--nocapture'],
            'non-test-provider': ['cargo', 'check', '-p', 'topal-compiler', '--lib', '--locked', '-j1'],
            'Rust-ceiling': ['python3', '-B', 'scripts/check_rust_file_sizes.py'],
        }
        for label, command in commands.items():
            self.run(label, command, [[3, 0, 0]] if label == 'source-order'
                     else [[1, 0, 0]] if label in ['phase-refusal', 'retained-source-calls', 'runtime-constructor-application'] else None)
        path = self.output / 'components/qualification.json'
        assert observer.source_hashes() == self.before
        write(path, dict(passed=True, unchanged_inputs=True, watched_inputs=self.before,
            new_vm_runs=0, native_qualified=False,
            commands={name: self.record['commands'][name] for name in commands}))
        self.record['components'] = binding(path)
        self.save()
        return path

    def builds(self, components):
        text = self.run('build-only', ['cargo', 'test', '-p', 'topal-compiler', '--lib', '--locked', '-j1',
            'systems_boot_image::domain_failure::native_tests::provider_failure_selected_images_link_without_qualifying_native_contexts',
            '--', '--ignored', '--exact', '--test-threads=1', '--nocapture'], [[1, 0, 0]])
        cases = re.findall(r'provider-failure build-only case ([A-Za-z]+): ([^\n]+)', text)
        assert [name for name, path in cases] == observer.LABELS
        result = dict(passed=False, unchanged_inputs=False, components=binding(components),
            command=self.record['commands']['build-only'], cases={}, source_hashes_before=self.before,
            new_vm_runs=0, native_qualified=False)
        names = ['kernel.elf', 'bzImage', 'root.o', 'root.t', 'boot-domain-contract.json',
            'provider-fatal-static-binding.json', 'image-tables-plan-binding.json', 'kernel-image-boot-binding.json',
            'source-component.json', 'linked-inputs.json', 'static-elf-abi-fixture.elf']
        for selected, (label, directory) in enumerate(cases):
            build = Path(directory).resolve()
            assert build.is_relative_to(CACHE.resolve())
            kernel = (build / 'kernel.elf').read_bytes()
            contract, static = load(build / 'boot-domain-contract.json'), load(build / 'provider-fatal-static-binding.json')
            site = decode_failure_site(kernel, contract)
            assert site['selection'] == selected and site == static['site']
            assert bind_boot_resource(site['producer'], load(build / 'kernel-image-boot-binding.json')) == static['boot_resource']
            assert check_inputs(contract, (build / 'root.t').read_bytes(), (build / 'root.o').read_bytes()) == static['source_inputs']
            application = None
            if selected in [2, 4]:
                application = bind_application((build / 'static-elf-abi-fixture.elf').read_bytes(),
                    (build / 'provider-fatal-user-linked.elf').read_bytes(), load(build / 'source-component.json'),
                    (ROOT / 'linux-kernel/labs/qemu/x86_64/user_extent_boot_domain_syscall_cases.c').read_bytes())
            assert application == static['application']
            result['cases'][label] = dict(selection=selected, build=str(build.relative_to(ROOT)),
                artifacts={name: {key: value for key, value in binding(build / name).items() if key != 'path'} for name in names},
                static_replay_passed=True, native_execution=False)
        result['source_hashes_after'] = observer.source_hashes()
        result['passed'] = result['unchanged_inputs'] = result['source_hashes_after'] == self.before
        assert result['passed']
        path = self.output / 'builds/qualification.json'
        write(path, result)
        for case in result['cases'].values():
            observer.fixture(ROOT / case['build'], path)
        self.record['builds'] = binding(path)
        self.save()
        return path

    def activation(self, builds):
        text = self.run('provider-models', ['python3', '-B', '-m', 'unittest', 'discover',
            '-s', 'linux-kernel/tools/user-memory', '-p', 'test_boot_domain_provider_*.py'])
        assert re.search(r'^Ran 16 tests in ', text, re.M) and re.search(r'^OK\s*$', text, re.M)
        proof = load(builds)
        result = dict(passed=False, unchanged_inputs=False, models=dict(run=16, failures=0, errors=0),
            cases={}, new_vm_runs=0, native_qualified=False, source_hashes_before=self.before)
        for label in observer.LABELS:
            case = proof['cases'][label]
            inputs = observer.fixture(ROOT / case['build'], builds)
            program = observer.profile(inputs)
            ast.parse(program['prefix'] + program['program'])
            local = {role: owned_functions(inputs['kernel'], role, names) for role, names in [
                ('boot-domain-syscall-runtime', ['d.send', 'd.park', 'd.counter', 'd.read', 'd.time_ok', 'topal_x86_boot_domain_abort_v1']),
                ('boot-domain-syscall-constructor', ['p.park'])]}
            result['cases'][label] = dict(build=case['build'], selection=case['selection'],
                kernel_sha256=sha(inputs['kernel']), owned_functions=local,
                program_sha256=sha((program['prefix'] + program['program']).encode()), native_execution=False)
        result['source_hashes_after'] = observer.source_hashes()
        result['passed'] = result['unchanged_inputs'] = result['source_hashes_after'] == self.before
        assert result['passed']
        path = self.output / 'activation/qualification.json'
        write(path, result)
        self.record['activation'] = binding(path)
        self.save()
        return path

    def native(self, builds, activation):
        proof = load(builds)
        for selected, label in enumerate(observer.LABELS):
            build = ROOT / proof['cases'][label]['build']
            args = ['python3', '-B', 'linux-kernel/labs/qemu/x86_64/boot_domain_provider_inspect.py', str(build),
                    '--build-qualification', str(builds), '--observer-qualification', str(activation)]
            self.run(label + '-guest', args)
            self.run(label + '-readback', args + ['--replay-only'])
            path = build / 'boot-domain-provider-native/provider-readback.json'
            result = load(path)
            assert result['passed'] is result['native_execution'] is True and result['selection'] == selected
            assert result['saved_record_controls']['passed'] and result['saved_record_controls']['rejected'] > 0
            if selected:
                assert result['hardware_halt_verified'] and result['halt_controls']['passed']
                protocol = result['replay']['selected']
                assert protocol['complete_protocol'] == (selected in [1, 2])
                assert protocol['pending_mask'] == (0 if selected in [1, 2] else 2 if selected == 3 else 3)
                assert protocol['actual_entry_records'] == (2 if selected in [1, 2] else 1 if selected == 3 else 0)
                if selected != 4:
                    contexts = protocol['context_records']
                    assert [(row['participant'], row['purpose']) for row in contexts] == (
                        [(0, 4), (1, 2)] if selected == 2 else [(0, 1), (1, 2)] if selected == 1 else [(0, 1)])
                else:
                    assert protocol['admitted_coordinator'] is False and protocol['rejected_context_checked']
            else:
                assert result['replay']['selected']['healthy_retention_checked']
                assert result['replay']['selected']['bridge_returns'] == 3
                assert result['replay']['selected']['ordinary_retirement']['phases'] == 7
            assert result['public_initialization_certified'] is result['production_qualified'] is False
            self.record['cases'][label] = dict(build=str(build.relative_to(ROOT)), native=result, readback=binding(path))
            self.save()

    def main(self):
        try:
            components = self.components()
            builds = self.builds(components)
            activation = self.activation(builds)
            self.native(builds, activation)
            predecessor = self.output / 'predecessor'
            self.run('predecessor-cohort', ['python3', '-B',
                'linux-kernel/tools/user-memory/run_boot_participant_source_lowering.py', str(predecessor)])
            result = load(predecessor / 'qualification.json')
            assert result['passed'] and result['unchanged_inputs']
            reference_path = ROOT / 'linux-kernel/tools/user-memory/results/stage-4-boot-participant-source-lowering.json'
            reference = load(reference_path)
            assert reference['passed'] and reference['unchanged_inputs']
            current, original, compared = result, reference, 0
            # Four source, four domain, three continuation and three entry
            # profiles, followed by the backing/startup pair and legacy build.
            for depth in range(4):
                assert set(current['cases']) == set(original['cases'])
                for label, case in current['cases'].items():
                    for artifact in ['kernel.elf', 'bzImage']:
                        assert case['artifacts'][artifact] == original['cases'][label]['artifacts'][artifact]
                    compared += 1
                current, original = current['predecessor'], original['predecessor']
            assert current['artifacts']['kernel.elf'] == original['artifacts']['kernel.elf']
            for name in ['kernel.elf', 'bzImage']:
                assert binding(ROOT / current['guest_build'] / name)['sha256'] == binding(ROOT / original['guest_build'] / name)['sha256']
                assert binding(ROOT / current['old_startup']['path'] / name)['sha256'] == binding(ROOT / original['old_startup']['path'] / name)['sha256']
            assert current['predecessor']['legacy_build']['kernel_sha256'] == original['predecessor']['legacy_build']['kernel_sha256']
            assert compared == 14
            self.record['predecessor_byte_identity'] = dict(reference=binding(reference_path),
                selected_kernel_boot_pairs=compared + 2, legacy_build_only_kernel=True)
            self.record['predecessor'] = result
            events = dict((key, int(value)) for key, value in
                (line.split() for line in (self.resources / 'memory.events').read_text().splitlines()))
            assert all(events[key] == 0 for key in ['oom', 'oom_kill', 'oom_group_kill'])
            assert (self.resources / 'memory.swap.max').read_text().strip() == '0'
            self.record['passed'] = True
        except BaseException:
            self.record['failure'] = traceback.format_exc()
            print(self.record['failure'], flush=True)
        finally:
            self.record['unchanged_inputs'] = self.before == observer.source_hashes()
            self.record['passed'] &= self.record['unchanged_inputs']
            self.record['seconds'] = time.monotonic() - self.start
            self.save()
        return 0 if self.record['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    assert output.is_relative_to(CACHE.resolve())
    raise SystemExit(Cohort(output).main())
