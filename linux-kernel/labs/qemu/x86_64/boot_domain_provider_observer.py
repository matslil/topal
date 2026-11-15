"""Read-only GDB fragment for private provider-fatal qualification, not run yet."""

GDB_HELPERS = r'''
def provider_breakpoint_budget():
    active=[bp for bp in (gdb.breakpoints() or [])
        if bp.enabled and bp.type==gdb.BP_HARDWARE_BREAKPOINT]
    assert len(active)<=4,'provider observer exceeded its four hardware observation sites'

def provider_context():
    return dict(registers={n:reg(n) for n in ['rip','rsp','rax','rbx','rbp','rcx','r11',
        'rdi','rsi','rdx','r10','r8','r9','r12','r13','r14','r15',
        'cr0','cr3','cr4','cs','ss','eflags']},monitor=monitor_registers())

def capture_provider_state(label):
    state=capture_domain(label)
    state['ordinary_banks']=[]
    for index,owner in enumerate(extent_owners):
        previous=observed['phases'][3]['banks'][index]
        token=words(address('topal_x86_frame_root_tokens_v1')+owner['slot']*24,3)
        record=words(address('topal_x86_frame_registry_v1')+token[2]*64,8)
        cells=words(address('topal_x86_frame_table_v1')+128+record[2]*24,record[3]*3)
        assert token==previous['token'] and record==previous['record'] and cells==previous['cells']
        data=memory(previous['base'],previous['bytes'])
        path=label+'-ordinary-'+str(index)+'.bin'
        with open(os.path.join(os.path.dirname(observation_path),path),'wb') as stream:stream.write(data)
        state['ordinary_banks'].append(dict(token=token,record=record,cells=cells,
            start=previous['base'],bytes=len(data),file=path,sha256=hashlib.sha256(data).hexdigest()))
    if profile['provider_selection'] in [2,4]:
        state['active_owners']=capture_active_owners(label)
        state['controller']=words(profile['producer']['context']['base'],52)
    return state

class ProviderEntry(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_participant_continuation_call_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            rows=observed.setdefault('domain_calls',[])
            operation=reg('rdi')
            expected=[0,1,1] if profile['provider_selection']==0 else [0] if profile['provider_selection']==3 else [0,1]
            assert len(rows)<len(expected) and operation==expected[len(rows)]
            assert reg('eflags')&0x700==0
            row=dict(operation=operation,ordinal=len(rows),return_pc=words(reg('rsp'),1)[0],
                ptid=list(gdb.selected_thread().ptid),
                before=domain_context(),state_before=capture_domain('before-'+str(len(rows))))
            if operation==0:
                boot=words(address('topal_x86_image_boot_observation_v1'),128)
                observed['original_gdt']=memory(boot[9],48).hex()
                observed['original_idt']=memory(boot[11],4096).hex()
                boot_read_breakpoint.enabled=False
                if profile['provider_selection']:
                    # Fault cases stop during this same initial four-phase
                    # window. Later ordinary-retirement checkpoints would only
                    # consume observation sites; an unexpected halt cannot pass.
                    old=[bp for bp in (gdb.breakpoints() or []) if isinstance(bp,Checkpoint)]
                    assert len(old)==2 and len(observed['phases'])==4
                    for bp in old:bp.enabled=False
                self.abort=ProviderAbortCall()
                if profile['provider_selection']:
                    ProviderTerminal()
                if profile['provider_selection']==3:
                    ProviderEarlyAP()
                if profile['provider_selection']==4:
                    ProviderRejected()
            rows.append(row)
            self.enabled=False
            ProviderReturn(self,row)
            provider_breakpoint_budget()
            return False
        except Exception:fail()

class ProviderReturn(gdb.Breakpoint):
    def __init__(self,entry,row):
        super().__init__('*topal_x86_participant_continuation_return_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
        self.entry,self.row=entry,row
    def stop(self):
        try:
            self.enabled=False
            row=self.row
            row['result']=reg('rax')
            row['return_site']=reg('rip')
            row['after']=domain_context()
            assert row['before']['registers']==row['after']['registers'] and reg('rax')==1
            assert reg('eflags')&0x700==0
            row['state_after']=capture_domain('after-'+str(row['ordinal']))
            state=row['state_after']
            assert state['entry'][:4]==[8590131204,0,2,1]
            assert state['bridge']==[0,0,row['operation'],row['ordinal']+1,1]+[0]*11
            assert state['journal'][:9]==[1,0,1,2,3,0,0,0,100000000]
            if row['ordinal']==0:
                self.entry.enabled=True
            elif row['ordinal']==1:
                if profile['provider_selection']==0:
                    self.entry.abort.enabled=False
                    self.entry.enabled=True
                    RetainedEvent()
                elif profile['provider_selection'] in [2,4]:
                    ProviderProcessEntry()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ProviderAbortCall(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_domain_abort_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            assert profile['provider_selection'] and 'provider_abort' not in observed
            expected=1001 if profile['provider_selection']==3 else 30201 if profile['provider_selection']==1 else 30202
            assert reg('rdi')==expected and reg('cs')==16
            # The read is recorded separately and must be checked against the
            # actual retained privileged stack and producer in offline replay.
            observed['provider_abort']=dict(reason=reg('rdi'),return_pc=words(reg('rsp'),1)[0],
                ptid=list(gdb.selected_thread().ptid),context=provider_context(),
                state=capture_provider_state('provider-abort'))
            self.enabled=False
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ProviderProcessEntry(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_systems_static_image_process_enter',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert reg('cs')==16 and 'process_entry' not in observed
            observed['process_entry']=dict(context=provider_context(),
                return_pc=words(reg('rsp'),1)[0],context_argument=words(reg('rsp')+8,1)[0],
                ptid=list(gdb.selected_thread().ptid),state=capture_provider_state('process-entry'))
            ProviderApplicationSyscall()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ProviderApplicationSyscall(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['application']['syscall_instruction']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert reg('cs')==43 and reg('rax')==39 and 'application_syscall' not in observed
            assert [reg(n) for n in ['rdi','rsi','rdx']]==[0,0,0]
            observed['application_syscall']=dict(context=provider_context(),
                caller_return_pc=words(reg('rsp'),1)[0],ptid=list(gdb.selected_thread().ptid),
                state=capture_provider_state('application-syscall'))
            ProviderKernelSite()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ProviderKernelSite(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_provider_syscall_failure_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert reg('cs')==16 and reg('rax')==39 and 'kernel_failure_site' not in observed
            observed['kernel_failure_site']=dict(context=provider_context(),
                ptid=list(gdb.selected_thread().ptid),state=capture_provider_state('kernel-site'))
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ProviderEarlyAP(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_participant_target_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert reg('cs')==16 and reg('rsi')==1 and 'early_ap' not in observed
            observed['early_ap']=dict(context=provider_context(),
                ptid=list(gdb.selected_thread().ptid),state=capture_domain('early-ap'))
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ProviderTerminal(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_domain_observe_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            kind,slot=reg('rdi'),reg('rsi')
            assert kind in [2,3,4,5] and slot in [0,1]
            rows=observed.setdefault('terminal_events',[])
            assert len(rows)<12
            rows.append(dict(kind=kind,slot=slot,ptid=list(gdb.selected_thread().ptid),
                registers={n:reg(n) for n in ['cr0','cr3','cr4','rip','rsp','cs','eflags']},
                state=capture_provider_state('terminal-'+str(len(rows)))))
            terminal=kind in [4,5]
            if terminal:
                assert slot==0 and kind==(5 if profile['provider_selection']==3 else 4)
                observed['passed']=True
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return terminal
        except Exception:fail()

class ProviderRejected(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_domain_context_rejected_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            assert profile['provider_selection']==4 and 'context_rejection' not in observed
            assert reg('rdi')==0 and reg('rsi')==2
            frame=reg('rdx')
            observed['context_rejection']=dict(slot=reg('rdi'),vector=reg('rsi'),frame=frame,
                frame_words=words(frame,7),ptid=list(gdb.selected_thread().ptid),
                context=provider_context(),state=capture_provider_state('context-rejection'))
            observed['passed']=True
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return True
        except Exception:fail()
'''


