use language (version is v0.1)
use library board (version is v0.1)
use library drivers (version is v0.1)
use library transport (version is v0.1)

# TK-DEC-746. Keep one function and its confirmed queue together.
# The bus and device providers supply observations, never a ready disk.
# TK-DEC-751. The binding pairs the negotiated feature words with
# the domain and buffer labels from the corresponding population.
# TK-DEC-784. Keep the device words before mapping and ring limits
# clip them. Different devices can have identical queue budgets.
pub RootStorage is Union
  StorageAbsent
  ActiveStorage : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int)))

# TK-DEC-750. Include the provider domain and buffer labels in the
# identity checked before scanning and again before publication.
keep-storage is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), features : (Int, Int), labels : List Int,
    field : (Int, Int, Int, Int, Int, Int), words : List (Int, Int)),
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int))
) -> RootStorage
  (entry-count labels) = 4
    false then StorageAbsent
    true then ActiveStorage (source, session, budget, (features, labels, field, words))

# TK-DEC-752. Keep the notification field from the same observation
# that supplied the chosen queue. It is relative to the selected BAR.
notification-field is fn (
  (facts : (Int, Int, Int, Int), field : (Int, Int, Int, Int, Int, Int))
) -> (Int, Int, Int, Int, Int, Int)
  field

confirmed-storage is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), report : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))),
  (features : (Int, Int), labels : List Int, words : List (Int, Int), layout : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int)))
) -> RootStorage
  layout
    None then StorageAbsent
    Some fields then keep-storage ((source, features, labels, notification-field report, words), fields)

accepted-storage is fn (
  (candidate : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))),
    acceptance : (Int, Int, Int, Int, Int), labels : List Int, words : List (Int, Int)),
  layout : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
) -> RootStorage
  candidate
    None then StorageAbsent
    Some fields then confirmed-storage (fields, (feature-words acceptance, labels, words, layout))

sample-words is fn (
  (device : Int, lifetime : Int, status : Int, before : Int, after : Int, values : List (Int, Int))
) -> List (Int, Int)
  values

# Only pci-confirm on this exact acceptance can produce a ready layout.
feature-words is fn ((device : Int, lifetime : Int, low : Int, high : Int, status : Int)) -> (Int, Int)
  (low, high)

pub root-storage is fn (
  (source : Optional (Int, Int, Int, Int, Int, Int, Int),
    candidate : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))),
    offer : (Int, Int, Int, Int, Int, Boolean), acceptance : (Int, Int, Int, Int, Int),
    sample : (Int, Int, Int, Int, Int, List (Int, Int)), resources : (Int, Int, Int)),
  (table : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int),
    available : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int),
    used : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int),
    enabled : ((Int, Int, Int, Int, Int, Int), Int), ready : ((Int, Int, Int, Int, Int, Int), Int))
) -> RootStorage
  controller is board q35-root root-controller source
  selected is board q35-root root-queue (controller, candidate)
  empty : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int) is Empty
  receipts is empty append table append available append used
  populated is transport virtio-config pci-population ((controller, offer, acceptance, sample), (selected, resources, receipts))
  confirmed is transport virtio-config pci-queue-enabled (populated, enabled)
  running is transport virtio-config queue-ready (confirmed, ready)
  labels is transport virtio-config queue-installation populated
  accepted-storage ((candidate, acceptance, labels, sample-words sample), transport virtio-config active-layout running)

# TK-DEC-798. The ordered path obtains both the operation and its
# result from a single feature exchange on the manifest function.
pub StorageNegotiation is Union
  NoNegotiation
  AwaitingFeature : ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
  Negotiated : (((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int, Int))

waiting-feature is fn (
  proposal : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
) -> StorageNegotiation
  proposal
    None then NoNegotiation
    Some operation then AwaitingFeature operation

negotiated-pair is fn (
  site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)),
  (offer : (Int, Int, Int, Int, Int, Boolean), acceptance : (Int, Int, Int, Int, Int))
) -> StorageNegotiation
  Negotiated (site, offer, acceptance)

feature-progress is fn (
  (site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), operation : Optional (Int, Int, Int, Optional Int)),
  result : Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int, Int))
) -> StorageNegotiation
  result
    None then waiting-feature (transport virtio-pci feature-field (site, operation))
    Some pair then negotiated-pair (site, pair)

negotiate-at is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  reports : (Boolean, List (Int, Int, Int, Boolean, Int))
) -> StorageNegotiation
  controller is board q35-root root-controller (Some source)
  exchange is transport virtio-config feature-exchange (controller, reports)
  pending is transport virtio-config feature-operation exchange
  feature-progress (((source, rows), pending), transport virtio-config negotiated-features exchange)

negotiate-reports is fn (
  platform : Boolean,
  (site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), reports : List (Int, Int, Int, Boolean, Int))
) -> StorageNegotiation
  negotiate-at (site, (platform, reports))

pub storage-negotiation is fn (
  platform : Boolean, sample : Optional (((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), List (Int, Int, Int, Boolean, Int))
) -> StorageNegotiation
  sample
    None then NoNegotiation
    Some observed then negotiate-reports (platform, observed)

pub storage-operation is fn (
  state : StorageNegotiation
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int) is None
  state
    AwaitingFeature operation then Some operation
    otherwise absent

# Resolve the queue notification in the original regions. The queue
# observation must still identify this controller and queue zero.
negotiated-queue is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  (current : (Int, Int, Int, Int, Int, Int, Int), count : Int, index : Int, offset : Int, entries : Int, enabled : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) is None
  (current = source) and (index = 0)
    false then absent
    true then queue-at (((source, rows), offset), (count, index, entries, enabled))

queue-at is fn (
  (site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), offset : Int),
  facts : (Int, Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))) is None
  transport virtio-pci running-notice (Some site, offset)
    None then absent
    Some field then Some (site-source site, (facts, field))

site-source is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> (Int, Int, Int, Int, Int, Int, Int)
  source

