"""Two actual view/selection attempts with read-only sequential hardware sites."""
GDB_EXTENSION=r'''
PhaseFinalRejected=AnchorRejected

class PhaseViewSnapshot(gdb.Breakpoint):
    def __init__(self,attempt):
        self.attempt=attempt
        super().__init__('*'+hex(profile['view_snapshot']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            rows=observed.setdefault('phase_views',[])
            assert len(rows)==self.attempt
            row=anchor_capture('phase-view-snapshot-'+str(self.attempt))
            at=reg('rcx');top=address('topal_x86_participant_slots_v1')+32768
            assert at%16==0 and reg('rsp')+8<=at<at+96<=top-56
            row.update(vector=reg('rdi'),frame_address=reg('rsi'),raw_anchor=reg('rdx'),
                snapshot_address=at,snapshot_words=words(at,12),frame_words=words(reg('rsi'),7))
            rows.append(dict(attempt=self.attempt,snapshot=row,stages=[]))
            PhaseViewStages(self.attempt)
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class PhaseViewStages(gdb.Breakpoint):
    def __init__(self,attempt):
        self.attempt=attempt
        super().__init__('*'+hex(profile['view_observe']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            rows=observed['phase_views'][self.attempt]['stages'];stage=reg('rdi')
            assert stage==len(rows) and len(rows)<4
            row=anchor_capture('phase-view-stage-'+str(self.attempt)+'-'+str(stage))
            frame=observed['anchor_argument']['frame_address']
            row.update(stage=stage,raw_anchor=reg('rsi'),frame_address=frame,frame_words=words(frame,7))
            rows.append(row)
            if stage==3:
                self.enabled=False
                PhaseSelectionEvents(self.attempt)
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class PhaseSelectionEvents(gdb.Breakpoint):
    def __init__(self,attempt):
        self.attempt=attempt;self.count=0
        super().__init__('*'+hex(profile['selection_observe']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            expected=[0,1,2] if self.attempt==0 else [0,3]
            stage=reg('rdi');assert self.count<len(expected) and stage==expected[self.count]
            row=anchor_capture('phase-selection-'+str(self.attempt)+'-'+str(stage))
            frame=observed['anchor_argument']['frame_address']
            row.update(attempt=self.attempt,stage=stage,raw_anchor=reg('rsi'),value=reg('rdx'),
                frame_address=frame,frame_words=words(frame,7))
            observed.setdefault('phase_selection_events',[]).append(row);self.count+=1
            if self.count==len(expected):
                self.enabled=False
                PhaseResult(self.attempt)
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class PhaseResult(gdb.Breakpoint):
    def __init__(self,attempt):
        self.attempt=attempt
        super().__init__('*'+hex(profile['selection_result']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert reg('rdi')==self.attempt
            row=anchor_capture('phase-result-'+str(self.attempt))
            row.update(attempt=reg('rdi'),vector=reg('rsi'),frame_address=reg('rdx'),
                raw_anchor=reg('rcx'),result=reg('r8'),frame_words=words(reg('rdx'),7))
            observed['phase_views'][self.attempt]['result']=row
            if self.attempt==0:PhaseViewSnapshot(1)
            else:PhaseFinalRejected()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

def AnchorRejected():
    return PhaseViewSnapshot(0)
'''


def compose(profile,tools_path):
    import ast,hashlib
    from boot_domain_entry_anchor_observer import compose as raw_compose
    raw=raw_compose(profile,tools_path)
    prefix=raw['prefix']+GDB_EXTENSION
    ast.parse(prefix+raw['program'])
    return dict(prefix=prefix,program=raw['program'],
        program_sha256=hashlib.sha256((prefix+raw['program']).encode()).hexdigest(),native_execution=False)
