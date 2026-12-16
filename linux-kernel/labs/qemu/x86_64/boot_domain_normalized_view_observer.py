"""Read-only native observations of local view guards and their returned result."""
GDB_EXTENSION=r'''
RawAnchorRejected=AnchorRejected

class ViewSnapshot(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['view_snapshot']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert 'normalized_snapshot' not in observed
            row=anchor_capture('normalized-view-snapshot')
            at=reg('rcx')
            top=address('topal_x86_participant_slots_v1')+32768
            assert at%16==0 and reg('rsp')+8<=at<at+96<=top-56
            row.update(vector=reg('rdi'),frame_address=reg('rsi'),raw_anchor=reg('rdx'),
                snapshot_address=at,snapshot_words=words(at,12),frame_words=words(reg('rsi'),7))
            observed['normalized_snapshot']=row
            ViewStages()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ViewStages(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['view_observe']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            rows=observed.setdefault('normalized_stages',[])
            stage=reg('rdi')
            assert stage==len(rows) and len(rows)<4
            row=anchor_capture('normalized-view-stage-'+str(stage))
            frame=observed['anchor_argument']['frame_address']
            row.update(stage=stage,raw_anchor=reg('rsi'),frame_address=frame,frame_words=words(frame,7))
            rows.append(row)
            if stage==3:
                self.enabled=False
                ViewResult()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class ViewResult(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['view_result']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert 'normalized_result' not in observed
            row=anchor_capture('normalized-view-result')
            row.update(vector=reg('rdi'),frame_address=reg('rsi'),raw_anchor=reg('rdx'),
                result=reg('rcx'),frame_words=words(reg('rsi'),7))
            observed['normalized_result']=row
            RawAnchorRejected()
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

# The inherited raw-argument observer lends its fourth site to the next local
# predicate. No target register, memory, application or instruction is changed.
def AnchorRejected():
    return ViewSnapshot()
'''


def compose(profile,tools_path):
    import ast,hashlib
    from boot_domain_entry_anchor_observer import compose as raw_compose
    raw=raw_compose(profile,tools_path)
    prefix=raw['prefix']+GDB_EXTENSION
    ast.parse(prefix+raw['program'])
    return dict(prefix=prefix,program=raw['program'],
        program_sha256=hashlib.sha256((prefix+raw['program']).encode()).hexdigest(),native_execution=False)
