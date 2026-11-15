"""Observe raw register preservation at real selected exception entry."""
GDB_EXTENSION=r'''
def anchor_capture(label,source=False):
    context=provider_context()
    sp=context['registers']['rsp']
    top=profile['writer_stack_end'] if source else address('topal_x86_participant_slots_v1')+32768
    low=profile['writer_stack_start'] if source else top-4096
    assert low<=sp<=top and 0<=top-sp<=4096
    data=memory(sp,top-sp) if sp<top else b''
    name=label+'-stack.bin'
    with open(os.path.join(os.path.dirname(observation_path),name),'wb') as stream:stream.write(data)
    return dict(context=context,ptid=list(gdb.selected_thread().ptid),
        frame_context=words(address('topal_x86_frame_context_v1'),4),
        record_words=words(profile['returned_region']['start'],32),
        controller_words=words(profile['controller_region']['start'],78),
        active_owners=capture_active_owners(label),state=capture_provider_state(label),
        stack=dict(start=sp,end=top,file=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))

class AnchorProviderReturn(ProviderReturn):
    def stop(self):
        result=super().stop()
        try:
            if self.row['ordinal']==1:
                self.entry.enabled=False
                AnchorWriterMarker()
                provider_breakpoint_budget()
            return result
        except Exception:fail()

class AnchorWriterMarker(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['writer_observe']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            rows=observed.setdefault('returned_writers',[])
            stage,kind=reg('rdi'),reg('rsi')
            expected=[(stage,kind) for kind in range(4) for stage in range(3)]
            assert len(rows)<12 and (stage,kind)==expected[len(rows)]
            row=anchor_capture('entry-anchor-writer-'+str(len(rows)),True)
            row.update(stage=stage,kind=kind)
            rows.append(row)
            if (stage,kind)==(2,3):
                self.enabled=False
                AnchorSourceFault()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class AnchorSourceFault(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['anchor_fault']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert 'anchor_source_fault' not in observed
            observed['anchor_source_fault']=anchor_capture('entry-anchor-source-fault',True)
            AnchorVectorEntry()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class AnchorVectorEntry(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['anchor_vector']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert 'anchor_vector_entry' not in observed
            row=anchor_capture('entry-anchor-vector')
            row['hardware_frame']=words(reg('rsp'),5)
            observed['anchor_vector_entry']=row
            AnchorArgument()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class AnchorArgument(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['anchor_observe']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert 'anchor_argument' not in observed
            row=anchor_capture('entry-anchor-argument')
            row.update(vector=reg('rdi'),frame_address=reg('rsi'),raw_anchor=reg('rdx'),
                frame_words=words(reg('rsi'),7))
            observed['anchor_argument']=row
            AnchorRejected()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class AnchorRejected(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_domain_context_rejected_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            assert 'anchor_rejected' not in observed and reg('rdi')==0 and reg('rsi')==6
            row=anchor_capture('entry-anchor-rejected')
            row.update(slot=reg('rdi'),vector=reg('rsi'),frame_address=reg('rdx'),frame_words=words(reg('rdx'),7))
            observed['anchor_rejected']=row
            observed['passed']=True
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return True
        except Exception:fail()
'''

def compose(profile,tools_path):
    import ast,hashlib
    from boot_domain_returned_content_observer import compose as base_compose
    base=base_compose(profile,tools_path)
    prefix=base['prefix']
    assert prefix.count('ProviderReturn(self,row)')==1
    prefix=prefix.replace('ProviderReturn(self,row)','AnchorProviderReturn(self,row)',1)+GDB_EXTENSION
    ast.parse(prefix+base['program'])
    return dict(prefix=prefix,program=base['program'],
        program_sha256=hashlib.sha256((prefix+base['program']).encode()).hexdigest(),native_execution=False)
