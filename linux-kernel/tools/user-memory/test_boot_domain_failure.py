"""TOPAL-SYSTEMS-BOOT-DOMAIN-FAILURE-001; model evidence only."""
from dataclasses import replace
from itertools import permutations
import unittest

from boot_domain_failure import FailureDomain, TerminalFacts, TerminalRoute
from boot_participants import ArrivalFacts, Rendezvous
from test_boot_participants import arrive, fixture


def make(count=2,ready=True,arrived=True,deadline=100,budget=10):
    session,participants,owners,shared=fixture(count)
    routes=tuple(TerminalRoute(p.identity,p.entry,('kernel','process-interrupted'),
                              'qualified-platform-terminal-notification') for p in participants)
    domain=FailureDomain(session,'cpu-0',participants,owners,routes,deadline,budget,shared)
    domain.arm(owners,participants,1)
    if ready:
        for route in routes:
            domain.entry_ready(session,route.participant,route,'kernel',owners,participants)
    facts=None
    if arrived:
        model=Rendezvous(session,'cpu-0',participants,owners,shared)
        model.arm(owners,participants)
        for p in participants:arrive(model,session,p,owners)
        facts=model.complete(owners,participants)
        domain.publish_arrival(facts,owners,participants)
    return domain,session,participants,owners,routes,facts


def terminal(domain,session,participants,owners,routes,index,context='kernel'):
    domain.enter_terminal(session,participants[index].identity,routes[index],context,owners,participants)


