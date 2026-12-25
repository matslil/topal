"""Independent static backing bytes/roles; no CPU entry or ownership minting."""
import hashlib
import struct
from kernel_image_plan import require
from boot_image_binding import symbols,entry_words,check_pages
from boot_processors import processors

ISSUER=int.from_bytes(b'SUPPORT1','little')
CAPACITY=16
STRIDE=9*4096
NAMES=dict(root=('topal_x86_participant_root_v1',16384,4096),
           slots=('topal_x86_participant_slots_v1',CAPACITY*STRIDE,4096),
           journal=('topal_x86_participant_support_v1',256,8))


def root_bytes(base):
    values=entry_words()
    for index,offset in [(0,4096),(512,8192),(515,12288)]:values[index]=(base+offset)|3
    return struct.pack('<2048Q',*values)


def slot_bytes(rows,base,root):
    require(0<len(rows)<=CAPACITY and all(len(r)==4 and r[3]==1 for r in rows),'complete enabled slot membership')
    data=bytearray(CAPACITY*STRIDE)
    for index,(kind,uid,apic,flags) in enumerate(rows):
        slot=base+index*STRIDE
        words=[1,1,uid,apic,kind,flags,index,root,slot,8192,slot+8192,4096,slot+12288,24576,1,0]
        struct.pack_into('<16Q',data,index*STRIDE+8192,*words)
    return bytes(data)


def check_storage(root,slots,rootbase,slotsbase,rows,prepared):
    require(type(prepared) is bool,'typed preparation state')
    require(root==(root_bytes(rootbase) if prepared else bytes(16384)),'complete independent rebased root')
    require(slots==(slot_bytes(rows,slotsbase,rootbase) if prepared else bytes(CAPACITY*STRIDE)),
            'complete slot identity, zero stack/exception/tail and unused capacity')


def loaded_bytes(kernel,start,length):
    offset=struct.unpack_from('<Q',kernel,32)[0]
    size,count=struct.unpack_from('<HH',kernel,54)
    require(size==56 and offset+count*size<=len(kernel),'complete ELF program headers')
    matches=[]
    for i in range(count):
        kind,flags,fileoff,virtual,physical,filesz,memsz,alignment=struct.unpack_from('<IIQQQQQQ',kernel,offset+i*size)
        if kind==1 and physical<=start and start+length<=physical+memsz:
            require(virtual==physical and filesz<=memsz and fileoff+filesz<=len(kernel),'qualified static load segment')
            at=start-physical; initialized=kernel[fileoff+at:fileoff+min(at+length,filesz)] if at<filesz else b''
            matches.append(initialized+bytes(length-len(initialized)))
    require(len(matches)==1,'one exact loaded static region')
    return matches[0]


