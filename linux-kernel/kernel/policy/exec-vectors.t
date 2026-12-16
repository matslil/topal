use language (version is v0.1)

# TK-LINUX-EXEC-VECTORS-001. A string observation contains the nonzero
# prefix, followed by Some true for a terminator, Some false for a
# failed read or None when the next observation is missing. A vector
# ends the same way, at the slot after its observed non-null entries.
# Only a complete pair publishes the two (spans, bytes) aggregates.
pub ExecVectors is Union
  UnobservedInput
  InaccessibleInput
  ExcessInput
  EmptyArguments
  OwnedVectors : ((List (Int, Int), List Int), (List (Int, Int), List Int))

VectorState is Union
  Incomplete
  Inaccessible
  Exhausted
  Packed : (List (Int, Int), List Int)

initial is fn () -> VectorState
  spans : List (Int, Int) is Empty
  bytes : List Int is Empty
  Packed (spans, bytes)

# A span starts at a byte offset and counts the final zero.
add-string is fn (
  (spans : List (Int, Int), bytes : List Int),
  (prefix : List Int, terminated : Boolean)
) -> VectorState
  offset : Int is entry-count bytes
  length : Int is (entry-count prefix) + 1
  terminated
    false then Inaccessible
    true then Packed (spans append (offset, length), bytes concat (prefix append 0))

finish-string is fn (
  saved : (List (Int, Int), List Int),
  (prefix : List Int, ending : Optional Boolean)
) -> VectorState
  ending
    None then Incomplete
    Some terminated then add-string (saved, (prefix, terminated))

bounded-string is fn (
  saved : (List (Int, Int), List Int),
  (prefix : List Int, ending : Optional Boolean, available : Int)
) -> VectorState
  (entry-count prefix) >= available
    true then Exhausted
    false then finish-string (saved, (prefix, ending))

read-string is fn (
  (spans : List (Int, Int), bytes : List Int),
  (prefix : List Int, ending : Optional Boolean, limit : Int)
) -> VectorState
  available is limit - (entry-count bytes)
  seen is prefix select-index (0 .. available)
  valid is seen fold true { ok, b } ok and ((b > 0) and (b < 256))
  valid
    false then Incomplete
    true then bounded-string ((spans, bytes), (prefix, ending, available))

# One more non-null slot proves a count overflow without its contents.
admit-entry is fn (
  (spans : List (Int, Int), bytes : List Int),
  (prefix : List Int, ending : Optional Boolean, count : Int, limit : Int)
) -> VectorState
  (entry-count spans) >= count
    true then Exhausted
    false then read-string ((spans, bytes), (prefix, ending, limit))

observe-entry is fn (
  state : VectorState,
  entry : (List Int, Optional Boolean, Int, Int)
) -> VectorState
  state
    Packed saved then admit-entry (saved, entry)
    otherwise state

finish-vector is fn (state : VectorState, ending : Optional Boolean) -> VectorState
  ending
    None then Incomplete
    Some terminated then check-slot (state, terminated)

check-slot is fn (state : VectorState, terminated : Boolean) -> VectorState
  terminated
    true then state
    false then Inaccessible

pack is fn (
  (entries : List (List Int, Optional Boolean), ending : Optional Boolean),
  (count : Int, limit : Int)
) -> VectorState
  # These rows are already data. Once a failure is selected the fold
  # carries it unchanged and no later row enters the string decision.
  result is entries fold (initial ()) { state, (prefix, end) } observe-entry (state, (prefix, end, count, limit))
  result
    Packed saved then finish-vector (result, ending)
    otherwise result

environment is fn (vector : Optional (List (List Int, Optional Boolean), Optional Boolean)) -> VectorState
  vector
    None then initial ()
    Some observed then pack (observed, (16, 1024))

pair is fn (arguments : (List (Int, Int), List Int), state : VectorState) -> ExecVectors
  state
    Incomplete then UnobservedInput
    Inaccessible then InaccessibleInput
    Exhausted then ExcessInput
    Packed values then OwnedVectors (arguments, values)

with-arguments is fn (
  (spans : List (Int, Int), bytes : List Int),
  env : Optional (List (List Int, Optional Boolean), Optional Boolean)
) -> ExecVectors
  empty? spans
    true then EmptyArguments
    false then pair ((spans, bytes), environment env)

arguments is fn (
  observed : (List (List Int, Optional Boolean), Optional Boolean),
  env : Optional (List (List Int, Optional Boolean), Optional Boolean)
) -> ExecVectors
  pack (observed, (8, 256))
    Incomplete then UnobservedInput
    Inaccessible then InaccessibleInput
    Exhausted then ExcessInput
    Packed values then with-arguments (values, env)

pub copy-vectors is fn (
  argv : Optional (List (List Int, Optional Boolean), Optional Boolean),
  envp : Optional (List (List Int, Optional Boolean), Optional Boolean)
) -> ExecVectors
  argv
    None then InaccessibleInput
    Some observed then arguments (observed, envp)
