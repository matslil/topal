"""Alter saved observations only. No guest, executable or live state is changed."""
from copy import deepcopy
import hashlib

from boot_domain_context import FIELDS


def inspect_halt_session(record):
    from boot_domain_failure_native import inspect_halt
    result = inspect_halt(record)
    identities = [(cpu['cpu-index'], cpu['thread-id']) for cpu in record['samples'][0]['cpus']]
    assert all([(cpu['cpu-index'], cpu['thread-id']) for cpu in sample['cpus']] == identities
               for sample in record['samples'])
    return result


def inspect_halt_controls(record):
    inspect_halt_session(record)
    def suspended(value):
        value['samples'][-1]['before'] = dict(running=False, status='debug')
    def command(value):
        next(row['sent'] for row in value['transcript']
            if row.get('sent', {}).get('execute') == 'human-monitor-command')['arguments']['command-line'] = 'stop'
    def unhalted(value):
        cpu = value['samples'][-1]['registers'][1]
        old = cpu['monitor']
        cpu['monitor'] = old.replace('HLT=1', 'HLT=0')
        cpu['halted'] = 0
        for row in value['transcript']:
            response = row.get('received', {})
            if response.get('id') == 5 * len(value['samples']):
                assert response['return'] == old
                response['return'] = cpu['monitor']
    cases = [
        ('debugger-suspension', suspended),
        ('state-changing-monitor-command', command),
        ('coherent-unhalted-cpu', unhalted),
        ('missing-cpu', lambda value: value['samples'][-1]['cpus'].pop()),
        ('unexpected-vm-event', lambda value: value['transcript'].append(dict(received=dict(event='STOP')))),
        ('missing-detach', lambda value: value.__setitem__('debugger_detached', False)),
        ('missing-samples', lambda value: value.__setitem__('samples', [])),
    ]
    rejected = []
    for name, change in cases:
        candidate = deepcopy(record)
        change(candidate)
        try:
            inspect_halt_session(candidate)
        except (AssertionError, KeyError, ValueError, IndexError):
            rejected.append(name)
        else:
            raise AssertionError('altered hardware-halt record accepted: ' + name)
    if len(record['samples']) > 1:
        candidate = deepcopy(record)
        cpus = candidate['samples'][-1]['cpus']
        cpus[0]['thread-id'] += 10000
        response_id = 5 * len(candidate['samples']) - 2
        response = next(row['received'] for row in candidate['transcript']
            if row.get('received', {}).get('id') == response_id)
        response['return'] = deepcopy(cpus)
        try:
            inspect_halt_session(candidate)
        except (AssertionError, KeyError, ValueError, IndexError):
            rejected.append('coherent-replaced-cpu-thread')
        else:
            raise AssertionError('CPU thread replacement accepted')
    return dict(passed=True, rejected=len(rejected), controls=rejected,
        scope='Altered saved QMP transcripts only; no live monitor command or guest-state mutation')


