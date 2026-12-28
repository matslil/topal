use language (version is v0.1)

# TK-DEC-522. A provider identifies the device, its lifetime and
# the platform access mode. No feature selection performs a transaction.
pub BlockFeatures is Union
  NoFeatures
  Proposed : (Int, Int, Int, Int)
  Accepted : (Int, Int, Int, Int)

word? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 4294967296)

required-high is fn (platform : Boolean) -> Int
  platform
    true then 3
    false then 1

selected-low is fn (low : Int) -> Int
  # Retain low bits 1 and 2 for limits and 5 and 6 for disk properties.
  limits is (low % 8) - (low % 2)
  properties is (low % 128) - (low % 32)
  limits + properties

pub block-choice is fn (
  (device : Int, lifetime : Int, kind : Int, status : Int),
  (low : Int, high : Int, platform : Boolean)
) -> BlockFeatures
  bound is (device > 0) and (lifetime > 0)
  identified is (kind = 2) and (status = 3)
  words is (word? low) and (word? high)
  required is required-high platform
  (bound and identified) and (words and ((high % 4) = required))
    false then NoFeatures
    true then Proposed (device, lifetime, selected-low low, required)

pub selected-features is fn (features : BlockFeatures) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  features
    Proposed chosen then Some chosen
    otherwise absent

matching-features is fn (
  chosen : (Int, Int, Int, Int),
  (device : Int, lifetime : Int, low : Int, high : Int, status : Int)
) -> BlockFeatures
  (status = 11) and (chosen = (device, lifetime, low, high))
    true then Accepted chosen
    false then NoFeatures

pub confirm-features is fn (
  features : BlockFeatures, observation : (Int, Int, Int, Int, Int)
) -> BlockFeatures
  features
    Proposed chosen then matching-features (chosen, observation)
    otherwise NoFeatures

add-field is fn (offsets : List Int, (present : Boolean, offset : Int)) -> List Int
  present
    true then offsets append offset
    false then offsets

planned-fields is fn (
  (device : Int, lifetime : Int, low : Int, high : Int), length : Int
) -> Optional List Int
  absent : Optional List Int is None
  empty : List Int is Empty
  capacity is empty append 0 append 4
  sizes is add-field (capacity, ((low % 4) >= 2, 8))
  segments is add-field (sizes, ((low % 8) >= 4, 12))
  offsets is add-field (segments, (low >= 64, 20))
  fits is offsets fold true { ok, offset } ok and ((offset + 4) <= length)
  fits
    true then Some offsets
    false then absent

pub config-offsets is fn (features : BlockFeatures, length : Int) -> Optional List Int
  absent : Optional List Int is None
  features
    Accepted chosen then planned-fields (chosen, length)
    otherwise absent

# TK-DEC-741. Carry the selected PCI configuration extent through
# both parts of feature negotiation. No caller-supplied sample size.
pub BlockSetup is Union
  NoSetup
  Configuring : (BlockFeatures, Int)

controller-offer is fn (
  (device : Int, lifetime : Int, length : Int),
  (source : Int, epoch : Int, status : Int, low : Int, high : Int, platform : Boolean)
) -> BlockSetup
  current is (device = source) and (lifetime = epoch)
  current and ((length >= 8) and (length < 4294967296))
    false then NoSetup
    true then Configuring (block-choice ((device, lifetime, 2, status), (low, high, platform)), length)

pub pci-setup is fn (
  controller : Optional (Int, Int, Int), observation : (Int, Int, Int, Int, Int, Boolean)
) -> BlockSetup
  controller
    None then NoSetup
    Some fields then controller-offer (fields, observation)

setup-choice is fn ((features : BlockFeatures, length : Int)) -> Optional (Int, Int, Int, Int)
  selected-features features

pub pci-choice is fn (setup : BlockSetup) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  setup
    NoSetup then absent
    Configuring data then setup-choice data

accept-setup is fn (
  (features : BlockFeatures, length : Int), observation : (Int, Int, Int, Int, Int)
) -> BlockSetup
  Configuring (confirm-features (features, observation), length)

pub pci-confirm is fn (setup : BlockSetup, observation : (Int, Int, Int, Int, Int)) -> BlockSetup
  setup
    NoSetup then NoSetup
    Configuring data then accept-setup (data, observation)

pub pci-config-offsets is fn (setup : BlockSetup) -> Optional List Int
  absent : Optional List Int is None
  setup
    NoSetup then absent
    Configuring data then config-offsets data

# TK-DEC-796. One immutable prefix of the common configuration
# exchange after the provider's reset. No operation accesses a device.
pub FeatureExchange is Union
  InvalidExchange
  Exchange : ((Int, Int, Int), Boolean, Int, Int, Int, Int, Int)

# Common offset, width, write, value. Read values are expectations
# except for the two device words, which supply the offer.
feature-action is fn ((step : Int, low : Int, high : Int)) -> (Int, Int, Boolean, Int)
  step
    = 1 then (20, 1, false, 0)
    = 2 then (20, 1, true, 1)
    = 3 then (20, 1, false, 1)
    = 4 then (20, 1, true, 3)
    = 5 then (20, 1, false, 3)
    = 6 then (0, 4, true, 0)
    = 7 then (4, 4, false, 0)
    = 8 then (0, 4, true, 1)
    = 9 then (4, 4, false, 0)
    = 10 then (8, 4, true, 0)
    = 11 then (12, 4, true, low)
    = 12 then (8, 4, true, 1)
    = 13 then (12, 4, true, high)
    = 14 then (20, 1, true, 11)
    otherwise (20, 1, false, 11)

