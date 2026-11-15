"""Read-only same-IST observation; landing changes cannot certify retention."""
GDB_EXTENSION=r'''
RetainedBaseSource=AnchorSourceFault
retained_serial=0

def retained_capture(label,slot=0):
    global retained_serial
    context=provider_context();sp=context['registers']['rsp']
    base=address('topal_x86_participant_slots_v1')+slot*36864
    top=base+(32768 if slot==0 else 36864)
    assert top-4096<=sp<top
    payload=memory(sp,top-sp);lower=memory(top-4096,3968)
    names=[label+'-stack.bin',label+'-retained.bin']
    for name,data in zip(names,[payload,lower]):
        with open(os.path.join(os.path.dirname(observation_path),name),'wb') as stream:stream.write(data)
    row=dict(context=context,ptid=list(gdb.selected_thread().ptid),
        frame_context=words(address('topal_x86_frame_context_v1'),4),
        record_words=words(profile['returned_region']['start'],32),
        controller_words=words(profile['controller_region']['start'],78),
        active_owners=capture_active_owners(label),state=capture_provider_state(label),
        stack=dict(start=sp,end=top,file=names[0],bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest()),
        retained_stack=dict(start=top-4096,bytes=3968,file=names[1],sha256=hashlib.sha256(lower).hexdigest()),
        retained_sequence=retained_serial)
    retained_serial+=1
    return row

def retained_finished():
    done='stop' in observed.get('retained_reentry',{})
    expected=[(2,0),(3,0),(2,1),(3,1),(4,0)] if profile['retained_case']==3 else [(2,0)] if profile['retained_case']==2 else []
    actual=[(row['kind'],row['slot']) for row in observed.get('terminal_events',[])]
    done=done and len(actual)==len(expected) and set(actual)==set(expected)
    observed['passed']=done;provider_breakpoint_budget()
    with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
    return done

class AnchorSourceFault(RetainedBaseSource):
    def stop(self):
        result=super().stop()
        try:
            checkpoints=[bp for bp in (gdb.breakpoints() or []) if isinstance(bp,Checkpoint) and bp.enabled]
            assert len(checkpoints)==2 and len(observed['phases'])==4
            for bp in checkpoints:bp.enabled=False
            observed['terminal_events']=[]
            observed['retained_case']=profile['retained_case']
            RetainedSource();provider_breakpoint_budget()
            return result
        except Exception:fail()

class NativeTerminal(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*topal_x86_boot_domain_observe_v1',type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            kind,slot=reg('rdi'),reg('rsi')
            expected=[(2,0),(3,0),(2,1),(3,1),(4,0)] if profile['retained_case']==3 else [(2,0)] if profile['retained_case']==2 else []
            rows=observed['terminal_events'];assert (kind,slot) in expected
            assert (kind,slot) not in [(r['kind'],r['slot']) for r in rows]
            row=retained_capture('retained-native-terminal-'+str(len(rows)),slot)
            top=row['stack']['end'];frame=top-184
            row.update(kind=kind,slot=slot,registers=row['context']['registers'],frame_address=frame,frame_words=words(frame,7))
            rows.append(row)
            if (kind,slot)==(3,0):RetainedPeerVector()
            return retained_finished()
        except Exception:fail()

class RetainedPeerVector(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(address('topal_x86_boot_domain_vectors_v1')+2*32),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            assert profile['retained_case']==3 and 'retained_peer_vector' not in observed
            row=retained_capture('retained-native-peer-vector',1);row['hardware_frame']=words(reg('rsp'),5)
            assert row['ptid']!=observed['domain_calls'][0]['ptid']
            observed['retained_peer_vector']=row;RetainedPeerInput();provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class RetainedPeerInput(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['record_input']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False;assert reg('rdi')==1 and reg('rsi')==2
            row=retained_capture('retained-native-peer-input',1);frame,at=reg('rdx'),reg('r8')
            assert frame==row['stack']['end']-184 and at%16==0 and reg('rsp')+8<=at<at+104<=frame
            row.update(slot=1,vector=2,first=reg('rcx'),frame_address=frame,frame_words=words(frame,7),
                context_address=at,context_words=words(at,13))
            observed['retained_peer_input']=row;provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class RetainedSource(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['reentry_fault']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False;assert 'retained_reentry' not in observed and 'native_record_input' in observed
            row=retained_capture('retained-native-source')
            assert row['ptid']==observed['domain_calls'][0]['ptid']
            observed['retained_reentry']=dict(source=row)
            RetainedCompiledRefusal();RetainedVector();provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class RetainedCompiledRefusal(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['retained_compiled_entry']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        observed['unexpected_nested_compiled_entry']=provider_context()
        fail()
        return True

class RetainedVector(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['anchor_vector']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            row=retained_capture('retained-native-vector');row['hardware_frame']=words(reg('rsp'),5)
            observed['retained_reentry']['vector']=row
            RetainedCopyReturn();provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class RetainedCopyReturn(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['retained_copy_return']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False;assert reg('rax')==0
            row=retained_capture('retained-native-copy-return');frame=reg('rsi')
            row.update(result=reg('rax'),frame_address=frame,frame_words=words(frame,7),raw_anchor=reg('rdx'))
            observed['retained_reentry']['copy_return']=row
            RetainedStop();provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()

class RetainedStop(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['retained_stop']),type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            self.enabled=False
            row=retained_capture('retained-native-stop');frame=reg('rsi')
            row.update(result=reg('rax'),frame_address=frame,frame_words=words(frame,7),raw_anchor=reg('rdx'))
            observed['retained_reentry']['stop']=row
            return retained_finished()
        except Exception:fail()
'''


def compose(profile,tools_path):
    import ast,hashlib
    from boot_domain_returned_native_observer import compose as base_compose
    assert type(profile['retained_case']) is int and profile['retained_case'] in range(4)
    assert profile['returned_case']==1 and 'terminal_reentry' not in profile and 'record_reentry' not in profile
    base=base_compose(profile,tools_path);prefix=base['prefix']+GDB_EXTENSION
    ast.parse(prefix+base['program'])
    return dict(prefix=prefix,program=base['program'],
        program_sha256=hashlib.sha256((prefix+base['program']).encode()).hexdigest(),native_execution=False)
