"""QMP transcript models only; these tests never launch or halt a guest."""
from copy import deepcopy
import unittest

from boot_domain_provider_controls import inspect_halt_session, inspect_halt_controls


def transcript():
    value = dict(passed=True, debugger_detached=True, expected_cpu_count=2, samples=[],
        transcript=[dict(received={'QMP': {'version': {'qemu': dict(major=10, minor=2, micro=2)}}})])
    sequence = 0
    def query(command, response, arguments=None):
        nonlocal sequence
        sequence += 1
        request = dict(execute=command, id=sequence)
        if arguments is not None:
            request['arguments'] = arguments
        value['transcript'].append(dict(sent=request))
        value['transcript'].append(dict(received={'id': sequence, 'return': deepcopy(response)}))
    query('qmp_capabilities', {})
    for _ in range(2):
        sample = dict(before=dict(running=True, status='running'), after=dict(running=True, status='running'),
            cpus=[{'cpu-index': index, 'thread-id': index + 100, 'target': 'x86_64'} for index in range(2)],
            registers=[dict(cpu=index, halted=1, monitor=f'CPU#{index} HLT=1') for index in range(2)])
        query('query-status', sample['before'])
        query('query-cpus-fast', sample['cpus'])
        for index in range(2):
            query('human-monitor-command', sample['registers'][index]['monitor'],
                {'command-line': f'info registers {index}'})
        query('query-status', sample['after'])
        value['samples'].append(sample)
    return value


class ProviderHalt(unittest.TestCase):
    def test_consistent_running_detached_transcripts_require_actual_halt_bits_and_read_only_commands(self):
        record = transcript()
        self.assertEqual(inspect_halt_session(record)['actual_halted_cpus'], 2)
        result = inspect_halt_controls(record)
        self.assertTrue(result['passed'])
        self.assertEqual(result['rejected'], 8)
        self.assertIn('coherent-unhalted-cpu', result['controls'])
        self.assertIn('coherent-replaced-cpu-thread', result['controls'])

    def test_monitor_response_and_command_cannot_be_rebound_independently(self):
        for change in [
            lambda value: value['transcript'][3]['sent'].__setitem__('execute', 'stop'),
            lambda value: value['samples'][0]['registers'][0].__setitem__('monitor', 'CPU#1 HLT=1'),
            lambda value: value['samples'][0]['cpus'][0].__setitem__('thread-id', 0),
        ]:
            record = transcript()
            change(record)
            with self.assertRaises((AssertionError, KeyError)):
                inspect_halt_session(record)


if __name__ == '__main__':
    unittest.main()
