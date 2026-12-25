use language (version is v0.1)
use library std (version is v0.1)
# TK-DRIVER-DEPENDENCY-001. A decision about a single service request
# neither observes a provider nor transfers a capability.
pub ReferenceState is Enum (Absent, Invalid, Unresolved, Resolved)
pub SupplierState is Enum (Unchecked, Disabled, Waiting, Ready, Failed, Retiring, Cycle, Expired)
pub DependencyDecision is Enum (SkipOptional, MissingRequired, InvalidReference, MissingProvider, ObserveProvider, DisabledProvider, Defer, AcquisitionCandidate, ProviderFailed, ProviderRetiring, DependencyCycle, WaitExpired, InconsistentEvidence, InvalidInput)

when-absent is fn (required : Boolean) -> DependencyDecision
  required
    true then MissingRequired
    false then SkipOptional

without-target is fn (supplier : SupplierState, decision : DependencyDecision) -> DependencyDecision
  supplier
    Unchecked then decision
    otherwise InconsistentEvidence

with-target is fn (supplier : SupplierState) -> DependencyDecision
  supplier
    Unchecked then ObserveProvider
    Disabled then DisabledProvider
    Waiting then Defer
    Ready then AcquisitionCandidate
    Failed then ProviderFailed
    Retiring then ProviderRetiring
    Cycle then DependencyCycle
    Expired then WaitExpired

pub dependency-decision is fn ((required : Boolean, reference : ReferenceState, supplier : SupplierState)) -> DependencyDecision
  reference
    Absent then without-target (supplier, when-absent required)
    Invalid then without-target (supplier, InvalidReference)
    Unresolved then without-target (supplier, MissingProvider)
    Resolved then with-target supplier

# Hosted data adapter. Only the finite decision above belongs in the
# binder. Unknown observations must not default to a usable resource.
from-observation is fn ((required : Boolean, reference : ReferenceState, state : String)) -> DependencyDecision
  state
    = "unchecked" then dependency-decision (required, reference, Unchecked)
    = "disabled" then dependency-decision (required, reference, Disabled)
    = "waiting" then dependency-decision (required, reference, Waiting)
    = "ready" then dependency-decision (required, reference, Ready)
    = "failed" then dependency-decision (required, reference, Failed)
    = "retiring" then dependency-decision (required, reference, Retiring)
    = "cycle" then dependency-decision (required, reference, Cycle)
    = "expired" then dependency-decision (required, reference, Expired)
    otherwise InvalidInput

from-reference is fn ((required : Boolean, reference : String, state : String)) -> DependencyDecision
  reference
    = "absent" then from-observation (required, Absent, state)
    = "invalid" then from-observation (required, Invalid, state)
    = "unresolved" then from-observation (required, Unresolved, state)
    = "resolved" then from-observation (required, Resolved, state)
    otherwise InvalidInput

from-kind is fn ((kind : String, reference : String, state : String)) -> DependencyDecision
  kind
    = "required" then from-reference (true, reference, state)
    = "optional" then from-reference (false, reference, state)
    otherwise InvalidInput

finish-fields is fn ((kind : String, reference : String, state : String, rest : List String)) -> DependencyDecision
  empty? rest
    true then from-kind (kind, reference, state)
    false then InvalidInput

read-state is fn ((kind : String, reference : String, fields : List String)) -> DependencyDecision
  fields
    Entry (state, rest) then finish-fields (kind, reference, state, rest)
    Empty then InvalidInput

read-reference is fn (kind : String, fields : List String) -> DependencyDecision
  fields
    Entry (reference, rest) then read-state (kind, reference, rest)
    Empty then InvalidInput

words is std text words

solve is fn (input : String) -> DependencyDecision
  fields is words input
  fields
    Entry (kind, rest) then read-reference (kind, rest)
    Empty then InvalidInput
