"""Read-only observation of the closed initial returned-record constructor."""
GDB_EXTENSION = r'''
original_adoption_backing = capture_participant_backing

def capture_participant_backing(label):
    result = original_adoption_backing(label)
    rows = observed.setdefault('returned_header_samples', [])
    assert len(rows) < 256
    rows.append(dict(label=label, words=words(profile['returned_region']['start'],32)))
    return result

class AdoptionProviderEntry(ProviderEntry):
    def stop(self):
        result = super().stop()
        try:
            if len(observed['domain_calls']) == 1:
                # The old healthy abort tripwire is dormant during this known
                # constructor. Lend that site, preserving both ordinary future
                # checkpoints and the actual source-return observation.
                self.abort.enabled = False
                AdoptionMarker()
                provider_breakpoint_budget()
            return result
        except Exception:
            fail()

class AdoptionMarker(gdb.Breakpoint):
    def __init__(self):
        super().__init__('*'+hex(profile['adoption_sites']['p.r.observe']['address']),
            type=gdb.BP_HARDWARE_BREAKPOINT,internal=True)
    def stop(self):
        try:
            rows = observed.setdefault('returned_adoption', [])
            stage = reg('rdi')
            assert len(rows) < 3 and stage == [0,1,2][len(rows)]
            first = observed['domain_calls'][0]
            assert len(observed['domain_calls']) == 1 and 'after' not in first
            assert list(gdb.selected_thread().ptid) == first['ptid']
            assert reg('cs') == 16 and reg('ss') == 24 and reg('eflags') & 0x700 == 0
            base = profile['returned_region']['start']
            label = 'returned-adoption-'+str(stage)
            data = memory(0x101000,12288)+memory(0x107000,4096)
            name = label+'-bootstrap-tables.bin'
            with open(os.path.join(os.path.dirname(observation_path),name),'wb') as stream:
                stream.write(data)
            row = dict(stage=stage,ptid=list(gdb.selected_thread().ptid),
                context=provider_context(),record_words=words(base,32),
                boot=words(address('topal_x86_image_boot_observation_v1'),128),
                state=capture_provider_state(label),
                bootstrap_tables=dict(file=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
            rows.append(row)
            assert row['record_words'] == [0]*32 if stage < 2 else row['record_words'][0] == 2
            if stage == 2:
                self.enabled = False
            provider_breakpoint_budget()
            with open(observation_path,'w') as stream:json.dump(observed,stream,indent=2)
            return False
        except Exception:
            fail()
'''


def compose(profile, tools_path):
    import ast
    import hashlib
    import json
    from boot_domain_provider_observer import compose as base_compose
    # Stable literals after JSON preflight serialization/reload.
    profile = json.loads(json.dumps(profile, sort_keys=True))
    base = base_compose(profile, tools_path)
    assert base['prefix'].count('ProviderEntry()') == 1
    prefix = base['prefix'].replace('ProviderEntry()', 'AdoptionProviderEntry()', 1) + GDB_EXTENSION
    ast.parse(prefix + base['program'])
    return dict(prefix=prefix, program=base['program'],
        program_sha256=hashlib.sha256((prefix+base['program']).encode()).hexdigest(),
        native_execution=False)