finish-negotiation is fn (
  (site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), offer : (Int, Int, Int, Int, Int, Boolean), acceptance : (Int, Int, Int, Int, Int)),
  (queue : ((Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int),
    sample : (Int, Int, Int, Int, Int, List (Int, Int)), resources : (Int, Int, Int),
    receipts : ((((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), ((Int, Int, Int, Int, Int, Int), Int), ((Int, Int, Int, Int, Int, Int), Int)))
) -> RootStorage
  candidate is negotiated-queue (site, queue)
  root-storage ((Some (site-source site), candidate, offer, acceptance, sample, resources), receipts)

pub negotiated-storage is fn (
  state : StorageNegotiation,
  observations : (((Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int),
    (Int, Int, Int, Int, Int, List (Int, Int)), (Int, Int, Int),
    ((((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), ((Int, Int, Int, Int, Int, Int), Int), ((Int, Int, Int, Int, Int, Int), Int)))
) -> RootStorage
  state
    Negotiated fields then finish-negotiation (fields, observations)
    otherwise StorageAbsent

# TK-DEC-801. Neither queue geometry nor device words are supplied
# separately on this path. Both come from the same retained site.
pub StorageSurvey is Union
  NoSurvey
  RepeatSurvey
  AwaitingField : ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
  Surveyed : (((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, List (Int, Int)))

survey-sample is fn (
  (device : Int, lifetime : Int, low : Int, high : Int, status : Int),
  (revision : Int, words : List (Int, Int))
) -> (Int, Int, Int, Int, Int, List (Int, Int))
  (device, lifetime, status, revision, revision, words)

retained-survey is fn (
  (site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), offer : (Int, Int, Int, Int, Int, Boolean), acceptance : (Int, Int, Int, Int, Int)),
  (revision : Int, entries : Int, offset : Int, words : List (Int, Int))
) -> StorageSurvey
  queue is (site-source site, 1, 0, offset, entries, 0)
  sample is survey-sample (acceptance, (revision, words))
  Surveyed (site, offer, acceptance, queue, sample)

waiting-survey is fn (
  changed : Boolean, field : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
) -> StorageSurvey
  field
    Some operation then AwaitingField operation
    None then ended-survey changed

ended-survey is fn (changed : Boolean) -> StorageSurvey
  changed
    true then RepeatSurvey
    false then NoSurvey

survey-at is fn (
  (site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), offer : (Int, Int, Int, Int, Int, Boolean), acceptance : (Int, Int, Int, Int, Int)),
  reports : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int)
) -> StorageSurvey
  controller is board q35-root root-controller (Some (site-source site))
  features is transport virtio-config pci-setup (controller, offer)
  accepted is transport virtio-config pci-confirm (features, acceptance)
  rows is transport virtio-pci survey-words (site, reports)
  survey is transport virtio-config queue-survey (accepted, rows)
  operation is transport virtio-config survey-operation survey
  field is transport virtio-pci survey-field (site, operation)
  transport virtio-config survey-result survey
    None then waiting-survey (transport virtio-config survey-changed? survey, field)
    Some result then retained-survey ((site, offer, acceptance), result)

pub storage-survey is fn (
  state : StorageNegotiation,
  reports : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int)
) -> StorageSurvey
  state
    Negotiated fields then survey-at (fields, reports)
    otherwise NoSurvey

pub storage-field is fn (
  state : StorageSurvey
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int) is None
  state
    AwaitingField operation then Some operation
    otherwise absent

pub storage-changed? is fn (state : StorageSurvey) -> Boolean
  state
    RepeatSurvey then true
    otherwise false

# TK-DEC-802. Before either readback, expose only the next required
# part or the completed installation. No ready session follows here.
survey-parts is fn (
  (site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), offer : (Int, Int, Int, Int, Int, Boolean),
    acceptance : (Int, Int, Int, Int, Int), queue : ((Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), sample : (Int, Int, Int, Int, Int, List (Int, Int))),
  (resources : (Int, Int, Int), receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int))
) -> (Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), List Int)
  controller is board q35-root root-controller (Some (site-source site))
  selected is board q35-root root-queue (controller, negotiated-queue (site, queue))
  population is transport virtio-config pci-population ((controller, offer, acceptance, sample), (selected, resources, receipts))
  (transport virtio-config queue-needed population, transport virtio-config queue-installation population)

pub survey-buffers is fn (
  state : StorageSurvey, progress : ((Int, Int, Int), List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int))
) -> (Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  empty : List Int is Empty
  state
    Surveyed data then survey-parts (data, progress)
    otherwise (absent, empty)

activate-survey is fn (
  (site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), offer : (Int, Int, Int, Int, Int, Boolean),
    acceptance : (Int, Int, Int, Int, Int), queue : ((Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), sample : (Int, Int, Int, Int, Int, List (Int, Int))),
  (resources : (Int, Int, Int), receipts : ((((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), ((Int, Int, Int, Int, Int, Int), Int), ((Int, Int, Int, Int, Int, Int), Int)))
) -> RootStorage
  finish-negotiation ((site, offer, acceptance), (queue, sample, resources, receipts))

pub surveyed-storage is fn (
  state : StorageSurvey,
  publication : ((Int, Int, Int), ((((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), ((Int, Int, Int, Int, Int, Int), Int), ((Int, Int, Int, Int, Int, Int), Int)))
) -> RootStorage
  state
    Surveyed data then activate-survey (data, publication)
    otherwise StorageAbsent

# TK-DEC-805. Bind every activation operation to the surveyed generation,
# provider limits and the same three buffers used for later requests.
ActivationAttempt is Union
  Retained : (StorageSurvey, (Int, Int, Int), List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int))

pub StorageActivation is Union
  NoActivation
  AwaitingActivation : (ActivationAttempt, (Int, Int, Int, (Int, Int, Int, Int)), ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int))
  ActivatedStorage : RootStorage

queue-labels is fn (labels : List Int) -> (Int, Int, Int, Int)
  labels fold (0, 0, 0, 0) { (first, second, third, fourth), label } (second, third, fourth, label)

activation-generation is fn (
  (device : Int, lifetime : Int, status : Int, before : Int, after : Int, values : List (Int, Int))
) -> Int
  before

activation-binding is fn (
  (mapping : Int, space : Int, domain : Int), (revision : Int, labels : List Int)
) -> (Int, Int, Int, (Int, Int, Int, Int))
  (revision, mapping, space, queue-labels labels)

pending-activation is fn (
  (attempt : ActivationAttempt, binding : (Int, Int, Int, (Int, Int, Int, Int))),
  operation : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)
) -> StorageActivation
  operation
    None then NoActivation
    Some field then AwaitingActivation (attempt, binding, field)

activation-result is fn (
  (attempt : ActivationAttempt, binding : (Int, Int, Int, (Int, Int, Int, Int)), operation : Optional ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)),
  storage : RootStorage
) -> StorageActivation
  storage
    StorageAbsent then pending-activation ((attempt, binding), operation)
    ActiveStorage fields then ActivatedStorage storage

activate-at is fn (
  (site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), offer : (Int, Int, Int, Int, Int, Boolean),
    acceptance : (Int, Int, Int, Int, Int), queue : ((Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), sample : (Int, Int, Int, Int, Int, List (Int, Int))),
  (resources : (Int, Int, Int), receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int),
    reports : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int))
) -> StorageActivation
  state is Surveyed (site, offer, acceptance, queue, sample)
  attempt is Retained (state, resources, receipts, reports)
  controller is board q35-root root-controller (Some (site-source site))
  candidate is negotiated-queue (site, queue)
  selected is board q35-root root-queue (controller, candidate)
  population is transport virtio-config pci-population ((controller, offer, acceptance, sample), (selected, resources, receipts))
  labels is transport virtio-config queue-installation population
  binding is activation-binding (resources, (activation-generation sample, labels))
  words is transport virtio-pci activation-words (site, reports)
  progress is transport virtio-config queue-activation (population, words)
  operation is transport virtio-pci activation-field (site, transport virtio-config activation-operation progress)
  layout is transport virtio-config active-layout (transport virtio-config activation-confirmation progress)
  storage is accepted-storage ((candidate, acceptance, labels, sample-words sample), layout)
  activation-result ((attempt, binding, operation), storage)

activation-state is fn (
  state : StorageSurvey,
  (resources : (Int, Int, Int), receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), reports : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int))
) -> StorageActivation
  state
    Surveyed data then activate-at (data, (resources, receipts, reports))
    otherwise NoActivation

pub storage-activation is fn (
  state : StorageSurvey, (resources : (Int, Int, Int), receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int))
) -> StorageActivation
  empty : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int) is Empty
  activation-state (state, (resources, receipts, empty))

append-activation is fn (
  (state : StorageSurvey, resources : (Int, Int, Int), receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), reports : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int)),
  report : ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int)
) -> StorageActivation
  activation-state (state, (resources, receipts, reports append report))

continue-activation is fn (
  attempt : ActivationAttempt, report : ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int)
) -> StorageActivation
  attempt
    Retained data then append-activation (data, report)

match-activation is fn (
  (attempt : ActivationAttempt, expected : (Int, Int, Int, (Int, Int, Int, Int)), field : ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)),
  (binding : (Int, Int, Int, (Int, Int, Int, Int)), report : ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int))
) -> StorageActivation
  binding = expected
    false then NoActivation
    true then continue-activation (attempt, report)

pub activation-received is fn (
  state : StorageActivation, observation : ((Int, Int, Int, (Int, Int, Int, Int)), ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int))
) -> StorageActivation
  state
    AwaitingActivation current then match-activation (current, observation)
    otherwise NoActivation

activation-request is fn (
  (attempt : ActivationAttempt, binding : (Int, Int, Int, (Int, Int, Int, Int)), field : ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int))
) -> Optional ((Int, Int, Int, (Int, Int, Int, Int)), ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int))
  Some (binding, field)