driver-words is fn (
  (controller : (Int, Int, Int), platform : Boolean, first : Int, second : Int),
  (device : Int, lifetime : Int, low : Int, high : Int)
) -> FeatureExchange
  Exchange (controller, platform, first, second, low, high, 10)

feature-offer is fn (
  (device : Int, lifetime : Int, length : Int), (platform : Boolean, first : Int, second : Int)
) -> FeatureExchange
  controller is (device, lifetime, length)
  setup is pci-setup (Some controller, (device, lifetime, 3, first, second, platform))
  pci-choice setup
    None then InvalidExchange
    Some chosen then driver-words ((controller, platform, first, second), chosen)

advance-feature is fn (
  (controller : (Int, Int, Int), platform : Boolean, first : Int, second : Int, low : Int, high : Int, step : Int),
  value : Int
) -> FeatureExchange
  step
    = 7 then Exchange (controller, platform, value, 0, 0, 0, 8)
    = 9 then feature-offer (controller, (platform, first, value))
    otherwise Exchange (controller, platform, first, second, low, high, step + 1)

feature-match? is fn (
  (offset : Int, width : Int, write : Boolean, expected : Int),
  (delta : Int, size : Int, store : Boolean, value : Int)
) -> Boolean
  offered is (offset = 4) and (word? value)
  ((offset, width, write) = (delta, size, store)) and (offered or (value = expected))

check-feature is fn (
  (controller : (Int, Int, Int), platform : Boolean, first : Int, second : Int, low : Int, high : Int, step : Int),
  (ordinal : Int, delta : Int, width : Int, write : Boolean, value : Int)
) -> FeatureExchange
  expected is feature-action (step, low, high)
  current is (step <= 15) and (step = ordinal)
  current and (feature-match? (expected, (delta, width, write, value)))
    false then InvalidExchange
    true then advance-feature ((controller, platform, first, second, low, high, step), value)

receive-feature is fn (
  exchange : FeatureExchange, report : (Int, Int, Int, Boolean, Int)
) -> FeatureExchange
  exchange
    InvalidExchange then InvalidExchange
    Exchange state then check-feature (state, report)

start-exchange is fn (
  (device : Int, lifetime : Int, length : Int),
  (platform : Boolean, reports : List (Int, Int, Int, Boolean, Int))
) -> FeatureExchange
  valid is ((device > 0) and (lifetime > 0)) and ((length >= 8) and (length < 4294967296))
  start is Exchange ((device, lifetime, length), platform, 0, 0, 0, 0, 1)
  valid and ((entry-count reports) <= 15)
    false then InvalidExchange
    true then reports fold start { previous, row } receive-feature (previous, row)

# The transport checks the origin of every report before projection.
pub feature-exchange is fn (
  controller : Optional (Int, Int, Int), sample : (Boolean, List (Int, Int, Int, Boolean, Int))
) -> FeatureExchange
  controller
    None then InvalidExchange
    Some current then start-exchange (current, sample)

common-request is fn (
  step : Int, (offset : Int, width : Int, write : Boolean, value : Int)
) -> (Int, Int, Int, Optional Int)
  read : Optional Int is None
  write
    true then (step, offset, width, Some value)
    false then (step, offset, width, read)

pending-feature is fn (
  (controller : (Int, Int, Int), platform : Boolean, first : Int, second : Int, low : Int, high : Int, step : Int)
) -> Optional (Int, Int, Int, Optional Int)
  absent : Optional (Int, Int, Int, Optional Int) is None
  step <= 15
    false then absent
    true then Some (common-request (step, feature-action (step, low, high)))

pub feature-operation is fn (exchange : FeatureExchange) -> Optional (Int, Int, Int, Optional Int)
  absent : Optional (Int, Int, Int, Optional Int) is None
  exchange
    InvalidExchange then absent
    Exchange state then pending-feature state

feature-pair is fn (
  (device : Int, lifetime : Int, length : Int),
  (platform : Boolean, first : Int, second : Int, low : Int, high : Int)
) -> ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int, Int))
  ((device, lifetime, 3, first, second, platform), (device, lifetime, low, high, 11))

completed-features is fn (
  (controller : (Int, Int, Int), platform : Boolean, first : Int, second : Int, low : Int, high : Int, step : Int)
) -> Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int, Int)) is None
  step = 16
    true then Some (feature-pair (controller, (platform, first, second, low, high)))
    false then absent

pub negotiated-features is fn (
  exchange : FeatureExchange
) -> Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Boolean), (Int, Int, Int, Int, Int)) is None
  exchange
    InvalidExchange then absent
    Exchange state then completed-features state

# TK-DEC-523. Keep the two feature words, PCI generation and four
# storage limits with the original device and driver lifetime.
pub BlockLimits is Union
  NoLimits
  ChangedConfig
  StableLimits : ((Int, Int, Int, Int), Int, (Int, Int, Int, Int))

power? is fn (number : Int, ceiling : Int) -> Boolean
  powers is collect (1 iterate ({ n } n * 2) take-while ({ n } n <= ceiling))
  powers fold false { found, n } found or (n = number)

geometry? is fn (capacity : Int, unit : Int) -> Boolean
  (unit >= 512) and (power? (unit, 2147483648))
    false then false
    true then whole-blocks? (capacity, unit)

whole-blocks? is fn (capacity : Int, unit : Int) -> Boolean
  unit = 0
    true then false
    false then (capacity > 0) and (((capacity * 512) % unit) = 0)