def inspect(native,contract,kernel,layout,read):
    expected=dict(schema='topal.boot-participant-backing.x86_64/1',kernel_sha256=hashlib.sha256(kernel).hexdigest(),
        issuer='linked-static-boot-domain',issuer_tag=ISSUER,generation=1,pins=1,lifetime='kernel',
        capacity=CAPACITY,slot_bytes=STRIDE,stack_bytes=8192,mailbox_offset=8192,mailbox_bytes=4096,
        exception_offset=12288,exception_bytes=24576,bootstrap_root_backing=[[0x101000,12288],[0x107000,4096]],
        processor_startup=False,participant_arrival=False,root_activation=False,protected_context=False,production_qualified=False)
    require(set(contract)==set(expected)|{'regions'},'closed static backing contract')
    require(all(contract[k]==v and type(contract[k]) is type(v) for k,v in expected.items()),'exact typed backing profile')
    require(layout['kernel_sha256']==expected['kernel_sha256'],'actual final image layout')
    actual=symbols(kernel,[v[0] for v in NAMES.values()]);regions=contract['regions']
    require(set(regions)==set(NAMES),'complete role regions')
    phases=native['phases'];first=phases[0];boot=first['boot_registers']
    require(len(phases)==7 and [p['phase'] for p in phases]==list(range(7)),'complete ordinary table lifetime')
    require([0,boot[19]] in first['reservations'],'whole image allocator exclusion')
    for role,(name,length,alignment) in NAMES.items():
        found=actual[name];start=found['address'];end=start+length
        require(found['size']==length and found['type']==1,'actual whole static symbol')
        require(regions[role]==dict(symbol=name,start=start,bytes=length,alignment=alignment),'exact linked role binding')
        require(all(type(regions[role][k]) is int for k in ('start','bytes','alignment')),'typed region geometry')
        require(start%alignment==0 and 0x200000<=start<end<=boot[19]<=boot[17]<boot[18],
                'static bounds and resource exclusion')
        require(any(s['role']=='mutable' and s['start']<=start and end<=s['end'] for s in layout['spans']),
                'complete mutable allocated image role')
        require(loaded_bytes(kernel,start,length)==bytes(length),'complete loaded zero provenance')
        claims=first['firmware_claims']
        require(any(kind==1 and lo<=start and end<=hi for lo,hi,kind in claims),'whole available RAM')
        require(all(kind==1 or lo==hi or hi<=start or end<=lo for lo,hi,kind in claims),'conflicting firmware claim')
    ordered=sorted((r['start'],r['start']+r['bytes']) for r in regions.values())
    require(all(a[1]<=b[0] for a,b in zip(ordered,ordered[1:])),'disjoint whole static role extents')
    fact=first['processor_snapshot']['madt'];madt=read(fact['file'])
    require(len(madt)==fact['bytes'] and hashlib.sha256(madt).hexdigest()==fact['sha256'],'actual MADT bytes')
    inventory=first['processor_registers']
    require(len(inventory)==128 and all(type(v) is int and 0<=v<1<<64 for v in inventory),'complete typed inventory binding')
    rows,enabled=processors(madt,inventory[11]);count=len(rows)
    require(count==enabled==inventory[12]==inventory[13] and 1<=count<=CAPACITY,'complete supported membership')
    require([inventory[32+i*4:36+i*4] for i in range(count)]==rows,'actual retained participant identity')
    bootfact=first['boot_snapshot']['regions']['entry-tables'];original=read(bootfact['file'])
    require(len(original)==bootfact['bytes'] and hashlib.sha256(original).hexdigest()==bootfact['sha256'],'actual original root bytes')
    check_pages(original)
    root=regions['root']['start'];slots=regions['slots']['start'];checked=0

    def capture(row,label,state,controls,owners):
        nonlocal checked
        require(isinstance(row,dict) and row.get('journal_start')==regions['journal']['start'],'actual static owner journal')
        journal=row['journal']
        require(len(journal)==32 and all(type(v) is int and 0<=v<1<<64 for v in journal),'whole typed journal')
        values=[state,ISSUER,1,1,1,root,16384,slots,CAPACITY*STRIDE,STRIDE,CAPACITY,count,inventory[11],
                boot[16],boot[19],boot[17],boot[18],0x101000,12288,0x107000,4096]+[0]*11
        require(journal==(values if state else [0]*32),'exact whole retained backing identity')
        require(set(row['regions'])=={'root','slots'},'complete independently observed backing')
        buffers={}
        for role in ('root','slots'):
            fact=row['regions'][role];binding=regions[role]
            require(fact['start']==binding['start'] and fact['bytes']==binding['bytes'] and
                    fact['file']==f'participant-{label}-{role}.bin','closed actual static view')
            data=read(fact['file'])
            require(len(data)==fact['bytes'] and hashlib.sha256(data).hexdigest()==fact['sha256'],'complete captured bytes/digest')
            buffers[role]=data
        check_storage(buffers['root'],buffers['slots'],root,slots,rows,bool(state))
        active=controls['cr3']
        require(all(not (r['start']<=active<r['start']+r['bytes']) for r in regions.values()),'prepared support never activated')
        for owner in owners:
            start,end=owner
            require(all(end<=r['start'] or r['start']+r['bytes']<=start for r in regions.values()),'static/ordinary owner exclusion')
        checked+=1

    for i,p in enumerate(phases):
        capture(p.get('participant_backing'),'table-'+str(i),0 if i<3 else 1 if i==3 else 2,p['controls'],
                [(b['base'],b['base']+b['bytes']) for b in p['banks']])
    events=native['retention_events']
    require(4<=len(events)<=64 and native['retention_event_count']==len(events),'complete ordinary execution')
    for i,event in enumerate(events):
        capture(event.get('participant_backing'),'event-'+str(i),1,event['controls'],
                [(o['base'],o['base']+o['record'][3]*4096) for o in event['ordinary_owners']])
    final=native['final_bootstrap'];capture(final.get('participant_backing'),'terminal',2,final['controls'],
                                          [(final['base'],final['base']+5*4096)])
    return dict(passed=True,issuer='linked-static-boot-domain',root_base=root,root_bytes=16384,
        slots_base=slots,slots_bytes=CAPACITY*STRIDE,capacity=CAPACITY,participants=count,
        checked_snapshots=checked,ordinary_entries=len(events),final_owner_retained=True,reclamation=False,
        processor_startup=False,participant_arrival=False,root_activation=False,protected_context=False,production_qualified=False)