class BootDomainFailure(unittest.TestCase):
    def test_completion_samples_the_deadline_even_without_an_intervening_poll(self):
        for completed_at in [101,102]:
            d,s,p,o,r,_=make(deadline=100)
            d.fail(s,'cpu-1','first',2)
            d.fail(s,'cpu-0','concurrent fault',3)
            for i in range(2):terminal(d,s,p,o,r,i)
            if completed_at==101:
                self.assertIsInstance(d.complete_terminal(o,p,completed_at),TerminalFacts)
            else:
                with self.assertRaises(ValueError):d.complete_terminal(o,p,completed_at)
            self.assertEqual(d.retained,o)

    def test_live_arrival_admits_ordinary_work_but_terminal_facts_do_not(self):
        d,s,p,o,r,f=make()
        d.check_success_admission(o,p)
        d.fail(s,'cpu-1','actual kernel fault',2)
        with self.assertRaises(ValueError):d.check_success_admission(o,p)
        d.notify(s,'cpu-1','cpu-0')
        d.delivery_result(s,'cpu-0',True)
        terminal(d,s,p,o,r,0,'process-interrupted')
        terminal(d,s,p,o,r,1)
        result=d.complete_terminal(o,p,3)
        self.assertIsInstance(result,TerminalFacts)
        self.assertNotIsInstance(result,ArrivalFacts)
        self.assertEqual(result.first_reason,'actual kernel fault')
        self.assertEqual(result.participants,('cpu-0','cpu-1'))
        self.assertEqual(d.retained,o)
        with self.assertRaises(ValueError):d.publish_arrival(f,o,p)
        with self.assertRaises(ValueError):d.check_success_admission(o,p)

    def test_every_two_cpu_order_matches_separate_dependency_oracle(self):
        # Publication and actual terminal entry are independent of the sender's
        # later delivery result. Neither a global total order nor a synchronous
        # notification is assumed. All 5! schedules are checked by precedence.
        edges={('fault','notify'),('notify','delivery'),('notify','terminal-0'),
               ('fault','terminal-1')}
        accepted=0
        for order in permutations(['fault','notify','delivery','terminal-0','terminal-1']):
            d,s,p,o,r,_=make()
            seen=set();expected=True
            for event in order:
                allowed=all(a in seen for a,b in edges if b==event)
                try:
                    if event=='fault':d.fail(s,'cpu-1','first',2)
                    elif event=='notify':d.notify(s,'cpu-1','cpu-0')
                    elif event=='delivery':d.delivery_result(s,'cpu-0',True)
                    else:terminal(d,s,p,o,r,int(event[-1]))
                except ValueError:
                    self.assertFalse(allowed,(order,event))
                    expected=False
                    break
                else:
                    self.assertTrue(allowed,(order,event))
                seen.add(event)
            self.assertEqual(d.retained,o)
            if expected:
                self.assertEqual(d.complete_terminal(o,p,3).participants,('cpu-0','cpu-1'))
                accepted+=1
        # Independent count of topological sorts of the declared constraints.
        self.assertEqual(accepted,sum(all(order.index(a)<order.index(b) for a,b in edges)
                                      for order in permutations(['fault','notify','delivery','terminal-0','terminal-1'])))
        self.assertGreater(accepted,1)

    def test_delivery_and_debugger_knowledge_cannot_supply_peer_terminal_entry(self):
        d,s,p,o,r,_=make()
        d.fail(s,'cpu-1','first',2)
        d.notify(s,'cpu-1','cpu-0')
        d.delivery_result(s,'cpu-0',True)
        terminal(d,s,p,o,r,1)
        self.assertEqual(d.pending,('cpu-0',))
        self.assertFalse(d.unresolved_delivery)
        with self.assertRaises(ValueError):d.complete_terminal(o,p,3)
        self.assertEqual(d.retained,o)

    def test_target_entry_can_precede_notification_result(self):
        d,s,p,o,r,_=make()
        d.fail(s,'cpu-1','first',2)
        d.notify(s,'cpu-1','cpu-0')
        terminal(d,s,p,o,r,0)
        terminal(d,s,p,o,r,1)
        self.assertFalse(d.pending)
        self.assertEqual(d.unresolved_delivery,('cpu-0',))
        with self.assertRaises(ValueError):d.complete_terminal(o,p,3)
        d.delivery_result(s,'cpu-0',True)
        self.assertEqual(d.complete_terminal(o,p,3).first_reason,'first')

    def test_failed_delivery_stays_failed_even_if_peer_enters(self):
        d,s,p,o,r,_=make()
        d.fail(s,'cpu-1','original fault',2)
        d.notify(s,'cpu-1','cpu-0')
        with self.assertRaises(ValueError):d.delivery_result(s,'cpu-0',False)
        with self.assertRaises(ValueError):d.delivery_result(s,'cpu-0',True)
        for i in range(2):terminal(d,s,p,o,r,i)
        with self.assertRaises(ValueError):d.complete_terminal(o,p,3)
        self.assertEqual(d.first_reason,'original fault')
        self.assertEqual(d.retained,o)

    def test_reentry_and_concurrent_local_faults_keep_first_reason_and_storage(self):
        d,s,p,o,r,_=make(3)
        d.fail(s,'cpu-1','first fault',2)
        d.fail(s,'cpu-2','concurrent fault',3)
        d.notify(s,'cpu-2','cpu-0')
        d.delivery_result(s,'cpu-0',True)
        for i in [2,1,0,2,0,1]:terminal(d,s,p,o,r,i)
        result=d.complete_terminal(o,p,3)
        terminal(d,s,p,o,r,0)
        d.fail(s,'cpu-0','late fault',4)
        self.assertEqual(d.phase,'terminal')
        self.assertEqual(result.first_reason,d.first_reason)
        self.assertEqual(d.first_reason,'first fault')
        self.assertEqual(d.retained,o)

    def test_unentered_participant_remains_pending_and_cannot_be_notified_unsafely(self):
        d,s,p,o,r,_=make(ready=False,arrived=False)
        d.entry_ready(s,'cpu-0',r[0],'kernel',o,p)
        d.fail(s,'cpu-0','partial initialization',2)
        terminal(d,s,p,o,r,0)
        with self.assertRaises(ValueError):d.notify(s,'cpu-0','cpu-1')
        self.assertEqual(d.pending,('cpu-1',))
        with self.assertRaises(ValueError):d.complete_terminal(o,p[:1],3)
        self.assertEqual(d.retained,o)
        # A late target may reach its qualified failure route, but cannot
        # publish ordinary initialization or consume another epoch.
        d.entry_ready(s,'cpu-1',r[1],'kernel',o,p)
        d.notify(s,'cpu-0','cpu-1')
        terminal(d,s,p,o,r,1)
        d.delivery_result(s,'cpu-1',True)
        self.assertEqual(d.complete_terminal(o,p,3).participants,('cpu-0','cpu-1'))

    def test_deadline_and_stopped_clock_guard_never_remove_missing_members(self):
        for stopped in [False,True]:
            d,s,p,o,r,_=make(deadline=10,budget=3)
            d.fail(s,'cpu-1','first',2)
            d.poll(2)
            d.poll(2 if stopped else 11)
            with self.assertRaises(ValueError):d.poll(2 if stopped else 12)
            for i in range(2):d.fail(s,p[i].identity,'later',12)
            for i in range(2):terminal(d,s,p,o,r,i)
            with self.assertRaises(ValueError):d.complete_terminal(o,p,12)
            self.assertEqual(d.retained,o)
            self.assertEqual(d.first_reason,'first')

    def test_clock_reversal_wrap_and_boolean_values_poison_without_changing_reason(self):
        for tick in [0,-1,1<<64,True,None]:
            d,s,p,o,r,_=make()
            d.fail(s,'cpu-1','first',2)
            with self.subTest(tick=tick),self.assertRaises(ValueError):d.poll(tick)
            self.assertEqual(d.first_reason,'first')
            self.assertEqual(d.retained,o)
            d.fail(s,'cpu-0','second local fault',3)
            for i in range(2):terminal(d,s,p,o,r,i)
            with self.assertRaises(ValueError):d.complete_terminal(o,p,3)

    def test_foreign_session_unknown_cpu_and_unqualified_context_cannot_acknowledge(self):
        for case in ['session','cpu','context','route']:
            d,s,p,o,r,_=make()
            d.fail(s,'cpu-1','first',2)
            d.notify(s,'cpu-1','cpu-0')
            selected_s=replace(s,epoch=2) if case=='session' else s
            selected_p='cpu-2' if case=='cpu' else 'cpu-0'
            selected_r=replace(r[0],notification='foreign route') if case=='route' else r[0]
            with self.subTest(case=case),self.assertRaises(ValueError):
                d.enter_terminal(selected_s,selected_p,selected_r,
                                 'debugger-suspended' if case=='context' else 'kernel',o,p)
            self.assertEqual(d.pending,('cpu-0','cpu-1'))
            self.assertEqual(d.first_reason,'first')

    def test_whole_owner_changes_at_failure_and_completion_never_transfer_authority(self):
        for field,value in [('issuer','foreign'),('identity',999),('generation',2),
                            ('start',0x900000),('size',2048),('role','other'),('pins',0),('live',False)]:
            d,s,p,o,r,_=make()
            d.fail(s,'cpu-1','first',2)
            changed=(replace(o[0],**{field:value}),)+o[1:]
            with self.subTest(field=field),self.assertRaises(ValueError):
                d.enter_terminal(s,'cpu-1',r[1],'kernel',changed,p)
            self.assertEqual(d.retained,o)

    def test_missing_route_and_changed_entry_are_refused_before_arming(self):
        _,s,p,o,r,_=make()
        shared=('code','root')
        for routes in [r[:1],(r[0],r[0]),(replace(r[0],participant=[]),r[1]),
                       (replace(r[0],entry=replace(r[0].entry,root='foreign')),r[1]),
                       (replace(r[0],contexts=()),r[1]),(replace(r[0],contexts=('kernel','kernel')),r[1])]:
            with self.subTest(routes=routes),self.assertRaises(ValueError):
                FailureDomain(s,'cpu-0',p,o,routes,10,10,shared)

    def test_ordinary_admission_requires_every_exception_route_before_arrival(self):
        d,s,p,o,r,_=make(ready=False,arrived=False)
        d.entry_ready(s,'cpu-0',r[0],'kernel',o,p)
        with self.assertRaises(ValueError):d.publish_arrival(ArrivalFacts(s,('cpu-0','cpu-1')),o,p)
        self.assertEqual(d.phase,'failed')
        self.assertEqual(d.retained,o)

    def test_restart_and_epoch_rebinding_remain_unavailable_after_failure(self):
        d,s,p,o,r,_=make()
        d.fail(s,'cpu-1','first',2)
        with self.assertRaises(ValueError):d.arm(o,p,3)
        with self.assertRaises(ValueError):d.fail(replace(s,epoch=2),'cpu-1','new epoch',3)
        self.assertEqual(d.phase,'failed')
        self.assertEqual(d.first_reason,'first')
        self.assertEqual(d.retained,o)


if __name__=='__main__':
    unittest.main()