pub activation-field is fn (
  state : StorageActivation
) -> Optional ((Int, Int, Int, (Int, Int, Int, Int)), ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int))
  absent : Optional ((Int, Int, Int, (Int, Int, Int, Int)), ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Optional Int)) is None
  state
    AwaitingActivation current then activation-request current
    otherwise absent

pub activated-storage is fn (state : StorageActivation) -> RootStorage
  state
    ActivatedStorage storage then storage
    otherwise StorageAbsent

# TK-DEC-809. Keep the confirmed prefix separate from a prepared
# buffer until its entire logical reference has been published.
PublicationAttempt is Union
  QueueParts : (StorageSurvey, (Int, Int, Int), List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int))

pub StoragePublication is Union
  NoPublication
  BufferDue : (PublicationAttempt, ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
  ReferenceDue : (PublicationAttempt, (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
  ReferencesPublished : PublicationAttempt
  PublicationStopped : (List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int))

# TK-DEC-810. A missing confirmation cannot tell us whether the
# device has seen the pending reference. Keep that part separately.
published-parts is fn (
  (survey : StorageSurvey, resources : (Int, Int, Int), receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int))
) -> List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int)
  receipts

confirmed-parts is fn (attempt : PublicationAttempt) -> List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int)
  attempt
    QueueParts data then published-parts data

stop-prefix is fn (attempt : PublicationAttempt) -> StoragePublication
  absent : Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int) is None
  PublicationStopped (confirmed-parts attempt, absent)

stop-preparation is fn (
  (attempt : PublicationAttempt, requirement : ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> StoragePublication
  stop-prefix attempt

stop-reference is fn (
  (attempt : PublicationAttempt, part : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), operation : ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
) -> StoragePublication
  PublicationStopped (confirmed-parts attempt, Some part)

pub stop-publication is fn (state : StoragePublication) -> StoragePublication
  state
    BufferDue data then stop-preparation data
    ReferenceDue data then stop-reference data
    ReferencesPublished attempt then stop-prefix attempt
    otherwise state

pub publication-hold is fn (state : StoragePublication) -> Optional (List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int))
  absent : Optional (List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int)) is None
  state
    PublicationStopped data then Some data
    otherwise absent

end-publication is fn (attempt : PublicationAttempt, labels : List Int) -> StoragePublication
  (entry-count labels) = 4
    false then NoPublication
    true then ReferencesPublished attempt

publication-state is fn (
  attempt : PublicationAttempt, (next : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), labels : List Int)
) -> StoragePublication
  next
    None then end-publication (attempt, labels)
    Some requirement then BufferDue (attempt, requirement)

next-publication is fn (
  (survey : StorageSurvey, resources : (Int, Int, Int), receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int))
) -> StoragePublication
  attempt is QueueParts (survey, resources, receipts)
  publication-state (attempt, survey-buffers (survey, (resources, receipts)))

pub storage-publication is fn (
  survey : StorageSurvey, resources : (Int, Int, Int)
) -> StoragePublication
  empty : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int) is Empty
  next-publication (survey, resources, empty)

due-part is fn (
  (attempt : PublicationAttempt, requirement : ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  Some requirement

pub publication-buffer is fn (state : StoragePublication) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  state
    BufferDue data then due-part data
    otherwise absent

propose-reference is fn (
  (attempt : PublicationAttempt, part : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int)),
  proposal : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int))
) -> StoragePublication
  proposal
    None then stop-prefix attempt
    Some operation then ReferenceDue (attempt, part, operation)

prepare-at is fn (
  (site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), offer : (Int, Int, Int, Int, Int, Boolean),
    acceptance : (Int, Int, Int, Int, Int), queue : ((Int, Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), sample : (Int, Int, Int, Int, Int, List (Int, Int))),
  (resources : (Int, Int, Int), receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), observation : ((((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), Boolean, Boolean))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  controller is board q35-root root-controller (Some (site-source site))
  selected is board q35-root root-queue (controller, negotiated-queue (site, queue))
  population is transport virtio-config pci-population ((controller, offer, acceptance, sample), (selected, resources, receipts))
  prepared is transport virtio-config prepared-reference (population, observation)
  transport virtio-pci reference-field (site, prepared)

prepare-survey is fn (
  (survey : StorageSurvey, resources : (Int, Int, Int), receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int)),
  observation : ((((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), Boolean, Boolean)
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  survey
    Surveyed data then prepare-at (data, (resources, receipts, observation))
    otherwise absent

prepare-reference is fn (
  (attempt : PublicationAttempt, requirement : ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  (part : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), cleared : Boolean, device-owned : Boolean)
) -> StoragePublication
  attempt
    QueueParts data then propose-reference ((attempt, part), prepare-survey (data, (part, cleared, device-owned)))

pub publication-prepared is fn (
  state : StoragePublication, observation : ((((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), Boolean, Boolean)
) -> StoragePublication
  state
    BufferDue current then prepare-reference (current, observation)
    otherwise stop-publication state

due-reference is fn (
  (attempt : PublicationAttempt, part : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), operation : ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  Some operation

pub publication-reference is fn (state : StoragePublication) -> Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  state
    ReferenceDue current then due-reference current
    otherwise absent

append-publication is fn (
  (survey : StorageSurvey, resources : (Int, Int, Int), receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int)),
  part : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int)
) -> StoragePublication
  next-publication (survey, resources, receipts append part)

accept-reference is fn (attempt : PublicationAttempt, part : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int)) -> StoragePublication
  attempt
    QueueParts data then append-publication (data, part)

confirm-reference is fn (
  (attempt : PublicationAttempt, part : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), operation : ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int))),
  result : (Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int)), Boolean)
) -> StoragePublication
  transport virtio-pci reference-published? (Some operation, result)
    false then stop-reference (attempt, part, operation)
    true then accept-reference (attempt, part)

pub publication-received is fn (
  state : StoragePublication, result : (Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), (Int, Int, Int, Int, Int, Int)), Boolean)
) -> StoragePublication
  state
    ReferenceDue current then confirm-reference (current, result)
    otherwise stop-publication state

activate-parts is fn (
  (survey : StorageSurvey, resources : (Int, Int, Int), receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int))
) -> StorageActivation
  storage-activation (survey, (resources, receipts))

activate-publication is fn (attempt : PublicationAttempt) -> StorageActivation
  attempt
    QueueParts data then activate-parts data

pub published-activation is fn (state : StoragePublication) -> StorageActivation
  state
    ReferencesPublished attempt then activate-publication attempt
    otherwise NoActivation

port-layout is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), binding : ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int)))
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  Some (session, budget)

pub storage-layout is fn (
  storage : RootStorage
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int)) is None
  storage
    StorageAbsent then absent
    ActiveStorage fields then port-layout fields

# TK-DEC-747. The ticket owner must retain the successor even when
# the subsequent inquiry or partition scan fails.
pub StorageAssignment is Union
  NoAssignment : (Int, Int, Int, Int)
  AssignedStorage : ((Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))), (Int, Int, Int, Int, Int), Int, Optional Int)

storage-request is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), binding : ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
  need : ((Int, Int, Int, Int), Int, Int)
) -> Optional (Int, Int, Int, Int, Int)
  board q35-root root-request ((source, session), need)

reserve-request is fn (
  (supply : (Int, Int, Int, Int), space : Int, slots : Optional Int),
  (fields : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))), request : (Int, Int, Int, Int, Int))
) -> StorageAssignment
  assigned is drivers block-tickets reserve-on-device (supply, Some request)
  assigned receipt
    None then NoAssignment (assigned remaining)
    Some receipt then checked-assignment ((assigned remaining, fields, request, space, slots), receipt)

checked-assignment is fn (
  (remaining : (Int, Int, Int, Int), fields : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
    request : (Int, Int, Int, Int, Int), space : Int, slots : Optional Int), receipt : (Int, Int, Int, Int, Int)
) -> StorageAssignment
  request = receipt
    false then NoAssignment remaining
    true then AssignedStorage (remaining, fields, receipt, space, slots)