field is fn (values : List (Int, Int), (wanted : Int, fallback : Int)) -> Int
  values fold fallback { previous, (offset, value) } at-field ((wanted, previous), (offset, value))

at-field is fn ((wanted : Int, previous : Int), (offset : Int, value : Int)) -> Int
  wanted = offset
    true then value
    false then previous

segment-count is fn (reported : Int) -> Int
  reported = 0
    true then 1
    false then reported

decode-limits is fn (
  (chosen : (Int, Int, Int, Int), revision : Int), values : List (Int, Int)
) -> BlockLimits
  capacity is (field (values, (0, 0))) + (4294967296 * (field (values, (4, 0))))
  maximum is field (values, (8, 4294967295))
  count is segment-count (field (values, (12, 1)))
  unit is field (values, (20, 512))
  (maximum > 0) and (geometry? (capacity, unit))
    false then NoLimits
    true then StableLimits (chosen, revision, (capacity, unit, maximum, count))

inspect-words is fn (
  (chosen : (Int, Int, Int, Int), revision : Int, offsets : List Int), values : List (Int, Int)
) -> BlockLimits
  empty : List Int is Empty
  actual is values fold empty { result, (offset, value) } result append offset
  valid is values fold true { ok, (offset, value) } ok and (word? value)
  valid and (actual = offsets)
    false then NoLimits
    true then decode-limits ((chosen, revision), values)

inspect-sample is fn (
  (chosen : (Int, Int, Int, Int), before : Int, after : Int, offsets : List Int), values : List (Int, Int)
) -> BlockLimits
  before = after
    false then ChangedConfig
    true then exact-fields ((chosen, before, offsets), values)

exact-fields is fn (
  (chosen : (Int, Int, Int, Int), revision : Int, offsets : List Int), values : List (Int, Int)
) -> BlockLimits
  (entry-count values) = (entry-count offsets)
    false then NoLimits
    true then inspect-words ((chosen, revision, offsets), values)

current? is fn (
  (device : Int, lifetime : Int, low : Int, high : Int),
  (source : Int, epoch : Int, status : Int, before : Int, after : Int)
) -> Boolean
  owner is (device = source) and (lifetime = epoch)
  first is (before >= 0) and (before < 256)
  last is (after >= 0) and (after < 256)
  (owner and (status = 11)) and (first and last)

check-config is fn (
  (chosen : (Int, Int, Int, Int), offsets : List Int),
  (source : Int, epoch : Int, status : Int, before : Int, after : Int, values : List (Int, Int))
) -> BlockLimits
  current? (chosen, (source, epoch, status, before, after))
    false then NoLimits
    true then inspect-sample ((chosen, before, after, offsets), values)

sample is fn (
  (chosen : (Int, Int, Int, Int), length : Int), observation : (Int, Int, Int, Int, Int, List (Int, Int))
) -> BlockLimits
  planned-fields (chosen, length)
    None then NoLimits
    Some offsets then check-config ((chosen, offsets), observation)

pub block-limits is fn (
  (features : BlockFeatures, length : Int), observation : (Int, Int, Int, Int, Int, List (Int, Int))
) -> BlockLimits
  features
    Accepted chosen then sample ((chosen, length), observation)
    otherwise NoLimits

pub pci-limits is fn (
  setup : BlockSetup, observation : (Int, Int, Int, Int, Int, List (Int, Int))
) -> BlockLimits
  setup
    NoSetup then NoLimits
    Configuring data then block-limits (data, observation)

pub stable-config is fn (limits : BlockLimits) -> Optional ((Int, Int, Int, Int), Int, (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int), Int, (Int, Int, Int, Int)) is None
  limits
    StableLimits data then Some data
    otherwise absent

pub config-changed? is fn (limits : BlockLimits) -> Boolean
  limits
    ChangedConfig then true
    otherwise false

# TK-DEC-799. Continue the feature ordinals with a fresh sample.
# The only write selects queue zero. Status, generation and all
# negotiated device words are observations from this attempt.
pub QueueSurvey is Union
  InvalidSurvey
  ChangedSurvey
  Survey : (Int, List (Int, Int, Int, Boolean), List (Int, Int), List (Int, Int))

survey-start is fn (offsets : List Int) -> QueueSurvey
  empty : List (Int, Int, Int, Boolean) is Empty
  values : List (Int, Int) is Empty
  before is empty append (1, 20, 1, false) append (1, 21, 1, false)
  selector is before append (1, 18, 2, false) append (1, 22, 2, true) append (1, 22, 2, false)
  queue is selector append (1, 24, 2, false) append (1, 28, 2, false) append (1, 30, 2, false)
  device is offsets fold queue { fields, offset } fields append (4, offset, 4, false)
  all-fields is device append (1, 21, 1, false) append (1, 20, 1, false)
  Survey (16, all-fields, values, values)

survey-common? is fn (offset : Int, value : Int) -> Boolean
  offset
    = 20 then value = 11
    = 21 then (value >= 0) and (value < 256)
    = 18 then value = 1
    = 22 then value = 0
    = 24 then (value >= 4) and (power? (value, 32768))
    = 28 then value = 0
    = 30 then (value >= 0) and (value < 65536)
    otherwise false

retain-common is fn (
  (step : Int, rest : List (Int, Int, Int, Boolean), common : List (Int, Int), words : List (Int, Int)),
  (offset : Int, value : Int)
) -> QueueSurvey
  previous is field (common, (21, value))
  (offset = 21) and (not (previous = value))
    true then ChangedSurvey
    false then Survey (step + 1, rest, common append (offset, value), words)

