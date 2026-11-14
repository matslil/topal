"""Read the monitor CPU explicitly and bind it to GDB's actual registers."""
GDB_HELPERS = r'''
def monitor_registers():
    import re
    thread=gdb.selected_thread()
    index=thread.ptid[1]-1
    assert index in [0,1]
    text=gdb.execute('monitor info registers '+str(index),to_string=True)
    assert re.findall(r'CPU#(\d+)',text)==[str(index)]
    for name in ['rip','rsp','cr0','cr3','cr4']:
        spelling={'rip':'(?:RIP|EIP)','rsp':'(?:RSP|ESP)'}.get(name,name.upper())
        found=re.search(r'\b'+spelling+r'=([0-9a-fA-F]+)',text)
        assert found and int(found.group(1),16)==reg(name), dict(
            reason='monitor/GDB CPU binding',register=name,gdb=reg(name),ptid=thread.ptid,monitor=text)
    return text
'''