assign-storage is fn (
  fields : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
  (supply : (Int, Int, Int, Int), count : Int, space : Int, slots : Optional Int)
) -> StorageAssignment
  need is (supply, count, space)
  storage-request (fields, need)
    None then NoAssignment supply
    Some request then reserve-request ((supply, space, slots), (fields, request))

pub reserve-storage is fn (
  storage : RootStorage, (supply : (Int, Int, Int, Int), count : Int, space : Int)
) -> StorageAssignment
  manual : Optional Int is None
  storage
    StorageAbsent then NoAssignment supply
    ActiveStorage fields then assign-storage (fields, (supply, count, space, manual))

# TK-DEC-755. Reserve for the largest admitted table before any
# identity or disk read. The filesystem owns its separate estimate.
startup-table-cost is fn (
  (device : Int, lifetime : Int, sectors : Int, unit : Int, maximum : Int), (slots : Int, reads : Int)
) -> Optional Int
  absent : Optional Int is None
  reads < 4
    true then absent
    false then drivers gpt discovery-tickets (unit, slots)

reserve-sized is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), binding : ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
  (supply : (Int, Int, Int, Int), slots : Int, reads : Int, space : Int)
) -> StorageAssignment
  fields is (source, session, budget, binding)
  startup-table-cost (session, (slots, reads))
    None then NoAssignment supply
    Some count then assign-storage (fields, (supply, 1 + count + reads, space, Some slots))

pub reserve-startup is fn (
  storage : RootStorage, (supply : (Int, Int, Int, Int), slots : Int, reads : Int, space : Int)
) -> StorageAssignment
  storage
    StorageAbsent then NoAssignment supply
    ActiveStorage fields then reserve-sized (fields, (supply, slots, reads, space))

reserved-limit is fn (
  (remaining : (Int, Int, Int, Int), fields : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
    receipt : (Int, Int, Int, Int, Int), space : Int, slots : Optional Int)
) -> Optional Int
  slots

pub storage-limit is fn (assignment : StorageAssignment) -> Optional Int
  absent : Optional Int is None
  assignment
    NoAssignment supply then absent
    AssignedStorage data then reserved-limit data

remaining-supply is fn (
  (remaining : (Int, Int, Int, Int), fields : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
    receipt : (Int, Int, Int, Int, Int), space : Int, slots : Optional Int)
) -> (Int, Int, Int, Int)
  remaining

pub storage-remaining is fn (assignment : StorageAssignment) -> (Int, Int, Int, Int)
  assignment
    NoAssignment supply then supply
    AssignedStorage data then remaining-supply data

reserved-layout is fn (
  (remaining : (Int, Int, Int, Int), fields : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
    receipt : (Int, Int, Int, Int, Int), space : Int, slots : Optional Int)
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  port-layout fields

pub assigned-layout is fn (
  assignment : StorageAssignment
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int)) is None
  assignment
    NoAssignment supply then absent
    AssignedStorage data then reserved-layout data

select-inquiry is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), binding : ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
  (receipt : (Int, Int, Int, Int, Int), space : Int)
) -> Optional ((Int, Int, Int, Int, Int), Int)
  controller is board q35-root root-controller (Some source)
  # checked-assignment required exact agreement before retaining the receipt.
  grant is (receipt, Some receipt, space)
  probe is board q35-root pci-root-probe ((Some source, controller, Some session), grant)
  board q35-root root-inquiry probe

assigned-inquiry is fn (
  (remaining : (Int, Int, Int, Int), fields : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
    receipt : (Int, Int, Int, Int, Int), space : Int, slots : Optional Int)
) -> Optional ((Int, Int, Int, Int, Int), Int)
  select-inquiry (fields, (receipt, space))

pub storage-inquiry is fn (assignment : StorageAssignment) -> Optional ((Int, Int, Int, Int, Int), Int)
  absent : Optional ((Int, Int, Int, Int, Int), Int) is None
  assignment
    NoAssignment supply then absent
    AssignedStorage data then assigned-inquiry data

# TK-DEC-748. Check the original session and its queue budget.
# The board also verifies the ticket, capacity and exact serial.
identified-storage is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), binding : ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
  (receipt : (Int, Int, Int, Int, Int), space : Int, observed : (Int, Int, Int, Int, Int),
    actual : (Int, Int, Int, Int, Int), identity : (Int, Int, Int, List Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int)) is None
  (session = observed) and (budget = actual)
    false then absent
    true then Some (source, session, receipt, space, identity)

confirmed-inquiry is fn (
  (remaining : (Int, Int, Int, Int), fields : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
    receipt : (Int, Int, Int, Int, Int), space : Int, slots : Optional Int),
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), identity : (Int, Int, Int, List Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int))
  identified-storage (fields, (receipt, space, session, budget, identity))

scan-assignment is fn (
  assignment : StorageAssignment, observation : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, List Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int)) is None
  assignment
    NoAssignment supply then absent
    AssignedStorage data then confirmed-inquiry (data, observation)

storage-observation is fn (
  assignment : StorageAssignment, observation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, List Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int)) is None
  observation
    None then absent
    Some fields then scan-assignment (assignment, fields)

# TK-DEC-753. Keep the reservation with the checked identity evidence.
# The scanner supplies its result, never a separate plan or session.
pub StorageScan is Union
  NoScan
  Scanning : (StorageAssignment, Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int)), ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int))

pub begin-scan is fn (
  (assignment : StorageAssignment, storage : RootStorage),
  observation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, List Int))
) -> StorageScan
  evidence is storage-observation (assignment, observation)
  plan is board q35-root storage-plan evidence
  board q35-root live-discovery (plan, storage-current (assignment, storage))
    None then NoScan
    Some start then Scanning (assignment, evidence, start)

scan-start is fn (
  (assignment : StorageAssignment,
    evidence : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int)),
    start : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  Some start

pub scan-request is fn (scan : StorageScan) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
  scan
    NoScan then absent
    Scanning fields then scan-start fields

# TK-DEC-756. Supply the limit and request to selected-discovery
# together. A manual assignment has no funded entry limit.
funded-table is fn (
  (assignment : StorageAssignment,
    evidence : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int)),
    start : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int))
) -> (Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
  storage-limit assignment
    None then (absent, 0)
    Some slots then (Some start, slots)

pub scan-table is fn (scan : StorageScan) -> (Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
  scan
    NoScan then (absent, 0)
    Scanning fields then funded-table fields

# TK-DEC-762. Keep the original table selection only while the same
# confirmed device, queue, features and buffer binding remain current.
live-table is fn (
  (assignment : StorageAssignment,
    evidence : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int)),
    start : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)),
  storage : RootStorage
) -> (Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), Int)
  storage-current (assignment, storage)
    None then scan-table NoScan
    Some session then funded-table (assignment, evidence, start)

pub current-table is fn (scan : StorageScan, storage : RootStorage) -> (Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), Int)
  scan
    NoScan then scan-table NoScan
    Scanning fields then live-table (fields, storage)

pub storage-discovery is fn (
  (assignment : StorageAssignment, storage : RootStorage),
  observation : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, List Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  scan-request (begin-scan ((assignment, storage), observation))

table-source is fn (
  (assignment : StorageAssignment,
    evidence : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int)),
    start : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)),
  storage : RootStorage
) -> (Optional (Int, Int, Int, Int, Int, Int), Int)
  plan is board q35-root storage-plan evidence
  board q35-root root-table-source (plan, storage-current (assignment, storage))

