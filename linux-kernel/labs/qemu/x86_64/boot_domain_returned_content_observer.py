"""Read-only inactive content initialization and ordinary retention observation."""

GDB_EXTENSION=r'''
class ContentMarker(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['adoption_sites']['p.r.phase.observe']['address']),
            type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            rows=observed.setdefault('returned_content',[])
            stage=reg('rdi')
            assert len(rows)<3 and stage==[0,1,2][len(rows)]
            first=observed['domain_calls'][0]
            assert len(observed['domain_calls'])==1 and 'after' not in first
            assert list(gdb.selected_thread().ptid)==first['ptid']
            label='returned-content-'+str(stage)
            data=memory(0x101000,12288)+memory(0x107000,4096)
            name=label+'-bootstrap-tables.bin'
            with open(os.path.join(os.path.dirname(observation_path),name),'wb') as stream:stream.write(data)
            row=dict(stage=stage,ptid=list(gdb.selected_thread().ptid),context=provider_context(),
                record_words=words(profile['returned_region']['start'],32),
                controller_words=words(profile['controller_region']['start'],52),
                boot=words(address('topal_x86_image_boot_observation_v1'),128),
                state=capture_provider_state(label),
                bootstrap_tables=dict(file=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
            assert row['record_words'][0]==2 and row['controller_words']==[0]*52
            assert row['record_words'][20]==(1 if stage==2 else 0)
            rows.append(row)
            if stage==2:self.enabled=False
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:fail()
'''


def compose(profile,tools_path):
    import ast
    import hashlib
    import json
    from boot_domain_returned_adoption_observer import compose as base_compose
    profile=json.loads(json.dumps(profile,sort_keys=True))
    base=base_compose(profile,tools_path)
    old='            if stage == 2:\n                self.enabled = False\n'
    assert base['prefix'].count(old)==1
    prefix=base['prefix'].replace(old,old+'                ContentMarker()\n',1)+GDB_EXTENSION
    ast.parse(prefix+base['program'])
    return dict(prefix=prefix,program=base['program'],
        program_sha256=hashlib.sha256((prefix+base['program']).encode()).hexdigest(),native_execution=False)
