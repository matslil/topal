use language (version is v0.1)
use library vfs (version is v0.1)

# TK-DEC-847. The serialized caller retains the original words and
# supplies the current table and range owners together at each step.
observe is fn (
  (table : (Table : Type), files : (Files : Type)), selected : Optional Int
) -> Record (descriptor : Optional Int, missing : Boolean, owner : Optional (Int, Int), reference : Optional (Int, Int))
  codes is vfs descriptor-arguments descriptor-results ()
  entry is vfs descriptors slots-base-reference (table, selected)
  file is vfs immutable-file ranges-file (files, entry)
  seen is vfs immutable-file range-io-reference (file, entry)
  vfs descriptors slots-io-source ((table, codes limit), (selected, seen))

# Only a selected reference enters ranges-call. Immediate results and
# other providers remain with the descriptor dispatcher.
pub request is fn (
  (table : (Table : Type), files : (Files : Type)),
  (initial : List (Int, Int), words : (Int, Int, Int, Optional Int))
) -> Record (reference : Optional (Int, Int), offset : Optional Int, count : Int)
  args is vfs descriptor-arguments decode-read words
  selected is vfs descriptor-arguments read-descriptor args
  source is observe ((table, files), selected)
  plan is vfs descriptor-arguments descriptor-read (args, (initial, source))
  vfs descriptor-arguments descriptor-read-request plan

# TK-DEC-848. Capture once before ranges-start. Only the target
# interprets these words. Copy and return take the resulting pair.
pub RangeInvocation is Union
  SavedRead : (List (Int, Int), (Int, Int, Int, Optional Int))

pub capture is fn (
  (table : (Table : Type), files : (Files : Type)),
  (initial : List (Int, Int), words : (Int, Int, Int, Optional Int))
) -> (RangeInvocation, Record (reference : Optional (Int, Int), offset : Optional Int, count : Int))
  selected is request ((table, files), (initial, words))
  (SavedRead (initial, words), selected)

destination is fn ((fd : Int, candidate : Int, count : Int, supplied : Optional Int)) -> Int
  candidate

current-offer is fn (
  (table : (Table : Type), files : (Files : Type), call : (Call : Type)),
  (initial : List (Int, Int), words : (Int, Int, Int, Optional Int))
) -> Optional (Int, List Int)
  absent : Optional (Int, List Int) is None
  current is request ((table, files), (initial, words))
  vfs immutable-file ranges-transfer ((files, call), current)
    None then absent
    Some bytes then Some (destination words, bytes)

pub offer is fn (
  (table : (Table : Type), files : (Files : Type)),
  (invocation : RangeInvocation, call : (Call : Type))
) -> Optional (Int, List Int)
  invocation
    SavedRead saved then current-offer ((table, files, call), saved)

received is fn (
  candidate : Int, (address : Int, bytes : List Int)
) -> Record (matches : Boolean, copied : Optional List Int)
  (matches is candidate = address, copied is Some bytes)

delivery is fn (
  candidate : Int, receipt : Optional (Int, List Int)
) -> Record (matches : Boolean, copied : Optional List Int)
  absent : Optional List Int is None
  receipt
    None then (matches is true, copied is absent)
    Some pair then received (candidate, pair)

publish is fn (
  (files : (Files : Type), call : (Call : Type), plan : (Plan : Type)),
  copied : Optional List Int
) -> (Files, Optional Int)
  pending is vfs immutable-file range-confirm (call, copied)
  outcome is vfs immutable-file range-outcome pending
  decision is vfs descriptor-arguments descriptor-read-return (plan, outcome)
  result is vfs immutable-file ranges-publish-read ((files, pending), decision)
  (vfs immutable-file ranges-after-read result, vfs immutable-file ranges-read-value result)

selected-file? is fn (reference : Optional (Int, Int)) -> Boolean
  reference
    None then false
    Some pair then true

finish-current is fn (
  (table : (Table : Type), files : (Files : Type), call : (Call : Type), receipt : Optional (Int, List Int)),
  (initial : List (Int, Int), words : (Int, Int, Int, Optional Int))
) -> (Files, Optional Int)
  absent : Optional Int is None
  args is vfs descriptor-arguments decode-read words
  selected is vfs descriptor-arguments read-descriptor args
  source is observe ((table, files), selected)
  plan is vfs descriptor-arguments descriptor-read (args, (initial, source))
  current is vfs descriptor-arguments descriptor-read-request plan
  returned is delivery (destination words, receipt)
  (returned matches) and (selected-file? (current reference))
    false then (files, absent)
    true then publish ((files, call, plan), returned copied)

pub finish is fn (
  (table : (Table : Type), files : (Files : Type), receipt : Optional (Int, List Int)),
  (invocation : RangeInvocation, call : (Call : Type))
) -> (Files, Optional Int)
  invocation
    SavedRead saved then finish-current ((table, files, call, receipt), saved)

# TK-DEC-849. Require a fresh provider reply at each boundary.
pub provider-offer is fn (
  (table : (Table : Type), files : (Files : Type), current : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))),
  held : (Held : Type)
) -> Optional (Int, List Int)
  pending is vfs immutable-file ranges-recheck (held, current)
  offer ((table, files), pending)

pub provider-finish is fn (
  (table : (Table : Type), files : (Files : Type), receipt : Optional (Int, List Int), current : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))),
  held : (Held : Type)
) -> (Files, Optional Int)
  pending is vfs immutable-file ranges-recheck (held, current)
  finish ((table, files, receipt), pending)