def inspect_controls(observed, selected, replay, read):
    """Each control must be rejected by the complete selected reader."""
    replay(observed, read)
    cases = []

    def add(name, change):
        cases.append((name, change))

    def set_call(index, key, value):
        return lambda record: record['domain_calls'][index].__setitem__(key, value)

    def entry(record, cpu=0):
        rows = [row for row in record['terminal_events'] if row['kind'] == 2 and row['slot'] == cpu]
        assert len(rows) == 1
        return rows[0]

    def final(record):
        return record['terminal_events'][-1]['state']['journal']

    add('missing-source-initialization', lambda value: value['domain_calls'].pop(0))
    add('wrong-source-operation', set_call(0, 'operation', 1))
    add('foreign-source-caller', set_call(0, 'return_pc', observed['domain_calls'][0]['return_pc'] + 1))
    add('wrong-source-ordinal', set_call(0, 'ordinal', 99))
    add('foreign-source-thread', set_call(0, 'ptid', [7, 7, 7]))
    add('invented-source-result' if selected == 3 else 'failed-native-source-result', set_call(0, 'result', 0))
    add('missing-initial-phase', lambda value: value['phases'].pop(2))
    add('foreign-initial-root', lambda value: value['phases'][0]['controls'].__setitem__('cr3', 0))
    add('unpinned-initial-owner', lambda value: value['phases'][0]['banks'][0]['record'].__setitem__(6, 0))
    add('injected-state-claim', lambda value: value.__setitem__('target_state_injected', True))
    add('missing-native-cpu', lambda value: value['domain_calls'][0]['state_before']['cpus'].pop())
    add('application-privilege-at-source-call', lambda value: value['domain_calls'][0]['before']['registers'].__setitem__('cs', 43))
    if selected != 3:
        add('missing-immediate-consumer', lambda value: value['domain_calls'].pop(1))
        add('failed-immediate-consumer', set_call(1, 'result', 0))
        add('foreign-consumer-return-marker', set_call(1, 'return_site', 0))
        add('missing-retention-return', lambda value: value['domain_calls'][1].pop('after'))
        add('lost-ready-member-at-source-return', lambda value: value['domain_calls'][1]['state_after']['journal'].__setitem__(4, 1))
    if selected == 0:
        add('missing-late-validation', lambda value: value['domain_calls'].pop())
        add('poison-during-healthy-retirement', lambda value: value['domain_calls'][-1]['state_after']['journal'].__setitem__(1, 1))
        add('missing-ordinary-retirement', lambda value: value['phases'].pop())
        add('lost-ordinary-exit', lambda value: value['retention_events'].pop())
        add('invented-fatal-observation', lambda value: value.__setitem__('provider_abort', dict(reason=30201)))
    elif selected in [1, 2, 3]:
        add('missing-actual-bsp-entry', lambda value: value['terminal_events'].remove(entry(value)))
        if selected != 3:
            add('missing-actual-ap-entry', lambda value: value['terminal_events'].remove(entry(value, 1)))
        add('duplicate-native-entry', lambda value: value['terminal_events'].insert(0, deepcopy(entry(value))))
        add('ack-before-native-entry', lambda value: value['terminal_events'][0]['state']['journal'].__setitem__(7, 1))
        add('foreign-acknowledgment-bit', lambda value: value['terminal_events'][0]['state']['journal'].__setitem__(7, 4))
        add('acknowledgment-regression', lambda value: final(value).__setitem__(7, 0))
        add('wrong-coordinator', lambda value: value['terminal_events'][-1].__setitem__('slot', 1))
        add('wrong-final-outcome', lambda value: value['terminal_events'][-1].__setitem__('kind', 4 if selected == 3 else 5))
        add('missing-final-observation', lambda value: value['terminal_events'].pop())
        for name, index, replacement in [
            ('first-reason', 1, 1), ('epoch', 2, 2), ('inventory', 3, 1),
            ('route-readiness', 4, 0), ('notification-request', 5, 1),
            ('controller-delivery', 6, 1), ('deadline-span', 8, 0),
            ('initial-deadline-counter', 9, 0), ('failure-flags', 10, 0 if selected == 3 else 4),
            ('coordinator-election', 11, 0), ('clock-readiness', 12, 0), ('unexpected-mode', 20, 0)]:
            add(name, lambda value, index=index, replacement=replacement: final(value).__setitem__(index, replacement))
        add('disabled-clock', lambda value: value['terminal_events'][-1]['state']['clock'].__setitem__('config', 0))
        add('regressing-clock', lambda value: value['terminal_events'][-1]['state']['clock'].__setitem__('counter', 0))
        for register in ['cr0', 'cr3', 'cr4', 'cs', 'rsp']:
            add('current-' + register, lambda value, register=register: entry(value)['registers'].__setitem__(register, 0))
        add('foreign-terminal-thread', lambda value: entry(value).__setitem__('ptid', [9, 9, 9]))
        for index in FIELDS:
            mask = 256 if index == 22 else 1
            add('captured-context-' + str(index),
                lambda value, index=index, mask=mask: entry(value)['state']['journal'].__setitem__(64 + index,
                    entry(value)['state']['journal'][64 + index] ^ mask))
        add('foreign-frame-pointer', lambda value: entry(value)['state']['journal'].__setitem__(67, 0))
        add('saved-application-selector', lambda value: entry(value)['state']['journal'].__setitem__(69, 43))
        add('saved-application-stack', lambda value: entry(value)['state']['journal'].__setitem__(71, 0x7fe000))
        add('late-record-overwrite', lambda value: final(value).__setitem__(73, 0))
        add('lost-retained-owner', lambda value: entry(value)['state']['ordinary_banks'][0]['record'].__setitem__(6, 0))
        add('changed-retained-owner-bytes', lambda value: entry(value)['state']['ordinary_banks'][0].__setitem__('sha256', '0' * 64))
        add('lost-support-owner', lambda value: entry(value)['state']['backing']['journal'].__setitem__(3, 0))
        if selected == 1:
            add('foreign-bootstrap-call-stack', lambda value: value['provider_abort']['context']['registers'].__setitem__('rsp', 0x109000))
        if selected == 3:
            add('lost-early-ap-entry', lambda value: value.pop('early_ap'))
            add('foreign-early-ap-thread', lambda value: value['early_ap'].__setitem__('ptid', value['provider_abort']['ptid']))
            for register in ['cr0', 'cr3', 'cr4', 'cs', 'ss', 'rdi', 'rsi', 'rsp']:
                add('early-ap-' + register, lambda value, register=register:
                    value['early_ap']['context']['registers'].__setitem__(register, 0))
            for name, mask in [('cache-disable-cleared', 0x40000000), ('not-write-through-set', 0x20000000)]:
                add('early-ap-' + name, lambda value, mask=mask:
                    value['early_ap']['context']['registers'].__setitem__('cr0',
                        value['early_ap']['context']['registers']['cr0'] ^ mask))
            add('early-ap-foreign-efer', lambda value:
                value['early_ap']['context'].__setitem__('monitor',
                    value['early_ap']['context']['monitor'].replace('EFER=0000000000000500',
                        'EFER=0000000000000d00')))
            for name, index, replacement in [('released-live-bridge', 1, 0),
                    ('invented-completed-call', 3, 1), ('invented-continuation-snapshot', 4, 1)]:
                add(name, lambda value, index=index, replacement=replacement:
                    value['terminal_events'][-1]['state']['bridge'].__setitem__(index, replacement))
            add('invented-early-ap-reason', lambda value: value['early_ap']['state']['journal'].__setitem__(1, (2 << 32) | 1001))
            add('unready-ap-acknowledged', lambda value: final(value).__setitem__(7, 3))
            add('unready-ap-recorded', lambda value: final(value).__setitem__(160, 2))
            add('unready-ap-arrival-claimed', lambda value: value['early_ap']['state']['journal'].__setitem__(4, 3))
    else:
        assert selected == 4
        add('missing-context-rejection', lambda value: value.pop('context_rejection'))
        add('wrong-rejected-vector', lambda value: value['context_rejection'].__setitem__('vector', 6))
        add('wrong-rejected-slot', lambda value: value['context_rejection'].__setitem__('slot', 1))
        add('foreign-rejection-thread', lambda value: value['context_rejection'].__setitem__('ptid', [9, 9, 9]))
        for register in ['cr0', 'cr3', 'cr4', 'cs', 'ss', 'rsp']:
            replacement = 24 if register == 'ss' else 0
            add('rejected-current-' + register, lambda value, register=register, replacement=replacement:
                value['context_rejection']['context']['registers'].__setitem__(register, replacement))
        for index, replacement in [(0, 259), (1, 1), (2, 2), (3, 1), (4, 1), (5, 2),
            (6, 2), (7, 1), (8, 0), (9, 1), (10, 4), (11, 1), (12, 0), (64, 2), (160, 2)]:
            add('rejected-domain-field-' + str(index), lambda value, index=index, replacement=replacement:
                value['context_rejection']['state']['journal'].__setitem__(index, replacement))
        add('rejected-frame-pointer', lambda value: value['context_rejection'].__setitem__('frame', 0))
        add('rejected-frame-selector', lambda value: value['context_rejection']['frame_words'].__setitem__(3, 43))
        add('rejected-user-stack', lambda value: value['context_rejection']['frame_words'].__setitem__(5, 0x7fe000))
        add('invented-admitted-terminal-entry', lambda value: value.__setitem__('terminal_events', [dict(kind=2, slot=0)]))
    if selected in [2, 4]:
        for label, index, replacement in [('continuation', 1, 0), ('parent-root', 2, 0),
            ('process-root', 3, 0), ('self-pointer', 32, 0), ('saved-return-pc', 37, 0),
            ('saved-flags', 38, 0), ('saved-user-sp', 51, 0)]:
            add('producer-' + label, lambda value, index=index, replacement=replacement:
                value['kernel_failure_site']['state']['controller'].__setitem__(index, replacement))
        add('missing-process-entry', lambda value: value.pop('process_entry'))
        add('foreign-seventh-context-argument', lambda value: value['process_entry'].__setitem__('context_argument', 0))
        add('synthetic-application-request', lambda value: value['application_syscall']['context']['registers'].__setitem__('rip', 0x4a6100))
        add('different-application-request', lambda value: value['application_syscall']['context']['registers'].__setitem__('rax', 60))
        add('foreign-application-argument', lambda value: value['application_syscall']['context']['registers'].__setitem__('rdi', 1))
        add('foreign-application-caller', lambda value: value['application_syscall'].__setitem__('caller_return_pc', 0))
        add('missing-kernel-site', lambda value: value.pop('kernel_failure_site'))
        add('foreign-kernel-call-return', lambda value: value['provider_abort'].__setitem__('return_pc', 0))
        state_key = 'context_rejection' if selected == 4 else None
        for owner in range(5):
            def alter(value, owner=owner):
                state = value[state_key]['state'] if state_key else entry(value)['state']
                state['active_owners'][owner]['record'][6] = 0
            add('retired-active-owner-' + str(owner), alter)
        def lost_stack_pin(value):
            state = value[state_key]['state'] if state_key else entry(value)['state']
            state['active_owners'][4]['record'][6] = 1
        add('lost-second-user-stack-pin', lost_stack_pin)
    rejected = []
    for name, change in cases:
        candidate = deepcopy(observed)
        change(candidate)
        try:
            replay(candidate, read)
        except (AssertionError, KeyError, ValueError, IndexError):
            rejected.append(name)
        else:
            raise AssertionError('altered provider record accepted: ' + name)
    # Change an owned exception byte and truthfully recompute its saved digest.
    # Rejecting only a stale checksum would not cover this control's obligation.
    if selected:
        candidate = deepcopy(observed)
        state = candidate['context_rejection']['state'] if selected == 4 else entry(candidate)['state']
        region = state['backing']['regions']['slots']
        payload = bytearray(read(region['file']))
        payload[12288] ^= 1
        region['sha256'] = hashlib.sha256(payload).hexdigest()
        def altered_read(name):
            return bytes(payload) if name == region['file'] else read(name)
        try:
            replay(candidate, altered_read)
        except (AssertionError, KeyError, ValueError, IndexError):
            rejected.append('coherent-exception-byte-change')
        else:
            raise AssertionError('altered owned exception contents accepted')
    candidate = deepcopy(observed)
    if selected == 0:
        state = candidate['domain_calls'][-1]['state_after']
    else:
        state = candidate['context_rejection']['state'] if selected == 4 else entry(candidate)['state']
    region = state['backing']['regions']['root']
    payload = bytearray(read(region['file']))
    payload[0] ^= 64  # Nonleaf dirty is not an architected accessed-bit update.
    region['sha256'] = hashlib.sha256(payload).hexdigest()
    def altered_root_read(name):
        return bytes(payload) if name == region['file'] else read(name)
    try:
        replay(candidate, altered_root_read)
    except (AssertionError, KeyError, ValueError, IndexError):
        rejected.append('coherent-retained-root-change')
    else:
        raise AssertionError('altered retained support root accepted')
    assert len(rejected) == len(cases) + bool(selected) + 1
    return dict(passed=True, rejected=len(rejected), controls=rejected,
        scope='Altered saved observations and captured bytes only; not additional native cases',
        guest_state_mutation=False, application_patching=False)