pub scan-source is fn (scan : StorageScan, storage : RootStorage) -> (Optional (Int, Int, Int, Int, Int, Int), Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  scan
    NoScan then (absent, 1)
    Scanning fields then table-source (fields, storage)

# Check the number of tickets spent against the original disk unit.
fits-estimate? is fn (
  (device : Int, lifetime : Int, base : Int, size : Int, unit : Int, maximum : Int),
  (slots : Int, spent : Int)
) -> Boolean
  drivers gpt discovery-tickets (unit, slots)
    None then false
    Some allowed then spent <= allowed

within-table? is fn (
  (disk : (Int, Int, Int, Int, Int, Int), slot : Int, first : Int, stop : Int, space : Int),
  (slots : Int, next : Int)
) -> Boolean
  fits-estimate? (disk, (slots, next - first))

check-spending is fn (
  (start : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), slots : Int),
  (volume : (Int, Int, Int, Int, Int, Int), next : Int, end : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  within-table? (start, (slots, next))
    false then absent
    true then Some (volume, next, end, space)

funded-volume is fn (
  budget : (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), Int),
  selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  selection
    None then selection
    Some fields then check-spending (budget, fields)

select-volume is fn (
  (assignment : StorageAssignment,
    evidence : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int)),
    start : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)),
  (storage : RootStorage, result : Optional (((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)), (Int, Int, Int, Int)))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  plan is board q35-root storage-plan evidence
  selected is board q35-root root-selection ((plan, storage-current (assignment, storage)), result)
  storage-limit assignment
    None then selected
    Some slots then funded-volume ((start, slots), selected)

pub scan-partition is fn (
  (scan : StorageScan, storage : RootStorage),
  result : Optional (((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)), (Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  scan
    NoScan then absent
    Scanning fields then select-volume (fields, (storage, result))

# TK-DEC-749. A current queue with different bounds cannot complete
# an earlier scan, even if its geometry and disk identity still match.
same-storage is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), binding : ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
  current : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int)))
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  current = (source, session, budget, binding)
    false then absent
    true then Some session

check-storage is fn (
  (remaining : (Int, Int, Int, Int), fields : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
    receipt : (Int, Int, Int, Int, Int), space : Int, slots : Optional Int), storage : RootStorage
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  storage
    StorageAbsent then absent
    ActiveStorage current then same-storage (fields, current)

pub storage-current is fn (assignment : StorageAssignment, storage : RootStorage) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  assignment
    NoAssignment supply then absent
    AssignedStorage data then check-storage (data, storage)

# TK-DEC-773. The population records the domain, table, available
# and used labels in that order. Keep the queue bounds with them.
installed-labels is fn (
  (features : (Int, Int), labels : List Int, field : (Int, Int, Int, Int, Int, Int), words : List (Int, Int))
) -> (Int, Int, Int, Int)
  queue-labels labels

installed-storage is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int),
    binding : ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int)))
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  Some (session, budget, installed-labels binding)

current-installation is fn (storage : RootStorage) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  storage
    StorageAbsent then absent
    ActiveStorage fields then installed-storage fields

pub storage-installation is fn (
  assignment : StorageAssignment, storage : RootStorage
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  storage-current (assignment, storage)
    None then absent
    Some session then current-installation storage

# TK-DEC-814. Carry the original assignment into root preparation.
# The scanner supplies the partition and the first unspent ticket once.
pub StorageVolume is Union
  NoVolume
  SelectedVolume : (StorageAssignment, ((Int, Int, Int, Int, Int, Int), Int, Int, Int))

retain-volume is fn (
  (assignment : StorageAssignment,
    evidence : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int)),
    start : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)),
  (storage : RootStorage, result : Optional (((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)), (Int, Int, Int, Int)))
) -> StorageVolume
  select-volume ((assignment, evidence, start), (storage, result))
    None then NoVolume
    Some selected then SelectedVolume (assignment, selected)

pub scan-volume is fn (
  (scan : StorageScan, storage : RootStorage),
  result : Optional (((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)), (Int, Int, Int, Int))
) -> StorageVolume
  scan
    NoScan then NoVolume
    Scanning fields then retain-volume (fields, (storage, result))

live-volume is fn (
  (assignment : StorageAssignment, selected : ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  storage : RootStorage
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  storage-current (assignment, storage)
    None then absent
    Some session then Some selected

pub current-volume is fn (volume : StorageVolume, storage : RootStorage) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  volume
    NoVolume then absent
    SelectedVolume fields then live-volume (fields, storage)

# TK-DEC-817. Only the driver advances the shared supply. Preserve
# the installation and partition while replacing the volume interval.
pub VolumeReservation is Union
  NoRenewal : (Int, Int, Int, Int)
  RenewedVolume : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int), Int, Int, Int), StorageVolume)