survey-value is fn (
  (step : Int, rest : List (Int, Int, Int, Boolean), common : List (Int, Int), words : List (Int, Int)),
  (kind : Int, offset : Int, value : Int)
) -> QueueSurvey
  kind = 4
    true then Survey (step + 1, rest, common, words append (offset, value))
    false then retain-common ((step, rest, common, words), (offset, value))

survey-report is fn (
  (step : Int, expected : (Int, Int, Int, Boolean), rest : List (Int, Int, Int, Boolean), common : List (Int, Int), words : List (Int, Int)),
  (ordinal : Int, kind : Int, offset : Int, width : Int, write : Boolean, value : Int)
) -> QueueSurvey
  matches is (step = ordinal) and (expected = (kind, offset, width, write))
  valid is (word? value) and ((kind = 4) or (survey-common? (offset, value)))
  matches and valid
    false then InvalidSurvey
    true then survey-value ((step, rest, common, words), (kind, offset, value))

survey-next is fn (
  (step : Int, pending : List (Int, Int, Int, Boolean), common : List (Int, Int), words : List (Int, Int)),
  report : (Int, Int, Int, Int, Boolean, Int)
) -> QueueSurvey
  pending
    Empty then InvalidSurvey
    Entry (first, rest) then survey-report ((step, first, rest, common, words), report)

survey-advance is fn (
  state : QueueSurvey, report : (Int, Int, Int, Int, Boolean, Int)
) -> QueueSurvey
  state
    Survey data then survey-next (data, report)
    otherwise InvalidSurvey

survey-reports is fn (
  offsets : List Int, reports : List (Int, Int, Int, Int, Boolean, Int)
) -> QueueSurvey
  (entry-count reports) <= (10 + (entry-count offsets))
    false then InvalidSurvey
    true then reports fold (survey-start offsets) { state, row } survey-advance (state, row)

pub queue-survey is fn (
  setup : BlockSetup, reports : List (Int, Int, Int, Int, Boolean, Int)
) -> QueueSurvey
  pci-config-offsets setup
    None then InvalidSurvey
    Some offsets then survey-reports (offsets, reports)

pending-survey is fn (
  (step : Int, pending : List (Int, Int, Int, Boolean), common : List (Int, Int), words : List (Int, Int))
) -> Optional (Int, (Int, Int, Int, Boolean))
  absent : Optional (Int, (Int, Int, Int, Boolean)) is None
  pending
    Empty then absent
    Entry (first, rest) then Some (step, first)

pub survey-operation is fn (state : QueueSurvey) -> Optional (Int, (Int, Int, Int, Boolean))
  absent : Optional (Int, (Int, Int, Int, Boolean)) is None
  state
    Survey data then pending-survey data
    otherwise absent

# Successful observations still require the geometry and board checks.
survey-fields is fn (
  (step : Int, pending : List (Int, Int, Int, Boolean), common : List (Int, Int), words : List (Int, Int))
) -> Optional (Int, Int, Int, List (Int, Int))
  absent : Optional (Int, Int, Int, List (Int, Int)) is None
  empty? pending
    true then Some (field (common, (21, -1)), field (common, (24, -1)), field (common, (30, -1)), words)
    false then absent

pub survey-result is fn (state : QueueSurvey) -> Optional (Int, Int, Int, List (Int, Int))
  absent : Optional (Int, Int, Int, List (Int, Int)) is None
  state
    Survey data then survey-fields data
    otherwise absent

pub survey-changed? is fn (state : QueueSurvey) -> Boolean
  state
    ChangedSurvey then true
    otherwise false

# TK-DEC-785. Recheck the running single queue without reusing
# startup observations. Keep the original words before clipping.
pub RunningCheck is Union
  NoCheck
  Checking : (Int, Int, List (Int, Int))

checked-words is fn (
  (revision : Int, entries : Int, words : List (Int, Int)), limits : BlockLimits
) -> RunningCheck
  limits
    StableLimits data then Checking (revision, entries, words)
    otherwise NoCheck

chosen-words is fn (
  (chosen : (Int, Int, Int, Int), length : Int, revision : Int, entries : Int), words : List (Int, Int)
) -> RunningCheck
  planned-fields (chosen, length)
    None then NoCheck
    Some offsets then checked-words ((revision, entries, words), exact-fields ((chosen, revision, offsets), words))

pub running-check is fn (
  (device : Int, lifetime : Int, low : Int, high : Int, length : Int, revision : Int, entries : Int), words : List (Int, Int)
) -> RunningCheck
  owner is (device > 0) and (lifetime > 0)
  accepted is ((low >= 0) and (low = (selected-low low))) and ((high = 1) or (high = 3))
  stable is (revision >= 0) and (revision < 256)
  depth is (entries >= 4) and (power? (entries, 32768))
  (owner and accepted) and (stable and depth)
    false then NoCheck
    true then chosen-words (((device, lifetime, low, high), length, revision, entries), words)

# Region, displacement, width and little-endian value. The queue
# notification offset must still select the installed PCI field.
running-sequence is fn (
  (revision : Int, entries : Int, words : List (Int, Int)), index : Int
) -> List (Int, Int, Int, Int)
  empty : List (Int, Int, Int, Int) is Empty
  before is empty append (1, 20, 1, 15) append (1, 21, 1, revision)
  queue is before append (1, 18, 2, 1) append (1, 22, 2, 0) append (1, 24, 2, entries)
  active is queue append (1, 28, 2, 1) append (1, 30, 2, index)
  sample is words fold active { result, (offset, value) } result append (4, offset, 4, value)
  sample append (1, 21, 1, revision) append (1, 20, 1, 15)

