"""TOPAL-SYSTEMS-BOOT-DOMAIN-RETURNED-PHASE-001: ordering model only.

Bindings/frame descriptions are assumed model contracts, not live capabilities.
No transition establishes memory interpretation, ownership, entry or activation.
"""
from dataclasses import dataclass, field
from enum import Enum, auto


class Refused(ValueError):
    pass


class Phase(Enum):
    INACTIVE = auto()
    IN_PROVIDER = auto()
    NATIVE_RETURNED = auto()
    RESULT_ADMITTED = auto()
    ACTIVE = auto()
    EXPIRED = auto()
    SELECTED = auto()


@dataclass(frozen=True)
class Binding:
    image: str
    session: int
    epoch: int
    producer: str
    invocation: int

    def __post_init__(self):
        if not all(type(value) is str and value for value in (self.image, self.producer)):
            raise Refused('model image and producer identities required')
        if not all(type(value) is int and value > 0
                   for value in (self.session, self.epoch, self.invocation)):
            raise Refused('positive model session/epoch/invocation required')


@dataclass(frozen=True)
class FrameRetirement:
    invocation: int
    frame: str
    argument_bytes: int
    native_boundary: tuple

    def __post_init__(self):
        if type(self.invocation) is not int or self.invocation <= 0:
            raise Refused('model invocation required')
        if type(self.frame) is not str or not self.frame:
            raise Refused('model frame identity required')
        if type(self.argument_bytes) is not int or self.argument_bytes < 0:
            raise Refused('complete model argument extent required')
        if type(self.native_boundary) is not tuple or len(self.native_boundary) != 2:
            raise Refused('model provider-specific retirement boundary required')
        if not all(type(value) is int and value >= 0 for value in self.native_boundary):
            raise Refused('model boundary words required')


@dataclass
class ReturnedPhase:
    binding: Binding
    frame: FrameRetirement
    phase: Phase = field(default=Phase.INACTIVE, init=False)

    def __post_init__(self):
        if type(self.binding) is not Binding or type(self.frame) is not FrameRetirement:
            raise Refused('assumed model contracts required')
        if self.binding.invocation != self.frame.invocation or type(self.phase) is not Phase:
            raise Refused('model contracts must bind the same invocation')

    def _require(self, binding, phase):
        if type(binding) is not Binding or binding != self.binding or self.phase is not phase:
            raise Refused('exact model binding and ordered phase required')

    def _advance(self, phase):
        self.phase = phase
        return self

    def begin_provider(self, binding):
        self._require(binding, Phase.INACTIVE)
        return self._advance(Phase.IN_PROVIDER)

    def native_return(self, binding, *, success=True):
        self._require(binding, Phase.IN_PROVIDER)
        if type(success) is not bool:
            raise Refused('model native result must be Boolean')
        return self._advance(Phase.NATIVE_RETURNED if success else Phase.EXPIRED)

    def admit_result(self, binding):
        self._require(binding, Phase.NATIVE_RETURNED)
        return self._advance(Phase.RESULT_ADMITTED)

    def retire_frame(self, binding, frame):
        self._require(binding, Phase.RESULT_ADMITTED)
        if type(frame) is not FrameRetirement or frame != self.frame:
            raise Refused('complete expected model frame retirement required')
        return self._advance(Phase.ACTIVE)

    def before_effect(self, binding):
        # Unknown effects and already-expired ordinary paths remain closed.
        # No return/result callback can revive this one-shot phase instance.
        if type(binding) is not Binding or binding != self.binding or self.phase is Phase.SELECTED:
            raise Refused('terminal selection cannot resume ordinary effects')
        return self._advance(Phase.EXPIRED)

    def select_terminal(self, binding):
        self._require(binding, Phase.ACTIVE)
        return self._advance(Phase.SELECTED)

    @property
    def live_authority(self):
        return False

    @property
    def entry_acknowledged(self):
        return False
