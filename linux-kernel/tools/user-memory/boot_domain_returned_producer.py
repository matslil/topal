"""TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-PHASE-001: selected x86 instruction binding.

Static decoding and altered byte buffers grant no live or native authority.
"""
import hashlib
import struct

from boot_domain_process_producer import REGISTER_SAVES, one
from boot_participant_source_lowering import loaded


PREFIX = bytes.fromhex(
    '654889242530000000'       # save terminal syscall SP at GS:48
    '65488b0425100000000f22d8' # restore parent CR3 from GS:16
    '65488b242508000000'       # restore privileged resume SP from GS:8
    '65c604250000000002')     # write state 2 at GS:0
CLEAR_REGISTERS = b''.join(bytes.fromhex('6548c70425') + struct.pack('<I', offset)
                         + bytes(4) for _, _, _, offset in REGISTER_SAVES)
TRANSFER = PREFIX + CLEAR_REGISTERS + bytes.fromhex('0f01f8e9')
SELF_CLEAR = bytes.fromhex('6548c70425') + struct.pack('<I', 256) + bytes(4)
EPILOGUE = bytes.fromhex('0faef04883c428b801000000c3')


def inspect_kernel(kernel, facts):
    """Bind complete image/function bytes before decoding this selected ABI."""
    process = facts['process']
    assert all(type(process[key]) is int and process[key] > 0 for key in ['address', 'size'])
    assert hashlib.sha256(kernel).hexdigest() == facts['kernel_sha256']
    body = loaded(kernel, process['address'], process['size'])
    assert hashlib.sha256(body).hexdigest() == facts['process_body_sha256']
    call = loaded(kernel, facts['root_call'], 5)
    assert call[0] == 0xe8 and facts['root_call'] + 5 == facts['caller_return']
    assert facts['root_call'] + 5 + struct.unpack_from('<i', call, 1)[0] == process['address']
    caller = loaded(kernel, facts['caller_return'], 12)
    sites = inspect_body(body, caller, facts)
    return dict(sites=sites, static_controls=controls(body, caller, facts, sites),
                live_authority=False, native_execution=False, new_vm_runs=0)


def inspect_body(body, caller, facts):
    base = facts['process']['address']
    self_clear = one(body, SELF_CLEAR)
    terminal = one(body, TRANSFER)
    displacement = terminal + len(TRANSFER)
    target = displacement + 4 + struct.unpack_from('<i', body, displacement)[0]
    success = one(body, EPILOGUE)
    assert self_clear < terminal < target < success
    assert body[target:target + 2] == bytes.fromhex('31f6')
    assert base + success == facts['success_epilogue']
    assert base + success + len(EPILOGUE) - 1 == facts['success_ret']
    assert caller.hex() == facts['caller_check_bytes'] and len(caller) == 12
    assert caller[:4] == bytes.fromhex('84c00f84')
    assert facts['caller_return'] + 8 + struct.unpack_from('<i', caller, 4)[0] == facts['caller_fatal']
    assert caller[8:11] == bytes.fromhex('4883c4')
    assert caller[11] == facts['argument_bytes'] == 104
    assert facts['after_argument_unwind'] == facts['caller_return'] + 12
    return dict(self_clear=base + self_clear, terminal_transfer=base + terminal,
        state2_store=base + terminal + len(PREFIX) - 9,
        cleanup_entry=base + target, success_epilogue=base + success,
        success_ret=facts['success_ret'], complete_syscall_register_clear_count=len(REGISTER_SAVES),
        transfer_bytes=len(TRANSFER) + 4, source_argument_bytes=104)


def controls(body, caller, facts, sites):
    start = sites['terminal_transfer'] - facts['process']['address']
    self_at = sites['self_clear'] - facts['process']['address']
    epilogue = sites['success_epilogue'] - facts['process']['address']
    cases = [
        ('changed-completed-state', 'body', start + len(PREFIX) - 1, 1),
        ('foreign-root-register', 'body', start + PREFIX.index(bytes.fromhex('0f22d8')) + 2, 0xd0),
        ('foreign-resume-field', 'body', start + PREFIX.index(bytes.fromhex('65488b242508000000')) + 5, 16),
        ('uncleared-syscall-register', 'body', start + len(PREFIX) + 9, 1),
        ('missing-swapgs', 'body', start + len(PREFIX) + len(CLEAR_REGISTERS) + 2, 0xf9),
        ('uncleared-self-field', 'body', self_at + len(SELF_CLEAR) - 1, 1),
        ('failed-success-result', 'body', epilogue + len(EPILOGUE) - 5, 0),
        ('missing-source-result-test', 'caller', 0, 0x90),
        ('foreign-source-argument-unwind', 'caller', 11, 96),
    ]
    rejected = []
    for name, selected, offset, value in cases:
        altered_body, altered_caller = bytearray(body), bytearray(caller)
        (altered_body if selected == 'body' else altered_caller)[offset] = value
        try:
            inspect_body(bytes(altered_body), bytes(altered_caller), facts)
        except (AssertionError, ValueError, IndexError, struct.error):
            rejected.append(name)
        else:
            raise AssertionError('altered producer accepted: ' + name)
    altered = bytearray(body)
    struct.pack_into('<i', altered, start + len(TRANSFER), -(start + len(TRANSFER) + 8))
    try:
        inspect_body(bytes(altered), caller, facts)
    except (AssertionError, ValueError, IndexError, struct.error):
        rejected.append('foreign-cleanup-branch')
    else:
        raise AssertionError('foreign cleanup branch accepted')
    assert len(rejected) == 10
    return dict(rejected=len(rejected), controls=rejected,
        scope='Structural byte-buffer controls only; full image digests are checked separately')