pub running-reads is fn (check : RunningCheck) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  check
    NoCheck then empty
    Checking data then (running-sequence (data, 0)) fold empty { result, (kind, offset, width, value) } result append (kind, offset, width)

read-index is fn (previous : Int, (kind : Int, offset : Int, width : Int, value : Int)) -> Int
  (kind, offset, width) = (1, 30, 2)
    true then value
    false then previous

remaining-reads is fn (
  (first : (Int, Int, Int, Int), rest : List (Int, Int, Int, Int)),
  (expected : List (Int, Int, Int, Int), row : (Int, Int, Int, Int))
) -> List (Int, Int, Int, Int)
  first = row
    true then rest
    false then expected

consume-read is fn (
  expected : List (Int, Int, Int, Int), row : (Int, Int, Int, Int)
) -> List (Int, Int, Int, Int)
  expected
    Empty then expected
    Entry (first, rest) then remaining-reads ((first, rest), (expected, row))

matching-index is fn (
  data : (Int, Int, List (Int, Int)), observed : List (Int, Int, Int, Int)
) -> Optional Int
  absent : Optional Int is None
  index is observed fold -1 { previous, row } read-index (previous, row)
  expected is running-sequence (data, index)
  # With equal lengths, even one unmatched row leaves a nonempty tail.
  exact is (entry-count observed) = (entry-count expected)
  rest is observed fold expected { pending, row } consume-read (pending, row)
  ((index >= 0) and (index < 65536)) and (exact and (empty? rest))
    true then Some index
    false then absent

pub running-index is fn (check : RunningCheck, observed : List (Int, Int, Int, Int)) -> Optional Int
  absent : Optional Int is None
  check
    NoCheck then absent
    Checking data then matching-index (data, observed)

# TK-DEC-524. Bound a direct chain in exact bytes. Only the data
# and status use writable space. The header counts toward the chain.
fits-chain? is fn ((length : Int, space : Int)) -> Boolean
  (length + 17) <= 4294967296
    false then false
    true then (length + 1) <= space

fits-data? is fn ((length : Int, segment : Int, slots : Int, space : Int)) -> Boolean
  length <= (segment * slots)
    false then false
    true then fits-chain? (length, space)

positive-segments? is fn ((length : Int, segment : Int, slots : Int, space : Int)) -> Boolean
  slots > 0
    false then false
    true then fits-data? (length, segment, slots, space)

pub transfer-fits? is fn ((length : Int, segment : Int, slots : Int, space : Int)) -> Boolean
  length > 0
    false then false
    true then positive-segments? (length, segment, slots, space)

minimum is fn (a : Int, b : Int) -> Int
  a < b
    true then a
    false then b

rounded is fn (bytes : Int, unit : Int) -> Int
  unit = 0
    true then 0
    false then bytes - (bytes % unit)

# TK-DEC-793. Reserve one writable status byte before rounding.
payload-room is fn (space : Int) -> Int
  space > 0
    false then 0
    true then space - 1

pub transfer-limit is fn ((unit : Int, segment : Int, slots : Int, space : Int)) -> Int
  ceiling is minimum (4294967279, payload-room space)
  transfer-fits? (unit, segment, slots, space)
    false then 0
    true then rounded (minimum (ceiling, segment * slots), unit)

pub BlockQueue is Union
  NoQueue
  PlannedQueue : ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int))

# Retain the session, the queue bounds including the configuration
# generation, and the feature choices through the enable readback.
bounded-queue is fn (
  (device : Int, lifetime : Int, low : Int, high : Int),
  (revision : Int, entries : Int, capacity : Int, unit : Int, segment : Int, slots : Int, space : Int)
) -> BlockQueue
  maximum is transfer-limit (unit, segment, slots, space)
  session is (device, lifetime, capacity, unit, maximum)
  budget is (revision, entries, segment, slots, space)
  (segment >= 20) and (maximum > 0)
    false then NoQueue
    true then PlannedQueue (session, budget, (low, high))

direct-queue is fn (
  (capacity : Int, unit : Int, maximum : Int, count : Int),
  (chosen : (Int, Int, Int, Int), revision : Int, entries : Int, mapping : Int, space : Int)
) -> BlockQueue
  segment is minimum (mapping, maximum)
  slots is minimum (count, entries - 2)
  bounded-queue (chosen, (revision, entries, capacity, unit, segment, slots, space))

queue-owner? is fn (
  (device : Int, lifetime : Int, low : Int, high : Int),
  (source : Int, epoch : Int, index : Int, entries : Int, enabled : Int)
) -> Boolean
  current is (device = source) and (lifetime = epoch)
  available is (index = 0) and (enabled = 0)
  (current and available) and ((entries >= 4) and (power? (entries, 32768)))

inspect-queue is fn (
  (chosen : (Int, Int, Int, Int), revision : Int, geometry : (Int, Int, Int, Int)),
  (source : Int, epoch : Int, index : Int, entries : Int, enabled : Int, mapping : Int, space : Int)
) -> BlockQueue
  queue-owner? (chosen, (source, epoch, index, entries, enabled))
    false then NoQueue
    true then direct-queue (geometry, (chosen, revision, entries, mapping, space))

