"""Alter saved observations only; never modify an application or VM state."""
from copy import deepcopy

from boot_domain_failure_native import inspect, inspect_halt


def inspect_controls(observed, contract, kernel, read, halt, **inputs):
    def reject(name, change, *, qmp=False):
        candidate = deepcopy(halt if qmp else observed)
        change(candidate)
        try:
            inspect_halt(candidate) if qmp else inspect(candidate,contract,kernel,read,**inputs)
        except (AssertionError,ValueError,KeyError,IndexError):
            return name
        raise AssertionError('altered observation accepted: '+name)
    def journal(o):
        return o['terminal_events'][-1]['state']['journal']
    def actor(o, cpu):
        return next(r for r in o['terminal_events'] if r['kind']==2 and r['slot']==cpu)
    def foreign_ack(o):
        for row in o['terminal_events']:
            if row['kind']==3:
                row['slot']^=1
                return
        row=deepcopy(o['terminal_events'][0]);row['kind']=3;row['slot']^=1
        o['terminal_events'].insert(1,row)
    cases = [
        ('first-reason',lambda o:journal(o).__setitem__(1,1)),
        ('epoch',lambda o:journal(o).__setitem__(2,2)),
        ('inventory',lambda o:journal(o).__setitem__(3,1)),
        ('route-readiness',lambda o:journal(o).__setitem__(4,1)),
        ('notification-request',lambda o:journal(o).__setitem__(5,0)),
        ('controller-delivery',lambda o:journal(o).__setitem__(6,0)),
        ('missing-terminal-member',lambda o:journal(o).__setitem__(7,1)),
        ('deadline-span',lambda o:journal(o).__setitem__(8,0)),
        ('qualified-error-flag',lambda o:journal(o).__setitem__(10,1)),
        ('missing-native-entry',lambda o:o['terminal_events'].remove(actor(o,0))),
        ('ack-before-native-entry',lambda o:o['terminal_events'][0]['state']['journal'].__setitem__(7,3)),
        ('acknowledgment-regression',lambda o:actor(o,0)['state']['journal'].__setitem__(7,0)),
        ('foreign-acknowledgment-bit',lambda o:o['terminal_events'][0]['state']['journal'].__setitem__(7,4)),
        ('duplicate-native-entry',lambda o:o['terminal_events'].insert(1,deepcopy(actor(o,1)))),
        ('foreign-ack-event',foreign_ack),
        ('missing-coordinator-completion',lambda o:o['terminal_events'].pop()),
        ('current-root',lambda o:actor(o,0)['registers'].__setitem__('cr3',0)),
        ('current-controls',lambda o:actor(o,0)['registers'].__setitem__('cr4',0)),
        ('foreign-thread',lambda o:actor(o,0).__setitem__('ptid',[9,9,9])),
        ('omitted-observed-cpu',lambda o:actor(o,0)['state']['cpus'].pop()),
        ('hardware-frame-pointer',lambda o:actor(o,1)['state']['journal'].__setitem__(195,0)),
        ('saved-application-cs',lambda o:actor(o,0)['state']['journal'].__setitem__(69,0)),
        ('premature-reborrow',lambda o:actor(o,0)['state']['bridge'].__setitem__(3,99)),
        ('expired-clock',lambda o:o['terminal_events'][-1]['state']['clock'].__setitem__('counter',journal(o)[9]+100000000)),
        ('disabled-clock',lambda o:o['terminal_events'][-1]['state']['clock'].__setitem__('config',0)),
        ('retired-owner',lambda o:actor(o,0)['ordinary_banks'][0]['record'].__setitem__(6,0)),
        ('changed-owner-bytes',lambda o:actor(o,0)['ordinary_banks'][0].__setitem__('sha256','0'*64)),
    ]
    if contract['mode'] == 2:
        cases += [
            ('missing-user-entry',lambda o:o.pop('user_entry')),
            ('kernel-instead-of-user-frame',lambda o:actor(o,0)['state']['journal'].__setitem__(69,16)),
            ('foreign-user-owner',lambda o:actor(o,0)['active_owners'][4]['owner'].__setitem__('pins',1)),
            ('changed-user-handoff',lambda o:actor(o,0)['state']['journal'].__setitem__(22,0)),
            ('foreign-user-instruction',lambda o:actor(o,0)['state']['journal'].__setitem__(68,0)),
        ]
    from boot_domain_context import FIELDS
    for index in FIELDS:
        def change_capture(o,index=index):
            journal=actor(o,0)['state']['journal']
            # Flags need a protected bit; all other captures differ by one.
            journal[64+index] ^= 512 if index == 22 else 1
        cases.append(('captured-context-'+str(index),change_capture))
    cases.append(('late-context-overwrite',lambda o:journal(o).__setitem__(201,0)))
    rejected = [reject(name,change) for name,change in cases]
    def stopped(o):
        o['samples'][-1]['before'] = dict(running=False,status='debug')
    def command(o):
        next(r['sent'] for r in o['transcript'] if r.get('sent',{}).get('execute')=='human-monitor-command')['arguments']['command-line']='stop'
    def unhalted(o):
        sample=o['samples'][-1]
        row=sample['registers'][1]
        old=row['monitor']
        row['monitor']=old.replace('HLT=1','HLT=0')
        row['halted']=0
        # Keep the sample and actual response mutually consistent. The native
        # halt bit itself must remain required even with a true passed flag.
        for item in o['transcript']:
            reply=item.get('received',{})
            if reply.get('id') == 5*len(o['samples']):
                assert reply.get('return') == old
                reply['return']=row['monitor']
    for name,change in [
            ('debugger-suspension',stopped),('state-changing-monitor-command',command),
            ('coherent-hlt-zero',unhalted),
            ('missing-halted-cpu',lambda o:o['samples'][-1]['cpus'].pop()),
            ('unexpected-vm-event',lambda o:o['transcript'].append(dict(received=dict(event='STOP'))))]:
        rejected.append(reject(name,change,qmp=True))
    return dict(passed=True,rejected=len(rejected),controls=rejected,
        scope='Altered saved records only; no guest-state injection or application patching')