renewal-result is fn (
  (supply : (Int, Int, Int, Int), granted : (Int, Int, Int, Int, Int),
    previous : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), volume : StorageVolume)
) -> Record (remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
  (remaining is supply, receipt is Some granted)

pub volume-reservation is fn (
  state : VolumeReservation
) -> Record (remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
  missing : Optional (Int, Int, Int, Int, Int) is None
  state
    NoRenewal supply then (remaining is supply, receipt is missing)
    RenewedVolume fields then renewal-result fields

replacement-volume is fn (
  (supply : (Int, Int, Int, Int), granted : (Int, Int, Int, Int, Int),
    previous : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), volume : StorageVolume)
) -> StorageVolume
  volume

pub reserved-volume is fn (state : VolumeReservation) -> StorageVolume
  state
    NoRenewal supply then NoVolume
    RenewedVolume fields then replacement-volume fields

# TK-DEC-821. Both selections belong to the same installation.
# Losing it after reservation does not give the tickets back.
prior-selection is fn (
  (supply : (Int, Int, Int, Int), granted : (Int, Int, Int, Int, Int),
    previous : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), volume : StorageVolume),
  current : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  current
    None then current
    Some selected then Some previous

previous-selection is fn (
  state : VolumeReservation, current : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  missing : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  state
    NoRenewal supply then missing
    RenewedVolume fields then prior-selection (fields, current)

pub volume-renewal-report is fn (
  state : VolumeReservation, storage : RootStorage
) -> Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), replacement : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
  current is current-volume (reserved-volume state, storage)
  allocation is volume-reservation state
  (previous is previous-selection (state, current), replacement is current, remaining is allocation remaining, receipt is allocation receipt)

volume-prefix? is fn (
  (device : Int, generation : Int, initial : Int, limit : Int),
  (source : Int, lifetime : Int, first : Int, end : Int, stop : Int)
) -> Boolean
  same is (device, generation, limit) = (source, lifetime, stop)
  same and ((initial <= first) and (first < end))

after-volume? is fn (
  previous : Int, (device : Int, generation : Int, next : Int, limit : Int)
) -> Boolean
  next >= previous

renewed-volume is fn (
  (assignment : StorageAssignment, region : (Int, Int, Int, Int, Int, Int), space : Int),
  (device : Int, generation : Int, first : Int, end : Int, stop : Int)
) -> StorageVolume
  SelectedVolume (assignment, (region, first, end, space))

reserve-prefix is fn (
  (assignment : StorageAssignment, region : (Int, Int, Int, Int, Int, Int), start : Int, previous : Int, space : Int),
  (supply : (Int, Int, Int, Int), request : (Int, Int, Int, Int, Int))
) -> VolumeReservation
  result is drivers block-tickets reserve-on-device (supply, Some request)
  result receipt
    None then NoRenewal (result remaining)
    Some receipt then RenewedVolume (result remaining, receipt, (region, start, previous, space), renewed-volume ((assignment, region, space), receipt))

renewable-volume is fn (
  (region : (Int, Int, Int, Int, Int, Int), start : Int, previous : Int, space : Int),
  (assignment : StorageAssignment, supply : (Int, Int, Int, Int), request : (Int, Int, Int, Int, Int))
) -> VolumeReservation
  valid is volume-prefix? (storage-remaining assignment, request)
  valid and (after-volume? (previous, supply))
    false then NoRenewal supply
    true then reserve-prefix ((assignment, region, start, previous, space), (supply, request))

reserve-current is fn (
  (assignment : StorageAssignment, selected : ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  (storage : RootStorage, supply : (Int, Int, Int, Int), request : (Int, Int, Int, Int, Int))
) -> VolumeReservation
  storage-current (assignment, storage)
    None then NoRenewal supply
    Some session then renewable-volume (selected, (assignment, supply, request))

reserve-selected is fn (
  (volume : StorageVolume, storage : RootStorage, supply : (Int, Int, Int, Int)), request : (Int, Int, Int, Int, Int)
) -> VolumeReservation
  volume
    NoVolume then NoRenewal supply
    SelectedVolume fields then reserve-current (fields, (storage, supply, request))

pub reserve-volume is fn (
  (volume : StorageVolume, storage : RootStorage),
  (supply : (Int, Int, Int, Int), proposal : Optional (Int, Int, Int, Int, Int))
) -> VolumeReservation
  proposal
    None then NoRenewal supply
    Some request then reserve-selected ((volume, storage, supply), request)

# TK-DEC-827. An order captures a planning observation. Only the
# current serialized supply can authorize a split or survive refusal.
reserve-planned-volume is fn (
  (volume : StorageVolume, storage : RootStorage, supply : (Int, Int, Int, Int)),
  (observed : (Int, Int, Int, Int), proposal : Optional (Int, Int, Int, Int, Int))
) -> VolumeReservation
  supply = observed
    false then NoRenewal supply
    true then reserve-volume ((volume, storage), (supply, proposal))

# TK-DEC-832. The serialized owner starts once, then keeps only the
# successor. Confirmation of an older reservation cannot set its cursor.
OrderResult is Union
  DevicePrefix : Record (remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
  VolumePrefix : VolumeReservation

pub StorageOrders is Union
  OrderedStorage : (StorageAssignment, OrderResult)

pub storage-orders is fn (assignment : StorageAssignment) -> StorageOrders
  missing : Optional (Int, Int, Int, Int, Int) is None
  OrderedStorage (assignment, DevicePrefix (remaining is storage-remaining assignment, receipt is missing))

latest-order is fn ((assignment : StorageAssignment, result : OrderResult)) -> OrderResult
  result

order-allocation is fn (
  result : OrderResult
) -> Record (remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
  result
    DevicePrefix allocation then allocation
    VolumePrefix reservation then volume-reservation reservation

pub order-result is fn (
  state : StorageOrders
) -> Record (remaining : (Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
  state
    OrderedStorage fields then order-allocation (latest-order fields)

order-volume-result is fn (result : OrderResult) -> VolumeReservation
  result
    DevicePrefix allocation then NoRenewal (allocation remaining)
    VolumePrefix reservation then reservation

pub order-reservation is fn (state : StorageOrders) -> VolumeReservation
  state
    OrderedStorage fields then order-volume-result (latest-order fields)

submit-device is fn (
  (assignment : StorageAssignment, result : OrderResult),
  (storage : RootStorage, request : Optional (Int, Int, Int, Int, Int))
) -> StorageOrders
  allocation is order-allocation result
  supply is allocation remaining
  storage-current (assignment, storage)
    None then OrderedStorage (assignment, VolumePrefix (NoRenewal supply))
    Some session then OrderedStorage (assignment, DevicePrefix (drivers block-tickets reserve-on-device (supply, request)))

pub order-device is fn (
  (state : StorageOrders, storage : RootStorage), request : Optional (Int, Int, Int, Int, Int)
) -> StorageOrders
  state
    OrderedStorage fields then submit-device (fields, (storage, request))

# A matching live queue can have two different startup reservations.
matches-assignment? is fn (
  original : ((Int, Int, Int, Int), ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))), (Int, Int, Int, Int, Int), Int, Optional Int),
  candidate : StorageAssignment
) -> Boolean
  candidate
    NoAssignment supply then false
    AssignedStorage fields then original = fields

# TK-DEC-833. Two renewals can share the assignment but hold
# different volumes. Check the planned origin before reserving.
same-selection? is fn (
  selection : ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
  previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> Boolean
  previous
    None then false
    Some expected then selection = expected

volume-assignment? is fn (
  (candidate : StorageAssignment, selection : ((Int, Int, Int, Int, Int, Int), Int, Int, Int)),
  (assignment : StorageAssignment, previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Boolean
  assignment
    NoAssignment supply then false
    AssignedStorage fields then (same-selection? (selection, previous)) and (matches-assignment? (fields, candidate))

assigned-volume? is fn (
  volume : StorageVolume,
  (assignment : StorageAssignment, previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Boolean
  volume
    NoVolume then false
    SelectedVolume fields then volume-assignment? (fields, (assignment, previous))

submit-volume is fn (
  (assignment : StorageAssignment, result : OrderResult),
  (volume : StorageVolume, storage : RootStorage,
    order : Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
      request : ((Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int))))
) -> StorageOrders
  allocation is order-allocation result
  supply is allocation remaining
  assigned-volume? (volume, (assignment, order previous))
    false then OrderedStorage (assignment, VolumePrefix (NoRenewal supply))
    true then OrderedStorage (assignment, VolumePrefix (reserve-planned-volume ((volume, storage, supply), order request)))

pub order-volume is fn (
  (state : StorageOrders, volume : StorageVolume, storage : RootStorage),
  order : Record (previous : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
    request : ((Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int)))
) -> StorageOrders
  state
    OrderedStorage fields then submit-volume (fields, (volume, storage, order))

within-grant? is fn (
  (first : Int, stop : Int, space : Int), (ticket : Int, offset : Int, count : Int, capacity : Int)
) -> Boolean
  ((ticket >= first) and (ticket < stop)) and (capacity = space)

volume-request? is fn (
  (region : (Int, Int, Int, Int, Int, Int), first : Int, stop : Int, space : Int),
  (source : (Int, Int, Int, Int, Int, Int), request : (Int, Int, Int, Int))
) -> Boolean
  (source = region) and (within-grant? ((first, stop, space), request))

admitted-request? is fn (
  selection : ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
  request : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> Boolean
  request
    None then false
    Some fields then volume-request? (selection, fields)

volume-read? is fn (
  selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int),
  request : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> Boolean
  selection
    None then false
    Some fields then admitted-request? (fields, request)

no-access is fn () -> (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  missing : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  (absent, missing)

pub volume-access is fn (
  (volume : StorageVolume, storage : RootStorage),
  request : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
  volume-read? (current-volume (volume, storage), request)
    false then no-access ()
    true then checked-access (storage, request)

checked-access is fn (
  storage : RootStorage, request : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
) -> (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
  drivers block-read block-pending? (drivers block-read selected-read request)
    false then no-access ()
    true then (current-installation storage, request)

# TK-DEC-761/813. The current scan supplies the original limit and
# disk grant. Only the GPT cursor can name the next ticket and range.
pub discovery-access is fn (
  attempt : (Discovery : Type), (scan : StorageScan, storage : RootStorage)
) -> (Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)))
  grant is current-table (scan, storage)
  request is drivers gpt selected-discovery-request (attempt, grant)
  checked-access (storage, request)

# TK-DEC-777. Select the relative two-byte PCI field only for
# queue zero of the same installed session. Keep the token private.
notice-owner is fn (
  (device : Int, lifetime : Int, sectors : Int, unit : Int, maximum : Int),
  (revision : Int, entries : Int, segment : Int, slots : Int, space : Int)
) -> (Int, Int, Int)
  (device, lifetime, revision)

current-token? is fn (
  (device : Int, lifetime : Int, revision : Int, ordinal : Int), owner : (Int, Int, Int)
) -> Boolean
  (ordinal > 0) and ((device, lifetime, revision) = owner)

current-domain? is fn ((domain : Int, table : Int, available : Int, used : Int), expected : Int) -> Boolean
  domain = expected

notice-field is fn (
  (features : (Int, Int), labels : List Int, field : (Int, Int, Int, Int, Int, Int), words : List (Int, Int))
) -> (Int, Int, Int, Int, Int, Int)
  field

select-write is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int),
    binding : ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
  (token : (Int, Int, Int, Int), domain : Int, queue : Int)
) -> Optional ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), Int)
  absent : Optional ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), Int) is None
  current is current-token? (token, notice-owner (session, budget))
  current and ((queue = 0) and (current-domain? (installed-labels binding, domain)))
    false then absent
    true then Some (token, domain, source, notice-field binding, queue)

installed-write is fn (
  storage : RootStorage, request : ((Int, Int, Int, Int), Int, Int)
) -> Optional ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), Int)
  absent : Optional ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), Int) is None
  storage
    StorageAbsent then absent
    ActiveStorage fields then select-write (fields, request)

