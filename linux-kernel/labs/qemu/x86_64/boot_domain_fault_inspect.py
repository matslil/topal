"""Observe a compiler-owned AP fault within the authorized two-CPU VM."""
import json

TERMINAL_HELPER = r'''
def capture_active_owners(label):
    result=[]
    context=words(address('topal_x86_frame_context_v1'),4)
    for index,owner in enumerate([profile['active_owners']['bootstrap'],*profile['active_owners']['roles']]):
        token=words(address('topal_x86_frame_root_tokens_v1')+owner['slot']*24,3)
        assert token[0]==context[1] and 0<token[1]<context[2]
        record=words(address('topal_x86_frame_registry_v1')+token[2]*64,8)
        assert record[:2]==token[:2] and record[3:5]==[owner['count'],owner['alignment']]
        assert record[6:]==[owner['pins'],1]
        cells=words(address('topal_x86_frame_table_v1')+128+record[2]*24,record[3]*3)
        assert cells[0::3]==[token[1]]*record[3] and cells[1::3]==[record[5]]*record[3]
        assert cells[2::3]==list(range(cells[2],cells[2]+record[3]))
        start=cells[2]*4096
        data=memory(start,record[3]*4096)
        path=label+'-active-'+str(index)+'.bin'
        with open(os.path.join(os.path.dirname(observation_path),path),'wb') as f:f.write(data)
        result.append(dict(owner=owner,token=token,record=record,cells=cells,start=start,
            bytes=len(data),file=path,sha256=hashlib.sha256(data).hexdigest()))
    return result

class DomainUserEntry(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['user_probe']['entry']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            assert reg('cs')==43 and 'user_entry' not in observed
            owners=capture_active_owners('user-entry')
            assert reg('cr3')==owners[1]['start']
            journal=words(address('topal_x86_boot_domain_failure_v1'),256)
            assert journal[20]==2 and journal[22:25]==[owners[1]['start'],owners[4]['start']+4096,1]
            observed['user_entry']=dict(registers={n:reg(n) for n in ['rip','rsp','cs','cr0','cr3','cr4','eflags']},
                context=words(address('topal_x86_frame_context_v1'),4),active_owners=owners,
                journal=journal,ptid=list(gdb.selected_thread().ptid))
            self.enabled=False
            with open(observation_path,'w') as f:json.dump(observed,f,indent=2)
            return False
        except Exception:fail()

class DomainAbort(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_domain_observe_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            kind,slot=reg('rdi'),reg('rsi')
            assert kind in [2,3,4,5,6] and slot in [0,1]
            rows=observed.setdefault('terminal_events',[])
            assert len(rows)<12
            row=dict(kind=kind,slot=slot,ptid=list(gdb.selected_thread().ptid),
                registers={n:reg(n) for n in ['cr0','cr3','cr4','rip','rsp','cs','eflags']},
                state=capture_domain('terminal-'+str(len(rows))),ordinary_banks=[])
            for index,owner in enumerate(extent_owners):
                previous=observed['phases'][3]['banks'][index]
                token=words(address('topal_x86_frame_root_tokens_v1')+owner['slot']*24,3)
                assert token==previous['token']
                record=words(address('topal_x86_frame_registry_v1')+token[2]*64,8)
                assert record==previous['record']
                cells=words(address('topal_x86_frame_table_v1')+128+record[2]*24,record[3]*3)
                assert cells==previous['cells']
                data=memory(previous['base'],previous['bytes'])
                path='terminal-%d-ordinary-%d.bin'%(len(rows),index)
                with open(os.path.join(os.path.dirname(observation_path),path),'wb') as f:f.write(data)
                row['ordinary_banks'].append(dict(token=token,record=record,cells=cells,
                    start=previous['base'],bytes=len(data),file=path,sha256=hashlib.sha256(data).hexdigest()))
            if profile.get('userspace_fault'):
                row['active_owners']=capture_active_owners('terminal-'+str(len(rows)))
            rows.append(row)
            terminal=kind in [4,5,6]
            if terminal:observed['passed']=kind==(5 if profile.get('context_rejection') else 4)
            with open(observation_path,'w') as f:json.dump(observed,f,indent=2)
            return terminal
        except Exception:fail()
'''