def compose(profile, tools_path):
    """Build the read-only program without launching a debugger or a guest."""
    import ast
    from boot_domain_inspect import GDB_HELPERS as DOMAIN
    from boot_domain_fault_inspect import TERMINAL_HELPER
    from boot_processors_inspect import GDB_HELPERS as PROCESSORS
    from boot_startup_storage_inspect import GDB_HELPERS as STARTUP
    from participant_backing_inspect import GDB_HELPERS as BACKING
    from retained_tables_inspect import GDB_HELPERS as RETAINED
    from processor_monitor import GDB_HELPERS as MONITOR
    from image_backing_inspect import PROGRAM

    assert type(profile['provider_selection']) is int and profile['provider_selection'] in range(5)
    assert STARTUP.count('RetainedEvent()') == 1
    assert PROGRAM.count('if tables: BootRead()') == 1
    common = DOMAIN[:DOMAIN.index('class DomainAbort(gdb.Breakpoint):')]
    active = TERMINAL_HELPER[:TERMINAL_HELPER.index('class DomainUserEntry(gdb.Breakpoint):')]
    prefix = (f'profile={profile!r}\nimport sys\nsys.path.insert(0,{str(tools_path)!r})\n'
        'from inactive_image_tables import encode as table_encode\n' +
        PROCESSORS + BACKING + RETAINED + MONITOR +
        STARTUP.replace('RetainedEvent()', 'ProviderEntry()') + common + active + GDB_HELPERS)
    program = PROGRAM.replace('if tables: BootRead()', 'if tables: boot_read_breakpoint=BootRead()')
    ast.parse(prefix + program)
    return dict(prefix=prefix, program=program, native_execution=False)