notification-write is fn (
  storage : RootStorage, request : Optional ((Int, Int, Int, Int), Int, Int)
) -> Optional ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), Int)
  absent : Optional ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), Int) is None
  request
    None then absent
    Some fields then installed-write (storage, fields)

pub storage-notification is fn (
  (assignment : StorageAssignment, storage : RootStorage), request : Optional ((Int, Int, Int, Int), Int, Int)
) -> Optional ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), Int)
  absent : Optional ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), Int) is None
  storage-current (assignment, storage)
    None then absent
    Some session then notification-write (storage, request)

same-write? is fn (
  expected : ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), Int),
  observed : Optional ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), Int)
) -> Boolean
  observed
    None then false
    Some actual then expected = actual

pub storage-notified? is fn (
  (assignment : StorageAssignment, storage : RootStorage),
  (request : Optional ((Int, Int, Int, Int), Int, Int),
    observed : Optional ((Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), Int))
) -> Boolean
  storage-notification ((assignment, storage), request)
    None then false
    Some fields then same-write? (fields, observed)

# The common and interrupt regions must both be separate from
# notification storage and reachable through the original gateway.
separate-region? is fn (
  (gateway : Int, bar : Int, base : Int, size : Int, displacement : Int, width : Int),
  (access : Int, other : Int, offset : Int, length : Int, delta : Int, span : Int)
) -> Boolean
  location is (gateway = access) and ((bar >= 0) and (bar <= 5))
  fits is (base >= 0) and ((size > 0) and ((base + size) <= 4294967296))
  separate is (not (bar = other)) or (((base + size) <= offset) or ((offset + length) <= base))
  (location and fits) and separate

# TK-DEC-782. A read clears the status. Select once and check that
# same observation against the live assignment before using either bit.
interrupt-field? is fn (
  (gateway : Int, bar : Int, base : Int, size : Int, displacement : Int, width : Int),
  notification : (Int, Int, Int, Int, Int, Int)
) -> Boolean
  field is (gateway, bar, base, size, displacement, width)
  (separate-region? (field, notification)) and ((displacement, width) = (0, 1))

status-request is fn (
  (token : (Int, Int, Int, Int), controls : (Int, Int, Int, Int), step : (Int, Int, Int, Int)),
  (source : (Int, Int, Int, Int, Int, Int, Int), status : (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  Some (token, controls, step, source, status)

matching-request? is fn (
  (token : (Int, Int, Int, Int), controls : (Int, Int, Int, Int), step : (Int, Int, Int, Int)),
  (owner : (Int, Int, Int), current : (Int, Int, Int, Int))
) -> Boolean
  matches is (current-token? (token, owner)) and (controls = current)
  matches and (transport virtio-block signal-buffers? (controls, step))

layout-interrupt is fn (
  (request : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int)), source : (Int, Int, Int, Int, Int, Int, Int), field : (Int, Int, Int, Int, Int, Int)),
  (observed : (Int, Int, Int, Int, Int, Int, Int), notification : (Int, Int, Int, Int, Int, Int), status : (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  current is (source = observed) and (field = notification)
  current and (interrupt-field? (status, field))
    false then absent
    true then status-request (request, (source, status))

active-interrupt is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int),
    binding : ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
  (request : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int)), layout : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  matching-request? (request, (notice-owner (session, budget), installed-labels binding))
    false then absent
    true then layout-interrupt ((request, source, notice-field binding), layout)

selected-interrupt is fn (
  (storage : RootStorage, request : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int))), layout : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  layout
    None then absent
    Some fields then installed-interrupt (storage, (request, fields))

installed-interrupt is fn (
  storage : RootStorage, (request : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int)), layout : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  storage
    StorageAbsent then absent
    ActiveStorage fields then active-interrupt (fields, (request, layout))

assigned-interrupt is fn (
  (storage : RootStorage, request : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int))),
  layout : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  request
    None then absent
    Some fields then selected-interrupt ((storage, fields), layout)

pub storage-interrupt is fn (
  (assignment : StorageAssignment, storage : RootStorage),
  (request : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int)), layout : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  storage-current (assignment, storage)
    None then absent
    Some session then assigned-interrupt ((storage, request), layout)

reported-status is fn (
  expected : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)),
  (observed : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)), bytes : List Int)
) -> Optional (Boolean, Boolean)
  absent : Optional (Boolean, Boolean) is None
  expected = observed
    false then absent
    true then transport virtio-pci interrupt-bits bytes

pub storage-indications is fn (
  (assignment : StorageAssignment, storage : RootStorage),
  (request : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int)), layout : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)),
    observed : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)), bytes : List Int)
) -> Optional (Boolean, Boolean)
  absent : Optional (Boolean, Boolean) is None
  storage-interrupt ((assignment, storage), (request, layout))
    None then absent
    Some expected then reported-status (expected, (observed, bytes))

# Retain the original indications for configuration handling.
pub queue-signal? is fn (indications : Optional (Boolean, Boolean)) -> Boolean
  indications
    None then false
    Some flags then flags = (true, false)

# TK-DEC-788. Derive the check from the assignment and pending work,
# both before the provider reads and again on return.
StorageReview is Union
  NoReview
  Reviewing : (((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean), ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int, Int, Int, Int), List (Int, Int), (Int, Int, Int, Int, Int, Int))

review-owner is fn (
  (device : Int, lifetime : Int, segment : Int, bus : Int, slot : Int, function : Int, length : Int),
  (revision : Int, entries : Int, size : Int, count : Int, space : Int)
) -> (Int, Int, Int, Int, Int)
  (device, lifetime, length, revision, entries)

review-profile is fn (
  (device : Int, lifetime : Int, length : Int, revision : Int, entries : Int), (low : Int, high : Int)
) -> (Int, Int, Int, Int, Int, Int, Int)
  (device, lifetime, low, high, length, revision, entries)

review-binding is fn (
  (request : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean), site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), source : (Int, Int, Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int)),
  (features : (Int, Int), labels : List Int, field : (Int, Int, Int, Int, Int, Int), words : List (Int, Int))
) -> StorageReview
  Reviewing (request, site, review-profile (review-owner (source, budget), features), words, field)

after-signal? is fn ((queue : Int, message : Int, reply : Int, index : Int)) -> Boolean
  index > 0

review-target? is fn (
  (token : (Int, Int, Int, Int), controls : (Int, Int, Int, Int), step : (Int, Int, Int, Int), pending : Boolean),
  (owner : (Int, Int, Int), labels : (Int, Int, Int, Int))
) -> Boolean
  (after-signal? step) and (matching-request? ((token, controls, step), (owner, labels)))

review-site is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), binding : ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
  (request : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean), observed : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> StorageReview
  current is review-target? (request, (notice-owner (session, budget), installed-labels binding))
  current and (source = observed)
    false then NoReview
    true then review-binding ((request, (observed, rows), source, budget), binding)

review-request is fn (
  (storage : RootStorage, request : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean)), (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> StorageReview
  storage
    StorageAbsent then NoReview
    ActiveStorage fields then review-site (fields, (request, source, rows))

review-layout is fn (
  (storage : RootStorage, request : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean)), site : Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int))
) -> StorageReview
  site
    None then NoReview
    Some fields then review-request ((storage, request), fields)

