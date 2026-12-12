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
word is fn (fields : List String, index : Int) -> String
  first (fields drop index)
    Some value then value
    None then ""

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

from-fields is fn (fields : List String) -> DependencyDecision
  kind is word (fields, 0)
  reference is word (fields, 1)
  state is word (fields, 2)
  kind
    = "required" then from-reference (true, reference, state)
    = "optional" then from-reference (false, reference, state)
    otherwise InvalidInput

words is std text words

solve is fn (input : String) -> DependencyDecision
  fields is words input
  (entry-count fields) = 3
    true then from-fields fields
    false then InvalidInput