pub plan-queue is fn (
  limits : BlockLimits, observation : (Int, Int, Int, Int, Int, Int, Int)
) -> BlockQueue
  limits
    StableLimits data then inspect-queue (data, observation)
    otherwise NoQueue

# TK-DEC-742. Only a selected PCI queue can reach the planner.
pci-queue is fn (
  (limits : BlockLimits, mapping : Int, space : Int),
  (device : Int, lifetime : Int, index : Int, entries : Int, enabled : Int)
) -> BlockQueue
  plan-queue (limits, (device, lifetime, index, entries, enabled, mapping, space))

selected-plan is fn (
  (limits : BlockLimits, source : Optional (Int, Int, Int, Int, Int)), (mapping : Int, space : Int)
) -> BlockQueue
  source
    None then NoQueue
    Some fields then pci-queue ((limits, mapping, space), fields)

budget-fields is fn (
  (device : Int, lifetime : Int, capacity : Int, unit : Int, maximum : Int),
  (revision : Int, entries : Int, segment : Int, slots : Int, space : Int)
) -> Optional (Int, Int, Int, Int)
  Some (entries, slots, segment, maximum)

planned-budget is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), features : (Int, Int))
) -> Optional (Int, Int, Int, Int)
  budget-fields (session, budget)

pub queue-budget is fn (queue : BlockQueue) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  queue
    NoQueue then absent
    PlannedQueue plan then planned-budget plan