assigned-review is fn (
  (storage : RootStorage, site : Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int))), request : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean)
) -> StorageReview
  request
    None then NoReview
    Some fields then review-layout ((storage, fields), site)

storage-review is fn (
  (assignment : StorageAssignment, storage : RootStorage),
  (request : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean), site : Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)))
) -> StorageReview
  storage-current (assignment, storage)
    None then NoReview
    Some session then assigned-review ((storage, site), request)

fields-for is fn (
  site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), sequence : (Check : Type)
) -> List (Int, Int, Int, Int, Int, Int)
  transport virtio-pci running-fields (Some site, transport virtio-config running-reads sequence)

review-fields is fn (
  (request : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean), site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), profile : (Int, Int, Int, Int, Int, Int, Int), words : List (Int, Int), field : (Int, Int, Int, Int, Int, Int))
) -> List (Int, Int, Int, Int, Int, Int)
  fields-for (site, transport virtio-config running-check (profile, words))

pub storage-reads is fn (
  (assignment : StorageAssignment, storage : RootStorage), (request : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean), site : Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)))
) -> List (Int, Int, Int, Int, Int, Int)
  empty : List (Int, Int, Int, Int, Int, Int) is Empty
  storage-review ((assignment, storage), (request, site))
    NoReview then empty
    Reviewing data then review-fields data

same-notice? is fn (expected : (Int, Int, Int, Int, Int, Int), actual : Optional (Int, Int, Int, Int, Int, Int)) -> Boolean
  actual
    None then false
    Some field then expected = field

checked-notice? is fn (
  (site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), field : (Int, Int, Int, Int, Int, Int)), offset : Optional Int
) -> Boolean
  offset
    None then false
    Some index then same-notice? (field, transport virtio-pci running-notice (Some site, index))

checked-sample? is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int)),
  (sequence : (Check : Type), field : (Int, Int, Int, Int, Int, Int),
    owner : (Int, Int, Int, Int, Int, Int, Int), reports : List (Int, Int, Int, Int, Int, Int, Int))
) -> Boolean
  sample is transport virtio-pci running-words (rows, reports)
  offset is transport virtio-config running-index (sequence, sample)
  (source = owner) and (checked-notice? (((source, rows), field), offset))

reviewed is fn (
  (request : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean), site : ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)), profile : (Int, Int, Int, Int, Int, Int, Int), words : List (Int, Int), field : (Int, Int, Int, Int, Int, Int)),
  (observed : ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean), owner : (Int, Int, Int, Int, Int, Int, Int), reports : List (Int, Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean)
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean) is None
  # Recompute at receipt. Use this same check for the expected fields
  # and the reported values, including the notification offset.
  sequence is transport virtio-config running-check (profile, words)
  fields is fields-for (site, sequence)
  complete is (not (empty? fields)) and ((entry-count fields) = (entry-count reports))
  current is (request = observed) and complete
  current and (checked-sample? (site, (sequence, field, owner, reports)))
    false then absent
    true then Some request

pub storage-rechecked is fn (
  (assignment : StorageAssignment, storage : RootStorage),
  (request : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean), site : Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)),
    report : (((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean), (Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int, Int)))
) -> Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean)
  absent : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean) is None
  storage-review ((assignment, storage), (request, site))
    NoReview then absent
    Reviewing data then reviewed (data, report)

# TK-DEC-791. The cleanup owner retains this installation when
# normal admission stops. Never borrow another controller's status.
reset-owner? is fn (
  (device : Int, lifetime : Int, ticket : Int, sector : Int, count : Int),
  (source : Int, epoch : Int, revision : Int)
) -> Boolean
  ((device, lifetime) = (source, epoch)) and (ticket > 0)

reset-target? is fn (
  (token : (Int, Int, Int, Int), key : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int), step : (Int, Int, Int, Int), broken : Boolean, remaining : Int),
  (owner : (Int, Int, Int), labels : (Int, Int, Int, Int))
) -> Boolean
  current is matching-request? ((token, controls, step), (owner, labels))
  current and ((remaining > 0) and (reset-owner? (key, owner)))

reset-register is fn (
  (request : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), source : (Int, Int, Int, Int, Int, Int, Int), notification : (Int, Int, Int, Int, Int, Int)),
  fields : List (Int, Int, Int, Int, Int, Int)
) -> Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  fields
    Empty then absent
    Entry (field, rest) then selected-reset ((request, source, notification), field)

selected-reset is fn (
  (request : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), source : (Int, Int, Int, Int, Int, Int, Int), notification : (Int, Int, Int, Int, Int, Int)),
  (gateway : Int, bar : Int, base : Int, size : Int, displacement : Int, width : Int)
) -> Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  field is (gateway, bar, base, size, displacement, width)
  common is ((base % 4) = 0) and (size >= 56)
  common and (separate-region? (field, notification))
    false then absent
    true then Some (request, source, field)

reset-site is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), binding : ((Int, Int), List Int, (Int, Int, Int, Int, Int, Int), List (Int, Int))),
  (request : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), observed : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  current is reset-target? (request, (notice-owner (session, budget), installed-labels binding))
  empty : List (Int, Int, Int) is Empty
  fields is transport virtio-pci running-fields (Some (observed, rows), empty append (1, 20, 1))
  current and (source = observed)
    false then absent
    true then reset-register ((request, source, notice-field binding), fields)

reset-storage is fn (
  (storage : RootStorage, request : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int)), (source : (Int, Int, Int, Int, Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int))
) -> Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  storage
    StorageAbsent then absent
    ActiveStorage fields then reset-site (fields, (request, source, rows))

reset-layout is fn (
  (storage : RootStorage, request : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int)), site : Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int))
) -> Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  site
    None then absent
    Some fields then reset-storage ((storage, request), fields)

assigned-reset is fn (
  (storage : RootStorage, site : Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int))), request : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int)
) -> Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  request
    None then absent
    Some fields then reset-layout ((storage, fields), site)

pub storage-reset is fn (
  (assignment : StorageAssignment, storage : RootStorage),
  (request : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), site : Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)))
) -> Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int))
  absent : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
  storage-current (assignment, storage)
    None then absent
    Some session then assigned-reset ((storage, site), request)

reset-index is fn ((queue : Int, message : Int, reply : Int, index : Int)) -> Int
  index

reset-write? is fn (
  (token : (Int, Int, Int, Int), key : (Int, Int, Int, Int, Int), controls : (Int, Int, Int, Int), step : (Int, Int, Int, Int), broken : Boolean, remaining : Int)
) -> Boolean
  (reset-index step) = 0

reset-report is fn (
  request : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (value : Int, tail : List Int)
) -> Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), Int)
  absent : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), Int) is None
  byte is (value >= 0) and (value < 256)
  valid is (not (reset-write? request)) or (value = 0)
  (empty? tail) and (byte and valid)
    false then absent
    true then Some (request, value)

status-byte is fn (request : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), bytes : List Int) -> Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), Int)
  absent : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), Int) is None
  bytes
    Empty then absent
    Entry (value, tail) then reset-report (request, (value, tail))

checked-status is fn (
  (request : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), source : (Int, Int, Int, Int, Int, Int, Int), field : (Int, Int, Int, Int, Int, Int)),
  (observed : (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)), bytes : List Int)
) -> Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), Int)
  absent : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), Int) is None
  observed = (request, source, field)
    false then absent
    true then status-byte (request, bytes)

pub storage-reset-result is fn (
  (assignment : StorageAssignment, storage : RootStorage),
  (request : Optional ((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), site : Optional ((Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int, Int, Int, Int)),
    observed : (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), (Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)), bytes : List Int)
) -> Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), Int)
  absent : Optional (((Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int), Boolean, Int), Int) is None
  storage-reset ((assignment, storage), (request, site))
    None then absent
    Some expected then checked-status (expected, (observed, bytes))