REJECTION_HELPER = r'''
class UnqualifiedProbe(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_domain_kernel_probe_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            assert 'unqualified_probe' not in observed
            observed['unqualified_probe']=dict(ptid=list(gdb.selected_thread().ptid),
                registers={n:reg(n) for n in ['rip','rsp','cs','cr0','cr3','cr4']},
                state=capture_domain('unqualified-probe'))
            self.enabled=False
            ContextRejected()
            return False
        except Exception:fail()

class ContextRejected(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_domain_context_rejected_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            rows=observed.setdefault('context_rejections',[])
            assert len(rows)<3
            frame=reg('rdx')
            rows.append(dict(slot=reg('rdi'),vector=reg('rsi'),frame=frame,
                frame_words=words(frame,7),ptid=list(gdb.selected_thread().ptid),
                registers={n:reg(n) for n in ['rip','rsp','cs','cr0','cr3','cr4']},
                state=capture_domain('context-rejection-'+str(len(rows)))))
            with open(observation_path,'w') as f:json.dump(observed,f,indent=2)
            return False
        except Exception:fail()
'''


def helpers(healthy,*,context_rejection=False):
    start = healthy.index('class DomainAbort(gdb.Breakpoint):')
    end = healthy.index('class DomainEntry(gdb.Breakpoint):',start)
    result=healthy[:start]+TERMINAL_HELPER+'\n'+healthy[end:]
    if context_rejection:
        marker='self.failure=DomainAbort()'
        assert result.count(marker)==1
        result=result.replace(marker,marker+'\n                UnqualifiedProbe()')
        result += '\n'+REJECTION_HELPER
    return result


def finish(build, *, work_name='boot-domain-fault-native', require_halt=False):
    import sys
    import topal_gate
    sys.path.insert(0,str(topal_gate.LINUX_KERNEL/'tools/user-memory'))
    work = build/work_name
    observed = json.loads((work/'observations.json').read_text())
    contract = json.loads((build/'boot-domain-contract.json').read_text())
    if contract['mode']==3:
        from boot_domain_context_rejection import inspect
    else:
        from boot_domain_failure_native import inspect
    user = contract['mode'] == 2
    result = inspect(observed,contract,(build/'kernel.elf').read_bytes(),lambda name:(work/name).read_bytes(),
        source=json.loads((build/'source-component.json').read_text()) if user else None,
        owners=json.loads((build/'root-backing-owners.json').read_text()) if user else None,
        user_image=(build/'static-elf-abi-fixture.elf').read_bytes() if user else None)
    result['observations'] = work_name+'/observations.json'
    if require_halt:
        from boot_domain_failure_native import inspect_halt
        halt = json.loads((work/'post-detach-halt.json').read_text())
        result['halt_replay'] = inspect_halt(halt)
        result['hardware_halt_verified'] = True
    serial = (work/'serial.log').read_bytes()
    if contract.get('source_lowering'):
        from boot_participant_source_lowering import inspect as inspect_source
        result['source_lowering']=inspect_source(observed,contract,(build/'kernel.elf').read_bytes())
        assert serial.count(b'TOPAL_BOOT_PARTICIPANTS_ARRIVED')==(1 if user else 0)
    assert b'TOPAL_KERNEL_PROCESS_EXEC_COMMITTED' not in serial
    assert (b'TOPAL_KERNEL_STATIC_ELF_INITIAL_RANDOM_DELIVERED_OK' in serial) is user
    (build/'boot-domain-fault-observations.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__ == '__main__':
    import argparse
    import re
    import sys
    import boot_domain_inspect
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build')
    parser.add_argument('--work-name',default='boot-domain-fault-native')
    parser.add_argument('--verify-halt',action='store_true')
    parser.add_argument('--userspace',action='store_true')
    parser.add_argument('--reject-context',action='store_true')
    args = parser.parse_args()
    assert re.fullmatch(r'boot-domain-fault-native(?:-retry-[1-9][0-9]*)?',args.work_name)
    sys.argv = [sys.argv[0],args.build]
    boot_domain_inspect.main(fault=True,work_name=args.work_name,verify_halt=args.verify_halt,userspace=args.userspace,
        reject_context=args.reject_context)