# TK-DEC-744. Use the ring depth even when the device has negotiated
# fewer data segments. Each role has its own minimum alignment.
storage-part is fn (
  (device : Int, lifetime : Int, revision : Int, index : Int, entries : Int, enabled : Int),
  (domain : Int, role : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  key is (device, lifetime, revision, index, entries, domain)
  role
    = 1 then Some (key, 1, 16 * entries, 16)
    = 2 then Some (key, 2, 6 + (2 * entries), 2)
    = 3 then Some (key, 3, 6 + (8 * entries), 4)
    otherwise absent

storage-plan is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), features : (Int, Int)),
  (domain : Int, role : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  domain > 0
    false then absent
    true then storage-part (queue-key (session, budget), (domain, role))

pub queue-storage is fn (
  queue : BlockQueue, request : (Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  queue
    PlannedQueue fields then storage-plan (fields, request)
    otherwise absent

# TK-DEC-745. Buffer labels represent successful provider reports
# in publication order. The provider retains the actual resources.
pub QueuePopulation is Union
  NoPopulation
  Installing : (BlockQueue, Int, List Int)

pub plan-pci-queue is fn (
  (limits : BlockLimits, source : Optional (Int, Int, Int, Int, Int)), (mapping : Int, space : Int, domain : Int)
) -> QueuePopulation
  queue is selected-plan ((limits, source), (mapping, space))
  empty : List Int is Empty
  queue-storage (queue, (domain, 1))
    None then NoPopulation
    Some first then Installing (queue, domain, empty)

population-budget is fn (
  (queue : BlockQueue, domain : Int, labels : List Int)
) -> Optional (Int, Int, Int, Int)
  queue-budget queue

pub pci-queue-budget is fn (population : QueuePopulation) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  population
    NoPopulation then absent
    Installing data then population-budget data

next-part is fn (
  (queue : BlockQueue, domain : Int, labels : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  queue-storage (queue, (domain, (entry-count labels) + 1))

pub queue-needed is fn (population : QueuePopulation) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  population
    NoPopulation then absent
    Installing data then next-part data

# TK-DEC-863. Reserve storage before the first publication. The
# ordinary per-part planner remains the sole source of dimensions.
part-shape is fn (
  prior : List (Int, Int), (key : (Int, Int, Int, Int, Int, Int), role : Int, length : Int, alignment : Int)
) -> List (Int, Int)
  prior append (length, alignment)

include-part is fn (
  prior : List (Int, Int), part : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
) -> List (Int, Int)
  part
    None then prior
    Some fields then part-shape (prior, fields)

pool-owner is fn (
  (device : Int, lifetime : Int, revision : Int, queue : Int, depth : Int, domain : Int)
) -> (Int, Int, Int)
  (device, lifetime, domain)

queue-parts is fn (
  (queue : BlockQueue, domain : Int), (key : (Int, Int, Int, Int, Int, Int), role : Int, length : Int, alignment : Int)
) -> Optional ((Int, Int, Int), List (Int, Int))
  absent : Optional ((Int, Int, Int), List (Int, Int)) is None
  empty : List (Int, Int) is Empty
  two is include-part (empty append (length, alignment), queue-storage (queue, (domain, 2)))
  three is include-part (two, queue-storage (queue, (domain, 3)))
  ((role = 1) and ((entry-count three) = 3))
    false then absent
    true then Some (pool-owner key, three)

initial-parts is fn (
  (queue : BlockQueue, domain : Int, labels : List Int)
) -> Optional ((Int, Int, Int), List (Int, Int))
  absent : Optional ((Int, Int, Int), List (Int, Int)) is None
  next-part (queue, domain, labels)
    None then absent
    Some part then queue-parts ((queue, domain), part)

pub queue-allocation is fn (population : QueuePopulation) -> Optional ((Int, Int, Int), List (Int, Int))
  absent : Optional ((Int, Int, Int), List (Int, Int)) is None
  population
    NoPopulation then absent
    Installing data then initial-parts data

part-matches? is fn (
  (queue : BlockQueue, domain : Int, labels : List Int),
  (reported : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), label : Int)
) -> Boolean
  fresh is (label > 0) and (not (labels contains-entry label))
  next-part (queue, domain, labels)
    None then false
    Some expected then fresh and (expected = reported)

# TK-DEC-807. Preparation permits a proposal only. The provider keeps
# the device-owned buffer and supplies its reference privately.
part-reference is fn (
  (key : (Int, Int, Int, Int, Int, Int), role : Int, size : Int, alignment : Int), label : Int
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  Some (key, role, label, 0)

prepared-part is fn (
  (queue : BlockQueue, domain : Int, labels : List Int),
  (reported : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), label : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  part-matches? ((queue, domain, labels), (reported, label))
    false then absent
    true then part-reference (reported, label)

match-preparation is fn (
  population : QueuePopulation, part : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  population
    NoPopulation then absent
    Installing data then prepared-part (data, part)

pub prepared-reference is fn (
  population : QueuePopulation,
  (part : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int), cleared : Boolean, device-owned : Boolean)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  cleared and device-owned
    false then absent
    true then match-preparation (population, part)

report-part is fn (
  (queue : BlockQueue, domain : Int, labels : List Int),
  (reported : ((Int, Int, Int, Int, Int, Int), Int, Int, Int), label : Int)
) -> QueuePopulation
  part-matches? ((queue, domain, labels), (reported, label))
    false then NoPopulation
    true then Installing (queue, domain, labels append label)

pub queue-installed is fn (
  population : QueuePopulation, receipt : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int)
) -> QueuePopulation
  population
    NoPopulation then NoPopulation
    Installing data then report-part (data, receipt)

# TK-DEC-802. Use the same planning and receipt checks before and
# during activation. Never accept a fourth queue reference.
pub pci-population is fn (
  (controller : Optional (Int, Int, Int), offer : (Int, Int, Int, Int, Int, Boolean),
    acceptance : (Int, Int, Int, Int, Int), observation : (Int, Int, Int, Int, Int, List (Int, Int))),
  (selected : Optional (Int, Int, Int, Int, Int), resources : (Int, Int, Int),
    receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int))
) -> QueuePopulation
  setup is pci-confirm (pci-setup (controller, offer), acceptance)
  limits is pci-limits (setup, observation)
  queue is plan-pci-queue ((limits, selected), resources)
  (entry-count receipts) <= 3
    false then NoPopulation
    true then receipts fold queue { previous, row } queue-installed (previous, row)

# TK-DEC-750. Only complete reports identify a queue installation.
buffer-labels is fn ((queue : BlockQueue, domain : Int, labels : List Int)) -> List Int
  empty : List Int is Empty
  (entry-count labels) = 3
    false then empty
    true then (empty append domain) concat labels

pub queue-installation is fn (population : QueuePopulation) -> List Int
  empty : List Int is Empty
  population
    NoPopulation then empty
    Installing data then buffer-labels data

# TK-DEC-525. Keep enablement and driver readiness separate. Each
# observation also identifies queue zero and the configuration sample.
pub QueueConfirmation is Union
  NoConfirmation
  EnabledQueue : BlockQueue
  ReadyQueue : BlockQueue

queue-key is fn (
  (device : Int, lifetime : Int, capacity : Int, unit : Int, maximum : Int),
  (revision : Int, entries : Int, segment : Int, slots : Int, space : Int)
) -> (Int, Int, Int, Int, Int, Int)
  (device, lifetime, revision, 0, entries, 1)

same-queue? is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), features : (Int, Int)),
  observed : (Int, Int, Int, Int, Int, Int)
) -> Boolean
  (queue-key (session, budget)) = observed

matches-queue? is fn (queue : BlockQueue, observed : (Int, Int, Int, Int, Int, Int)) -> Boolean
  queue
    NoQueue then false
    PlannedQueue data then same-queue? (data, observed)

pub queue-enabled is fn (
  queue : BlockQueue, (observed : (Int, Int, Int, Int, Int, Int), status : Int)
) -> QueueConfirmation
  (status = 11) and (matches-queue? (queue, observed))
    false then NoConfirmation
    true then EnabledQueue queue

confirm-population is fn (
  (queue : BlockQueue, domain : Int, labels : List Int), observation : ((Int, Int, Int, Int, Int, Int), Int)
) -> QueueConfirmation
  (entry-count labels) = 3
    false then NoConfirmation
    true then queue-enabled (queue, observation)

pub pci-queue-enabled is fn (
  population : QueuePopulation, observation : ((Int, Int, Int, Int, Int, Int), Int)
) -> QueueConfirmation
  population
    NoPopulation then NoConfirmation
    Installing data then confirm-population (data, observation)

check-ready is fn (
  queue : BlockQueue, (observed : (Int, Int, Int, Int, Int, Int), status : Int)
) -> QueueConfirmation
  (status = 15) and (matches-queue? (queue, observed))
    false then NoConfirmation
    true then ReadyQueue queue

pub queue-ready is fn (
  enabled : QueueConfirmation, observation : ((Int, Int, Int, Int, Int, Int), Int)
) -> QueueConfirmation
  enabled
    EnabledQueue queue then check-ready (queue, observation)
    otherwise NoConfirmation

# TK-DEC-803. Ordinals 16 through 30 are reserved for the survey.
# Every read is independent, including reads immediately after writes.
activation-fields is fn (
  (device : Int, lifetime : Int, revision : Int, index : Int, entries : Int, enabled : Int)
) -> List (Int, Int, Boolean, Int)
  empty : List (Int, Int, Boolean, Int) is Empty
  selector is (22, 2, false, index)
  depth is (24, 2, false, entries)
  generation is (21, 1, false, revision)
  accepted is (20, 1, false, 11)
  running is (20, 1, false, 15)
  active is (28, 2, false, enabled)
  before is empty append accepted append generation append selector append depth
  enable is before append (28, 2, false, 0) append (28, 2, true, enabled) append active
  checked is enable append selector append depth append generation append accepted
  ready is checked append (20, 1, true, 15) append running
  ready append selector append depth append active append generation append running

ActivationPrefix is Union
  BrokenPrefix
  Remaining : (Int, List (Int, Int, Boolean, Int))

activation-report is fn (
  (step : Int, first : (Int, Int, Boolean, Int), rest : List (Int, Int, Boolean, Int)),
  (ordinal : Int, offset : Int, width : Int, write : Boolean, value : Int)
) -> ActivationPrefix
  (step = ordinal) and (first = (offset, width, write, value))
    false then BrokenPrefix
    true then Remaining (step + 1, rest)

activation-next is fn (
  (step : Int, pending : List (Int, Int, Boolean, Int)), report : (Int, Int, Int, Boolean, Int)
) -> ActivationPrefix
  pending
    Empty then BrokenPrefix
    Entry (first, rest) then activation-report ((step, first, rest), report)

activation-advance is fn (
  state : ActivationPrefix, report : (Int, Int, Int, Boolean, Int)
) -> ActivationPrefix
  state
    BrokenPrefix then BrokenPrefix
    Remaining data then activation-next (data, report)

pub QueueActivation is Union
  InvalidActivation
  PendingActivation : (Int, Int, Int, Optional Int)
  ActivatedQueue : QueueConfirmation

activation-progress is fn (
  (population : QueuePopulation, key : (Int, Int, Int, Int, Int, Int)),
  (step : Int, pending : List (Int, Int, Boolean, Int))
) -> QueueActivation
  pending
    Empty then ActivatedQueue (queue-ready (pci-queue-enabled (population, (key, 11)), (key, 15)))
    Entry (first, rest) then PendingActivation (common-request (step, first))

activation-at is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), features : (Int, Int)),
  (population : QueuePopulation, reports : List (Int, Int, Int, Boolean, Int))
) -> QueueActivation
  key is queue-key (session, budget)
  start is Remaining (31, activation-fields key)
  progress is reports fold start { previous, row } activation-advance (previous, row)
  progress
    BrokenPrefix then InvalidActivation
    Remaining data then activation-progress ((population, key), data)

