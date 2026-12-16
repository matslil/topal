"""Read-only native callback observations; no guest state injection."""
GDB_EXTENSION = r'''
def writer_capture(label):
    context=provider_context()
    sp=context['registers']['rsp']
    end=profile['writer_stack_end']
    assert profile['writer_stack_start']<=sp<=end and 0<=end-sp<=4096
    data=memory(sp,end-sp) if sp<end else b''
    name=label+'-adapter-stack.bin'
    with open(os.path.join(os.path.dirname(observation_path),name),'wb') as stream:stream.write(data)
    return dict(context=context,ptid=list(gdb.selected_thread().ptid),
        frame_context=words(address('topal_x86_frame_context_v1'),4),
        record_words=words(profile['returned_region']['start'],32),
        controller_words=words(profile['controller_region']['start'],78),
        active_owners=capture_active_owners(label),state=capture_provider_state(label),
        stack=dict(start=sp,end=end,file=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))

class WriterProviderReturn(ProviderReturn):
    def stop(self):
        result=super().stop()
        try:
            if self.row['ordinal']==1:
                self.entry.enabled=False
                WriterMarker(self.entry)
                provider_breakpoint_budget()
            return result
        except Exception:fail()

class WriterMarker(gdb.Breakpoint):
    def __init__(self,entry):
        super().__init__('*'+hex(profile['writer_observe']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
        self.entry=entry
    def stop(self):
        try:
            rows=observed.setdefault('returned_writers',[])
            stage,kind=reg('rdi'),reg('rsi')
            expected=[(stage,kind) for kind in range(5) for stage in range(3)]
            if profile['writer_selection']==1:expected += [(0,5),(1,5),(3,255)]
            assert len(rows)<len(expected) and (stage,kind)==expected[len(rows)]
            row=writer_capture('returned-writer-'+str(len(rows)))
            row.update(stage=stage,kind=kind)
            rows.append(row)
            assert row['ptid']==observed['domain_calls'][0]['ptid']
            terminal=False
            if (stage,kind)==(2,4):
                self.enabled=False
                if profile['writer_selection']==0:self.entry.enabled=True
                else:WriterRestoreReturn(self)
            if (stage,kind)==(3,255):
                assert profile['writer_selection']==1 and 'writer_restore_failure' in observed
                observed['passed']=True
                terminal=True
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return terminal
        except Exception:fail()

class WriterRestoreReturn(gdb.Breakpoint):
    def __init__(self,marker):
        super().__init__('*'+hex(profile['writer_restore_return']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
        self.marker=marker
    def stop(self):
        try:
            self.enabled=False
            assert 'writer_restore_failure' not in observed and reg('rax')==0
            row=writer_capture('returned-writer-restore-failure')
            row.update(result=reg('rax'),return_pc=reg('rip'))
            observed['writer_restore_failure']=row
            self.marker.enabled=True
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()
'''

def compose(profile,tools_path):
    import ast,hashlib
    from boot_domain_returned_content_observer import compose as base_compose
    base=base_compose(profile,tools_path)
    prefix=base['prefix']
    assert prefix.count('ProviderReturn(self,row)')==1
    prefix=prefix.replace('ProviderReturn(self,row)','WriterProviderReturn(self,row)',1)+GDB_EXTENSION
    ast.parse(prefix+base['program'])
    return dict(prefix=prefix,program=base['program'],
        program_sha256=hashlib.sha256((prefix+base['program']).encode()).hexdigest(),
        native_execution=False)
