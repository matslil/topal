"""Read actual pinned-QEMU CPU halt state after debugger detachment.

Only capability negotiation and read-only status/register queries are sent.
The VM must remain running: debugger suspension cannot satisfy this check.
QMP/HMP research: https://www.qemu.org/docs/master/interop/qmp-spec.html and
https://www.qemu.org/docs/master/interop/qemu-qmp-ref.html . HMP is deliberately
restricted to the separately verified QEMU 10.2.2 x86 provider, not a stable ABI.
"""
import json
import re
import socket
import time


class ReadOnlyQmp:
    def __init__(self, path, transcript):
        self.socket = socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        self.socket.settimeout(2)
        self.socket.connect(str(path))
        self.stream = self.socket.makefile('rwb',buffering=0)
        self.transcript = transcript
        self.received_bytes = 0
        try:
            greeting = self.receive()
            assert greeting['QMP']['version']['qemu'] == dict(major=10,minor=2,micro=2)
            self.sequence = 0
            self.query('qmp_capabilities')
        except BaseException:
            self.close()
            raise

    def receive(self):
        line = self.stream.readline(1 << 20)
        assert line and len(line) < 1 << 20
        self.received_bytes += len(line)
        assert self.received_bytes <= 4 << 20
        value = json.loads(line)
        self.transcript.append(dict(received=value))
        return value

    def query(self, command, arguments=None):
        assert command in ['qmp_capabilities','query-status','query-cpus-fast','human-monitor-command']
        if command == 'human-monitor-command':
            assert set(arguments) == {'command-line'}
            assert re.fullmatch(r'info registers [0-9]+',arguments['command-line'])
        else:
            assert arguments is None
        self.sequence += 1
        request = dict(execute=command,id=self.sequence)
        if arguments is not None:
            request['arguments'] = arguments
        self.transcript.append(dict(sent=request))
        self.stream.write(json.dumps(request).encode()+b'\n')
        deadline = time.monotonic()+2
        for _ in range(100):
            remaining = deadline-time.monotonic()
            assert remaining > 0, 'QMP response deadline expired'
            self.socket.settimeout(remaining)
            response = self.receive()
            if 'event' in response:
                continue
            assert response.get('id') == self.sequence and 'error' not in response
            return response['return']
        raise AssertionError('too many asynchronous QMP events')

    def close(self):
        self.stream.close()
        self.socket.close()


def observe(path, work, expected_cpu_count):
    result = dict(passed=False,debugger_detached=True,expected_cpu_count=expected_cpu_count,
        scope='Actual HLT after native terminal entry; no owner or stop-certificate authority',
        transcript=[],samples=[])
    client = None
    try:
        client = ReadOnlyQmp(path,result['transcript'])
        deadline = time.monotonic()+5
        for _ in range(128):
            before = client.query('query-status')
            assert before['running'] is True and before['status'] == 'running'
            cpus = client.query('query-cpus-fast')
            assert sorted(c['cpu-index'] for c in cpus) == list(range(expected_cpu_count))
            assert all(c['target'] == 'x86_64' for c in cpus)
            registers = []
            for index in range(expected_cpu_count):
                text = client.query('human-monitor-command',{'command-line':f'info registers {index}'})
                cpu = re.search(r'\bCPU#([0-9]+)\b',text)
                halted = re.search(r'\bHLT=([01])\b',text)
                assert cpu and int(cpu.group(1)) == index and halted
                registers.append(dict(cpu=index,halted=int(halted.group(1)),monitor=text))
            after = client.query('query-status')
            assert after['running'] is True and after['status'] == 'running'
            result['samples'].append(dict(before=before,cpus=cpus,registers=registers,after=after))
            if all(r['halted'] == 1 for r in registers):
                result['passed'] = True
                return result
            assert time.monotonic() < deadline, 'native CPUs did not reach HLT'
            time.sleep(.02)
        raise AssertionError('halt observation guard exhausted')
    finally:
        if client is not None:
            client.close()
        (work/'post-detach-halt.json').write_text(json.dumps(result,indent=2)+'\n')
