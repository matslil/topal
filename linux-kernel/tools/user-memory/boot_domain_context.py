"""Independent hardware/capture comparison; never grants live context authority."""
import re

FIELDS = (9,10,11,12,13,14,17,18,19,20,21,22,23)


def inspect(record, current, monitor, *, slot, slot_base, userspace):
    assert len(record) == 32 and slot in [0,1]
    assert record[0] == 2
    text = monitor.replace('\r','')
    def descriptor(name):
        match = re.search(r'^'+name+r'=\s*([0-9a-f]+)\s+([0-9a-f]+)',text,re.M|re.I)
        assert match
        return tuple(int(v,16) for v in match.groups())
    gdt, idt = descriptor('GDT'),descriptor('IDT')
    task = re.search(r'^TR\s*=\s*([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)',text,re.M|re.I)
    code = re.search(r'^CS\s*=\s*([0-9a-f]+)',text,re.M|re.I)
    stack = re.search(r'^SS\s*=\s*([0-9a-f]+)',text,re.M|re.I)
    efer = re.search(r'\bEFER=([0-9a-f]+)',text,re.I)
    assert task and code and stack and efer
    task = tuple(int(v,16) for v in task.groups())
    assert gdt == (slot_base+12288,63) and idt == (slot_base+20480,4095)
    assert task == (48 if slot==0 else 32,slot_base+12416,103)
    assert int(code.group(1),16) == current['cs'] == 16
    assert int(stack.group(1),16) == 0
    flags = record[22]
    assert type(flags) is int and 0 <= flags < 1<<64 and flags & 1792 == 0
    purpose = 2 if slot else 3 if userspace else 1
    expected = [current['cr0'],current['cr3'],current['cr4'],int(efer.group(1),16),
                gdt[0],idt[0],task[0],gdt[1],idt[1],16,0,flags,purpose]
    assert [record[index] for index in FIELDS] == expected
    assert record[24:] == [0]*8
    return dict(passed=True,current_context_checked=True,participant=slot,
                purpose=purpose,captured_words=len(FIELDS),source_authority=False)
