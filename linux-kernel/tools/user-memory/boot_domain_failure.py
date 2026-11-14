"""TK-DEC-299 failure-order model; supplied events confer no native authority.

The model retains the same complete arrival inventory and whole owners. It
distinguishes requests/delivery from actual provider terminal-entry facts. It
does not install exception routes, stop CPUs, issue source resources, or prove
the supplied context, ownership, clock, or hardware observations true.
"""
from dataclasses import dataclass

from boot_participants import ArrivalFacts, Entry, Rendezvous, Session, name, natural, require


@dataclass(frozen=True)
class TerminalRoute:
    participant: str
    entry: Entry
    contexts: tuple
    notification: str


@dataclass(frozen=True)
class TerminalFacts:
    """Historical modeled participation, with no release/activation authority."""
    session: Session
    participants: tuple
    first_reason: str


class FailureDomain:
    def __init__(self, session, bootstrap, participants, owners, routes,
                 deadline_ticks, poll_budget, shared=()):
        # Reuse the arrival model's complete ownership, disjointness, roles,
        # identity/generation, sharing and inventory checks without changing it.
        Rendezvous(session, bootstrap, participants, owners, shared)
        require(type(routes) is tuple and len(routes)==len(participants) and
                all(isinstance(r,TerminalRoute) and name(r.participant) for r in routes),
                'complete typed terminal routes')
        by_id={p.identity:p for p in participants}
        require({r.participant for r in routes}==set(by_id), 'exact terminal membership')
        for route in routes:
            require(route.entry==by_id[route.participant].entry and name(route.notification),
                    'same participant entry and qualified notification purpose')
            require(type(route.contexts) is tuple and route.contexts and
                    all(name(c) for c in route.contexts) and
                    len(set(route.contexts))==len(route.contexts), 'distinct qualified local contexts')
        require(natural(deadline_ticks) and natural(poll_budget), 'finite qualified deadline and stopped-clock guard')
        self._session,self._participants,self._owners=session,participants,owners
        self._routes={r.participant:r for r in routes}
        self._phase='prepared'
        self._first_reason=None
        self._ready=set()
        self._faulted=set()
        self._requests=set()
        self._delivered=set()
        self._results=set()
        self._terminal=set()
        self._delivery_failed=False
        self._expired=False
        self._arrival_published=False
        self._deadline_ticks,self._budget=deadline_ticks,poll_budget
        self._last_tick=None
        self._failure_tick=None

    @property
    def phase(self):
        return self._phase

    @property
    def first_reason(self):
        return self._first_reason

    @property
    def retained(self):
        return self._owners

    @property
    def pending(self):
        return tuple(p.identity for p in self._participants if p.identity not in self._terminal)

    @property
    def unresolved_delivery(self):
        return tuple(sorted(self._requests-self._delivered))

    def _poison(self, reason):
        if self._first_reason is None:
            self._first_reason=reason
            self._failure_tick=self._last_tick
        if self._phase!='terminal':
            self._phase='failed'

    def _check(self, condition, message):
        if not condition:
            if self._phase!='prepared':
                self._poison(message)
            raise ValueError(message)

    def _binding(self,session,participant):
        self._check(isinstance(session,Session) and session==self._session,
                    'same failed boot/image/session')
        self._check(name(participant) and participant in self._routes, 'complete retained participant identity')

    def _owners_equal(self,owners,participants):
        try:
            require(type(owners) is tuple, 'typed whole owners')
            Rendezvous._validate_owners(owners)
        except ValueError as error:
            self._check(False,'invalid retained failure owners: '+str(error))
        self._check(len(owners)==len(self._owners) and set(owners)==set(self._owners),
                    'same complete issuer/identity/generation/extent/role/pin binding')
        self._check(type(participants) is tuple and participants==self._participants,
                    'complete retained inventory cannot shrink or change')

    def _clock(self,tick):
        valid=(type(tick) is int and 0<=tick<1<<64 and
               (self._last_tick is None or tick>=self._last_tick))
        if not valid and self._phase!='prepared':
            self._expired=True
        self._check(valid, 'qualified monotonic nonwrapping tick')
        self._last_tick=tick

    def arm(self,owners,participants,tick):
        self._check(self._phase=='prepared', 'one retained failure session without restart')
        self._owners_equal(owners,participants)
        self._clock(tick)
        self._phase='live'

    def entry_ready(self,session,participant,route,context,owners,participants):
        self._binding(session,participant)
        self._check(self._phase in ['live','failed'], 'terminal route cannot be rearmed')
        self._owners_equal(owners,participants)
        expected=self._routes[participant]
        self._check(route==expected and context in expected.contexts,
                    'qualified target-local terminal context and exact route')
        self._check(participant not in self._ready, 'one initial route adoption per participant')
        self._ready.add(participant)

    def publish_arrival(self,facts,owners,participants):
        self._owners_equal(owners,participants)
        self._check(self._phase=='live' and not self._arrival_published,
                    'arrival success cannot follow poison or duplicate publication')
        self._check(isinstance(facts,ArrivalFacts) and facts.session==self._session and
                    facts.participants==tuple(p.identity for p in self._participants),
                    'same complete historical arrival binding')
        self._check(self._ready==set(self._routes), 'all actual exception routes ready before ordinary admission')
        self._arrival_published=True

    def check_success_admission(self,owners,participants):
        self._owners_equal(owners,participants)
        self._check(self._phase=='live' and self._arrival_published,
                    'ordinary success admission requires unpoisoned arrived domain')

    def fail(self,session,participant,reason,tick):
        self._binding(session,participant)
        self._check(self._phase in ['live','failed','terminal'] and name(reason),
                    'failure belongs to an armed retained domain')
        self._clock(tick)
        self._poison(reason)
        self._faulted.add(participant)
        if self._failure_tick is None:
            self._failure_tick=tick

    def notify(self,session,sender,target):
        self._binding(session,sender)
        self._binding(session,target)
        self._check(self._phase=='failed' and sender in self._faulted|self._terminal and sender!=target,
                    'terminal notification follows actual local failure or terminal entry')
        self._check(target in self._ready, 'target terminal route must be qualified before notification')
        self._check(target not in self._requests, 'one modeled notification request per target')
        self._requests.add(target)

    def delivery_result(self,session,participant,success):
        self._binding(session,participant)
        self._check(self._phase=='failed' and participant in self._requests and
                    participant not in self._results, 'one result for an actual terminal notification')
        self._results.add(participant)
        if success is not True:
            self._delivery_failed=True
            self._check(False, 'terminal notification failed or was unqualified')
        self._delivered.add(participant)

    def enter_terminal(self,session,participant,route,context,owners,participants):
        self._binding(session,participant)
        self._check(self._phase in ['failed','terminal'], 'actual terminal entry requires poison')
        self._owners_equal(owners,participants)
        expected=self._routes[participant]
        self._check(participant in self._ready and route==expected and context in expected.contexts,
                    'actual matching qualified non-returning terminal route')
        self._check(participant in self._faulted|self._requests,
                    'terminal entry follows local fault or matching peer notification')
        # Reentry is idempotent: it grants nothing new, resets no storage and
        # cannot replace the first failure. Native safety remains an obligation.
        self._terminal.add(participant)

    def poll(self,tick):
        self._check(self._phase=='failed', 'deadline applies to unresolved failed-domain protocol')
        self._clock(tick)
        if self._failure_tick is None:
            # A protocol inconsistency can poison before an explicit fault
            # event. Its first qualified observation starts this bounded wait.
            self._failure_tick=tick
        self._budget-=1
        if tick-self._failure_tick>=self._deadline_ticks or self._budget<=0:
            self._expired=True
            self._check(False,'terminal participation deadline expired; all owners retained')

    def complete_terminal(self,owners,participants,tick):
        self._owners_equal(owners,participants)
        self._check(self._phase=='failed' and not self.pending,
                    'every retained participant must actually enter terminal')
        self._clock(tick)
        if self._failure_tick is None or tick-self._failure_tick>=self._deadline_ticks:
            self._expired=True
        self._check(not self._expired and not self._delivery_failed and
                    self._requests==self._delivered, 'complete successful notification results remain separate')
        self._phase='terminal'
        return TerminalFacts(self._session,tuple(p.identity for p in self._participants),self._first_reason)
