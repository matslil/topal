use language (version is v0.1)

# TK-X64-DESCRIPTOR-ARGUMENTS-001. A model input is a register image.
word? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 18446744073709551616)

low-word is fn (value : Int) -> Int
  value % 4294967296

pub decode-descriptor is fn (word : Int) -> Optional Int
  absent : Optional Int is None
  word? word
    true then Some (low-word word)
    false then absent

# These predicates operate on words after the register-domain check.
pub dup3-flags? is fn (flags : Int) -> Boolean
  low is low-word flags
  low = 0
    true then true
    false then low = 524288

different? is fn (source : Int, target : Int) -> Boolean
  (low-word source) = (low-word target)
    true then false
    false then true

pub dup3-valid? is fn ((source : Int, target : Int, flags : Int)) -> Boolean
  dup3-flags? flags
    true then different? (source, target)
    false then false

invalid-words is fn () -> Record (source : Optional Int, target : Int, distinct : Boolean, close : Optional Boolean)
  no-source : Optional Int is None
  no-flag : Optional Boolean is None
  (source is no-source, target is 0, distinct is false, close is no-flag)

pub decode-dup2 is fn (source : Int, target : Int) -> Record (source : Optional Int, target : Int, distinct : Boolean, close : Optional Boolean)
  (word? source) and (word? target)
    false then invalid-words ()
    true then (source is Some (low-word source), target is low-word target, distinct is false, close is Some false)

dup3-flag is fn ((source : Int, target : Int, flags : Int)) -> Optional Boolean
  absent : Optional Boolean is None
  dup3-valid? (source, target, flags)
    false then absent
    true then Some ((low-word flags) = 524288)

pub decode-dup3 is fn ((source : Int, target : Int, flags : Int)) -> Record (source : Optional Int, target : Int, distinct : Boolean, close : Optional Boolean)
  ((word? source) and (word? target)) and (word? flags)
    false then invalid-words ()
    true then (source is Some (low-word source), target is low-word target, distinct is true, close is dup3-flag (source, target, flags))

# TK-X64-DESCRIPTOR-RESULT-001. Native signed results for the bounded profile.
pub descriptor-results is fn () -> Record (limit : Int, last-status : Int, close-bit : Int, bad-descriptor : Int, bad-argument : Int, exhausted : Int)
  (limit is 16, last-status is 4294967295, close-bit is 1, bad-descriptor is -9, bad-argument is -22, exhausted is -24)

# TK-X64-DESCRIPTOR-HANDOFF-001. Input, output, error and the
# already reopened executable. The capacity comes from descriptor-results.
standard-streams is fn () -> List (Int, Int)
  empty : List (Int, Int) is Empty
  empty append (1, 0) append (2, 1) append (3, 1)

initial-descriptions is fn () -> List (Int, Int)
  (standard-streams ()) append (4, 32768)

pub descriptor-inheritance is fn () -> Record (file-slot : Int, file-owner : Int, statuses : List Int)
  empty : List Int is Empty
  words is (initial-descriptions ()) fold empty { result, (id, status) } result append status
  (file-slot is 3, file-owner is 4, statuses is words)

pub descriptor-inherited-owners is fn (streams : List (Int, Int), member : Optional (Int, Int)) -> List (Int, Int)
  empty : List (Int, Int) is Empty
  member
    None then empty
    Some pair then streams append pair

# TK-X64-CONSOLE-STAT-001. A number reused by another owner grants
# no console identity. Unknown and non-console owners stay unselected.
pub descriptor-console is fn (initial : List (Int, Int), observed : Record (missing : Boolean, owner : Optional (Int, Int))) -> Record (missing : Boolean, console : Boolean)
  ready is initial = (initial-descriptions ())
  valid is ready and (not (observed missing))
  observed owner
    None then (missing is ready and (observed missing), console is false)
    Some pair then (missing is false, console is valid and ((standard-streams ()) contains-entry pair))
