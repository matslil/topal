"""Read-only native freshness/view rejection observation; no state injection."""

GDB_EXTENSION = r'''
original_rejection_backing = capture_participant_backing

def capture_participant_backing(label):
    result = original_rejection_backing(label)
    rows = observed.setdefault('returned_header_samples', [])
    assert len(rows) < 256
    rows.append(dict(label=label,words=words(profile['returned_region']['start'],32)))
    return result

def rejection_bootstrap_owner(label):
    owner = profile['active_owners']['bootstrap']
    token = words(address('topal_x86_frame_root_tokens_v1')+owner['slot']*24,3)
    ctx = words(address('topal_x86_frame_context_v1'),4)
    assert token[0]==ctx[1] and 0<token[1]<ctx[2] and token[2]<ctx[3]
    record = words(address('topal_x86_frame_registry_v1')+token[2]*64,8)
    assert record[:2]==token[:2] and record[3:5]==[5,1] and record[6:]==[1,1]
    cells = words(address('topal_x86_frame_table_v1')+128+record[2]*24,15)
    base = cells[2]*4096
    assert reg('cr3')==base
    data = memory(base,5*4096)
    name = label+'-bootstrap-owner.bin'
    with open(os.path.join(os.path.dirname(observation_path),name),'wb') as stream:stream.write(data)
    return dict(owner=owner,token=token,record=record,cells=cells,base=base,
        bytes=len(data),file=name,sha256=hashlib.sha256(data).hexdigest())

class RejectionProviderEntry(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_participant_continuation_call_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            rows = observed.setdefault('domain_calls',[])
            expected = [0] if profile['rejection_selection']==1 else [0,1,1]
            assert len(rows)<len(expected) and reg('rdi')==expected[len(rows)]
            assert reg('eflags')&0x700==0
            row = dict(operation=reg('rdi'),ordinal=len(rows),return_pc=words(reg('rsp'),1)[0],
                ptid=list(gdb.selected_thread().ptid),before=domain_context(),
                state_before=capture_domain('before-'+str(len(rows))))
            if not rows:
                boot = words(address('topal_x86_image_boot_observation_v1'),128)
                observed['original_gdt']=memory(boot[9],48).hex()
                observed['original_idt']=memory(boot[11],4096).hex()
                boot_read_breakpoint.enabled=False
                finals=[bp for bp in (gdb.breakpoints() or []) if isinstance(bp,Checkpoint) and bp.final]
                assert len(finals)==1 and len(observed['phases'])==4
                finals[0].enabled=False
                RejectionMarker()
            elif len(rows)==2:
                for bp in (gdb.breakpoints() or []):
                    if isinstance(bp,RetainedEvent):bp.enabled=False
            rows.append(row)
            self.enabled=False
            RejectionProviderReturn(self,row)
            provider_breakpoint_budget()
            return False
        except Exception:fail()

class RejectionProviderReturn(gdb.Breakpoint):
    def __init__(self,entry,row):
        super().__init__('*topal_x86_participant_continuation_return_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
        self.entry,self.row=entry,row
    def stop(self):
        try:
            # Neither rejection case is allowed to return from its last call.
            assert profile['rejection_selection']==2 and self.row['ordinal']<2
            self.enabled=False
            row=self.row
            row.update(result=reg('rax'),return_site=reg('rip'),after=domain_context())
            assert row['result']==1 and row['before']['registers']==row['after']['registers']
            row['state_after']=capture_domain('after-'+str(row['ordinal']))
            assert row['state_after']['bridge']==[0,0,row['operation'],row['ordinal']+1,1]+[0]*11
            self.entry.enabled=True
            if row['ordinal']==1:RetainedEvent()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class RejectionWord(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['adoption_sites']['p.r.word']['address']),
            type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            rows=observed.setdefault('rejected_word_lookups',[])
            assert profile['rejection_selection']==1 and not rows and reg('rdi')==0
            rows.append(dict(index=reg('rdi'),ptid=list(gdb.selected_thread().ptid),context=provider_context()))
            provider_breakpoint_budget()
            return False
        except Exception:fail()

class RejectionMarker(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['adoption_sites']['p.r.observe']['address']),
            type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            rows=observed.setdefault('returned_adoption',[])
            sequence=[0,1,2,0,1,3] if profile['rejection_selection']==1 else [0,1,2,0,3]
            stage=reg('rdi')
            assert len(rows)<len(sequence) and stage==sequence[len(rows)]
            assert list(gdb.selected_thread().ptid)==observed['domain_calls'][0]['ptid']
            assert reg('cs')==16 and reg('ss')==24 and reg('eflags')&0x700==0
            label='returned-rejection-'+str(len(rows))
            data=memory(0x101000,12288)+memory(0x107000,4096)
            name=label+'-bootstrap-tables.bin'
            with open(os.path.join(os.path.dirname(observation_path),name),'wb') as stream:stream.write(data)
            row=dict(stage=stage,ptid=list(gdb.selected_thread().ptid),context=provider_context(),
                record_words=words(profile['returned_region']['start'],32),
                boot=words(address('topal_x86_image_boot_observation_v1'),128),
                state=capture_provider_state(label),
                bootstrap_tables=dict(file=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
            if len(rows)>=3 and profile['rejection_selection']==2:
                row['bootstrap_owner']=rejection_bootstrap_owner(label)
            rows.append(row)
            if len(rows)==4:
                observed['rejected_word_lookups']=[]
                RejectionWord()
            terminal=stage==3
            if terminal:
                assert len(rows)==len(sequence)
                assert len(observed['rejected_word_lookups'])==(1 if profile['rejection_selection']==1 else 0)
                assert row['state']['journal'][1]==0 and row['state']['journal'][5:8]==[0,0,0]
                observed['retention_event_count']=len(observed.get('retention_events',[]))
                observed['passed']=True
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return terminal
        except Exception:fail()
'''


def compose(profile, tools_path):
    import ast
    import hashlib
    import json
    from boot_domain_provider_observer import compose as base_compose
    profile=json.loads(json.dumps(profile,sort_keys=True))
    assert profile['provider_selection']==0 and profile['rejection_selection'] in [1,2]
    base=base_compose(profile,tools_path)
    assert base['prefix'].count('ProviderEntry()')==1
    prefix=base['prefix'].replace('ProviderEntry()','RejectionProviderEntry()',1)+GDB_EXTENSION
    ast.parse(prefix+base['program'])
    return dict(prefix=prefix,program=base['program'],
        program_sha256=hashlib.sha256((prefix+base['program']).encode()).hexdigest(),native_execution=False)