activation-plan is fn (
  (queue : BlockQueue, domain : Int, labels : List Int), reports : List (Int, Int, Int, Boolean, Int)
) -> QueueActivation
  queue
    NoQueue then InvalidActivation
    PlannedQueue data then activation-at (data, (Installing (queue, domain, labels), reports))

activation-start is fn (
  population : QueuePopulation, reports : List (Int, Int, Int, Boolean, Int)
) -> QueueActivation
  population
    NoPopulation then InvalidActivation
    Installing data then activation-plan (data, reports)

pub queue-activation is fn (
  population : QueuePopulation, reports : List (Int, Int, Int, Boolean, Int)
) -> QueueActivation
  ((entry-count reports) <= 18) and ((entry-count (queue-installation population)) = 4)
    false then InvalidActivation
    true then activation-start (population, reports)

pub activation-operation is fn (state : QueueActivation) -> Optional (Int, Int, Int, Optional Int)
  absent : Optional (Int, Int, Int, Optional Int) is None
  state
    PendingActivation operation then Some operation
    otherwise absent

pub activation-confirmation is fn (state : QueueActivation) -> QueueConfirmation
  state
    ActivatedQueue confirmation then confirmation
    otherwise NoConfirmation

active-queue is fn (confirmation : QueueConfirmation) -> BlockQueue
  confirmation
    ReadyQueue queue then queue
    otherwise NoQueue

session-fields is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), features : (Int, Int))
) -> (Int, Int, Int, Int, Int)
  session

pub active-session is fn (confirmation : QueueConfirmation) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  active-queue confirmation
    NoQueue then absent
    PlannedQueue data then Some (session-fields data)

# TK-DEC-526. Keep a single source for the live session and all
# limits needed to retain a command through completion.
layout is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), features : (Int, Int))
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  Some (session, budget)

pub active-layout is fn (
  confirmation : QueueConfirmation
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int)) is None
  active-queue confirmation
    NoQueue then absent
    PlannedQueue data then layout data

# Divide length minus one so the final segment is always nonempty.
shape is fn ((full : Int, remainder : Int), segment : Int) -> Optional (Int, Int, Int)
  Some (full, segment, remainder + 1)

split is fn (
  (revision : Int, entries : Int, segment : Int, slots : Int, space : Int), length : Int
) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  (segment > 0) and (transfer-fits? (length, segment, slots, space))
    false then absent
    true then divide-segments (length, segment)

divide-segments is fn (length : Int, segment : Int) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  segment = 0
    true then absent
    false then shape ((length - 1) /% segment, segment)

request-fits? is fn (
  (device : Int, lifetime : Int, capacity : Int, unit : Int, maximum : Int), length : Int
) -> Boolean
  (length <= maximum) and ((rounded (length, unit)) = length)

split-request is fn (
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int), features : (Int, Int)), length : Int
) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  request-fits? (session, length)
    false then absent
    true then split (budget, length)

pub payload-shape is fn (confirmation : QueueConfirmation, length : Int) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  active-queue confirmation
    NoQueue then absent
    PlannedQueue data then split-request (data, length)
