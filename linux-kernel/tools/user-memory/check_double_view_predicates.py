"""TK-DEC-319 host-array check of the actual preparation and comparison templates."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from kernel_image_plan import require
from run_boot_domain_retained_native import CACHE, ROOT, binding, resource_group, save_result


HERE = Path(__file__).resolve().parent
RUNTIME = ROOT / 'src/topal-compiler/src/runtime'
PREPARE = RUNTIME / 'kernel_boot_domain_double_prepare.ll'
CHECK = RUNTIME / 'kernel_boot_domain_double_check.ll'
ARRAYS = HERE / 'double_view_arrays.c'


def host_module():
    # Keep only the data functions. Resolve their helpers to the fixture's
    # bounded array operations. The guest probe has no host definition.
    declaration, body = PREPARE.read_text().split('\n', 1)
    require(declaration == 'declare void @topal_x86_boot_domain_double_fault_probe_v1(ptr) noreturn',
            'unexpected preparation template')
    check = CHECK.read_text()
    body += check.replace('{{PREFIX}}', 'p') + check.replace('{{PREFIX}}', 'd')
    require(not re.search(r'\b(asm|load|store|inttoptr)\b|_probe_v1', body),
            'host templates must access data only through the array helpers')
    return body + """
@topal_x86_participant_slots_v1 = external global [589824 x i8]
@topal_x86_boot_domain_vectors_v1 = external global [8192 x i8]
declare void @snapshot(i32)
declare void @check_zero(i64, i64)
declare i64 @read_word(i64)
declare void @write_word(i64, i64)
declare void @require_view(i32, i64)
define internal void @p.c.snapshot(i1 %save) {
  %s = zext i1 %save to i32
  call void @snapshot(i32 %s)
  ret void
}
define internal void @p.zero(i64 %at, i64 %words) {
  call void @check_zero(i64 %at, i64 %words)
  ret void
}
define internal i64 @p.read(i64 %at) {
  %word = call i64 @read_word(i64 %at)
  ret i64 %word
}
define internal i64 @d.read(i64 %at) {
  %word = call i64 @read_word(i64 %at)
  ret i64 %word
}
define internal void @p.write(i64 %at, i64 %word) {
  call void @write_word(i64 %at, i64 %word)
  ret void
}
define internal void @p.require(i1 %ok, i64 %reason) {
  %v = zext i1 %ok to i32
  call void @require_view(i32 %v, i64 %reason)
  ret void
}
define void @prepare() {
  call void @p.df.prepare()
  ret void
}
define i32 @constructor_check() {
  %ok = call i1 @p.df.check()
  %v = zext i1 %ok to i32
  ret i32 %v
}
define i32 @runtime_check() {
  %ok = call i1 @d.df.check()
  %v = zext i1 %ok to i32
  ret i32 %v
}
"""


def run():
    require(__debug__, 'run with assertions enabled')
    resource = resource_group()
    CACHE.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='double-view-arrays-', dir=CACHE))
    sources = [Path(__file__), ARRAYS, PREPARE, CHECK]
    result = dict(schema='topal.kernel.double-view-arrays/1', passed=False, new_vm_runs=0,
                  native_qualified=False, owner_authority=False, snapshot_assumed=True,
                  inputs=[binding(path) for path in sources], commands=[])
    print(work.relative_to(ROOT))

    def command(*args):
        argv = ['rtk', 'proxy', *map(str, args)]
        result['commands'].append(argv)
        return subprocess.check_output(argv, cwd=work, text=True, timeout=30)

    try:
        if os.environ.get('TOPAL_LLVM_TOOLS'):
            tools = Path(os.environ['TOPAL_LLVM_TOOLS']).resolve()
        elif os.environ.get('LLVM_SYS_220_PREFIX'):
            tools = Path(os.environ['LLVM_SYS_220_PREFIX']).resolve() / 'bin'
        else:
            target = Path(command('rustc', '--print', 'target-libdir').strip())
            tools = target.parent / 'bin'
        version = command(tools / 'llc', '--version')
        require(re.search(r'LLVM version 22\.', version), 'expected LLVM 22')
        module = work / 'arrays.ll'
        module.write_text(host_module())
        command(tools / 'opt', '-passes=verify', '-disable-output', module)
        command(tools / 'llc', '-O2', '-filetype=obj', '-mtriple=x86_64-unknown-linux-gnu',
                '-relocation-model=static', module, '-o', 'arrays.o')
        imports = command(tools / 'llvm-nm', '--undefined-only', '--format=just-symbols', 'arrays.o')
        require(set(imports.splitlines()) == {
            'topal_x86_participant_slots_v1', 'topal_x86_boot_domain_vectors_v1',
            'snapshot', 'read_word', 'write_word', 'check_zero', 'require_view',
        }, 'unexpected host object references')
        command('cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-fno-pie', '-no-pie',
                ARRAYS, 'arrays.o', '-o', 'arrays')
        summary = command(work / 'arrays').strip()
        require(summary == 'complete pool matched, both checks rejected 65536 bit changes and a stale source',
                'missing array test result')
        require(result['inputs'] == [binding(path) for path in sources], 'changed test inputs')
        events = dict(line.split() for line in (resource / 'memory.events').read_text().splitlines())
        require(all(events[k] == '0' for k in ('oom', 'oom_kill', 'oom_group_kill')),
                'out of memory during validation')
        result.update(passed=True, summary=summary, llvm=version.splitlines()[1].strip(),
                      files=[binding(work / name) for name in ('arrays.ll', 'arrays.o', 'arrays')])
    finally:
        save_result(work, result, resource)
    print(json.dumps({key: result[key] for key in ('passed', 'summary', 'resources')}, indent=2))


if __name__ == '__main__':
    run()
