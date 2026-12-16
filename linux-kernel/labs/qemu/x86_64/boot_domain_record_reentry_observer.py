"""Read-only peer publication and nested rejection; no absent ack is inferred."""
GDB_EXTENSION=r'''

RecordBaseSource=AnchorSourceFault
record_serial=0

def record_tag(row):
    global record_serial
    row['record_sequence']=record_serial;record_serial+=1
    return row

def reentry_capture(label,nmi_source=False):
    context=provider_context();sp=context['registers']['rsp']
    slot=address('topal_x86_participant_slots_v1')+36864
    top=slot+(36864 if nmi_source else 32768)
    assert top-4096<=sp<top
    data=memory(sp,top-sp);stack_file=label+'-stack.bin'
    frozen=memory(slot+32768,4096);nmi_file=label+'-nmi-stack.bin'
    for name,payload in [(stack_file,data),(nmi_file,frozen)]:
        with open(os.path.join(os.path.dirname(observation_path),name),'wb') as stream:stream.write(payload)
    return dict(context=context,ptid=list(gdb.selected_thread().ptid),
        frame_context=words(address('topal_x86_frame_context_v1'),4),
        record_words=words(profile['returned_region']['start'],32),
        controller_words=words(profile['controller_region']['start'],78),
        active_owners=capture_active_owners(label),state=capture_provider_state(label),
        stack=dict(start=sp,end=top,file=stack_file,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()),
        nmi_stack=dict(start=slot+32768,bytes=4096,file=nmi_file,sha256=hashlib.sha256(frozen).hexdigest()))


record_capture_raw=reentry_capture
def reentry_capture(label,nmi_source=False):
    return record_tag(record_capture_raw(label,nmi_source))

class AnchorSourceFault(RecordBaseSource):
    def stop(self):
        result=super().stop()
        try:
            checkpoints=[bp for bp in (gdb.breakpoints() or []) if isinstance(bp,Checkpoint) and bp.enabled]
            assert len(checkpoints)==2 and len(observed['phases'])==4
            for bp in checkpoints:bp.enabled=False
            ReentrySource();provider_breakpoint_budget()
            return result
        except Exception:fail()

class NativeTerminal(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_domain_observe_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            kind,slot=reg('rdi'),reg('rsi')
            assert (kind,slot) in [(2,0),(3,0),(5,0)]+([(2,1)] if profile['record_reentry']==2 else [])
            rows=observed.setdefault('terminal_events',[])
            assert (kind,slot) not in [(r['kind'],r['slot']) for r in rows]
            context=provider_context();sp=context['registers']['rsp']
            top=address('topal_x86_participant_slots_v1')+slot*36864+(32768 if slot==0 else 36864)
            assert top-4096<=sp<top
            payload=memory(sp,top-sp);label='record-reentry-terminal-'+str(len(rows));name=label+'-stack.bin'
            with open(os.path.join(os.path.dirname(observation_path),name),'wb') as stream:stream.write(payload)
            frame=top-56
            row=record_tag(dict(kind=kind,slot=slot,ptid=list(gdb.selected_thread().ptid),context=context,
                registers=context['registers'],state=capture_provider_state(label),
                frame_context=words(address('topal_x86_frame_context_v1'),4),
                record_words=words(profile['returned_region']['start'],32),
                controller_words=words(profile['controller_region']['start'],78),
                active_owners=capture_active_owners(label),frame_address=frame,frame_words=words(frame,7),
                stack=dict(start=sp,end=top,file=name,bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest())))
            rows.append(row)
            if (kind,slot)==(3,0):PeerRecordInput()
            if kind==5:observed['record_reentry_exhausted']=True
            done=observed.get('record_reentry_exhausted') is True and 'rejected' in observed.get('record_reentry',{})
            observed['passed']=done;provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return done
        except Exception:fail()

class PeerRecordInput(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['record_input']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert reg('rdi')==1 and reg('rsi')==2 and 'original_peer_record_input' not in observed
            row=reentry_capture('record-reentry-original-peer-input',True)
            frame,at=reg('rdx'),reg('r8')
            assert at%16==0 and reg('rsp')+8<=at<at+104<=frame
            row.update(slot=reg('rdi'),vector=reg('rsi'),frame_address=frame,frame_words=words(frame,7),
                first=reg('rcx'),context_address=at,context_words=words(at,13))
            observed['original_peer_record_input']=row;provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ReentrySource(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['reentry_fault']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert 'record_reentry' not in observed and 'original_peer_record_input' in observed
            row=reentry_capture('record-reentry-source',True)
            assert row['ptid']==observed['original_peer_record_input']['ptid'] and row['state']['journal'][7]==1
            observed['record_reentry']=dict(source=row)
            ReentryVector();provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ReentryVector(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['anchor_vector']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            row=reentry_capture('record-reentry-vector');row['hardware_frame']=words(reg('rsp'),5)
            observed['record_reentry']['vector']=row
            ReentryArgument();provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ReentryArgument(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['anchor_observe']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            row=reentry_capture('record-reentry-argument')
            row.update(vector=reg('rdi'),frame_address=reg('rsi'),raw_anchor=reg('rdx'),frame_words=words(reg('rsi'),7))
            observed['record_reentry']['argument']=row
            ReentrySnapshot();provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ReentrySnapshot(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['view_snapshot']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            row=reentry_capture('record-reentry-snapshot');at=reg('rcx')
            frame=observed['record_reentry']['argument']['frame_address']
            assert at%16==0 and reg('rsp')+8<=at<at+96<=frame
            row.update(snapshot_address=at,snapshot_words=words(at,12))
            observed['record_reentry']['snapshot']=row
            ReentrySelection();provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ReentrySelection(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['selection_observe']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False;assert reg('rdi')==3 and reg('rdx')==0
            observed['record_reentry']['selection']=reentry_capture('record-reentry-selection')
            ReentryRejected();provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ReentryRejected(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_domain_context_rejected_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert reg('rdi')==1 and reg('rsi')==6
            row=reentry_capture('record-reentry-rejected')
            row.update(slot=reg('rdi'),vector=reg('rsi'),frame_address=reg('rdx'),frame_words=words(reg('rdx'),7))
            observed['record_reentry']['rejected']=row
            done=observed.get('record_reentry_exhausted') is True
            observed['passed']=done;provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return done
        except Exception:fail()

'''

def compose(profile,tools_path):
    import ast,hashlib
    from boot_domain_returned_native_observer import compose as base_compose
    assert type(profile['record_reentry']) is int and profile['record_reentry'] in [0,1,2]
    assert profile['returned_case']==1 and 'terminal_reentry' not in profile
    base=base_compose(profile,tools_path);prefix=base['prefix']+GDB_EXTENSION
    ast.parse(prefix+base['program'])
    return dict(prefix=prefix,program=base['program'],program_sha256=hashlib.sha256((prefix+base['program']).encode()).hexdigest(),native_execution=False)
