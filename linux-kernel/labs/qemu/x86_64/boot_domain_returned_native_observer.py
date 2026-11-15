"""Four-case read-only observer. Hardware sites are lent sequentially."""
GDB_EXTENSION=r'''
class AnchorProviderReturn(ProviderReturn):
    def stop(self):
        result=super().stop()
        try:
            if self.row['ordinal']==1:
                self.entry.enabled=False
                NativeWriterMarker(self.entry)
                provider_breakpoint_budget()
            return result
        except Exception:fail()

class NativeWriterMarker(gdb.Breakpoint):
    def __init__(self,entry):
        self.entry=entry
        super().__init__('*'+hex(profile['writer_observe']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            case=profile['returned_case'];count={0:5,1:4,2:1,3:5}[case]
            rows=observed.setdefault('returned_writers',[])
            sequence=[(stage,kind) for kind in range(count) for stage in range(3)]
            pair=(reg('rdi'),reg('rsi'));assert len(rows)<len(sequence) and pair==sequence[len(rows)]
            row=anchor_capture('returned-native-writer-'+str(len(rows)),True)
            row.update(stage=pair[0],kind=pair[1]);rows.append(row)
            if len(rows)==len(sequence):
                self.enabled=False
                if case==0:self.entry.enabled=True
                elif case==3:NativeRestoreReturn()
                else:AnchorSourceFault()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class NativeRestoreReturn(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['writer_restore_return']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            row=anchor_capture('returned-native-restore-false',True)
            row.update(result=reg('rax'),return_pc=reg('rip'))
            assert row['result']==0 and 'writer_restore_failure' not in observed
            observed['writer_restore_failure']=row
            AnchorSourceFault();provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

def native_frame(row):
    frame=observed['anchor_argument']['frame_address']
    row.update(frame_address=frame,frame_words=words(frame,7))
    return row

class NativeSnapshot(gdb.Breakpoint):
    def __init__(self,attempt):
        self.attempt=attempt
        super().__init__('*'+hex(profile['view_snapshot']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            rows=observed.setdefault('native_views',[]);assert len(rows)==self.attempt
            row=native_frame(anchor_capture('returned-native-view-'+str(self.attempt)))
            at=reg('rcx');assert at%16==0 and reg('rsp')+8<=at<at+96<=row['frame_address']
            row.update(vector=reg('rdi'),raw_anchor=reg('rdx'),snapshot_address=at,snapshot_words=words(at,12))
            rows.append(dict(attempt=self.attempt,snapshot=row,stages=[]))
            if profile['returned_case']==2:NativeSelectionEvents([3])
            else:NativeViewStages(self.attempt)
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class NativeViewStages(gdb.Breakpoint):
    def __init__(self,attempt):
        self.attempt=attempt
        super().__init__('*'+hex(profile['view_observe']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            rows=observed['native_views'][self.attempt]['stages'];stage=reg('rdi')
            assert stage==len(rows) and stage<4
            row=native_frame(anchor_capture('returned-native-view-stage-'+str(self.attempt)+'-'+str(stage)))
            row.update(stage=stage,raw_anchor=reg('rsi'));rows.append(row)
            if stage==3:
                self.enabled=False
                if self.attempt==0:NativeSelectionEvents([0,1,2] if profile['returned_case']==1 else [0,3])
                else:NativeRecapture()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class NativeSelectionEvents(gdb.Breakpoint):
    def __init__(self,expected):
        self.expected=expected;self.count=0
        super().__init__('*'+hex(profile['selection_observe']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            stage=reg('rdi');assert self.count<len(self.expected) and stage==self.expected[self.count]
            row=native_frame(anchor_capture('returned-native-select-'+str(self.count)))
            row.update(stage=stage,raw_anchor=reg('rsi'),value=reg('rdx'))
            observed.setdefault('native_selection',[]).append(row);self.count+=1
            if self.count==len(self.expected):
                self.enabled=False
                if profile['returned_case']==1:NativeLocal(0)
                else:NativeFinalRejected()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class NativeLocal(gdb.Breakpoint):
    def __init__(self,stage):
        self.stage=stage
        super().__init__('*'+hex(profile['terminal_observe']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False;assert reg('rdi')==self.stage
            row=native_frame(anchor_capture('returned-native-local-'+str(self.stage)))
            row.update(stage=reg('rdi'),raw_anchor=reg('rsi'))
            observed.setdefault('native_local',[]).append(row)
            if self.stage==0:NativeSnapshot(1)
            else:NativeRecordInput()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class NativeRecapture(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['view_snapshot']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            row=native_frame(anchor_capture('returned-native-local-recapture'))
            at=reg('rcx');assert at%16==0 and reg('rsp')+8<=at<at+104<=row['frame_address']
            row.update(vector=reg('rdi'),raw_anchor=reg('rdx'),snapshot_address=at,snapshot_words=words(at,12))
            observed['native_recapture']=row;NativeLocal(1);provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class NativeRecordInput(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['record_input']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            row=native_frame(anchor_capture('returned-native-record-input'))
            at=reg('r8');assert at%16==0 and reg('rsp')+8<=at<at+104<=row['frame_address']
            row.update(slot=reg('rdi'),vector=reg('rsi'),first=reg('rcx'),context_address=at,context_words=words(at,13))
            assert reg('rdx')==row['frame_address'] and row['context_words'][12]==5
            observed['native_record_input']=row
            NativeTerminal();provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class NativeTerminal(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_domain_observe_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            kind,slot=reg('rdi'),reg('rsi');assert kind in [2,3,4] and slot in [0,1]
            rows=observed.setdefault('terminal_events',[]);assert len(rows)<6
            context=provider_context();sp=context['registers']['rsp']
            top=address('topal_x86_participant_slots_v1')+slot*36864+(32768 if slot==0 else 36864)
            assert top-4096<=sp<top
            payload=memory(sp,top-sp);name='returned-native-terminal-'+str(len(rows))
            with open(os.path.join(os.path.dirname(observation_path),name+'-stack.bin'),'wb') as stream:stream.write(payload)
            frame=top-56
            row=dict(kind=kind,slot=slot,ptid=list(gdb.selected_thread().ptid),context=context,
                registers=context['registers'],state=capture_provider_state(name),
                frame_context=words(address('topal_x86_frame_context_v1'),4),
                record_words=words(profile['returned_region']['start'],32),
                controller_words=words(profile['controller_region']['start'],78),
                active_owners=capture_active_owners(name),frame_address=frame,frame_words=words(frame,7),
                stack=dict(start=sp,end=top,file=name+'-stack.bin',bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest()))
            rows.append(row)
            done=kind==4
            if done:assert slot==0;observed['passed']=True
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return done
        except Exception:fail()

NativeFinalRejected=AnchorRejected
def AnchorRejected():return NativeSnapshot(0)
'''

def compose(profile,tools_path):
    import ast,hashlib
    from boot_domain_entry_anchor_observer import compose as base_compose
    assert type(profile['returned_case']) is int and profile['returned_case'] in range(4)
    base=base_compose(profile,tools_path)
    prefix=base['prefix']+GDB_EXTENSION
    ast.parse(prefix+base['program'])
    return dict(prefix=prefix,program=base['program'],
        program_sha256=hashlib.sha256((prefix+base['program']).encode()).hexdigest(),native_execution=False)
